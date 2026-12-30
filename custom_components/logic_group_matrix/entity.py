"""Shared base entity definitions for the Logic Group Matrix integration."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import DOMAIN, MANUFACTURER_NAME, NAME
from .manager import DiscoveredMatrixDevice, MatrixManager


class MatrixBaseEntity(Entity):
    """Base entity wired to MatrixManager state notifications."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, manager: MatrixManager) -> None:
        """Initialize the base entity."""
        self._manager = manager

    async def async_added_to_hass(self) -> None:
        """Subscribe to manager state updates when added to Home Assistant."""
        self.async_on_remove(
            self._manager.add_state_listener(self.async_write_ha_state)
        )


class MatrixHubEntity(MatrixBaseEntity):
    """Entity belonging to the central Logic Group Matrix controller device."""

    def __init__(self, manager: MatrixManager, entry_id: str) -> None:
        """Initialize hub-level entity."""
        super().__init__(manager)
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry_id)},
            name=NAME,
            manufacturer=MANUFACTURER_NAME,
            model="Matrix Controller Hub",
            entry_type=DeviceEntryType.SERVICE,
        )


class MatrixDeviceEntity(MatrixBaseEntity):
    """Entity attached directly to the existing Z-Wave JS Matrix wall controller device."""

    def __init__(
        self,
        manager: MatrixManager,
        entry_id: str,
        device: DiscoveredMatrixDevice,
    ) -> None:
        """Initialize per-controller entity linked to the physical Z-Wave JS device."""
        super().__init__(manager)
        self._matrix_device_id = device.device_id
        if device.zwave_identifiers:
            # Attach directly to the existing Z-Wave JS DeviceEntry so area, name,
            # relays, and Logic Group Matrix entities appear together on one device.
            self._attr_device_info = DeviceInfo(
                identifiers=set(device.zwave_identifiers),
            )
        else:
            info = DeviceInfo(
                identifiers={(DOMAIN, f"device_{device.device_id}")},
                name=device.name,
                manufacturer=MANUFACTURER_NAME,
                model=device.profile.display_name,
                suggested_area=device.area_name,
            )
            if manager.hub_device_id:
                info["via_device_id"] = manager.hub_device_id
            self._attr_device_info = info
