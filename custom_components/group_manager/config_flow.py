"""Config flow: one entry, confirmed by the user; its option is Zigbee2MQTT's base topic."""

from __future__ import annotations

from typing import Any

import probatio

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.core import callback

from .const import CONF_Z2M_BASE_TOPIC, DEFAULT_Z2M_BASE_TOPIC, DOMAIN


class GroupManagerConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up Group Manager."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> GroupManagerOptionsFlow:
        """The options: Zigbee2MQTT's base topic."""
        return GroupManagerOptionsFlow()

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Confirm, then create the one entry."""
        if user_input is not None:
            return self.async_create_entry(title="Group Manager", data={})
        return self.async_show_form(step_id="user")


class GroupManagerOptionsFlow(OptionsFlowWithReload):
    """Zigbee2MQTT's base topic, for its groups on <base>/bridge/groups."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """One field: the base topic."""
        if user_input is not None:
            topic = user_input[CONF_Z2M_BASE_TOPIC].strip().strip("/") or DEFAULT_Z2M_BASE_TOPIC
            return self.async_create_entry(
                data={**self.config_entry.options, CONF_Z2M_BASE_TOPIC: topic}
            )
        current = self.config_entry.options.get(CONF_Z2M_BASE_TOPIC, DEFAULT_Z2M_BASE_TOPIC)
        schema = probatio.Schema({probatio.Required(CONF_Z2M_BASE_TOPIC, default=current): str})
        return self.async_show_form(step_id="init", data_schema=schema)
