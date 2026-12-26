"""Binary sensor platform for Logic Group Matrix."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.components.binary_sensor import BinarySensorEntity

from .const import DOMAIN
from .entity import MatrixDeviceEntity
from .manager import DiscoveredMatrixDevice, MatrixManager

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
    """Set up per-controller overlay active binary sensors."""
    manager = entry.runtime_data
    known_ids: set[str] = set()

    def _create_for_device(device: DiscoveredMatrixDevice) -> None:
        if device.device_id in known_ids:
            return
        known_ids.add(device.device_id)
        async_add_entities(
            [MatrixOverlayActiveBinarySensor(manager, entry.entry_id, device)]
        )

    for device in manager.devices.values():
        _create_for_device(device)

    entry.async_on_unload(manager.add_device_added_listener(_create_for_device))


class MatrixOverlayActiveBinarySensor(MatrixDeviceEntity, BinarySensorEntity):
    """Binary sensor indicating whether a transient overlay is active on a Matrix controller."""

    _attr_translation_key = "overlay_active"
    _attr_icon = "mdi:layers-triple-outline"

    def __init__(
        self,
        manager: MatrixManager,
        entry_id: str,
        device: DiscoveredMatrixDevice,
    ) -> None:
        """Initialize the per-controller overlay binary sensor."""
        super().__init__(manager, entry_id, device)
        self._attr_unique_id = f"{DOMAIN}_{device.device_id}_overlay_active"

    @property
    def available(self) -> bool:
        """Return True while the underlying Matrix device is present in the registry."""
        return self._matrix_device_id in self._manager.devices

    @property
    def is_on(self) -> bool:
        """Return True when an overlay session is active on this controller."""
        return self._matrix_device_id in self._manager.active_overlays

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return active overlay details and controller model information."""
        device = self._manager.devices.get(self._matrix_device_id)
        attrs: dict[str, Any] = {
            "zwave_device_id": self._matrix_device_id,
            "model": device.profile.model_key if device is not None else None,
        }
        session = self._manager.active_overlays.get(self._matrix_device_id)
        if session is not None:
            attrs.update(session.to_attribute_dict())
        else:
            attrs["overlay_type"] = None
            attrs["active_buttons"] = []
        return attrs
