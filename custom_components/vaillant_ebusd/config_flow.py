"""Config flow."""

from __future__ import annotations

import asyncio
from typing import Any

from homeassistant.components import mqtt
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.selector import (
    BooleanSelector,
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
)
import voluptuous as vol

from .const import (
    CONF_BOILER_MODEL,
    CONF_FAST_INTERVAL,
    CONF_PREFIX,
    CONF_ROOM_SENSOR,
    CONF_VENTILATION,
    DEFAULT_BOILER_MODEL,
    DEFAULT_FAST_INTERVAL,
    DEFAULT_PREFIX,
    DEFAULT_VENTILATION,
    DOMAIN,
)

PROBE_TIMEOUT = 5


async def _async_find_ebusd(hass: HomeAssistant, prefix: str) -> bool:
    """Return whether ebusd reports under the prefix (a retained topic)."""
    found = asyncio.Event()

    @callback
    def received(msg: mqtt.ReceiveMessage) -> None:
        if msg.payload == "true":
            found.set()

    unsubscribe = await mqtt.async_subscribe(hass, f"{prefix}/global/running", received)
    try:
        async with asyncio.timeout(PROBE_TIMEOUT):
            await found.wait()
    except TimeoutError:
        return False
    finally:
        unsubscribe()
    return True


class VaillantConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up the heating system behind an ebusd."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for ebusd's topic prefix and the boiler."""
        errors: dict[str, str] = {}
        user_input = user_input or {}
        if user_input:
            prefix = user_input[CONF_PREFIX].strip().strip("/")
            await self.async_set_unique_id(prefix)
            self._abort_if_unique_id_configured()
            if not prefix or set("#+") & set(prefix):
                errors[CONF_PREFIX] = "invalid_prefix"
            elif not await mqtt.async_wait_for_mqtt_client(self.hass):
                return self.async_abort(reason="mqtt_not_available")
            elif await _async_find_ebusd(self.hass, prefix):
                return self.async_create_entry(
                    title=f"Vaillant {user_input[CONF_BOILER_MODEL]}",
                    data={**user_input, CONF_PREFIX: prefix},
                )
            else:
                errors["base"] = "ebusd_not_found"
        schema = vol.Schema(
            {
                vol.Required(CONF_PREFIX, default=DEFAULT_PREFIX): TextSelector(),
                vol.Required(
                    CONF_BOILER_MODEL, default=DEFAULT_BOILER_MODEL
                ): TextSelector(),
            }
        )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(schema, user_input),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> VaillantOptionsFlow:
        """Return the options flow."""
        return VaillantOptionsFlow()


class VaillantOptionsFlow(OptionsFlowWithReload):
    """Polling, the room sensor and the ventilation."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the options."""
        if user_input is not None:
            user_input[CONF_FAST_INTERVAL] = int(user_input[CONF_FAST_INTERVAL])
            return self.async_create_entry(data=user_input)
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_FAST_INTERVAL, default=DEFAULT_FAST_INTERVAL
                ): NumberSelector(
                    NumberSelectorConfig(
                        min=30,
                        max=600,
                        unit_of_measurement="s",
                        mode=NumberSelectorMode.BOX,
                    )
                ),
                vol.Required(
                    CONF_VENTILATION, default=DEFAULT_VENTILATION
                ): BooleanSelector(),
                vol.Optional(CONF_ROOM_SENSOR): EntitySelector(
                    EntitySelectorConfig(domain="sensor", device_class="temperature")
                ),
            }
        )
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                schema, self.config_entry.options
            ),
        )
