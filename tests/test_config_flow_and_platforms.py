"""Unit tests for config flow, setup/unload, service handlers, entities, and diagnostics."""

from __future__ import annotations

import asyncio
import pathlib
import sys
from typing import Any
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from ha_stubs import (
    FakeConfigEntry,
    FakeDeviceEntry,
    FakeEntityEntry,
    FakeHass,
    _AbortFlow,
    install_ha_stubs,
)

install_ha_stubs()

from homeassistant.exceptions import (
    ConfigEntryNotReady,
    HomeAssistantError,
    ServiceValidationError,
)

from custom_components.logic_group_matrix import (
    async_remove_config_entry_device,
    async_setup,
    async_setup_entry,
    async_unload_entry,
)
from custom_components.logic_group_matrix.binary_sensor import (
    MatrixOverlayActiveBinarySensor,
    async_setup_entry as async_setup_binary_sensors,
)
from custom_components.logic_group_matrix.button import (
    MatrixSyncLedsButton,
    async_setup_entry as async_setup_buttons,
)
from custom_components.logic_group_matrix.config_flow import (
    MatrixConfigFlow,
    MatrixOptionsFlow,
)
from custom_components.logic_group_matrix.const import (
    CONF_FAILSAFE_TIMEOUT_SECONDS,
    CONF_LEGACY_TWO_STEP_RESET,
    CONF_MAX_CONCURRENT_NODES,
    CONF_OVERLAY_PACING_MS,
    CONF_STATUS_PACING_MS,
    DOMAIN,
    SERVICE_ACTIVATE_OVERLAY,
    SERVICE_BEGIN_STATUS_BATCH,
    SERVICE_CLAIM_STATUS_BUTTONS,
    SERVICE_CLEAR_OVERLAYS,
    SERVICE_COMMIT_STATUS_BATCH,
    SERVICE_CONFIGURE_DEVICE,
    SERVICE_DEACTIVATE_OVERLAY,
    SERVICE_SET_GLOBAL_RGB_LEVEL,
    SERVICE_SET_LED,
    SERVICE_UPDATE_OVERLAY,
    ZWAVE_JS_DOMAIN,
)
from custom_components.logic_group_matrix.diagnostics import (
    async_get_config_entry_diagnostics,
)
from custom_components.logic_group_matrix.entity import MatrixDeviceEntity
from custom_components.logic_group_matrix.manager import (
    DiscoveredMatrixDevice,
)
from custom_components.logic_group_matrix.profiles import PROFILE_ZRB5120
from custom_components.logic_group_matrix.sensor import (
    MatrixActiveOverlaysSensor,
    async_setup_entry as async_setup_sensors,
)
from custom_components.logic_group_matrix.services import ALL_SERVICES


def _sample_options(
    *,
    overlay_pacing_ms: int = 15,
    status_pacing_ms: int = 30,
    max_concurrent_nodes: int = 3,
    failsafe_timeout_seconds: int = 180,
    legacy_two_step_reset: bool = True,
) -> dict[str, Any]:
    return {
        CONF_OVERLAY_PACING_MS: overlay_pacing_ms,
        CONF_STATUS_PACING_MS: status_pacing_ms,
        CONF_MAX_CONCURRENT_NODES: max_concurrent_nodes,
        CONF_FAILSAFE_TIMEOUT_SECONDS: failsafe_timeout_seconds,
        CONF_LEGACY_TWO_STEP_RESET: legacy_two_step_reset,
    }


def _add_matrix_device(
    hass: FakeHass,
    device_id: str,
    model: str = "ZRB5120",
    name: str = "Wall controller",
) -> FakeDeviceEntry:
    device = FakeDeviceEntry(
        id=device_id,
        manufacturer="Logic Group",
        model=model,
        name=name,
        identifiers={(ZWAVE_JS_DOMAIN, f"home-{device_id}")},
    )
    hass.device_registry.add(device)
    return device


