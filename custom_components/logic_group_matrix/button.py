"""Button platform for Logic Group Matrix."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory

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
    """Set up per-controller diagnostic LED resync buttons."""
    manager = entry.runtime_data
    known_ids: set[str] = set()

    def _create_for_device(device: DiscoveredMatrixDevice) -> None:
        if device.device_id in known_ids:
            return
        known_ids.add(device.device_id)
        async_add_entities([MatrixSyncLedsButton(manager, entry.entry_id, device)])

    for device in manager.devices.values():
        _create_for_device(device)

    entry.async_on_unload(manager.add_device_added_listener(_create_for_device))


class MatrixSyncLedsButton(MatrixDeviceEntity, ButtonEntity):
    """Diagnostic button to flush LED cache and force-resync status LEDs to hardware."""

    _attr_translation_key = "sync_leds"
    _attr_icon = "mdi:led-strip-variant"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
        self,
        manager: MatrixManager,
        entry_id: str,
        device: DiscoveredMatrixDevice,
    ) -> None:
        """Initialize the LED resync button."""
        super().__init__(manager, entry_id, device)
        self._attr_unique_id = f"{DOMAIN}_{device.device_id}_sync_leds"

    @property
    def available(self) -> bool:
        """Return True while the underlying Matrix device is present in the registry."""
        return self._matrix_device_id in self._manager.devices

    async def async_press(self) -> None:
        """Invalidate hardware LED cache and push cached permanent status LEDs."""
        await self._manager.async_sync_device_leds(self._matrix_device_id)
