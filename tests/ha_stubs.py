"""Minimal Home Assistant runtime stubs so unit tests run anywhere with stdlib unittest."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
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


class _StubSensorStateClass(StrEnum):
    MEASUREMENT = "measurement"


class _StubEvent:
    def __init__(self, event_type: str, data: dict[str, Any] | None = None) -> None:
        self.event_type = event_type
        self.data = data or {}


class _StubState:
    def __init__(self, state: str, attributes: dict[str, Any] | None = None) -> None:
        self.state = state
        self.attributes = attributes or {}


class _AbortFlow(Exception):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass
class FakeDeviceEntry:
    id: str
    manufacturer: str | None = None
    model: str | None = None
    model_id: str | None = None
    name: str | None = None
    name_by_user: str | None = None
    area_id: str | None = None
    disabled: bool = False
    identifiers: set[tuple[str, str]] = field(default_factory=set)
    config_entries: set[str] = field(default_factory=set)


@dataclass
class FakeEntityEntry:
    entity_id: str
    domain: str
    platform: str
    device_id: str | None = None
    unique_id: str | None = None


@dataclass
class FakeServiceCall:
    domain: str
    service: str
    data: dict[str, Any]
    return_response: bool = False


class FakeConfigEntry:
    def __init__(
        self,
        entry_id: str = "entry_1",
        domain: str = "logic_group_matrix",
        data: dict[str, Any] | None = None,
        options: dict[str, Any] | None = None,
    ) -> None:
        self.entry_id = entry_id
        self.domain = domain
        self.data = dict(data) if data else {}
        self.options = dict(options) if options else {}
        self.runtime_data: Any = None
        self._update_listeners: list[Callable[..., Any]] = []
        self._unload_callbacks: list[Callable[[], None]] = []

    def add_update_listener(self, listener: Callable[..., Any]) -> Callable[[], None]:
        self._update_listeners.append(listener)

        def _unsub() -> None:
            if listener in self._update_listeners:
                self._update_listeners.remove(listener)

        return _unsub

    def async_on_unload(self, callback: Callable[[], None]) -> None:
        self._unload_callbacks.append(callback)

    def run_unload_callbacks(self) -> None:
        for callback in list(self._unload_callbacks):
            callback()
        self._unload_callbacks.clear()


class _DeviceMap(dict[str, FakeDeviceEntry]):
    """Dict whose iteration yields DeviceEntry values, matching HA 2026+ DeviceRegistry.devices."""

    def __iter__(self) -> Any:
        return iter(self.values())


class FakeDeviceRegistry:
    def __init__(self) -> None:
        self.devices: _DeviceMap = _DeviceMap()
        self.removed_device_ids: list[str] = []

    def add(self, entry: FakeDeviceEntry) -> None:
        self.devices[entry.id] = entry

    def async_get(self, device_id: str) -> FakeDeviceEntry | None:
        return self.devices.get(device_id)

    def async_remove_device(self, device_id: str) -> None:
        self.removed_device_ids.append(device_id)
        self.devices.pop(device_id, None)

    def async_get_or_create(
        self,
        *,
        config_entry_id: str,
        identifiers: set[tuple[str, str]] | None = None,
        name: str | None = None,
        manufacturer: str | None = None,
        model: str | None = None,
        entry_type: Any = None,
        via_device_id: str | None = None,
        **_kwargs: Any,
    ) -> FakeDeviceEntry:
        ident_set = set(identifiers or ())
        for existing in self.devices:
            if existing.identifiers & ident_set:
                return existing
        new_id = f"hub_device_{len(self.devices) + 1}"
        entry = FakeDeviceEntry(
            id=new_id,
            manufacturer=manufacturer,
            model=model,
            name=name,
            identifiers=ident_set,
            config_entries={config_entry_id},
        )
        self.devices[new_id] = entry
        return entry


class FakeEntityRegistry:
    def __init__(self) -> None:
        self.entities: dict[str, FakeEntityEntry] = {}

    def add(self, entry: FakeEntityEntry) -> None:
        self.entities[entry.entity_id] = entry


class FakeStates:
    def __init__(self) -> None:
        self._states: dict[str, _StubState] = {}

    def set(
        self, entity_id: str, state: str, attributes: dict[str, Any] | None = None
    ) -> None:
        self._states[entity_id] = _StubState(state, attributes)

    def get(self, entity_id: str) -> _StubState | None:
        return self._states.get(entity_id)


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
        self.registered: dict[tuple[str, str], dict[str, Any]] = {}

    def async_register(
        self,
        domain: str,
        service: str,
        handler: Callable[..., Any],
        *,
        schema: Any = None,
        supports_response: Any = None,
    ) -> None:
        self.registered[(domain, service)] = {
            "handler": handler,
            "schema": schema,
            "supports_response": supports_response,
        }

    def has_service(self, domain: str, service: str) -> bool:
        return (domain, service) in self.registered

    def async_remove(self, domain: str, service: str) -> None:
        self.registered.pop((domain, service), None)

    async def async_call(
        self,
        domain: str,
        service: str,
        service_data: dict[str, Any] | None = None,
        *,
        target: dict[str, Any] | None = None,
        blocking: bool = False,
        return_response: bool = False,
    ) -> Any:
        if (domain, service) in self.registered:
            spec = self.registered[(domain, service)]
            validated = (
                spec["schema"](dict(service_data or {}))
                if spec["schema"] is not None
                else dict(service_data or {})
            )
            call = FakeServiceCall(
                domain=domain,
                service=service,
                data=validated,
                return_response=return_response,
            )
            return await spec["handler"](call)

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
                return await result
        return None


class FakeConfigEntries:
    def __init__(self) -> None:
        self._entries: list[FakeConfigEntry] = []
        self.forwarded_platforms: list[tuple[str, list[Any]]] = []
        self.unloaded_platforms: list[tuple[str, list[Any]]] = []
        self.unload_ok = True

    def add(self, entry: FakeConfigEntry) -> None:
        self._entries.append(entry)

    def async_entries(self, domain: str | None = None) -> list[FakeConfigEntry]:
        if domain is None:
            return list(self._entries)
        return [entry for entry in self._entries if entry.domain == domain]

    async def async_forward_entry_setups(
        self, entry: FakeConfigEntry, platforms: list[Any]
    ) -> None:
        self.forwarded_platforms.append((entry.entry_id, list(platforms)))

    async def async_unload_platforms(
        self, entry: FakeConfigEntry, platforms: list[Any]
    ) -> bool:
        self.unloaded_platforms.append((entry.entry_id, list(platforms)))
        if self.unload_ok:
            entry.run_unload_callbacks()
        return self.unload_ok


class FakeAreaRegistry:
    def __init__(self) -> None:
        self.areas: dict[str, types.SimpleNamespace] = {}

    def add(self, area_id: str, name: str) -> None:
        self.areas[area_id] = types.SimpleNamespace(id=area_id, name=name)

    def async_get_area(self, area_id: str) -> types.SimpleNamespace | None:
        return self.areas.get(area_id)


class FakeHass:
    def __init__(self, service_handler: Callable[..., Any] | None = None) -> None:
        self.bus = FakeBus()
        self.services = FakeServices(handler=service_handler)
        self.device_registry = FakeDeviceRegistry()
        self.entity_registry = FakeEntityRegistry()
        self.area_registry = FakeAreaRegistry()
        self.states = FakeStates()
        self.config_entries = FakeConfigEntries()
        self.config = types.SimpleNamespace(components={"zwave_js"})
        self.scheduled_callbacks: list[tuple[float, Callable[..., Any]]] = []
        self._tasks: list[Any] = []

    def async_create_task(self, coro: Any) -> Any:
        import asyncio

        task = asyncio.create_task(coro)
        self._tasks.append(task)
        return task


def _redact_data(data: Any, to_redact: Iterable[str]) -> Any:
    redact_set = set(to_redact)
    if isinstance(data, Mapping):
        return {
            key: ("**REDACTED**" if key in redact_set else _redact_data(val, redact_set))
            for key, val in data.items()
        }
    if isinstance(data, list):
        return [_redact_data(item, redact_set) for item in data]
    return data


def install_ha_stubs() -> None:
    """Install lightweight homeassistant.* modules into sys.modules if HA is not installed."""
    if "homeassistant" in sys.modules:
        return

    if "voluptuous" not in sys.modules:
        try:
            import voluptuous  # noqa: F401
        except ModuleNotFoundError:
            vol_mod = types.ModuleType("voluptuous")

            class _Invalid(Exception):
                pass

            class _Key:
                def __init__(
                    self,
                    schema: Any,
                    default: Any = ...,
                    required: bool = False,
                ) -> None:
                    self.schema = schema
                    self.default = default
                    self.required = required

            def _apply_validator(validator: Any, value: Any) -> Any:
                if isinstance(validator, list) and len(validator) == 1:
                    if not isinstance(value, list):
                        raise _Invalid(f"expected list, got {type(value).__name__}")
                    return [_apply_validator(validator[0], item) for item in value]
                if isinstance(validator, type):
                    if not isinstance(value, validator):
                        raise _Invalid(
                            f"expected {validator.__name__}, got {type(value).__name__}"
                        )
                    return value
                if callable(validator):
                    return validator(value)
                if value != validator:
                    raise _Invalid(f"expected {validator!r}, got {value!r}")
                return value

            class _Schema:
                def __init__(self, schema: dict[Any, Any], **_kw: Any) -> None:
                    self.schema = schema

                def __call__(self, data: dict[str, Any]) -> dict[str, Any]:
                    out: dict[str, Any] = {}
                    for key_spec, validator in self.schema.items():
                        key = (
                            key_spec.schema if isinstance(key_spec, _Key) else key_spec
                        )
                        if key in data:
                            out[key] = _apply_validator(validator, data[key])
                        elif isinstance(key_spec, _Key) and key_spec.default is not ...:
                            out[key] = key_spec.default
                        elif isinstance(key_spec, _Key) and key_spec.required:
                            raise _Invalid(f"missing required key {key}")
                    return out

            def _any(*validators: Any) -> Callable[[Any], Any]:
                def _validate(value: Any) -> Any:
                    last_err: Exception | None = None
                    for validator in validators:
                        try:
                            return _apply_validator(validator, value)
                        except Exception as err:  # noqa: BLE001
                            last_err = err
                    raise _Invalid(str(last_err))

                return _validate

            def _all(*validators: Any) -> Callable[[Any], Any]:
                def _validate(value: Any) -> Any:
                    current = value
                    for validator in validators:
                        current = _apply_validator(validator, current)
                    return current

                return _validate

            def _coerce(target_type: type) -> Callable[[Any], Any]:
                def _validate(value: Any) -> Any:
                    try:
                        return target_type(value)
                    except Exception as err:  # noqa: BLE001
                        raise _Invalid(str(err)) from err

                return _validate

            def _range(min: Any = None, max: Any = None) -> Callable[[Any], Any]:  # noqa: A002
                def _validate(value: Any) -> Any:
                    if min is not None and value < min:
                        raise _Invalid(f"{value} < {min}")
                    if max is not None and value > max:
                        raise _Invalid(f"{value} > {max}")
                    return value

                return _validate

            def _in(container: Any) -> Callable[[Any], Any]:
                def _validate(value: Any) -> Any:
                    if value not in container:
                        raise _Invalid(f"{value} not in {container}")
                    return value

                return _validate

            vol_mod.Invalid = _Invalid
            vol_mod.Schema = _Schema
            vol_mod.Required = lambda key, default=...: _Key(
                key, default=default, required=True
            )
            vol_mod.Optional = lambda key, default=...: _Key(
                key, default=default, required=False
            )
            vol_mod.Any = _any
            vol_mod.All = _all
            vol_mod.Coerce = _coerce
            vol_mod.Range = _range
            vol_mod.In = _in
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
    core_mod.ServiceCall = FakeServiceCall
    core_mod.ServiceResponse = dict[str, Any] | None
    core_mod.SupportsResponse = types.SimpleNamespace(
        NONE="none", OPTIONAL="optional", ONLY="only"
    )
    core_mod.callback = lambda fn: fn

    config_entries_mod = types.ModuleType("homeassistant.config_entries")

    class _GenericConfigEntry:
        def __class_getitem__(cls, _item: Any) -> type:
            return cls

    class _StubConfigFlow:
        def __init_subclass__(cls, domain: str | None = None, **kwargs: Any) -> None:
            super().__init_subclass__(**kwargs)
            cls.domain = domain

        def __init__(self) -> None:
            self.hass: Any = None
            self._unique_id: str | None = None
            self._configured_unique_ids: set[str] = set()
            self._reconfigure_entry: FakeConfigEntry | None = None

        async def async_set_unique_id(self, unique_id: str) -> None:
            self._unique_id = unique_id

        def _abort_if_unique_id_configured(self) -> None:
            if self._unique_id in self._configured_unique_ids:
                raise _AbortFlow("already_configured")

        def _get_reconfigure_entry(self) -> FakeConfigEntry:
            assert self._reconfigure_entry is not None
            return self._reconfigure_entry

        def async_abort(self, *, reason: str) -> dict[str, Any]:
            return {"type": "abort", "reason": reason}

        def async_create_entry(
            self,
            *,
            title: str = "",
            data: dict[str, Any] | None = None,
            options: dict[str, Any] | None = None,
        ) -> dict[str, Any]:
            return {
                "type": "create_entry",
                "title": title,
                "data": data or {},
                "options": options or {},
            }

        def async_show_form(
            self,
            *,
            step_id: str,
            data_schema: Any = None,
            description_placeholders: dict[str, str] | None = None,
            errors: dict[str, str] | None = None,
        ) -> dict[str, Any]:
            return {
                "type": "form",
                "step_id": step_id,
                "data_schema": data_schema,
                "description_placeholders": description_placeholders or {},
                "errors": errors or {},
            }

        def async_update_reload_and_abort(
            self,
            entry: FakeConfigEntry,
            *,
            options: dict[str, Any] | None = None,
            data: dict[str, Any] | None = None,
        ) -> dict[str, Any]:
            if options is not None:
                entry.options = dict(options)
            if data is not None:
                entry.data = dict(data)
            return {
                "type": "abort",
                "reason": "reconfigure_successful",
                "options": dict(entry.options),
            }

    class _StubOptionsFlow:
        def __init__(self) -> None:
            self.config_entry: Any = None

        def async_create_entry(
            self, *, title: str = "", data: dict[str, Any] | None = None
        ) -> dict[str, Any]:
            return {"type": "create_entry", "title": title, "data": data or {}}

        def async_show_form(
            self, *, step_id: str, data_schema: Any = None
        ) -> dict[str, Any]:
            return {"type": "form", "step_id": step_id, "data_schema": data_schema}

    config_entries_mod.ConfigEntry = _GenericConfigEntry
    config_entries_mod.ConfigFlow = _StubConfigFlow
    config_entries_mod.ConfigFlowResult = dict[str, Any]
    config_entries_mod.OptionsFlow = _StubOptionsFlow

    exceptions_mod = types.ModuleType("homeassistant.exceptions")

    class _StubHAError(Exception):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__(*args)
            self.translation_domain = kwargs.get("translation_domain")
            self.translation_key = kwargs.get("translation_key")
            self.translation_placeholders = kwargs.get("translation_placeholders")

    exceptions_mod.HomeAssistantError = _StubHAError
    exceptions_mod.ServiceValidationError = type(
        "ServiceValidationError", (_StubHAError,), {}
    )
    exceptions_mod.ConfigEntryNotReady = type(
        "ConfigEntryNotReady", (_StubHAError,), {}
    )

    helpers_mod = types.ModuleType("homeassistant.helpers")
    helpers_mod.__path__ = []  # type: ignore[attr-defined]

    cv_mod = types.ModuleType("homeassistant.helpers.config_validation")
    cv_mod.config_entry_only_config_schema = lambda domain: {}

    def _ha_cv_string(value: Any) -> str:
        """Mirror Home Assistant's cv.string: rejects None/dict, coerces lists/bools via str()."""
        if value is None or isinstance(value, dict):
            raise ValueError("invalid string")
        return str(value)

    cv_mod.string = _ha_cv_string
    cv_mod.boolean = bool
    cv_mod.ensure_list = (
        lambda value: []
        if value is None
        else (list(value) if isinstance(value, (list, tuple, set)) else [value])
    )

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
    dr_mod.async_entries_for_config_entry = lambda registry, entry_id: [
        device
        for device in registry.devices
        if entry_id in getattr(device, "config_entries", set())
    ]

    er_mod = types.ModuleType("homeassistant.helpers.entity_registry")
    er_mod.EVENT_ENTITY_REGISTRY_UPDATED = "entity_registry_updated"
    er_mod.async_get = lambda hass: hass.entity_registry

    entity_mod = types.ModuleType("homeassistant.helpers.entity")

    class _StubEntity:
        def async_on_remove(self, callback: Callable[[], None]) -> None:
            callbacks: list[Callable[[], None]] = self.__dict__.setdefault(
                "_remove_callbacks", []
            )
            callbacks.append(callback)

        def async_write_ha_state(self) -> None:
            self.__dict__["write_ha_state_count"] = (
                self.__dict__.get("write_ha_state_count", 0) + 1
            )

        def simulate_remove(self) -> None:
            callbacks: list[Callable[[], None]] = self.__dict__.setdefault(
                "_remove_callbacks", []
            )
            for callback in list(callbacks):
                callback()
            callbacks.clear()

    entity_mod.Entity = _StubEntity

    selector_mod = types.ModuleType("homeassistant.helpers.selector")
    selector_mod.NumberSelectorMode = types.SimpleNamespace(BOX="box", SLIDER="slider")
    selector_mod.NumberSelectorConfig = lambda **kwargs: dict(kwargs)
    selector_mod.NumberSelector = lambda config=None: (lambda value: value)
    selector_mod.BooleanSelector = lambda config=None: (lambda value: bool(value))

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

    components_mod = types.ModuleType("homeassistant.components")
    components_mod.__path__ = []  # type: ignore[attr-defined]

    sensor_mod = types.ModuleType("homeassistant.components.sensor")
    sensor_mod.SensorEntity = type("SensorEntity", (_StubEntity,), {})
    sensor_mod.SensorStateClass = _StubSensorStateClass

    binary_sensor_mod = types.ModuleType("homeassistant.components.binary_sensor")
    binary_sensor_mod.BinarySensorEntity = type("BinarySensorEntity", (_StubEntity,), {})

    button_mod = types.ModuleType("homeassistant.components.button")
    button_mod.ButtonEntity = type("ButtonEntity", (_StubEntity,), {})

    diagnostics_mod = types.ModuleType("homeassistant.components.diagnostics")
    diagnostics_mod.async_redact_data = _redact_data

    ha_mod.const = const_mod
    ha_mod.core = core_mod
    ha_mod.config_entries = config_entries_mod
    ha_mod.exceptions = exceptions_mod
    ha_mod.helpers = helpers_mod
    ha_mod.components = components_mod
    helpers_mod.config_validation = cv_mod
    helpers_mod.typing = typing_mod
    helpers_mod.area_registry = ar_mod
    helpers_mod.device_registry = dr_mod
    helpers_mod.entity_registry = er_mod
    helpers_mod.entity = entity_mod
    helpers_mod.selector = selector_mod
    helpers_mod.event = event_mod
    components_mod.sensor = sensor_mod
    components_mod.binary_sensor = binary_sensor_mod
    components_mod.button = button_mod
    components_mod.diagnostics = diagnostics_mod

    for mod_name, mod_obj in {
        "homeassistant": ha_mod,
        "homeassistant.const": const_mod,
        "homeassistant.core": core_mod,
        "homeassistant.config_entries": config_entries_mod,
        "homeassistant.exceptions": exceptions_mod,
        "homeassistant.helpers": helpers_mod,
        "homeassistant.helpers.config_validation": cv_mod,
        "homeassistant.helpers.typing": typing_mod,
        "homeassistant.helpers.area_registry": ar_mod,
        "homeassistant.helpers.device_registry": dr_mod,
        "homeassistant.helpers.entity_registry": er_mod,
        "homeassistant.helpers.entity": entity_mod,
        "homeassistant.helpers.selector": selector_mod,
        "homeassistant.helpers.event": event_mod,
        "homeassistant.components": components_mod,
        "homeassistant.components.sensor": sensor_mod,
        "homeassistant.components.binary_sensor": binary_sensor_mod,
        "homeassistant.components.button": button_mod,
        "homeassistant.components.diagnostics": diagnostics_mod,
    }.items():
        sys.modules[mod_name] = mod_obj
