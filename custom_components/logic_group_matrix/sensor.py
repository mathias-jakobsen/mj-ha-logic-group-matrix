"""Sensor platform for Logic Group Matrix."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass

from .const import DOMAIN
from .entity import MatrixHubEntity
from .manager import MatrixManager

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from . import MatrixConfigEntry

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MatrixConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Logic Group Matrix sensors from a config entry."""
    manager = entry.runtime_data
    async_add_entities([MatrixActiveOverlaysSensor(manager, entry.entry_id)])


class MatrixActiveOverlaysSensor(MatrixHubEntity, SensorEntity):
    """Central sensor tracking active overlay sessions across all Matrix wall controllers."""

    _attr_translation_key = "active_overlays"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, manager: MatrixManager, entry_id: str) -> None:
        """Initialize the active overlays sensor."""
        super().__init__(manager, entry_id)
        self._attr_unique_id = f"{DOMAIN}_{entry_id}_active_overlays"

    @property
    def native_value(self) -> int:
        """Return count of currently active overlay sessions."""
        return len(self._manager.active_overlays)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return native overlay mapping and discovered controller summary."""
        return {
            "overlays": self._manager.get_overlays_attribute(),
            "discovered_devices": {
                device_id: {
                    "name": device.name,
                    "area": device.area_name,
                    "model": device.profile.model_key,
                }
                for device_id, device in self._manager.devices.items()
            },
        }
