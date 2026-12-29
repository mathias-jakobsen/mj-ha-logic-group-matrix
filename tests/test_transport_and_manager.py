"""Async unit tests for ZwaveLedTransport and MatrixManager."""

from __future__ import annotations

import asyncio
import pathlib
import sys
from typing import Any
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from ha_stubs import (
    FakeDeviceEntry,
    FakeEntityEntry,
    FakeHass,
    _StubState,
    install_ha_stubs,
)

install_ha_stubs()

from custom_components.logic_group_matrix.const import (
    CC_CENTRAL_SCENE,
    CC_CONFIGURATION,
    EVENT_OVERLAY,
    LED_MODE_OVERRIDE,
    LED_MODE_STATUS_BOTH,
    ZWAVE_JS_DOMAIN,
)
from custom_components.logic_group_matrix.manager import MatrixManager
from custom_components.logic_group_matrix.profiles import (
    PROFILE_ZDB5100,
    PROFILE_ZRB5120,
)
from custom_components.logic_group_matrix.services import (
    SCHEMA_ACTIVATE_OVERLAY,
    SCHEMA_CLAIM_STATUS_BUTTONS,
    SCHEMA_COMMIT_STATUS_BATCH,
    SCHEMA_SET_LED,
    _resolve_device_ids,
)
from custom_components.logic_group_matrix.zwave_transport import TransportConfig


