"""Diagnostics support for Logic Group Matrix."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.components.diagnostics import async_redact_data

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from . import MatrixConfigEntry

TO_REDACT: set[str] = {"metadata", "playlist", "area_id"}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,
    entry: MatrixConfigEntry,
) -> dict[str, Any]:
    """Return diagnostics for the Logic Group Matrix config entry."""
    manager = entry.runtime_data
    transport = manager.transport

    discovered_devices = {
        device_id: {
            "model": device.profile.model_key,
            "display_name": device.profile.display_name,
            "decouple_parameters": list(device.profile.decouple_parameters),
            "cached_last_sent_endpoints": sorted(
                transport.last_sent_leds.get(device_id, {}).keys()
            ),
            "cached_shadow_status_endpoints": sorted(
                manager.desired_status_leds.get(device_id, {}).keys()
            ),
            "has_active_overlay": device_id in manager.active_overlays,
        }
        for device_id, device in manager.devices.items()
    }

    active_overlays = {
        device_id: async_redact_data(session.to_attribute_dict(), TO_REDACT)
        for device_id, session in manager.active_overlays.items()
    }

    return {
        "options": dict(entry.options),
        "discovered_device_count": len(discovered_devices),
        "discovered_devices": discovered_devices,
        "active_overlay_count": len(active_overlays),
        "active_overlays": active_overlays,
        "transport_stats": transport.stats.as_dict(),
    }
