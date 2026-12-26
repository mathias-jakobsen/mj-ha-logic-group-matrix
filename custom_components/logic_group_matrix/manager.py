"""Central runtime manager for Logic Group Matrix devices, overlays, and status LED shadow cache."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import logging
import time
from typing import TYPE_CHECKING, Any
import uuid

from .const import (
    ALL_BUTTON_STRINGS,
    CC_SWITCH_COLOR,
    DEFAULT_BLINK_INTERVAL,
    DEFAULT_FAILSAFE_TIMEOUT_SECONDS,
    EVENT_OVERLAY,
    LED_MODE_OVERRIDE,
    LED_MODE_STATUS_BOTH,
    STATUS_BATCH_TTL_SECONDS,
    VALID_BUTTON_ENDPOINTS,
    ZWAVE_JS_DOMAIN,
)
from .led import (
    LedCommand,
    build_led_command,
    build_off_command,
    normalize_button_endpoints,
    resolve_button_commands,
)
from .profiles import MatrixDeviceProfile, resolve_matrix_profile
from .zwave_transport import TransportConfig, ZwaveLedTransport

if TYPE_CHECKING:
    from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant

_LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class DiscoveredMatrixDevice:
    """Tracked Logic Group Matrix Z-Wave device discovered in Home Assistant."""

    device_id: str
    name: str
    profile: MatrixDeviceProfile
    zwave_identifiers: frozenset[tuple[str, str]] = frozenset()
    area_id: str | None = None
    area_name: str | None = None


@dataclass(slots=True)
class OverlaySession:
    """Active transient overlay state for a single Matrix wall controller."""

    device_id: str
    overlay_type: str
    active_buttons: tuple[int, ...]
    touched_endpoints: set[int]
    metadata: dict[str, Any]
    activated_at: datetime
    failsafe_expires_at: datetime | None
    failsafe_cancel: CALLBACK_TYPE | None = None

    def to_attribute_dict(self) -> dict[str, Any]:
        """Serialize overlay session for sensor/binary_sensor attributes."""
        data: dict[str, Any] = {
            "overlay_type": self.overlay_type,
            "active_buttons": [str(ep) for ep in self.active_buttons],
            "activated_at": self.activated_at.isoformat(),
        }
        if self.failsafe_expires_at is not None:
            data["failsafe_expires_at"] = self.failsafe_expires_at.isoformat()
        if self.metadata:
            data.update(self.metadata)
        return data


@dataclass(slots=True)
class StatusBatch:
    """Short-lived in-memory first-claim-wins button staging batch."""

    batch_id: str
    created_monotonic: float
    claimed: dict[int, LedCommand] = field(default_factory=dict)


class MatrixManager:
    """Central manager coordinating Matrix devices, overlays, shadow status LEDs, and transport."""

    def __init__(
        self,
        hass: HomeAssistant,
        transport_config: TransportConfig | None = None,
        failsafe_timeout_seconds: int = DEFAULT_FAILSAFE_TIMEOUT_SECONDS,
    ) -> None:
        """Initialize the Matrix runtime manager."""
        self._hass = hass
        self._transport = ZwaveLedTransport(hass, config=transport_config)
        self._failsafe_timeout_seconds = failsafe_timeout_seconds

        self._devices: dict[str, DiscoveredMatrixDevice] = {}
        self._light_entity_to_device: dict[str, tuple[str, int | None]] = {}
        self._node_status_entity_to_device: dict[str, str] = {}

        self._active_overlays: dict[str, OverlaySession] = {}
        self._desired_status_leds: dict[str, dict[int, LedCommand]] = {}
        self._status_batches: dict[str, StatusBatch] = {}

        self._state_listeners: set[Callable[[], None]] = set()
        self._device_added_listeners: set[Callable[[DiscoveredMatrixDevice], None]] = set()
        self._unsub_callbacks: list[CALLBACK_TYPE] = []

    @property
    def transport(self) -> ZwaveLedTransport:
        """Return the underlying Z-Wave transport engine."""
        return self._transport

    @property
    def devices(self) -> dict[str, DiscoveredMatrixDevice]:
        """Return discovered Matrix devices keyed by HA device_id."""
        return self._devices

    @property
    def active_overlays(self) -> dict[str, OverlaySession]:
        """Return active overlay sessions keyed by HA device_id."""
        return self._active_overlays

    @property
    def desired_status_leds(self) -> dict[str, dict[int, LedCommand]]:
        """Return the shadow permanent status LED cache."""
        return self._desired_status_leds

    @property
    def failsafe_timeout_seconds(self) -> int:
        """Return default overlay failsafe timeout in seconds."""
        return self._failsafe_timeout_seconds

    def add_state_listener(self, callback: Callable[[], None]) -> CALLBACK_TYPE:
        """Subscribe an entity callback to overlay/device state changes."""
        self._state_listeners.add(callback)

        def _unsub() -> None:
            self._state_listeners.discard(callback)

        return _unsub

    def add_device_added_listener(
        self, callback: Callable[[DiscoveredMatrixDevice], None]
    ) -> CALLBACK_TYPE:
        """Subscribe a platform callback for newly discovered Matrix devices."""
        self._device_added_listeners.add(callback)

        def _unsub() -> None:
            self._device_added_listeners.discard(callback)

        return _unsub

    def _notify_state_listeners(self) -> None:
        """Notify all subscribed entity callbacks immediately."""
        for listener in list(self._state_listeners):
            try:
                listener()
            except Exception:  # noqa: BLE001
                _LOGGER.exception("Error notifying Logic Group Matrix entity listener")

    def update_options(
        self,
        *,
        transport_config: TransportConfig,
        failsafe_timeout_seconds: int,
    ) -> None:
        """Apply updated Options Flow settings without reloading the integration."""
        self._transport.update_config(transport_config)
        self._failsafe_timeout_seconds = failsafe_timeout_seconds

    def get_overlays_attribute(self) -> dict[str, dict[str, Any]]:
        """Return the sensor overlays attribute mapping device_id -> session dict."""
        return {
            device_id: session.to_attribute_dict()
            for device_id, session in self._active_overlays.items()
        }

    def get_locked_endpoints(self, device_id: str) -> set[int]:
        """Return set of endpoints currently locked by an active overlay on device_id."""
        session = self._active_overlays.get(device_id)
        if session is None:
            return set()
        if not session.active_buttons:
            return set(VALID_BUTTON_ENDPOINTS)
        return set(session.active_buttons)

    def get_device_profile(self, device_id: str) -> MatrixDeviceProfile | None:
        """Resolve the MatrixDeviceProfile for a device_id (cached or via device registry)."""
        discovered = self._devices.get(device_id)
        if discovered is not None:
            return discovered.profile

        from homeassistant.helpers import device_registry as dr

        dev_reg = dr.async_get(self._hass)
        dev_entry = dev_reg.async_get(device_id)
        if dev_entry is None:
            return None
        return resolve_matrix_profile(dev_entry)

    async def async_start(self) -> None:
        """Discover existing Matrix devices and register Home Assistant event listeners."""
        from homeassistant.const import (
            EVENT_CALL_SERVICE,
            EVENT_HOMEASSISTANT_STARTED,
            EVENT_STATE_CHANGED,
        )
        from homeassistant.helpers import device_registry as dr
        from homeassistant.helpers import entity_registry as er

        self._refresh_discovered_devices()
        self._rebuild_entity_maps()

        def _handle_device_registry_updated(event: Event) -> None:
            self._refresh_discovered_devices()
            self._rebuild_entity_maps()

        def _handle_entity_registry_updated(event: Event) -> None:
            self._rebuild_entity_maps()

        def _handle_ha_started(event: Event) -> None:
            self._refresh_discovered_devices()
            self._rebuild_entity_maps()

        self._unsub_callbacks.append(
            self._hass.bus.async_listen(
                dr.EVENT_DEVICE_REGISTRY_UPDATED, _handle_device_registry_updated
            )
        )
        self._unsub_callbacks.append(
            self._hass.bus.async_listen(
                er.EVENT_ENTITY_REGISTRY_UPDATED, _handle_entity_registry_updated
            )
        )
        self._unsub_callbacks.append(
            self._hass.bus.async_listen(
                EVENT_HOMEASSISTANT_STARTED, _handle_ha_started
            )
        )
        self._unsub_callbacks.append(
            self._hass.bus.async_listen(EVENT_CALL_SERVICE, self._handle_call_service)
        )
        self._unsub_callbacks.append(
            self._hass.bus.async_listen(
                "zwave_js_value_notification", self._handle_zwave_value_notification
            )
        )
        self._unsub_callbacks.append(
            self._hass.bus.async_listen(EVENT_STATE_CHANGED, self._handle_state_changed)
        )

    async def async_shutdown(self) -> None:
        """Unsubscribe all listeners, cancel failsafe timers, and stop workers."""
        for unsub in self._unsub_callbacks:
            unsub()
        self._unsub_callbacks.clear()

        for session in self._active_overlays.values():
            if session.failsafe_cancel is not None:
                session.failsafe_cancel()
                session.failsafe_cancel = None
        self._active_overlays.clear()
        self._status_batches.clear()

        await self._transport.async_shutdown()

    def _refresh_discovered_devices(self) -> None:
        """Scan HA device registry for Logic Group Matrix ZRB5120 / ZDB5100 controllers."""
        from homeassistant.helpers import area_registry as ar
        from homeassistant.helpers import device_registry as dr

        dev_reg = dr.async_get(self._hass)
        area_reg = ar.async_get(self._hass)
        found_ids: set[str] = set()
        newly_added: list[DiscoveredMatrixDevice] = []
        changed = False

        for device_entry in dev_reg.devices:
            if device_entry.disabled:
                continue
            profile = resolve_matrix_profile(device_entry)
            if profile is None:
                continue

            found_ids.add(device_entry.id)
            zwave_ids = frozenset(
                identifier
                for identifier in device_entry.identifiers
                if identifier[0] == ZWAVE_JS_DOMAIN
            )
            area_entry = (
                area_reg.async_get_area(device_entry.area_id)
                if device_entry.area_id
                else None
            )
            resolved_area_name = area_entry.name if area_entry is not None else None
            name = (
                device_entry.name_by_user
                or device_entry.name
                or f"{profile.display_name} ({device_entry.id[:6]})"
            )
            existing = self._devices.get(device_entry.id)
            if existing is None:
                discovered = DiscoveredMatrixDevice(
                    device_id=device_entry.id,
                    name=name,
                    profile=profile,
                    zwave_identifiers=zwave_ids,
                    area_id=device_entry.area_id,
                    area_name=resolved_area_name,
                )
                self._devices[device_entry.id] = discovered
                newly_added.append(discovered)
                changed = True
            elif (
                existing.name != name
                or existing.area_id != device_entry.area_id
                or existing.area_name != resolved_area_name
                or existing.zwave_identifiers != zwave_ids
            ):
                existing.name = name
                existing.area_id = device_entry.area_id
                existing.area_name = resolved_area_name
                existing.zwave_identifiers = zwave_ids
                changed = True

        removed_ids = set(self._devices.keys()) - found_ids
        for removed_id in removed_ids:
            self._devices.pop(removed_id, None)
            self._transport.invalidate_cache(removed_id)
            changed = True

        for discovered in newly_added:
            for listener in list(self._device_added_listeners):
                try:
                    listener(discovered)
                except Exception:  # noqa: BLE001
                    _LOGGER.exception(
                        "Error handling newly discovered Matrix device %s",
                        discovered.device_id,
                    )

        if changed:
            self._notify_state_listeners()

    def _rebuild_entity_maps(self) -> None:
        """Map Z-Wave JS light and node-status entities belonging to Matrix devices."""
        from homeassistant.helpers import entity_registry as er

        ent_reg = er.async_get(self._hass)
        light_map: dict[str, tuple[str, int | None]] = {}
        status_map: dict[str, str] = {}

        for entity_entry in ent_reg.entities.values():
            if (
                entity_entry.platform != ZWAVE_JS_DOMAIN
                or entity_entry.device_id not in self._devices
            ):
                continue

            device_id = entity_entry.device_id
            if entity_entry.domain == "light":
                endpoint = _infer_endpoint_from_unique_id(entity_entry.unique_id)
                light_map[entity_entry.entity_id] = (device_id, endpoint)
            elif (
                entity_entry.domain == "sensor"
                and "node_status" in (entity_entry.entity_id or "")
            ):
                status_map[entity_entry.entity_id] = device_id

        self._light_entity_to_device = light_map
        self._node_status_entity_to_device = status_map

    def _handle_call_service(self, event: Event) -> None:
        """Invalidate LED cache when an external caller controls Matrix LEDs directly."""
        domain = event.data.get("domain")
        service = event.data.get("service")
        service_data = event.data.get("service_data")
        if not isinstance(service_data, Mapping):
            return

        if domain == ZWAVE_JS_DOMAIN and service == "invoke_cc_api":
            if service_data.get("command_class") != CC_SWITCH_COLOR:
                return
            target_devices = _extract_id_list(service_data.get("device_id"))
            endpoint_raw = service_data.get("endpoint")
            endpoints: list[int] | None = None
            if endpoint_raw is not None:
                try:
                    ep = int(endpoint_raw)
                    if ep in VALID_BUTTON_ENDPOINTS:
                        endpoints = [ep]
                except (TypeError, ValueError):
                    endpoints = None

            for device_id in target_devices:
                if device_id in self._devices and not self._transport.is_in_flight(
                    device_id
                ):
                    self._transport.invalidate_cache(
                        device_id, endpoints=endpoints, external=True
                    )
            return

        if domain == "light" and service in ("turn_on", "turn_off", "toggle"):
            entity_ids = _extract_id_list(service_data.get("entity_id"))
            for entity_id in entity_ids:
                mapping = self._light_entity_to_device.get(entity_id)
                if mapping is not None:
                    device_id, endpoint = mapping
                    self._transport.invalidate_cache(
                        device_id,
                        endpoints=[endpoint] if endpoint is not None else None,
                        external=True,
                    )

    def _handle_zwave_value_notification(self, event: Event) -> None:
        """Invalidate standalone override cache on physical keypress (manual p. 14)."""
        device_id = event.data.get("device_id")
        if not isinstance(device_id, str) or device_id not in self._devices:
            return
        if device_id in self._active_overlays:
            return

        raw_key = event.data.get("property_key")
        try:
            endpoint = int(raw_key)
        except (TypeError, ValueError):
            return

        if endpoint in VALID_BUTTON_ENDPOINTS and self._transport.is_endpoint_standalone_override(
            device_id, endpoint
        ):
            self._transport.invalidate_cache(device_id, endpoints=[endpoint], external=True)

    def _handle_state_changed(self, event: Event) -> None:
        """Invalidate LED cache if a Matrix Z-Wave node recovers from dead/unavailable."""
        entity_id = event.data.get("entity_id")
        if not isinstance(entity_id, str):
            return
        device_id = self._node_status_entity_to_device.get(entity_id)
        if device_id is None:
            return

        old_state = event.data.get("old_state")
        new_state = event.data.get("new_state")
        old_val = (old_state.state if old_state is not None else "").lower()
        new_val = (new_state.state if new_state is not None else "").lower()
        if old_val in ("dead", "unavailable", "unknown") and new_val in (
            "alive",
            "ready",
            "awake",
        ):
            _LOGGER.debug(
                "Matrix device %s recovered (%s -> %s); invalidating LED cache",
                device_id,
                old_val,
                new_val,
            )
            self._transport.invalidate_cache(device_id, external=True)

    # ------------------------------------------------------------------
    # Direct LED control
    # ------------------------------------------------------------------
    async def async_set_led(
        self,
        device_ids: list[str],
        *,
        leds: Mapping[str | int, Any] | None = None,
        buttons: Any = None,
        color: Any = None,
        color_preset: str | None = None,
        rgb_color: list[int] | None = None,
        brightness: int | float = 100,
        mode: str = LED_MODE_STATUS_BOTH,
        blink: bool = False,
        blink_interval: int = DEFAULT_BLINK_INTERVAL,
        clear_unselected: bool = False,
        force: bool = False,
    ) -> dict[str, Any]:
        """Send direct or status LED commands to one or more Matrix controllers."""
        commands = resolve_button_commands(
            leds=leds,
            buttons=buttons,
            color=color,
            color_preset=color_preset,
            rgb_color=rgb_color,
            brightness=brightness,
            mode=mode,
            blink=blink,
            blink_interval=blink_interval,
            clear_unselected=clear_unselected,
        )
        if not commands:
            return {
                "success": True,
                "devices_updated": 0,
                "commands_sent": 0,
                "commands_skipped": 0,
            }

        is_override_call = all(not cmd.is_permanent for cmd in commands.values())
        tasks: list[asyncio.Future[tuple[int, int]] | asyncio.Coroutine[Any, Any, tuple[int, int]]] = []

        for device_id in device_ids:
            locked = self.get_locked_endpoints(device_id)
            to_transmit: dict[int, LedCommand] = {}

            for endpoint, cmd in commands.items():
                if cmd.is_permanent:
                    self._desired_status_leds.setdefault(device_id, {})[endpoint] = cmd
                    if endpoint in locked:
                        # Protected by active overlay: shadow cache updated, 0 Z-Wave packets.
                        continue
                to_transmit[endpoint] = cmd

            if to_transmit:
                if is_override_call:
                    tasks.append(
                        self._transport.async_send_high_priority(
                            device_id, to_transmit, force=force, wait=True
                        )
                    )
                else:
                    tasks.append(
                        self._transport.async_send_status(
                            device_id, to_transmit, force=force, wait=True
                        )
                    )

        results = await asyncio.gather(*tasks) if tasks else []
        total_sent = sum(item[0] for item in results)
        total_skipped = sum(item[1] for item in results)

        return {
            "success": True,
            "devices_updated": len(device_ids),
            "commands_sent": total_sent,
            "commands_skipped": total_skipped,
        }

    # ------------------------------------------------------------------
    # Atomic overlay lifecycle
    # ------------------------------------------------------------------
    async def async_activate_overlay(
        self,
        device_id: str,
        *,
        overlay_type: str = "default",
        active_buttons: Any = None,
        leds: Mapping[str | int, Any] | None = None,
        brightness: int | float = 80,
        blink: bool = False,
        blink_interval: int = DEFAULT_BLINK_INTERVAL,
        metadata: Mapping[str, Any] | None = None,
        failsafe_timeout: int | None = None,
        fire_event: bool = False,
    ) -> dict[str, Any]:
        """Atomically lock buttons in RAM, schedule failsafe watchdog, and send overlay LEDs."""
        led_commands: dict[int, LedCommand] = {}
        if leds:
            led_commands = resolve_button_commands(
                leds=leds,
                brightness=brightness,
                mode=LED_MODE_OVERRIDE,
                blink=blink,
                blink_interval=blink_interval,
            )

        if active_buttons is not None:
            resolved_endpoints = normalize_button_endpoints(active_buttons)
        elif led_commands:
            resolved_endpoints = sorted(led_commands.keys())
        else:
            resolved_endpoints = list(VALID_BUTTON_ENDPOINTS)

        # Cancel any existing failsafe timer for this device before replacing session.
        existing = self._active_overlays.get(device_id)
        if existing is not None and existing.failsafe_cancel is not None:
            existing.failsafe_cancel()

        now = datetime.now(timezone.utc)
        timeout_s = (
            self._failsafe_timeout_seconds
            if failsafe_timeout is None
            else int(failsafe_timeout)
        )
        expires_at = (
            now + timedelta(seconds=timeout_s) if timeout_s > 0 else None
        )
        touched = set(led_commands.keys()) | set(resolved_endpoints)

        session = OverlaySession(
            device_id=device_id,
            overlay_type=overlay_type,
            active_buttons=tuple(resolved_endpoints),
            touched_endpoints=touched,
            metadata=dict(metadata) if metadata else {},
            activated_at=now,
            failsafe_expires_at=expires_at,
        )

        if timeout_s > 0:
            session.failsafe_cancel = self._schedule_failsafe(
                device_id, overlay_type, timeout_s
            )

        # Step 1 (<1 ms): Acquire lock in RAM and notify entities immediately.
        self._active_overlays[device_id] = session
        self._transport.cancel_pending_status(device_id, touched)
        self._notify_state_listeners()

        # Step 2: Immediately transmit overlay LEDs at high priority.
        sent = 0
        skipped = 0
        if led_commands:
            sent, skipped = await self._transport.async_send_high_priority(
                device_id, led_commands, force=False, wait=True
            )

        # Step 3: Optionally fire lifecycle event.
        if fire_event:
            self._hass.bus.async_fire(
                EVENT_OVERLAY,
                {
                    "action": "activate",
                    "device_id": device_id,
                    "overlay_type": overlay_type,
                    "active_buttons": [str(ep) for ep in resolved_endpoints],
                },
            )

        return {
            "success": True,
            "device_id": device_id,
            "is_active": True,
            "overlay_type": overlay_type,
            "active_buttons": [str(ep) for ep in resolved_endpoints],
            "commands_sent": sent,
            "commands_skipped": skipped,
        }

    async def async_update_overlay(
        self,
        device_id: str,
        *,
        overlay_type: str | None = None,
        active_buttons: Any = None,
        leds: Mapping[str | int, Any] | None = None,
        brightness: int | float = 80,
        blink: bool = False,
        blink_interval: int = DEFAULT_BLINK_INTERVAL,
        metadata: Mapping[str, Any] | None = None,
        force: bool = False,
    ) -> dict[str, Any]:
        """Update metadata, active buttons, and/or live LEDs of an active overlay."""
        session = self._active_overlays.get(device_id)
        if session is None:
            return {
                "success": False,
                "device_id": device_id,
                "is_active": False,
                "commands_sent": 0,
                "commands_skipped": 0,
            }

        state_changed = False
        if overlay_type is not None and overlay_type != session.overlay_type:
            session.overlay_type = overlay_type
            state_changed = True
        if active_buttons is not None:
            new_buttons = tuple(normalize_button_endpoints(active_buttons))
            if new_buttons != session.active_buttons:
                session.active_buttons = new_buttons
                session.touched_endpoints.update(new_buttons)
                state_changed = True
        if metadata:
            session.metadata.update(metadata)
            state_changed = True

        if state_changed:
            self._notify_state_listeners()

        sent = 0
        skipped = 0
        if leds:
            led_commands = resolve_button_commands(
                leds=leds,
                brightness=brightness,
                mode=LED_MODE_OVERRIDE,
                blink=blink,
                blink_interval=blink_interval,
            )
            if led_commands:
                session.touched_endpoints.update(led_commands.keys())
                sent, skipped = await self._transport.async_send_high_priority(
                    device_id, led_commands, force=force, wait=True
                )

        return {
            "success": True,
            "device_id": device_id,
            "is_active": True,
            "overlay_type": session.overlay_type,
            "active_buttons": [str(ep) for ep in session.active_buttons],
            "commands_sent": sent,
            "commands_skipped": skipped,
        }

    async def async_deactivate_overlay(
        self,
        device_id: str,
        *,
        restore_status_leds: bool = True,
        event_action: str = "deactivate",
        event_data: Mapping[str, Any] | None = None,
        fire_event: bool = True,
    ) -> dict[str, Any]:
        """Release overlay lock and immediately restore cached permanent status LEDs.

        Clean 0-packet no-op when no overlay is active on device_id (safe for lifecycle resets).
        """
        session = self._active_overlays.pop(device_id, None)
        if session is None:
            return {
                "success": True,
                "was_active": False,
                "device_id": device_id,
                "commands_sent": 0,
                "commands_skipped": 0,
            }

        if session.failsafe_cancel is not None:
            session.failsafe_cancel()
            session.failsafe_cancel = None

        # Step 1 (<1 ms): Unlock switch immediately so normal room buttons work right away.
        self._notify_state_listeners()

        # Step 2: Restore ONLY the touched buttons from shadow status LED cache (no dark flash!).
        sent = 0
        skipped = 0
        if restore_status_leds:
            restore_commands = self._build_restore_commands(
                device_id, session.touched_endpoints
            )
            if restore_commands:
                sent, skipped = await self._transport.async_send_high_priority(
                    device_id, restore_commands, force=False, wait=True
                )

        # Step 3: Optionally emit overlay lifecycle completion event.
        if fire_event:
            payload: dict[str, Any] = {
                "action": event_action,
                "device_id": device_id,
                "overlay_type": session.overlay_type,
                "active_buttons": [],
            }
            if event_data:
                payload.update(event_data)
            self._hass.bus.async_fire(EVENT_OVERLAY, payload)

        return {
            "success": True,
            "was_active": True,
            "device_id": device_id,
            "overlay_type": session.overlay_type,
            "commands_sent": sent,
            "commands_skipped": skipped,
        }

    async def async_clear_overlays(
        self,
        *,
        restore_status_leds: bool = True,
        fire_event: bool = True,
    ) -> dict[str, Any]:
        """Deactivate all currently active overlays across all Matrix controllers."""
        active_ids = list(self._active_overlays.keys())
        if not active_ids:
            return {"success": True, "cleared_count": 0}

        await asyncio.gather(
            *(
                self.async_deactivate_overlay(
                    device_id,
                    restore_status_leds=restore_status_leds,
                    event_action="deactivate",
                    fire_event=fire_event,
                )
                for device_id in active_ids
            )
        )
        return {"success": True, "cleared_count": len(active_ids)}

    def _build_restore_commands(
        self,
        device_id: str,
        touched_endpoints: set[int],
    ) -> dict[int, LedCommand]:
        """Build restoration commands for touched endpoints using the shadow status cache."""
        shadow = self._desired_status_leds.get(device_id, {})
        commands: dict[int, LedCommand] = {}
        for endpoint in sorted(touched_endpoints):
            if endpoint not in VALID_BUTTON_ENDPOINTS:
                continue
            cached_status = shadow.get(endpoint)
            if cached_status is not None:
                commands[endpoint] = cached_status
            else:
                commands[endpoint] = build_off_command(endpoint, mode=LED_MODE_STATUS_BOTH)
        return commands

    def _schedule_failsafe(
        self,
        device_id: str,
        overlay_type: str,
        timeout_seconds: int,
    ) -> CALLBACK_TYPE:
        """Schedule an async failsafe watchdog to auto-release orphaned overlays."""
        from homeassistant.helpers.event import async_call_later

        def _on_timeout(_now: datetime) -> None:
            session = self._active_overlays.get(device_id)
            if session is None or session.overlay_type != overlay_type:
                return
            _LOGGER.warning(
                "Overlay '%s' on Logic Group Matrix device %s exceeded failsafe timeout (%ss); auto-deactivating",
                overlay_type,
                device_id,
                timeout_seconds,
            )
            self._hass.async_create_task(
                self.async_deactivate_overlay(
                    device_id,
                    restore_status_leds=True,
                    event_action="timeout",
                    fire_event=True,
                )
            )

        return async_call_later(self._hass, timeout_seconds, _on_timeout)

    # ------------------------------------------------------------------
    # RAM status LED batching (eliminates input_text helpers & device loops)
    # ------------------------------------------------------------------
    def begin_status_batch(self) -> str:
        """Create a new in-memory first-claim-wins status LED staging batch."""
        self._prune_expired_batches()
        batch_id = uuid.uuid4().hex
        self._status_batches[batch_id] = StatusBatch(
            batch_id=batch_id,
            created_monotonic=time.monotonic(),
        )
        return batch_id

    def claim_status_buttons(
        self,
        batch_id: str,
        *,
        buttons: Any = None,
        color: Any = "off",
        brightness: int | float = 50,
        mode: str = LED_MODE_STATUS_BOTH,
        blink: bool = False,
        blink_interval: int = DEFAULT_BLINK_INTERVAL,
        clear_unselected: bool = False,
    ) -> bool:
        """Claim unclaimed buttons in a RAM status batch (first-claim-wins)."""
        batch = self._status_batches.get(batch_id)
        if batch is None:
            return False

        target_endpoints = normalize_button_endpoints(buttons)
        for endpoint in target_endpoints:
            if endpoint not in batch.claimed:
                batch.claimed[endpoint] = build_led_command(
                    endpoint=endpoint,
                    color=color,
                    brightness=brightness,
                    mode=mode,
                    blink=blink,
                    blink_interval=blink_interval,
                )

        if clear_unselected:
            for endpoint in VALID_BUTTON_ENDPOINTS:
                if endpoint not in batch.claimed:
                    batch.claimed[endpoint] = build_off_command(
                        endpoint, mode=LED_MODE_STATUS_BOTH
                    )

        return True

    async def async_commit_status_batch(
        self,
        batch_id: str,
        device_ids: list[str],
        *,
        force: bool = False,
    ) -> dict[str, Any]:
        """Apply a staged RAM status batch to all target devices with shadow caching and diffing."""
        batch = self._status_batches.pop(batch_id, None)
        if batch is None or not batch.claimed or not device_ids:
            return {
                "success": True,
                "devices_updated": 0,
                "commands_sent": 0,
                "commands_skipped": 0,
            }

        tasks: list[asyncio.Coroutine[Any, Any, tuple[int, int]]] = []
        for device_id in device_ids:
            locked = self.get_locked_endpoints(device_id)
            shadow = self._desired_status_leds.setdefault(device_id, {})
            to_transmit: dict[int, LedCommand] = {}

            for endpoint, cmd in batch.claimed.items():
                shadow[endpoint] = cmd
                if endpoint not in locked:
                    to_transmit[endpoint] = cmd

            if to_transmit:
                tasks.append(
                    self._transport.async_send_status(
                        device_id, to_transmit, force=force, wait=True
                    )
                )

        results = await asyncio.gather(*tasks) if tasks else []
        sent = sum(item[0] for item in results)
        skipped = sum(item[1] for item in results)
        _LOGGER.debug(
            "Committed status batch %s to %d devices (sent=%d, skipped=%d)",
            batch_id,
            len(device_ids),
            sent,
            skipped,
        )
        return {
            "success": True,
            "devices_updated": len(device_ids),
            "commands_sent": sent,
            "commands_skipped": skipped,
        }

    def _prune_expired_batches(self) -> None:
        """Remove any orphaned status batches older than STATUS_BATCH_TTL_SECONDS."""
        now = time.monotonic()
        expired = [
            bid
            for bid, batch in self._status_batches.items()
            if (now - batch.created_monotonic) > STATUS_BATCH_TTL_SECONDS
        ]
        for bid in expired:
            self._status_batches.pop(bid, None)

    # ------------------------------------------------------------------
    # Hardware resync & configuration helpers
    # ------------------------------------------------------------------
    async def async_sync_device_leds(self, device_id: str) -> tuple[int, int]:
        """Invalidate LED cache for device_id and force-transmit cached permanent status LEDs."""
        self._transport.invalidate_cache(device_id)
        locked = self.get_locked_endpoints(device_id)
        shadow = self._desired_status_leds.get(device_id, {})
        to_send = {
            ep: cmd for ep, cmd in shadow.items() if ep not in locked
        }
        if not to_send:
            return (0, 0)
        return await self._transport.async_send_high_priority(
            device_id, to_send, force=True, wait=True
        )


def _extract_id_list(raw: Any) -> list[str]:
    """Normalize a single string or iterable of IDs into a list of non-empty strings."""
    if isinstance(raw, str) and raw:
        return [raw]
    if isinstance(raw, (list, tuple, set)):
        return [str(item) for item in raw if item]
    return []


def _infer_endpoint_from_unique_id(unique_id: str | None) -> int | None:
    """Infer Z-Wave endpoint 1..4 from a zwave_js entity unique_id if present."""
    if not unique_id:
        return None
    # Typical zwave_js unique_id format: "<home_id>.<node_id>-51-<endpoint>-targetColor"
    parts = unique_id.split("-")
    for index, part in enumerate(parts):
        if part == str(CC_SWITCH_COLOR) and index + 1 < len(parts):
            try:
                ep = int(parts[index + 1])
                if ep in VALID_BUTTON_ENDPOINTS:
                    return ep
            except ValueError:
                return None
    return None