class TestTransportAndManager(unittest.IsolatedAsyncioTestCase):
    """Verify traffic optimization, caching, shadow restore, concurrency, and safety."""

    def _register_switch(
        self,
        hass: FakeHass,
        device_id: str,
        model: str = "ZRB5120",
        name: str = "Wall controller",
        area_id: str | None = None,
    ) -> None:
        hass.device_registry.add(
            FakeDeviceEntry(
                id=device_id,
                manufacturer="Logic Group",
                model=model,
                name=name,
                area_id=area_id,
                identifiers={(ZWAVE_JS_DOMAIN, f"home-{device_id}")},
            )
        )

    async def test_device_discovery_preserves_zwave_identifiers_and_area(self) -> None:
        hass = FakeHass()
        hass.area_registry.add("kitchen", "Kitchen")
        self._register_switch(hass, "dev_k", "ZRB5120", "Wall controller", area_id="kitchen")
        manager = MatrixManager(
            hass,
            transport_config=TransportConfig(overlay_pacing_ms=0, status_pacing_ms=0),
        )
        await manager.async_start()
        try:
            dev = manager.devices["dev_k"]
            self.assertEqual(dev.area_id, "kitchen")
            self.assertEqual(dev.area_name, "Kitchen")
            self.assertEqual(dev.zwave_identifiers, frozenset({(ZWAVE_JS_DOMAIN, "home-dev_k")}))
        finally:
            await manager.async_shutdown()

    async def test_single_packet_and_led_cache_diffing(self) -> None:
        hass = FakeHass()
        self._register_switch(hass, "dev_a", "ZRB5120")
        manager = MatrixManager(
            hass,
            transport_config=TransportConfig(overlay_pacing_ms=0, status_pacing_ms=0),
        )
        await manager.async_start()
        try:
            # First call sends 1 packet per button (4 total, NOT 8!).
            res1 = await manager.async_set_led(
                ["dev_a"],
                leds={"1": "red", "2": "green", "3": "blue", "4": "off"},
                mode=LED_MODE_STATUS_BOTH,
                brightness=100,
            )
            self.assertEqual(res1["commands_sent"], 4)
            self.assertEqual(res1["commands_skipped"], 0)
            self.assertEqual(len(hass.services.calls), 4)
            # Verify warmWhite = 112 on status_both
            self.assertEqual(
                hass.services.calls[0]["service_data"]["parameters"][0]["warmWhite"],
                112,
            )

            # Identical second call sends ZERO Z-Wave packets!
            res2 = await manager.async_set_led(
                ["dev_a"],
                leds={"1": "red", "2": "green", "3": "blue", "4": "off"},
                mode=LED_MODE_STATUS_BOTH,
                brightness=100,
            )
            self.assertEqual(res2["commands_sent"], 0)
            self.assertEqual(res2["commands_skipped"], 4)
            self.assertEqual(len(hass.services.calls), 4)

            # Changing only button 2 sends ONLY 1 packet!
            res3 = await manager.async_set_led(
                ["dev_a"],
                leds={"1": "red", "2": "yellow", "3": "blue", "4": "off"},
                mode=LED_MODE_STATUS_BOTH,
                brightness=100,
            )
            self.assertEqual(res3["commands_sent"], 1)
            self.assertEqual(res3["commands_skipped"], 3)
            self.assertEqual(hass.services.calls[-1]["service_data"]["endpoint"], 2)

            # Force=True bypasses cache.
            res4 = await manager.async_set_led(
                ["dev_a"],
                leds={"2": "yellow"},
                mode=LED_MODE_STATUS_BOTH,
                force=True,
            )
            self.assertEqual(res4["commands_sent"], 1)
        finally:
            await manager.async_shutdown()

    async def test_legacy_two_step_reset_only_when_leaving_override_or_blink(self) -> None:
        hass = FakeHass()
        self._register_switch(hass, "dev_a", "ZRB5120")
        manager = MatrixManager(
            hass,
            transport_config=TransportConfig(
                overlay_pacing_ms=0,
                status_pacing_ms=0,
                legacy_two_step_reset=True,
            ),
        )
        await manager.async_start()
        try:
            await manager.async_set_led(
                ["dev_a"], leds={"1": "green"}, mode=LED_MODE_OVERRIDE
            )
            self.assertEqual(len(hass.services.calls), 1)

            # Transition override -> status_both sends 2 packets (16 then 112).
            await manager.async_set_led(
                ["dev_a"], leds={"1": "red"}, mode=LED_MODE_STATUS_BOTH
            )
            self.assertEqual(len(hass.services.calls), 3)
            self.assertEqual(
                hass.services.calls[1]["service_data"]["parameters"][0]["warmWhite"], 16
            )
            self.assertEqual(
                hass.services.calls[2]["service_data"]["parameters"][0]["warmWhite"], 112
            )
        finally:
            await manager.async_shutdown()

    async def test_atomic_overlay_shadow_cache_and_instant_restore(self) -> None:
        hass = FakeHass()
        self._register_switch(hass, "dev_a", "ZRB5120")
        manager = MatrixManager(
            hass,
            transport_config=TransportConfig(overlay_pacing_ms=0, status_pacing_ms=0),
        )
        await manager.async_start()
        try:
            # Deactivate when nothing is active must be a 0-packet no-op (safe for lifecycle resets).
            noop = await manager.async_deactivate_overlay("dev_a")
            self.assertFalse(noop["was_active"])
            self.assertEqual(len(hass.services.calls), 0)

            # 1. Establish initial permanent status LEDs on buttons 1-4 via RAM batch.
            b1 = manager.begin_status_batch()
            self.assertTrue(
                manager.claim_status_buttons(b1, buttons=["1", "2"], color="white", brightness=20)
            )
            self.assertTrue(
                manager.claim_status_buttons(b1, buttons=["2", "3", "4"], color="blue", brightness=50)
            )
            commit1 = await manager.async_commit_status_batch(b1, ["dev_a"])
            self.assertEqual(commit1["commands_sent"], 4)
            # First-claim-wins: button 2 stays white (51,51,51), button 3 is blue (0,0,128).
            self.assertEqual(
                manager.desired_status_leds["dev_a"][2].wire_signature[:3], (51, 51, 51)
            )
            self.assertEqual(
                manager.desired_status_leds["dev_a"][3].wire_signature[:3], (0, 0, 128)
            )

            hass.services.calls.clear()

            # 2. Activate overlay locking ONLY buttons 1 and 2.
            act = await manager.async_activate_overlay(
                "dev_a",
                overlay_type="playlist_picker",
                active_buttons=["1", "2"],
                leds={"1": "green", "2": "orange"},
                brightness=80,
            )
            self.assertTrue(act["is_active"])
            self.assertEqual(act["commands_sent"], 2)
            self.assertEqual(len(hass.services.calls), 2)
            self.assertEqual(manager.get_locked_endpoints("dev_a"), {1, 2})

            hass.services.calls.clear()

            # 3. While overlay is active, status batch updates all 4 buttons.
            # Buttons 1 & 2 MUST update shadow cache ONLY (0 Z-Wave packets);
            # buttons 3 & 4 transmit immediately!
            b2 = manager.begin_status_batch()
            manager.claim_status_buttons(
                b2, buttons=["1", "2", "3", "4"], color="purple", brightness=40
            )
            commit2 = await manager.async_commit_status_batch(b2, ["dev_a"])
            self.assertEqual(commit2["commands_sent"], 2)
            sent_eps = [c["service_data"]["endpoint"] for c in hass.services.calls]
            self.assertEqual(sent_eps, [3, 4])

            hass.services.calls.clear()

            # 4. Deactivate overlay -> immediately restores FRESH purple shadow status
            # on ONLY touched buttons 1 & 2 (no dark flash, no status_led roundtrip!).
            deact = await manager.async_deactivate_overlay(
                "dev_a", event_action="playing", event_data={"playlist": "Jazz"}
            )
            self.assertTrue(deact["was_active"])
            self.assertEqual(deact["commands_sent"], 2)
            restored_eps = [c["service_data"]["endpoint"] for c in hass.services.calls]
            self.assertEqual(restored_eps, [1, 2])
            self.assertEqual(
                hass.services.calls[0]["service_data"]["parameters"][0],
                {"red": 102, "green": 0, "blue": 102, "warmWhite": 112},
            )
            # Event fired with merged payload
            self.assertEqual(hass.bus.fired_events[-1][0], EVENT_OVERLAY)
            self.assertEqual(hass.bus.fired_events[-1][1]["action"], "playing")
            self.assertEqual(hass.bus.fired_events[-1][1]["playlist"], "Jazz")
        finally:
            await manager.async_shutdown()

    async def test_external_control_invalidates_led_cache(self) -> None:
        hass = FakeHass()
        self._register_switch(hass, "dev_a", "ZRB5120")
        hass.entity_registry.add(
            FakeEntityEntry(
                entity_id="light.hallway_button_2",
                domain="light",
                platform=ZWAVE_JS_DOMAIN,
                device_id="dev_a",
                unique_id="12345.6-51-2-targetColor",
            )
        )
        hass.entity_registry.add(
            FakeEntityEntry(
                entity_id="sensor.hallway_node_status",
                domain="sensor",
                platform=ZWAVE_JS_DOMAIN,
                device_id="dev_a",
                unique_id="12345.6-node_status",
            )
        )
        manager = MatrixManager(
            hass,
            transport_config=TransportConfig(overlay_pacing_ms=0, status_pacing_ms=0),
        )
        await manager.async_start()
        try:
            await manager.async_set_led(
                ["dev_a"], leds={"1": "red", "2": "red"}, mode=LED_MODE_STATUS_BOTH
            )
            self.assertEqual(len(hass.services.calls), 2)

            # 1) External light.turn_on on button 2 invalidates ONLY button 2 cache.
            hass.bus.async_fire(
                "call_service",
                {
                    "domain": "light",
                    "service": "turn_on",
                    "service_data": {"entity_id": "light.hallway_button_2"},
                },
            )
            res = await manager.async_set_led(
                ["dev_a"], leds={"1": "red", "2": "red"}, mode=LED_MODE_STATUS_BOTH
            )
            self.assertEqual(res["commands_sent"], 1)
            self.assertEqual(hass.services.calls[-1]["service_data"]["endpoint"], 2)

            # 2) External zwave_js.invoke_cc_api CC 51 (including string "51") invalidates button 1 cache.
            hass.bus.async_fire(
                "call_service",
                {
                    "domain": ZWAVE_JS_DOMAIN,
                    "service": "invoke_cc_api",
                    "service_data": {
                        "device_id": "dev_a",
                        "command_class": "51",
                        "endpoint": 1,
                    },
                },
            )
            res2 = await manager.async_set_led(
                ["dev_a"], leds={"1": "red", "2": "red"}, mode=LED_MODE_STATUS_BOTH
            )
            self.assertEqual(res2["commands_sent"], 1)
            self.assertEqual(hass.services.calls[-1]["service_data"]["endpoint"], 1)

            # 3) Physical Central Scene press on standalone override endpoint invalidates cache,
            # while non-Central-Scene value notifications are ignored.
            await manager.async_set_led(
                ["dev_a"], leds={"3": "cyan"}, mode=LED_MODE_OVERRIDE
            )
            hass.bus.async_fire(
                "zwave_js_value_notification",
                {"device_id": "dev_a", "command_class": 32, "property_key": "003"},
            )
            ignored = await manager.async_set_led(
                ["dev_a"], leds={"3": "cyan"}, mode=LED_MODE_OVERRIDE
            )
            self.assertEqual(ignored["commands_sent"], 0)

            hass.bus.async_fire(
                "zwave_js_value_notification",
                {
                    "device_id": "dev_a",
                    "command_class": CC_CENTRAL_SCENE,
                    "property_key": "003",
                },
            )
            res3 = await manager.async_set_led(
                ["dev_a"], leds={"3": "cyan"}, mode=LED_MODE_OVERRIDE
            )
            self.assertEqual(res3["commands_sent"], 1)

            # 4) Z-Wave node dead -> alive tracks availability and invalidates entire device cache.
            hass.bus.async_fire(
                "state_changed",
                {
                    "entity_id": "sensor.hallway_node_status",
                    "old_state": _StubState("alive"),
                    "new_state": _StubState("dead"),
                },
            )
            self.assertFalse(manager.is_device_available("dev_a"))

            hass.bus.async_fire(
                "state_changed",
                {
                    "entity_id": "sensor.hallway_node_status",
                    "old_state": _StubState("dead"),
                    "new_state": _StubState("alive"),
                },
            )
            self.assertTrue(manager.is_device_available("dev_a"))
            res4 = await manager.async_set_led(
                ["dev_a"], leds={"1": "red", "2": "red"}, mode=LED_MODE_STATUS_BOTH
            )
            self.assertEqual(res4["commands_sent"], 2)
        finally:
            await manager.async_shutdown()

    async def test_model_safe_configure_device_and_global_rgb_level(self) -> None:
        hass = FakeHass()
        self._register_switch(hass, "dev_zrb", "ZRB5120")
        self._register_switch(hass, "dev_zdb", "ZDB5100")
        manager = MatrixManager(
            hass,
            transport_config=TransportConfig(overlay_pacing_ms=0, status_pacing_ms=0),
        )
        await manager.async_start()
        try:
            applied_zrb = await manager.transport.async_configure_device(
                "dev_zrb",
                PROFILE_ZRB5120,
                decouple_outputs=True,
                enable_central_scene=True,
                enable_enhanced_led=True,
                disable_local_led_indication=True,
            )
            zrb_params = [item["parameter"] for item in applied_zrb]
            self.assertEqual(zrb_params, [1, 2, 3, 4, 7, 10, 20, 28, 36, 44])

            applied_zdb = await manager.transport.async_configure_device(
                "dev_zdb",
                PROFILE_ZDB5100,
                decouple_outputs=True,
                enable_central_scene=True,
                enable_enhanced_led=True,
                disable_local_led_indication=False,
            )
            zdb_params = [item["parameter"] for item in applied_zdb]
            # CRITICAL SAFETY CHECK: ZDB5100 ONLY sets Parameter 1, NEVER 2, 3, or 4!
            self.assertEqual(zdb_params, [1, 7, 10])
            for unsafe in (2, 3, 4):
                self.assertNotIn(unsafe, zdb_params)

            # Parameter 14 single-packet 4-byte unsigned global RGB level.
            hass.services.calls.clear()
            await manager.transport.async_set_global_rgb_level("dev_zdb", 128, 64, 32)
            self.assertEqual(len(hass.services.calls), 1)
            call_data = hass.services.calls[0]["service_data"]
            self.assertEqual(call_data["command_class"], CC_CONFIGURATION)
            expected_packed = (128 << 24) | (64 << 16) | (32 << 8)
            self.assertEqual(call_data["parameters"][0]["parameter"], 14)
            self.assertEqual(call_data["parameters"][0]["value"], expected_packed)
            self.assertEqual(call_data["parameters"][0]["valueSize"], 4)
        finally:
            await manager.async_shutdown()

    async def test_global_concurrency_limit_and_error_recovery(self) -> None:
        in_flight = 0
        max_observed = 0
        fail_once = {"triggered": False}

        async def _slow_handler(record: dict[str, Any]) -> None:
            nonlocal in_flight, max_observed
            in_flight += 1
            max_observed = max(max_observed, in_flight)
            try:
                await asyncio.sleep(0.02)
                if not fail_once["triggered"] and record["target"].get("device_id") == "dev_1":
                    fail_once["triggered"] = True
                    raise RuntimeError("Simulated Z-Wave TX timeout")
            finally:
                in_flight -= 1

        hass = FakeHass(service_handler=_slow_handler)
        for idx in range(1, 5):
            self._register_switch(hass, f"dev_{idx}", "ZRB5120")

        manager = MatrixManager(
            hass,
            transport_config=TransportConfig(
                overlay_pacing_ms=0,
                status_pacing_ms=0,
                max_concurrent_nodes=2,
            ),
        )
        await manager.async_start()
        try:
            await manager.async_set_led(
                ["dev_1", "dev_2", "dev_3", "dev_4"],
                leds={"1": "green"},
                mode=LED_MODE_STATUS_BOTH,
            )
            self.assertLessEqual(max_observed, 2)
            self.assertEqual(manager.transport.stats.commands_failed, 1)
            # Failed endpoint must NOT be cached, so retry succeeds!
            retry = await manager.async_set_led(
                ["dev_1"], leds={"1": "green"}, mode=LED_MODE_STATUS_BOTH
            )
            self.assertEqual(retry["commands_sent"], 1)
        finally:
            await manager.async_shutdown()

    async def test_failsafe_watchdog_auto_releases_and_restores(self) -> None:
        hass = FakeHass()
        self._register_switch(hass, "dev_a", "ZRB5120")
        manager = MatrixManager(
            hass,
            transport_config=TransportConfig(overlay_pacing_ms=0, status_pacing_ms=0),
            failsafe_timeout_seconds=120,
        )
        await manager.async_start()
        try:
            await manager.async_set_led(
                ["dev_a"], leds={"1": "white"}, brightness=10, mode=LED_MODE_STATUS_BOTH
            )
            await manager.async_activate_overlay(
                "dev_a", overlay_type="generic", active_buttons=["1"], leds={"1": "red"}
            )
            self.assertEqual(len(hass.scheduled_callbacks), 1)
            delay, cb = hass.scheduled_callbacks[0]
            self.assertEqual(delay, 120)

            # Simulate timer firing.
            cb(None)
            await asyncio.gather(*hass._tasks)
            self.assertNotIn("dev_a", manager.active_overlays)
            self.assertEqual(hass.bus.fired_events[-1][1]["action"], "timeout")
        finally:
            await manager.async_shutdown()

    async def test_service_schemas_preserve_lists_and_bools_under_ha_cv_string(self) -> None:
        """Regression test: HA cv.string coerces lists/bools to str; schemas must preserve them."""
        claim_data = SCHEMA_CLAIM_STATUS_BUTTONS(
            {
                "batch_id": "batch-1",
                "buttons": ["1", "2", "3", "4"],
                "color": [255, 128, 0],
                "brightness": 31,
            }
        )
        self.assertEqual(claim_data["buttons"], ["1", "2", "3", "4"])
        self.assertEqual(claim_data["color"], [255, 128, 0])

        claim_bool = SCHEMA_CLAIM_STATUS_BUTTONS(
            {"batch_id": "batch-2", "buttons": [1, 3], "color": False}
        )
        self.assertEqual(claim_bool["buttons"], ["1", "3"])
        self.assertIs(claim_bool["color"], False)

        commit_data = SCHEMA_COMMIT_STATUS_BATCH(
            {"batch_id": "batch-1", "device_id": ["dev_1", "dev_2", "dev_3"]}
        )
        self.assertEqual(
            _resolve_device_ids(commit_data), ["dev_1", "dev_2", "dev_3"]
        )

        act_data = SCHEMA_ACTIVATE_OVERLAY(
            {
                "device_id": "dev_1",
                "active_buttons": ["1", "2"],
                "leds": {"1": "green", "2": "red"},
            }
        )
        self.assertEqual(act_data["device_id"], ["dev_1"])
        self.assertEqual(act_data["active_buttons"], ["1", "2"])

        set_led_data = SCHEMA_SET_LED(
            {
                "device_id": ["dev_1", "dev_2"],
                "buttons": "1,3",
                "color": "red",
            }
        )
        self.assertEqual(_resolve_device_ids(set_led_data), ["dev_1", "dev_2"])
        self.assertEqual(set_led_data["buttons"], ["1,3"])

    async def test_edge_cases_coalescing_empty_batches_and_device_light_invalidation(
        self,
    ) -> None:
        hass = FakeHass()
        self._register_switch(hass, "dev_a", "ZRB5120")
        manager = MatrixManager(
            hass,
            transport_config=TransportConfig(overlay_pacing_ms=0, status_pacing_ms=0),
        )
        await manager.async_start()
        try:
            # Empty commands no-op
            empty_led = await manager.async_set_led(["dev_a"], buttons="")
            self.assertEqual(empty_led["commands_sent"], 0)

            # Empty sync & empty clear_overlays & update_overlay when inactive
            self.assertEqual(await manager.async_sync_device_leds("dev_a"), (0, 0, 0))
            self.assertEqual((await manager.async_clear_overlays())["cleared_count"], 0)
            inactive_upd = await manager.async_update_overlay("dev_a", leds={"1": "red"})
            self.assertFalse(inactive_upd["is_active"])

            # Empty/invalid commit_status_batch returns clean zero result
            empty_commit = await manager.async_commit_status_batch("missing", ["dev_a"])
            self.assertEqual(empty_commit["devices_updated"], 0)

            # Status coalescing & cancel_pending_status (both full and per-endpoint)
            from custom_components.logic_group_matrix.led import build_led_command

            cmd_red = build_led_command(1, color="red", mode=LED_MODE_STATUS_BOTH)
            cmd_blue = build_led_command(1, color="blue", mode=LED_MODE_STATUS_BOTH)
            cmd_green = build_led_command(2, color="green", mode=LED_MODE_STATUS_BOTH)
            await manager.transport.async_send_status("dev_a", {}, wait=False)
            await manager.transport.async_send_status("dev_a", {1: cmd_red, 2: cmd_green}, wait=False)
            await manager.transport.async_send_status("dev_a", {1: cmd_blue}, wait=False)
            manager.transport.cancel_pending_status("dev_a")
            self.assertGreaterEqual(manager.transport.stats.commands_coalesced, 1)

            # External light.turn_on targeting device_id invalidates entire device cache.
            await manager.async_set_led(["dev_a"], leds={"1": "red"})
            hass.bus.async_fire(
                "call_service",
                {
                    "domain": "light",
                    "service": "turn_on",
                    "service_data": {"device_id": "dev_a"},
                },
            )
            res = await manager.async_set_led(["dev_a"], leds={"1": "red"})
            self.assertEqual(res["commands_sent"], 1)

            # Prune expired batches
            expired_id = manager.begin_status_batch()
            manager._status_batches[expired_id].created_monotonic -= 120.0
            manager.begin_status_batch()
            self.assertNotIn(expired_id, manager._status_batches)

            # Fire event on activate_overlay
            act = await manager.async_activate_overlay(
                "dev_a", overlay_type="generic", fire_event=True
            )
            self.assertTrue(act["is_active"])
            self.assertEqual(hass.bus.fired_events[-1][1]["action"], "activate")
        finally:
            await manager.async_shutdown()


if __name__ == "__main__":
    unittest.main()
