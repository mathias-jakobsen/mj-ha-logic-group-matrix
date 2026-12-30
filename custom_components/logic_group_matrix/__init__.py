"""The Logic Group Matrix integration."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv, device_registry as dr
from homeassistant.helpers.typing import ConfigType

from .const import (
    CONF_FAILSAFE_TIMEOUT_SECONDS,
    CONF_LEGACY_TWO_STEP_RESET,
    CONF_MAX_CONCURRENT_NODES,
    CONF_OVERLAY_PACING_MS,
    CONF_STATUS_PACING_MS,
    DEFAULT_FAILSAFE_TIMEOUT_SECONDS,
    DEFAULT_LEGACY_TWO_STEP_RESET,
    DEFAULT_MAX_CONCURRENT_NODES,
    DEFAULT_OVERLAY_PACING_MS,
    DEFAULT_STATUS_PACING_MS,
    DOMAIN,
    MANUFACTURER_NAME,
    NAME,
    PLATFORMS,
    ZWAVE_JS_DOMAIN,
)
from .manager import MatrixManager
from .services import async_register_services
from .zwave_transport import TransportConfig

if TYPE_CHECKING:
    from homeassistant.helpers.device_registry import DeviceEntry

type MatrixConfigEntry = ConfigEntry[MatrixManager]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


def _transport_config_from_entry(entry: MatrixConfigEntry) -> TransportConfig:
    """Build TransportConfig from ConfigEntry options."""
    options = entry.options
    return TransportConfig(
        overlay_pacing_ms=int(
            options.get(CONF_OVERLAY_PACING_MS, DEFAULT_OVERLAY_PACING_MS)
        ),
        status_pacing_ms=int(
            options.get(CONF_STATUS_PACING_MS, DEFAULT_STATUS_PACING_MS)
        ),
        max_concurrent_nodes=int(
            options.get(CONF_MAX_CONCURRENT_NODES, DEFAULT_MAX_CONCURRENT_NODES)
        ),
        legacy_two_step_reset=bool(
            options.get(CONF_LEGACY_TWO_STEP_RESET, DEFAULT_LEGACY_TWO_STEP_RESET)
        ),
    )


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up the Logic Group Matrix integration domain and register service actions."""
    async_register_services(hass)
    return True


async def _async_cleanup_legacy_shadow_devices(
    hass: HomeAssistant, entry: MatrixConfigEntry
) -> None:
    """Remove any legacy separate per-switch devices after merging onto Z-Wave JS devices."""
    device_registry = dr.async_get(hass)
    legacy_ids = [
        device.id
        for device in dr.async_entries_for_config_entry(
            device_registry, entry.entry_id
        )
        if any(
            domain == DOMAIN and identifier.startswith("device_")
            for domain, identifier in device.identifiers
        )
    ]
    for device_id in legacy_ids:
        device_registry.async_remove_device(device_id)


async def async_setup_entry(hass: HomeAssistant, entry: MatrixConfigEntry) -> bool:
    """Set up Logic Group Matrix from a config entry."""
    if ZWAVE_JS_DOMAIN not in hass.config.components:
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN,
            translation_key="zwave_js_not_ready",
        )

    transport_config = _transport_config_from_entry(entry)
    failsafe_timeout = int(
        entry.options.get(
            CONF_FAILSAFE_TIMEOUT_SECONDS, DEFAULT_FAILSAFE_TIMEOUT_SECONDS
        )
    )

    manager = MatrixManager(
        hass=hass,
        transport_config=transport_config,
        failsafe_timeout_seconds=failsafe_timeout,
    )
    entry.runtime_data = manager

    await _async_cleanup_legacy_shadow_devices(hass, entry)
    device_registry = dr.async_get(hass)
    hub_device = device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, entry.entry_id)},
        name=NAME,
        manufacturer=MANUFACTURER_NAME,
        model="Matrix Controller Hub",
        entry_type=dr.DeviceEntryType.SERVICE,
    )
    manager.hub_device_id = hub_device.id
    await manager.async_start()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    return True


async def _async_options_updated(
    hass: HomeAssistant, entry: MatrixConfigEntry
) -> None:
    """Apply updated options live without restarting the manager."""
    manager = entry.runtime_data
    manager.update_options(
        transport_config=_transport_config_from_entry(entry),
        failsafe_timeout_seconds=int(
            entry.options.get(
                CONF_FAILSAFE_TIMEOUT_SECONDS, DEFAULT_FAILSAFE_TIMEOUT_SECONDS
            )
        ),
    )


async def async_unload_entry(hass: HomeAssistant, entry: MatrixConfigEntry) -> bool:
    """Unload a Logic Group Matrix config entry."""
    unload_ok = bool(await hass.config_entries.async_unload_platforms(entry, PLATFORMS))
    if unload_ok:
        await entry.runtime_data.async_shutdown()
    return unload_ok


async def async_remove_config_entry_device(
    hass: HomeAssistant,
    config_entry: MatrixConfigEntry,
    device_entry: DeviceEntry,
) -> bool:
    """Allow removing stale Matrix devices no longer discovered in Z-Wave JS."""
    if (DOMAIN, config_entry.entry_id) in device_entry.identifiers:
        return False
    manager = config_entry.runtime_data
    return device_entry.id not in manager.devices
