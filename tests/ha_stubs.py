"""Minimal Home Assistant runtime stubs so unit tests run anywhere with stdlib unittest."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum
import sys
import types
from typing import Any


class _StubPlatform(StrEnum):
    SENSOR = "sensor"
    BINARY_SENSOR = "binary_sensor"
    BUTTON = "button"


class _StubEntityCategory(StrEnum):
    CONFIG = "config"
    DIAGNOSTIC = "diagnostic"


class _StubEvent:
    def __init__(self, event_type: str, data: dict[str, Any] | None = None) -> None:
        self.event_type = event_type
        self.data = data or {}


class _StubState:
    def __init__(self, state: str, attributes: dict[str, Any] | None = None) -> None:
        self.state = state
        self.attributes = attributes or {}


@dataclass
class FakeDeviceEntry:
    id: str
    manufacturer: str | None = None
    model: str | None = None
    name: str | None = None
    name_by_user: str | None = None
    area_id: str | None = None
    disabled: bool = False
    identifiers: set[tuple[str, str]] = field(default_factory=set)


@dataclass
class FakeEntityEntry:
    entity_id: str
    domain: str
    platform: str
    device_id: str | None = None
    unique_id: str | None = None


class _DeviceMap(dict):
    """Dict whose iteration yields DeviceEntry values, matching HA 2026+ DeviceRegistry.devices."""

    def __iter__(self):
        return iter(self.values())


class FakeDeviceRegistry:
    def __init__(self) -> None:
        self.devices: dict[str, FakeDeviceEntry] = _DeviceMap()

    def add(self, entry: FakeDeviceEntry) -> None:
        self.devices[entry.id] = entry

    def async_get(self, device_id: str) -> FakeDeviceEntry | None:
        return self.devices.get(device_id)


class FakeEntityRegistry:
    def __init__(self) -> None:
        self.entities: dict[str, FakeEntityEntry] = {}

    def add(self, entry: FakeEntityEntry) -> None:
        self.entities[entry.entity_id] = entry


class FakeBus:
    def __init__(self) -> None:
        self.listeners: dict[str, list[Callable[[_StubEvent], Any]]] = {}
        self.fired_events: list[tuple[str, dict[str, Any]]] = []

    def async_listen(
        self, event_type: str, listener: Callable[[_StubEvent], Any]
    ) -> Callable[[], None]:
        self.listeners.setdefault(event_type, []).append(listener)

        def _unsub() -> None:
            if listener in self.listeners.get(event_type, []):
                self.listeners[event_type].remove(listener)

        return _unsub

    def async_fire(
        self, event_type: str, event_data: dict[str, Any] | None = None
    ) -> None:
        payload = dict(event_data) if event_data else {}
        self.fired_events.append((event_type, payload))
        evt = _StubEvent(event_type, payload)
        for listener in list(self.listeners.get(event_type, [])):
            listener(evt)


class FakeServices:
    def __init__(self, handler: Callable[..., Any] | None = None) -> None:
        self.calls: list[dict[str, Any]] = []
        self._handler = handler

    async def async_call(
        self,
        domain: str,
        service: str,
        service_data: dict[str, Any] | None = None,
        *,
        target: dict[str, Any] | None = None,
        blocking: bool = False,
    ) -> None:
        record = {
            "domain": domain,
            "service": service,
            "service_data": dict(service_data) if service_data else {},
            "target": dict(target) if target else {},
            "blocking": blocking,
        }
        self.calls.append(record)
        if self._handler is not None:
            result = self._handler(record)
            if hasattr(result, "__await__"):
                await result


class FakeAreaRegistry:
    def __init__(self) -> None:
        self.areas: dict[str, types.SimpleNamespace] = {}

    def add(self, area_id: str, name: str) -> None:
        self.areas[area_id] = types.SimpleNamespace(id=area_id, name=name)

    def async_get_area(self, area_id: str) -> types.SimpleNamespace | None:
        return self.areas.get(area_id)


class FakeHass:
    def __init__(self, service_handler: Callable[..., Any] | None = None) -> None:
        import asyncio

        self.bus = FakeBus()
        self.services = FakeServices(handler=service_handler)
        self.device_registry = FakeDeviceRegistry()
        self.entity_registry = FakeEntityRegistry()
        self.area_registry = FakeAreaRegistry()
        self.scheduled_callbacks: list[tuple[float, Callable[..., Any]]] = []
        self._tasks: list[asyncio.Task[Any]] = []

    def async_create_task(self, coro: Any) -> Any:
        import asyncio

        task = asyncio.create_task(coro)
        self._tasks.append(task)
        return task


def install_ha_stubs() -> None:
    """Install lightweight homeassistant.* modules into sys.modules if HA is not installed."""
    if "homeassistant" in sys.modules:
        return

    # Minimal voluptuous stub if not installed in the test environment
    if "voluptuous" not in sys.modules:
        try:
            import voluptuous  # noqa: F401
        except ModuleNotFoundError:
            vol_mod = types.ModuleType("voluptuous")
            vol_mod.Schema = lambda schema, **kw: schema
            vol_mod.Required = lambda key, **kw: key
            vol_mod.Optional = lambda key, **kw: key
            vol_mod.Any = lambda *args: args
            vol_mod.All = lambda *args: args
            vol_mod.Coerce = lambda t: t
            vol_mod.Range = lambda **kw: kw
            vol_mod.In = lambda vals: vals
            sys.modules["voluptuous"] = vol_mod

    ha_mod = types.ModuleType("homeassistant")
    ha_mod.__path__ = []  # type: ignore[attr-defined]

    const_mod = types.ModuleType("homeassistant.const")
    const_mod.Platform = _StubPlatform
    const_mod.EntityCategory = _StubEntityCategory
    const_mod.EVENT_CALL_SERVICE = "call_service"
    const_mod.EVENT_HOMEASSISTANT_STARTED = "homeassistant_started"
    const_mod.EVENT_STATE_CHANGED = "state_changed"

    core_mod = types.ModuleType("homeassistant.core")
    core_mod.HomeAssistant = FakeHass
    core_mod.Event = _StubEvent
    core_mod.CALLBACK_TYPE = Callable[[], None]
    core_mod.ServiceCall = Any
    core_mod.ServiceResponse = dict[str, Any]
    core_mod.SupportsResponse = types.SimpleNamespace(
        NONE="none", OPTIONAL="optional", ONLY="only"
    )
    core_mod.callback = lambda fn: fn

    config_entries_mod = types.ModuleType("homeassistant.config_entries")

    class _GenericConfigEntry:
        def __class_getitem__(cls, _item: Any) -> type:
            return cls

    config_entries_mod.ConfigEntry = _GenericConfigEntry
    config_entries_mod.ConfigFlow = type("ConfigFlow", (), {})
    config_entries_mod.ConfigFlowResult = dict[str, Any]
    config_entries_mod.OptionsFlow = type("OptionsFlow", (), {})

    exceptions_mod = types.ModuleType("homeassistant.exceptions")

    class _StubHAError(Exception):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__(*args)
            self.translation_domain = kwargs.get("translation_domain")
            self.translation_key = kwargs.get("translation_key")

    exceptions_mod.HomeAssistantError = _StubHAError
    exceptions_mod.ServiceValidationError = type("ServiceValidationError", (_StubHAError,), {})

    helpers_mod = types.ModuleType("homeassistant.helpers")
    helpers_mod.__path__ = []  # type: ignore[attr-defined]

    cv_mod = types.ModuleType("homeassistant.helpers.config_validation")
    cv_mod.config_entry_only_config_schema = lambda domain: {}
    cv_mod.string = str
    cv_mod.boolean = bool

    typing_mod = types.ModuleType("homeassistant.helpers.typing")
    typing_mod.ConfigType = dict[str, Any]

    ar_mod = types.ModuleType("homeassistant.helpers.area_registry")
    ar_mod.async_get = lambda hass: hass.area_registry

    dr_mod = types.ModuleType("homeassistant.helpers.device_registry")
    dr_mod.EVENT_DEVICE_REGISTRY_UPDATED = "device_registry_updated"
    dr_mod.DeviceEntry = FakeDeviceEntry
    dr_mod.DeviceEntryType = types.SimpleNamespace(SERVICE="service")
    dr_mod.DeviceInfo = dict
    dr_mod.async_get = lambda hass: hass.device_registry

    er_mod = types.ModuleType("homeassistant.helpers.entity_registry")
    er_mod.EVENT_ENTITY_REGISTRY_UPDATED = "entity_registry_updated"
    er_mod.async_get = lambda hass: hass.entity_registry

    event_mod = types.ModuleType("homeassistant.helpers.event")

    def _async_call_later(
        hass: FakeHass, delay: float, action: Callable[..., Any]
    ) -> Callable[[], None]:
        entry = (delay, action)
        hass.scheduled_callbacks.append(entry)

        def _cancel() -> None:
            if entry in hass.scheduled_callbacks:
                hass.scheduled_callbacks.remove(entry)

        return _cancel

    event_mod.async_call_later = _async_call_later

    ha_mod.const = const_mod
    ha_mod.core = core_mod
    ha_mod.config_entries = config_entries_mod
    ha_mod.exceptions = exceptions_mod
    ha_mod.helpers = helpers_mod
    helpers_mod.config_validation = cv_mod
    helpers_mod.typing = typing_mod
    helpers_mod.area_registry = ar_mod
    helpers_mod.device_registry = dr_mod
    helpers_mod.entity_registry = er_mod
    helpers_mod.event = event_mod

    sys.modules["homeassistant"] = ha_mod
    sys.modules["homeassistant.const"] = const_mod
    sys.modules["homeassistant.core"] = core_mod
    sys.modules["homeassistant.config_entries"] = config_entries_mod
    sys.modules["homeassistant.exceptions"] = exceptions_mod
    sys.modules["homeassistant.helpers"] = helpers_mod
    sys.modules["homeassistant.helpers.config_validation"] = cv_mod
    sys.modules["homeassistant.helpers.typing"] = typing_mod
    sys.modules["homeassistant.helpers.area_registry"] = ar_mod
    sys.modules["homeassistant.helpers.device_registry"] = dr_mod
    sys.modules["homeassistant.helpers.entity_registry"] = er_mod
    sys.modules["homeassistant.helpers.event"] = event_mod
