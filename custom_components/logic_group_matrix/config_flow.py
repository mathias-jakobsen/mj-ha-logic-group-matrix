"""Config, options, and reconfigure flows for Logic Group Matrix."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
)
import voluptuous as vol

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
    NAME,
    ZWAVE_JS_DOMAIN,
)
from .profiles import resolve_matrix_profile


def _build_options_schema(defaults: Mapping[str, Any]) -> vol.Schema:
    """Build the shared Voluptuous schema for setup, options, and reconfigure steps."""
    return vol.Schema(
        {
            vol.Required(
                CONF_OVERLAY_PACING_MS,
                default=defaults.get(
                    CONF_OVERLAY_PACING_MS, DEFAULT_OVERLAY_PACING_MS
                ),
            ): NumberSelector(
                NumberSelectorConfig(
                    min=0,
                    max=500,
                    step=5,
                    unit_of_measurement="ms",
                    mode=NumberSelectorMode.BOX,
                )
            ),
            vol.Required(
                CONF_STATUS_PACING_MS,
                default=defaults.get(CONF_STATUS_PACING_MS, DEFAULT_STATUS_PACING_MS),
            ): NumberSelector(
                NumberSelectorConfig(
                    min=0,
                    max=500,
                    step=5,
                    unit_of_measurement="ms",
                    mode=NumberSelectorMode.BOX,
                )
            ),
            vol.Required(
                CONF_MAX_CONCURRENT_NODES,
                default=defaults.get(
                    CONF_MAX_CONCURRENT_NODES, DEFAULT_MAX_CONCURRENT_NODES
                ),
            ): NumberSelector(
                NumberSelectorConfig(
                    min=1,
                    max=8,
                    step=1,
                    mode=NumberSelectorMode.BOX,
                )
            ),
            vol.Required(
                CONF_FAILSAFE_TIMEOUT_SECONDS,
                default=defaults.get(
                    CONF_FAILSAFE_TIMEOUT_SECONDS, DEFAULT_FAILSAFE_TIMEOUT_SECONDS
                ),
            ): NumberSelector(
                NumberSelectorConfig(
                    min=30,
                    max=1800,
                    step=10,
                    unit_of_measurement="s",
                    mode=NumberSelectorMode.BOX,
                )
            ),
            vol.Required(
                CONF_LEGACY_TWO_STEP_RESET,
                default=defaults.get(
                    CONF_LEGACY_TWO_STEP_RESET, DEFAULT_LEGACY_TWO_STEP_RESET
                ),
            ): BooleanSelector(),
        }
    )


def _normalize_options(user_input: Mapping[str, Any]) -> dict[str, Any]:
    """Normalize form values to strict Python primitives."""
    return {
        CONF_OVERLAY_PACING_MS: int(user_input[CONF_OVERLAY_PACING_MS]),
        CONF_STATUS_PACING_MS: int(user_input[CONF_STATUS_PACING_MS]),
        CONF_MAX_CONCURRENT_NODES: int(user_input[CONF_MAX_CONCURRENT_NODES]),
        CONF_FAILSAFE_TIMEOUT_SECONDS: int(user_input[CONF_FAILSAFE_TIMEOUT_SECONDS]),
        CONF_LEGACY_TWO_STEP_RESET: bool(user_input[CONF_LEGACY_TWO_STEP_RESET]),
    }


def _count_discovered_matrix_devices(hass: HomeAssistant) -> int:
    """Count currently registered Logic Group Matrix devices in the HA device registry."""
    dev_reg = dr.async_get(hass)
    return sum(
        1
        for device in dev_reg.devices
        if not device.disabled and resolve_matrix_profile(device) is not None
    )


class MatrixConfigFlow(ConfigFlow, domain=DOMAIN):  # type: ignore[call-arg]
    """Handle a config flow for Logic Group Matrix."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow handler."""
        return MatrixOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle initial UI configuration."""
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()

        if ZWAVE_JS_DOMAIN not in self.hass.config.components:
            return self.async_abort(reason="zwave_js_not_loaded")

        if user_input is not None:
            return self.async_create_entry(
                title=NAME,
                data={},
                options=_normalize_options(user_input),
            )

        discovered_count = _count_discovered_matrix_devices(self.hass)
        return self.async_show_form(
            step_id="user",
            data_schema=_build_options_schema({}),
            description_placeholders={"discovered_count": str(discovered_count)},
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle reconfiguration of an existing config entry."""
        entry = self._get_reconfigure_entry()
        if user_input is not None:
            return self.async_update_reload_and_abort(
                entry,
                options=_normalize_options(user_input),
            )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=_build_options_schema(entry.options),
        )


class MatrixOptionsFlow(OptionsFlow):
    """Handle runtime tuning options for Logic Group Matrix."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage pacing, concurrency, failsafe, and compatibility options."""
        if user_input is not None:
            return self.async_create_entry(data=_normalize_options(user_input))

        return self.async_show_form(
            step_id="init",
            data_schema=_build_options_schema(self.config_entry.options),
        )