class TestConfigFlow(unittest.IsolatedAsyncioTestCase):
    """Achieve 100 % coverage of config_flow.py (Bronze config-flow-test-coverage)."""

    async def test_user_flow_form_and_create_entry(self) -> None:
        hass = FakeHass()
        _add_matrix_device(hass, "dev_1", "ZRB5120")
        _add_matrix_device(hass, "dev_2", "ZDB5100")

        flow = MatrixConfigFlow()
        flow.hass = hass

        form = await flow.async_step_user()
        self.assertEqual(form["type"], "form")
        self.assertEqual(form["step_id"], "user")
        self.assertEqual(form["description_placeholders"]["discovered_count"], "2")

        result = await flow.async_step_user(_sample_options())
        self.assertEqual(result["type"], "create_entry")
        self.assertEqual(result["options"][CONF_OVERLAY_PACING_MS], 15)
        self.assertIs(result["options"][CONF_LEGACY_TWO_STEP_RESET], True)

    async def test_user_flow_aborts_when_zwave_js_not_loaded(self) -> None:
        hass = FakeHass()
        hass.config.components = set()
        flow = MatrixConfigFlow()
        flow.hass = hass

        result = await flow.async_step_user()
        self.assertEqual(result["type"], "abort")
        self.assertEqual(result["reason"], "zwave_js_not_loaded")

    async def test_user_flow_aborts_when_already_configured(self) -> None:
        hass = FakeHass()
        flow = MatrixConfigFlow()
        flow.hass = hass
        flow._configured_unique_ids.add(DOMAIN)

        with self.assertRaises(_AbortFlow) as ctx:
            await flow.async_step_user()
        self.assertEqual(ctx.exception.reason, "already_configured")

    async def test_reconfigure_and_options_flow(self) -> None:
        hass = FakeHass()
        entry = FakeConfigEntry(options=_sample_options(overlay_pacing_ms=25))

        flow = MatrixConfigFlow()
        flow.hass = hass
        flow._reconfigure_entry = entry

        reconfig_form = await flow.async_step_reconfigure()
        self.assertEqual(reconfig_form["type"], "form")
        self.assertEqual(reconfig_form["step_id"], "reconfigure")

        reconfig_done = await flow.async_step_reconfigure(
            _sample_options(overlay_pacing_ms=50, max_concurrent_nodes=4)
        )
        self.assertEqual(reconfig_done["type"], "abort")
        self.assertEqual(reconfig_done["reason"], "reconfigure_successful")
        self.assertEqual(entry.options[CONF_OVERLAY_PACING_MS], 50)

        options_flow = MatrixConfigFlow.async_get_options_flow(entry)
        self.assertIsInstance(options_flow, MatrixOptionsFlow)
        options_flow.config_entry = entry

        opt_form = await options_flow.async_step_init()
        self.assertEqual(opt_form["type"], "form")
        self.assertEqual(opt_form["step_id"], "init")

        opt_done = await options_flow.async_step_init(
            _sample_options(status_pacing_ms=60, legacy_two_step_reset=False)
        )
        self.assertEqual(opt_done["type"], "create_entry")
        self.assertEqual(opt_done["data"][CONF_STATUS_PACING_MS], 60)
        self.assertIs(opt_done["data"][CONF_LEGACY_TWO_STEP_RESET], False)


