"""Service action registration and handlers for Logic Group Matrix."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Mapping
from typing import Any

from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
)
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
import voluptuous as vol

from .const import (
    ATTR_ACTIVE_BUTTONS,
    ATTR_BATCH_ID,
    ATTR_BLINK,
    ATTR_BLINK_INTERVAL,
    ATTR_BLUE,
    ATTR_BRIGHTNESS,
    ATTR_BUTTONS,
    ATTR_CLEAR_UNSELECTED,
    ATTR_COLOR,
    ATTR_COLOR_PRESET,
    ATTR_DEBOUNCE_MS,
    ATTR_DECOUPLE_OUTPUTS,
    ATTR_DEVICE_ID,
    ATTR_DISABLE_LOCAL_LED_INDICATION,
    ATTR_ENABLE_CENTRAL_SCENE,
    ATTR_ENABLE_ENHANCED_LED,
    ATTR_EVENT_ACTION,
    ATTR_EVENT_DATA,
    ATTR_FAILSAFE_TIMEOUT,
    ATTR_FIRE_EVENT,
    ATTR_FORCE,
    ATTR_GREEN,
    ATTR_HOLD_THRESHOLD_MS,
    ATTR_LEDS,
    ATTR_METADATA,
    ATTR_MODE,
    ATTR_OVERLAY_TYPE,
    ATTR_PRESS_THRESHOLD_MS,
    ATTR_RED,
    ATTR_RESTORE_STATUS_LEDS,
    ATTR_RGB_COLOR,
    BLINK_INTERVAL_MAX,
    BLINK_INTERVAL_MIN,
    DEFAULT_BLINK_INTERVAL,
    DOMAIN,
    LED_MODE_STATUS_BOTH,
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
    VALID_LED_MODES,
)
from .manager import MatrixManager
from .profiles import MatrixDeviceProfile

type ServiceHandler = Callable[
    [ServiceCall], Awaitable[ServiceResponse] | Awaitable[None]
]

ALL_SERVICES: tuple[str, ...] = (
    SERVICE_SET_LED,
    SERVICE_ACTIVATE_OVERLAY,
    SERVICE_UPDATE_OVERLAY,
    SERVICE_DEACTIVATE_OVERLAY,
    SERVICE_CLEAR_OVERLAYS,
    SERVICE_BEGIN_STATUS_BATCH,
    SERVICE_CLAIM_STATUS_BUTTONS,
    SERVICE_COMMIT_STATUS_BATCH,
    SERVICE_CONFIGURE_DEVICE,
    SERVICE_SET_GLOBAL_RGB_LEVEL,
)


def _get_manager(hass: HomeAssistant) -> MatrixManager:
    """Return the active MatrixManager or raise a translated HomeAssistantError."""
    entries = hass.config_entries.async_entries(DOMAIN)
    for entry in entries:
        runtime_data = getattr(entry, "runtime_data", None)
        if isinstance(runtime_data, MatrixManager):
            return runtime_data
    raise HomeAssistantError(
        translation_domain=DOMAIN,
        translation_key="integration_not_loaded",
    )


def _resolve_device_ids(data: Mapping[str, Any]) -> list[str]:
    """Extract and deduplicate target device_id value(s) from service data."""
    raw_list: list[str] = []
    if ATTR_DEVICE_ID in data and data[ATTR_DEVICE_ID]:
        raw = data[ATTR_DEVICE_ID]
        if isinstance(raw, str):
            raw_list.append(raw)
        elif isinstance(raw, list):
            raw_list.extend(str(item) for item in raw if item)

    deduplicated: list[str] = []
    seen: set[str] = set()
    for item in raw_list:
        cleaned = item.strip()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            deduplicated.append(cleaned)

    if not deduplicated:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="missing_device_id",
        )
    return deduplicated


def _resolve_single_device_id(data: Mapping[str, Any]) -> str:
    """Extract a single required device_id, rejecting multiple IDs."""
    device_ids = _resolve_device_ids(data)
    if len(device_ids) != 1:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="multiple_devices_not_supported",
        )
    return device_ids[0]


def _validate_matrix_devices(
    manager: MatrixManager, device_ids: list[str]
) -> dict[str, MatrixDeviceProfile]:
    """Verify every targeted device_id is a supported Logic Group Matrix controller."""
    profiles: dict[str, MatrixDeviceProfile] = {}
    for device_id in device_ids:
        profile = manager.get_device_profile(device_id)
        if profile is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="unsupported_device",
                translation_placeholders={"device_id": device_id},
            )
        profiles[device_id] = profile
    return profiles


_ENSURE_STRING_LIST = vol.All(cv.ensure_list, [cv.string])
_COLOR_SCHEMA = vol.Any(bool, [vol.Coerce(int)], cv.string)


SCHEMA_SET_LED = vol.Schema(
    {
        vol.Required(ATTR_DEVICE_ID): _ENSURE_STRING_LIST,
        vol.Optional(ATTR_LEDS): dict,
        vol.Optional(ATTR_BUTTONS): _ENSURE_STRING_LIST,
        vol.Optional(ATTR_COLOR): _COLOR_SCHEMA,
        vol.Optional(ATTR_COLOR_PRESET): cv.string,
        vol.Optional(ATTR_RGB_COLOR): [vol.Coerce(int)],
        vol.Optional(ATTR_BRIGHTNESS, default=100): vol.All(
            vol.Coerce(int), vol.Range(min=0, max=100)
        ),
        vol.Optional(ATTR_MODE, default=LED_MODE_STATUS_BOTH): vol.In(VALID_LED_MODES),
        vol.Optional(ATTR_BLINK, default=False): cv.boolean,
        vol.Optional(ATTR_BLINK_INTERVAL, default=DEFAULT_BLINK_INTERVAL): vol.All(
            vol.Coerce(int), vol.Range(min=BLINK_INTERVAL_MIN, max=BLINK_INTERVAL_MAX)
        ),
        vol.Optional(ATTR_CLEAR_UNSELECTED, default=False): cv.boolean,
        vol.Optional(ATTR_FORCE, default=False): cv.boolean,
    }
)

SCHEMA_ACTIVATE_OVERLAY = vol.Schema(
    {
        vol.Required(ATTR_DEVICE_ID): _ENSURE_STRING_LIST,
        vol.Optional(ATTR_OVERLAY_TYPE, default="default"): cv.string,
        vol.Optional(ATTR_ACTIVE_BUTTONS): _ENSURE_STRING_LIST,
        vol.Optional(ATTR_LEDS): dict,
        vol.Optional(ATTR_BRIGHTNESS, default=80): vol.All(
            vol.Coerce(int), vol.Range(min=0, max=100)
        ),
        vol.Optional(ATTR_BLINK, default=False): cv.boolean,
        vol.Optional(ATTR_BLINK_INTERVAL, default=DEFAULT_BLINK_INTERVAL): vol.All(
            vol.Coerce(int), vol.Range(min=BLINK_INTERVAL_MIN, max=BLINK_INTERVAL_MAX)
        ),
        vol.Optional(ATTR_METADATA): dict,
        vol.Optional(ATTR_FAILSAFE_TIMEOUT): vol.All(
            vol.Coerce(int), vol.Range(min=0, max=3600)
        ),
        vol.Optional(ATTR_FIRE_EVENT, default=False): cv.boolean,
    }
)

SCHEMA_UPDATE_OVERLAY = vol.Schema(
    {
        vol.Required(ATTR_DEVICE_ID): _ENSURE_STRING_LIST,
        vol.Optional(ATTR_OVERLAY_TYPE): cv.string,
        vol.Optional(ATTR_ACTIVE_BUTTONS): _ENSURE_STRING_LIST,
        vol.Optional(ATTR_LEDS): dict,
        vol.Optional(ATTR_BRIGHTNESS, default=80): vol.All(
            vol.Coerce(int), vol.Range(min=0, max=100)
        ),
        vol.Optional(ATTR_BLINK, default=False): cv.boolean,
        vol.Optional(ATTR_BLINK_INTERVAL, default=DEFAULT_BLINK_INTERVAL): vol.All(
            vol.Coerce(int), vol.Range(min=BLINK_INTERVAL_MIN, max=BLINK_INTERVAL_MAX)
        ),
        vol.Optional(ATTR_METADATA): dict,
        vol.Optional(ATTR_FORCE, default=False): cv.boolean,
    }
)

SCHEMA_DEACTIVATE_OVERLAY = vol.Schema(
    {
        vol.Required(ATTR_DEVICE_ID): _ENSURE_STRING_LIST,
        vol.Optional(ATTR_RESTORE_STATUS_LEDS, default=True): cv.boolean,
        vol.Optional(ATTR_EVENT_ACTION, default="deactivate"): cv.string,
        vol.Optional(ATTR_EVENT_DATA): dict,
        vol.Optional(ATTR_FIRE_EVENT, default=True): cv.boolean,
    }
)

SCHEMA_CLEAR_OVERLAYS = vol.Schema(
    {
        vol.Optional(ATTR_RESTORE_STATUS_LEDS, default=True): cv.boolean,
        vol.Optional(ATTR_FIRE_EVENT, default=True): cv.boolean,
    }
)

SCHEMA_BEGIN_STATUS_BATCH = vol.Schema({})

SCHEMA_CLAIM_STATUS_BUTTONS = vol.Schema(
    {
        vol.Required(ATTR_BATCH_ID): cv.string,
        vol.Optional(ATTR_BUTTONS, default=[]): _ENSURE_STRING_LIST,
        vol.Optional(ATTR_COLOR, default="off"): _COLOR_SCHEMA,
        vol.Optional(ATTR_BRIGHTNESS, default=50): vol.All(
            vol.Coerce(int), vol.Range(min=0, max=100)
        ),
        vol.Optional(ATTR_MODE, default=LED_MODE_STATUS_BOTH): vol.In(VALID_LED_MODES),
        vol.Optional(ATTR_BLINK, default=False): cv.boolean,
        vol.Optional(ATTR_BLINK_INTERVAL, default=DEFAULT_BLINK_INTERVAL): vol.All(
            vol.Coerce(int), vol.Range(min=BLINK_INTERVAL_MIN, max=BLINK_INTERVAL_MAX)
        ),
        vol.Optional(ATTR_CLEAR_UNSELECTED, default=False): cv.boolean,
    }
)

SCHEMA_COMMIT_STATUS_BATCH = vol.Schema(
    {
        vol.Required(ATTR_BATCH_ID): cv.string,
        vol.Required(ATTR_DEVICE_ID): _ENSURE_STRING_LIST,
        vol.Optional(ATTR_FORCE, default=False): cv.boolean,
    }
)

SCHEMA_CONFIGURE_DEVICE = vol.Schema(
    {
        vol.Required(ATTR_DEVICE_ID): _ENSURE_STRING_LIST,
        vol.Optional(ATTR_DECOUPLE_OUTPUTS, default=True): cv.boolean,
        vol.Optional(ATTR_ENABLE_CENTRAL_SCENE, default=True): cv.boolean,
        vol.Optional(ATTR_ENABLE_ENHANCED_LED, default=True): cv.boolean,
        vol.Optional(ATTR_DISABLE_LOCAL_LED_INDICATION, default=True): cv.boolean,
        vol.Optional(ATTR_DEBOUNCE_MS): vol.All(
            vol.Coerce(int), vol.Range(min=10, max=2550)
        ),
        vol.Optional(ATTR_PRESS_THRESHOLD_MS): vol.All(
            vol.Coerce(int), vol.Range(min=10, max=2550)
        ),
        vol.Optional(ATTR_HOLD_THRESHOLD_MS): vol.All(
            vol.Coerce(int), vol.Range(min=10, max=2550)
        ),
    }
)

SCHEMA_SET_GLOBAL_RGB_LEVEL = vol.Schema(
    {
        vol.Required(ATTR_DEVICE_ID): _ENSURE_STRING_LIST,
        vol.Required(ATTR_RED): vol.All(vol.Coerce(int), vol.Range(min=0, max=255)),
        vol.Required(ATTR_GREEN): vol.All(vol.Coerce(int), vol.Range(min=0, max=255)),
        vol.Required(ATTR_BLUE): vol.All(vol.Coerce(int), vol.Range(min=0, max=255)),
    }
)


def async_register_services(hass: HomeAssistant) -> None:
    """Register all Logic Group Matrix actions in Home Assistant (Bronze action-setup)."""

    async def _handle_set_led(call: ServiceCall) -> ServiceResponse:
        manager = _get_manager(hass)
        device_ids = _resolve_device_ids(call.data)
        _validate_matrix_devices(manager, device_ids)
        result = await manager.async_set_led(
            device_ids=device_ids,
            leds=call.data.get(ATTR_LEDS),
            buttons=call.data.get(ATTR_BUTTONS),
            color=call.data.get(ATTR_COLOR),
            color_preset=call.data.get(ATTR_COLOR_PRESET),
            rgb_color=call.data.get(ATTR_RGB_COLOR),
            brightness=call.data[ATTR_BRIGHTNESS],
            mode=call.data[ATTR_MODE],
            blink=call.data[ATTR_BLINK],
            blink_interval=call.data[ATTR_BLINK_INTERVAL],
            clear_unselected=call.data[ATTR_CLEAR_UNSELECTED],
            force=call.data[ATTR_FORCE],
        )
        return result if call.return_response else None

    async def _handle_activate_overlay(call: ServiceCall) -> ServiceResponse:
        manager = _get_manager(hass)
        device_id = _resolve_single_device_id(call.data)
        _validate_matrix_devices(manager, [device_id])
        result = await manager.async_activate_overlay(
            device_id=device_id,
            overlay_type=call.data[ATTR_OVERLAY_TYPE],
            active_buttons=call.data.get(ATTR_ACTIVE_BUTTONS),
            leds=call.data.get(ATTR_LEDS),
            brightness=call.data[ATTR_BRIGHTNESS],
            blink=call.data[ATTR_BLINK],
            blink_interval=call.data[ATTR_BLINK_INTERVAL],
            metadata=call.data.get(ATTR_METADATA),
            failsafe_timeout=call.data.get(ATTR_FAILSAFE_TIMEOUT),
            fire_event=call.data[ATTR_FIRE_EVENT],
        )
        return result if call.return_response else None

    async def _handle_update_overlay(call: ServiceCall) -> ServiceResponse:
        manager = _get_manager(hass)
        device_id = _resolve_single_device_id(call.data)
        _validate_matrix_devices(manager, [device_id])
        result = await manager.async_update_overlay(
            device_id=device_id,
            overlay_type=call.data.get(ATTR_OVERLAY_TYPE),
            active_buttons=call.data.get(ATTR_ACTIVE_BUTTONS),
            leds=call.data.get(ATTR_LEDS),
            brightness=call.data[ATTR_BRIGHTNESS],
            blink=call.data[ATTR_BLINK],
            blink_interval=call.data[ATTR_BLINK_INTERVAL],
            metadata=call.data.get(ATTR_METADATA),
            force=call.data[ATTR_FORCE],
        )
        return result if call.return_response else None

    async def _handle_deactivate_overlay(call: ServiceCall) -> ServiceResponse:
        manager = _get_manager(hass)
        device_ids = _resolve_device_ids(call.data)
        _validate_matrix_devices(manager, device_ids)
        if len(device_ids) == 1:
            result = await manager.async_deactivate_overlay(
                device_id=device_ids[0],
                restore_status_leds=call.data[ATTR_RESTORE_STATUS_LEDS],
                event_action=call.data[ATTR_EVENT_ACTION],
                event_data=call.data.get(ATTR_EVENT_DATA),
                fire_event=call.data[ATTR_FIRE_EVENT],
            )
            return result if call.return_response else None

        device_results = await asyncio.gather(
            *(
                manager.async_deactivate_overlay(
                    device_id=device_id,
                    restore_status_leds=call.data[ATTR_RESTORE_STATUS_LEDS],
                    event_action=call.data[ATTR_EVENT_ACTION],
                    event_data=call.data.get(ATTR_EVENT_DATA),
                    fire_event=call.data[ATTR_FIRE_EVENT],
                )
                for device_id in device_ids
            )
        )
        summary: dict[str, Any] = {
            "success": True,
            "deactivated_count": sum(
                1 for item in device_results if item.get("was_active")
            ),
            "commands_sent": sum(item["commands_sent"] for item in device_results),
            "commands_skipped": sum(
                item["commands_skipped"] for item in device_results
            ),
            "devices": dict(zip(device_ids, device_results, strict=True)),
        }
        return summary if call.return_response else None

    async def _handle_clear_overlays(call: ServiceCall) -> None:
        manager = _get_manager(hass)
        await manager.async_clear_overlays(
            restore_status_leds=call.data[ATTR_RESTORE_STATUS_LEDS],
            fire_event=call.data[ATTR_FIRE_EVENT],
        )

    async def _handle_begin_status_batch(call: ServiceCall) -> ServiceResponse:
        manager = _get_manager(hass)
        batch_id = manager.begin_status_batch()
        return {"batch_id": batch_id}

    async def _handle_claim_status_buttons(call: ServiceCall) -> None:
        manager = _get_manager(hass)
        claimed = manager.claim_status_buttons(
            batch_id=call.data[ATTR_BATCH_ID],
            buttons=call.data[ATTR_BUTTONS],
            color=call.data[ATTR_COLOR],
            brightness=call.data[ATTR_BRIGHTNESS],
            mode=call.data[ATTR_MODE],
            blink=call.data[ATTR_BLINK],
            blink_interval=call.data[ATTR_BLINK_INTERVAL],
            clear_unselected=call.data[ATTR_CLEAR_UNSELECTED],
        )
        if not claimed:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="invalid_batch_id",
                translation_placeholders={"batch_id": call.data[ATTR_BATCH_ID]},
            )

    async def _handle_commit_status_batch(call: ServiceCall) -> ServiceResponse:
        manager = _get_manager(hass)
        device_ids = _resolve_device_ids(call.data)
        _validate_matrix_devices(manager, device_ids)
        result = await manager.async_commit_status_batch(
            batch_id=call.data[ATTR_BATCH_ID],
            device_ids=device_ids,
            force=call.data[ATTR_FORCE],
        )
        return result if call.return_response else None

    async def _handle_configure_device(call: ServiceCall) -> ServiceResponse:
        manager = _get_manager(hass)
        device_ids = _resolve_device_ids(call.data)
        profiles = _validate_matrix_devices(manager, device_ids)
        results: dict[str, Any] = {}

        for device_id in device_ids:
            profile = profiles[device_id]
            applied = await manager.transport.async_configure_device(
                device_id=device_id,
                profile=profile,
                decouple_outputs=call.data[ATTR_DECOUPLE_OUTPUTS],
                enable_central_scene=call.data[ATTR_ENABLE_CENTRAL_SCENE],
                enable_enhanced_led=call.data[ATTR_ENABLE_ENHANCED_LED],
                disable_local_led_indication=call.data[
                    ATTR_DISABLE_LOCAL_LED_INDICATION
                ],
                debounce_ms=call.data.get(ATTR_DEBOUNCE_MS),
                press_threshold_ms=call.data.get(ATTR_PRESS_THRESHOLD_MS),
                hold_threshold_ms=call.data.get(ATTR_HOLD_THRESHOLD_MS),
            )
            results[device_id] = {
                "model": profile.model_key,
                "parameters_applied": applied,
            }

        result = {"success": True, "devices": results}
        return result if call.return_response else None

    async def _handle_set_global_rgb_level(call: ServiceCall) -> None:
        manager = _get_manager(hass)
        device_ids = _resolve_device_ids(call.data)
        _validate_matrix_devices(manager, device_ids)
        for device_id in device_ids:
            await manager.transport.async_set_global_rgb_level(
                device_id=device_id,
                red=call.data[ATTR_RED],
                green=call.data[ATTR_GREEN],
                blue=call.data[ATTR_BLUE],
            )

    registrations: list[tuple[str, ServiceHandler, vol.Schema, SupportsResponse]] = [
        (SERVICE_SET_LED, _handle_set_led, SCHEMA_SET_LED, SupportsResponse.OPTIONAL),
        (
            SERVICE_ACTIVATE_OVERLAY,
            _handle_activate_overlay,
            SCHEMA_ACTIVATE_OVERLAY,
            SupportsResponse.OPTIONAL,
        ),
        (
            SERVICE_UPDATE_OVERLAY,
            _handle_update_overlay,
            SCHEMA_UPDATE_OVERLAY,
            SupportsResponse.OPTIONAL,
        ),
        (
            SERVICE_DEACTIVATE_OVERLAY,
            _handle_deactivate_overlay,
            SCHEMA_DEACTIVATE_OVERLAY,
            SupportsResponse.OPTIONAL,
        ),
        (
            SERVICE_CLEAR_OVERLAYS,
            _handle_clear_overlays,
            SCHEMA_CLEAR_OVERLAYS,
            SupportsResponse.NONE,
        ),
        (
            SERVICE_BEGIN_STATUS_BATCH,
            _handle_begin_status_batch,
            SCHEMA_BEGIN_STATUS_BATCH,
            SupportsResponse.ONLY,
        ),
        (
            SERVICE_CLAIM_STATUS_BUTTONS,
            _handle_claim_status_buttons,
            SCHEMA_CLAIM_STATUS_BUTTONS,
            SupportsResponse.NONE,
        ),
        (
            SERVICE_COMMIT_STATUS_BATCH,
            _handle_commit_status_batch,
            SCHEMA_COMMIT_STATUS_BATCH,
            SupportsResponse.OPTIONAL,
        ),
        (
            SERVICE_CONFIGURE_DEVICE,
            _handle_configure_device,
            SCHEMA_CONFIGURE_DEVICE,
            SupportsResponse.OPTIONAL,
        ),
        (
            SERVICE_SET_GLOBAL_RGB_LEVEL,
            _handle_set_global_rgb_level,
            SCHEMA_SET_GLOBAL_RGB_LEVEL,
            SupportsResponse.NONE,
        ),
    ]

    for service_name, handler, schema, supports_response in registrations:
        if not hass.services.has_service(DOMAIN, service_name):
            hass.services.async_register(
                DOMAIN,
                service_name,
                handler,
                schema=schema,
                supports_response=supports_response,
            )