class TestSetupServicesPlatformsDiagnostics(unittest.IsolatedAsyncioTestCase):
    """Cover __init__.py, services.py handlers, platforms, entity.py, and diagnostics.py."""

    async def test_setup_entry_raises_not_ready_without_zwave_js(self) -> None:
        hass = FakeHass()
        hass.config.components = set()
        entry = FakeConfigEntry()

        with self.assertRaises(ConfigEntryNotReady) as ctx:
            await async_setup_entry(hass, entry)
        self.assertEqual(ctx.exception.translation_key, "zwave_js_not_ready")

    async def test_full_lifecycle_legacy_cleanup_options_and_stale_device_removal(
        self,
    ) -> None:
        hass = FakeHass()
        entry = FakeConfigEntry(
            entry_id="matrix_entry",
            options=_sample_options(overlay_pacing_ms=0, status_pacing_ms=0),
        )
        hass.config_entries.add(entry)
        _add_matrix_device(hass, "dev_1", "ZRB5120")

        # Legacy shadow device belonging to this config entry should be cleaned up on setup.
        legacy = FakeDeviceEntry(
            id="legacy_shadow",
            identifiers={(DOMAIN, "device_dev_1")},
            config_entries={"matrix_entry"},
        )
        hass.device_registry.add(legacy)

        self.assertTrue(await async_setup(hass, {}))
        for service_name in ALL_SERVICES:
            self.assertTrue(hass.services.has_service(DOMAIN, service_name))

        self.assertTrue(await async_setup_entry(hass, entry))
        self.assertIn("legacy_shadow", hass.device_registry.removed_device_ids)

        # Update options live via update listener.
        entry.options = _sample_options(
            overlay_pacing_ms=10,
            status_pacing_ms=20,
            max_concurrent_nodes=4,
            failsafe_timeout_seconds=90,
            legacy_two_step_reset=False,
        )
        for listener in entry._update_listeners:
            await listener(hass, entry)
        self.assertEqual(entry.runtime_data.failsafe_timeout_seconds, 90)
        self.assertEqual(entry.runtime_data.transport.config.max_concurrent_nodes, 4)

        # Hub device cannot be removed; active Matrix device cannot be removed; stale device can.
        hub_device = FakeDeviceEntry(
            id="hub_dev", identifiers={(DOMAIN, entry.entry_id)}
        )
        active_device = hass.device_registry.async_get("dev_1")
        assert active_device is not None
        stale_device = FakeDeviceEntry(id="removed_dev", identifiers={(ZWAVE_JS_DOMAIN, "old")})

        self.assertFalse(await async_remove_config_entry_device(hass, entry, hub_device))
        self.assertFalse(
            await async_remove_config_entry_device(hass, entry, active_device)
        )
        self.assertTrue(
            await async_remove_config_entry_device(hass, entry, stale_device)
        )

        # Removing active device from registry cleans up overlay, shadow cache, and worker.
        await entry.runtime_data.async_activate_overlay(
            "dev_1", overlay_type="generic", leds={"1": "red"}
        )
        hass.device_registry.devices.pop("dev_1")
        hass.bus.async_fire("device_registry_updated", {})
        if hass._tasks:
            await asyncio.gather(*hass._tasks)
        self.assertNotIn("dev_1", entry.runtime_data.devices)
        self.assertNotIn("dev_1", entry.runtime_data.active_overlays)

        self.assertTrue(await async_unload_entry(hass, entry))

    async def test_all_service_handlers_and_validation_errors(self) -> None:
        fail_state = {"fail_devices": set()}

        async def _handler(record: dict[str, Any]) -> None:
            if record["target"].get("device_id") in fail_state["fail_devices"]:
                raise RuntimeError("Z-Wave timeout")

        hass = FakeHass(service_handler=_handler)
        await async_setup(hass, {})

        # Before config entry is loaded -> integration_not_loaded
        with self.assertRaises(HomeAssistantError) as err_ctx:
            await hass.services.async_call(
                DOMAIN, SERVICE_BEGIN_STATUS_BATCH, {}, return_response=True
            )
        self.assertEqual(err_ctx.exception.translation_key, "integration_not_loaded")

        entry = FakeConfigEntry(
            entry_id="matrix_entry",
            options=_sample_options(
                overlay_pacing_ms=0, status_pacing_ms=0, legacy_two_step_reset=False
            ),
        )
        hass.config_entries.add(entry)
        _add_matrix_device(hass, "dev_1", "ZRB5120")
        _add_matrix_device(hass, "dev_2", "ZDB5100")
        hass.device_registry.add(
            FakeDeviceEntry(
                id="other_dev",
                manufacturer="Fibaro",
                model="FGD212",
                identifiers={(ZWAVE_JS_DOMAIN, "home-other")},
            )
        )
        await async_setup_entry(hass, entry)

        try:
            # Unsupported device rejected on set_led and set_global_rgb_level.
            with self.assertRaises(ServiceValidationError) as ctx:
                await hass.services.async_call(
                    DOMAIN,
                    SERVICE_SET_GLOBAL_RGB_LEVEL,
                    {"device_id": "other_dev", "red": 100, "green": 100, "blue": 100},
                )
            self.assertEqual(ctx.exception.translation_key, "unsupported_device")

            # Empty device_id rejected.
            with self.assertRaises(ServiceValidationError) as ctx:
                await hass.services.async_call(
                    DOMAIN, SERVICE_SET_LED, {"device_id": ["  "], "color": "red"}
                )
            self.assertEqual(ctx.exception.translation_key, "missing_device_id")

            # Multiple device_ids rejected on activate_overlay & update_overlay.
            with self.assertRaises(ServiceValidationError) as ctx:
                await hass.services.async_call(
                    DOMAIN,
                    SERVICE_ACTIVATE_OVERLAY,
                    {"device_id": ["dev_1", "dev_2"], "overlay_type": "generic"},
                )
            self.assertEqual(
                ctx.exception.translation_key, "multiple_devices_not_supported"
            )

            # set_led with unified device_id (list) and flexible color field.
            set_res = await hass.services.async_call(
                DOMAIN,
                SERVICE_SET_LED,
                {
                    "device_id": ["dev_1", "dev_2"],
                    "buttons": ["1"],
                    "color": "green",
                    "brightness": 50,
                },
                return_response=True,
            )
            self.assertTrue(set_res["success"])
            self.assertEqual(set_res["devices_updated"], 2)
            self.assertEqual(set_res["commands_sent"], 2)

            # Activate, update, and multi-device deactivate_overlay.
            act1 = await hass.services.async_call(
                DOMAIN,
                SERVICE_ACTIVATE_OVERLAY,
                {"device_id": "dev_1", "overlay_type": "picker", "leds": {"1": "blue"}},
                return_response=True,
            )
            self.assertTrue(act1["is_active"])
            await hass.services.async_call(
                DOMAIN,
                SERVICE_ACTIVATE_OVERLAY,
                {"device_id": "dev_2", "overlay_type": "picker", "leds": {"2": "red"}},
            )
            upd1 = await hass.services.async_call(
                DOMAIN,
                SERVICE_UPDATE_OVERLAY,
                {
                    "device_id": "dev_1",
                    "overlay_type": "picker_v2",
                    "active_buttons": ["1", "2"],
                    "leds": {"2": "yellow"},
                    "metadata": {"slot": 2},
                },
                return_response=True,
            )
            self.assertEqual(upd1["overlay_type"], "picker_v2")

            multi_deact = await hass.services.async_call(
                DOMAIN,
                SERVICE_DEACTIVATE_OVERLAY,
                {"device_id": ["dev_1", "dev_2"]},
                return_response=True,
            )
            self.assertEqual(multi_deact["deactivated_count"], 2)

            # Single-device deactivate_overlay returns flat dict.
            single_deact = await hass.services.async_call(
                DOMAIN,
                SERVICE_DEACTIVATE_OVERLAY,
                {"device_id": "dev_1"},
                return_response=True,
            )
            self.assertFalse(single_deact["was_active"])

            # clear_overlays
            await hass.services.async_call(
                DOMAIN,
                SERVICE_ACTIVATE_OVERLAY,
                {"device_id": "dev_1", "overlay_type": "generic"},
            )
            await hass.services.async_call(DOMAIN, SERVICE_CLEAR_OVERLAYS, {})
            self.assertEqual(len(entry.runtime_data.active_overlays), 0)

            # Status batch flow + invalid batch error.
            batch = await hass.services.async_call(
                DOMAIN, SERVICE_BEGIN_STATUS_BATCH, {}, return_response=True
            )
            batch_id = batch["batch_id"]
            await hass.services.async_call(
                DOMAIN,
                SERVICE_CLAIM_STATUS_BUTTONS,
                {
                    "batch_id": batch_id,
                    "buttons": ["1"],
                    "color": "cyan",
                    "clear_unselected": True,
                },
            )
            with self.assertRaises(ServiceValidationError) as ctx:
                await hass.services.async_call(
                    DOMAIN,
                    SERVICE_CLAIM_STATUS_BUTTONS,
                    {"batch_id": "expired", "buttons": ["1"]},
                )
            self.assertEqual(ctx.exception.translation_key, "invalid_batch_id")

            commit_res = await hass.services.async_call(
                DOMAIN,
                SERVICE_COMMIT_STATUS_BATCH,
                {"batch_id": batch_id, "device_id": ["dev_1", "dev_2"]},
                return_response=True,
            )
            self.assertTrue(commit_res["success"])

            # configure_device (default disable_local_led_indication=True) + set_global_rgb_level.
            cfg_res = await hass.services.async_call(
                DOMAIN,
                SERVICE_CONFIGURE_DEVICE,
                {
                    "device_id": ["dev_1", "dev_2"],
                    "debounce_ms": 50,
                    "press_threshold_ms": 200,
                    "hold_threshold_ms": 500,
                },
                return_response=True,
            )
            self.assertEqual(cfg_res["devices"]["dev_1"]["model"], "ZRB5120")
            self.assertEqual(cfg_res["devices"]["dev_2"]["model"], "ZDB5100")
            zdb_params = [
                p["parameter"] for p in cfg_res["devices"]["dev_2"]["parameters_applied"]
            ]
            self.assertIn(20, zdb_params)  # default disable_local_led_indication=True
            self.assertNotIn(4, zdb_params)

            await hass.services.async_call(
                DOMAIN,
                SERVICE_SET_GLOBAL_RGB_LEVEL,
                {"device_id": "dev_1", "red": 120, "green": 80, "blue": 40},
            )

            # Partial failure on multi-device returns success=False + failed_devices;
            # Total failure raises translated HomeAssistantError.
            fail_state["fail_devices"] = {"dev_1"}
            partial = await hass.services.async_call(
                DOMAIN,
                SERVICE_SET_LED,
                {
                    "device_id": ["dev_1", "dev_2"],
                    "buttons": ["1"],
                    "color": "orange",
                    "force": True,
                },
                return_response=True,
            )
            self.assertFalse(partial["success"])
            self.assertEqual(partial["failed_devices"], ["dev_1"])

            with self.assertRaises(HomeAssistantError) as ctx:
                await hass.services.async_call(
                    DOMAIN,
                    SERVICE_SET_LED,
                    {"device_id": "dev_1", "buttons": ["1"], "color": "orange", "force": True},
                )
            self.assertEqual(ctx.exception.translation_key, "zwave_transmission_failed")

            with self.assertRaises(HomeAssistantError) as ctx:
                await hass.services.async_call(
                    DOMAIN,
                    SERVICE_CONFIGURE_DEVICE,
                    {"device_id": "dev_1"},
                )
            self.assertEqual(ctx.exception.translation_key, "zwave_transmission_failed")

            with self.assertRaises(HomeAssistantError) as ctx:
                await hass.services.async_call(
                    DOMAIN,
                    SERVICE_SET_GLOBAL_RGB_LEVEL,
                    {"device_id": "dev_1", "red": 10, "green": 10, "blue": 10},
                )
            self.assertEqual(ctx.exception.translation_key, "zwave_transmission_failed")
        finally:
            await async_unload_entry(hass, entry)

    async def test_platforms_entities_and_diagnostics(self) -> None:
        hass = FakeHass()
        entry = FakeConfigEntry(
            entry_id="matrix_entry",
            options=_sample_options(overlay_pacing_ms=0, status_pacing_ms=0),
        )
        _add_matrix_device(hass, "dev_1", "ZRB5120", "Kitchen switch")
        hass.entity_registry.add(
            FakeEntityEntry(
                entity_id="sensor.kitchen_switch_node_status",
                domain="sensor",
                platform=ZWAVE_JS_DOMAIN,
                device_id="dev_1",
                unique_id="1-node_status",
            )
        )
        hass.states.set("sensor.kitchen_switch_node_status", "alive")

        await async_setup_entry(hass, entry)
        try:
            sensors: list[MatrixActiveOverlaysSensor] = []
            binary_sensors: list[MatrixOverlayActiveBinarySensor] = []
            buttons: list[MatrixSyncLedsButton] = []

            await async_setup_sensors(hass, entry, sensors.extend)
            await async_setup_binary_sensors(hass, entry, binary_sensors.extend)
            await async_setup_buttons(hass, entry, buttons.extend)

            self.assertEqual(len(sensors), 1)
            self.assertEqual(len(binary_sensors), 1)
            self.assertEqual(len(buttons), 1)

            sensor = sensors[0]
            binary = binary_sensors[0]
            button = buttons[0]

            await sensor.async_added_to_hass()
            await binary.async_added_to_hass()
            await button.async_added_to_hass()

            self.assertEqual(sensor.native_value, 0)
            self.assertTrue(binary.available)
            self.assertFalse(binary.is_on)
            self.assertIsNone(binary.extra_state_attributes["overlay_type"])

            # Activate overlay -> sensor count 1, binary sensor on, metadata present & redacted in diagnostics.
            await entry.runtime_data.async_set_led(
                ["dev_1"], leds={"1": "white"}, brightness=50
            )
            await entry.runtime_data.async_activate_overlay(
                "dev_1",
                overlay_type="playlist_picker",
                metadata={"playlist": "Secret Mix"},
            )
            self.assertEqual(sensor.native_value, 1)
            self.assertTrue(binary.is_on)
            self.assertEqual(binary.extra_state_attributes["overlay_type"], "playlist_picker")
            self.assertIn("dev_1", sensor.extra_state_attributes["discovered_devices"])

            diag = await async_get_config_entry_diagnostics(hass, entry)
            self.assertEqual(diag["discovered_device_count"], 1)
            self.assertEqual(diag["active_overlay_count"], 1)
            self.assertEqual(
                diag["active_overlays"]["dev_1"]["playlist"], "**REDACTED**"
            )

            # Button press syncs cached LEDs.
            await entry.runtime_data.async_deactivate_overlay("dev_1")
            hass.services.calls.clear()
            await button.async_press()
            self.assertEqual(len(hass.services.calls), 1)

            # Node status dead -> entities report unavailable.
            hass.bus.async_fire(
                "state_changed",
                {
                    "entity_id": "sensor.kitchen_switch_node_status",
                    "old_state": hass.states.get("sensor.kitchen_switch_node_status"),
                    "new_state": type("S", (), {"state": "dead"})(),
                },
            )
            self.assertFalse(binary.available)
            self.assertFalse(button.available)

            # Dynamic discovery adds entities for newly paired Matrix controller.
            _add_matrix_device(hass, "dev_2", "ZDB5100", "Bedroom dimmer")
            hass.bus.async_fire("device_registry_updated", {})
            self.assertEqual(len(binary_sensors), 2)
            self.assertEqual(len(buttons), 2)

            # Fallback MatrixDeviceEntity when zwave_identifiers is empty.
            fallback_device = DiscoveredMatrixDevice(
                device_id="dev_fallback",
                name="Fallback",
                profile=PROFILE_ZRB5120,
                zwave_identifiers=frozenset(),
            )
            fallback_entity = MatrixDeviceEntity(
                entry.runtime_data, entry.entry_id, fallback_device
            )
            self.assertIn(
                (DOMAIN, "device_dev_fallback"),
                fallback_entity._attr_device_info["identifiers"],
            )
            self.assertNotIn("via_device", fallback_entity._attr_device_info)
            self.assertEqual(
                fallback_entity._attr_device_info.get("via_device_id"),
                entry.runtime_data.hub_device_id,
            )

            sensor.simulate_remove()
            binary.simulate_remove()
            button.simulate_remove()
        finally:
            await async_unload_entry(hass, entry)


if __name__ == "__main__":
    unittest.main()
