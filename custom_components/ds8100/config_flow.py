"""Config flow for DS8100 scanner."""
from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.components.bluetooth import BluetoothServiceInfoBleak
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_ADDRESS
from homeassistant.core import callback

from .const import CONF_DECODE_PREFIX, CONF_FIRE_HA_TAG_EVENTS, DOMAIN

_LOGGER = logging.getLogger(__name__)


class DS8100ConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for DS8100 scanner."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the config flow."""
        self._discovery_info: BluetoothServiceInfoBleak | None = None

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        """Get the options flow for this handler."""
        return DS8100OptionsFlow(config_entry)

    async def async_step_bluetooth(
        self, discovery_info: BluetoothServiceInfoBleak
    ) -> ConfigFlowResult:
        """Handle the bluetooth discovery step."""
        await self.async_set_unique_id(discovery_info.address)
        self._abort_if_unique_id_configured()

        self._discovery_info = discovery_info
        name = discovery_info.name or discovery_info.address
        self.context["title_placeholders"] = {"name": name}

        return await self.async_step_bluetooth_confirm()

    async def async_step_bluetooth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirm discovery."""
        if self._discovery_info is None:
            return self.async_abort(reason="not_supported")

        if user_input is not None:
            return self.async_create_entry(
                title=self._discovery_info.name or "DS8100 Scanner",
                data={CONF_ADDRESS: self._discovery_info.address},
                options={
                    CONF_DECODE_PREFIX: user_input.get(CONF_DECODE_PREFIX, False),
                    CONF_FIRE_HA_TAG_EVENTS: user_input.get(CONF_FIRE_HA_TAG_EVENTS, False),
                },
            )

        name = self._discovery_info.name or self._discovery_info.address
        return self.async_show_form(
            step_id="bluetooth_confirm",
            data_schema=vol.Schema(
                {
                    vol.Optional(CONF_DECODE_PREFIX, default=False): bool,
                    vol.Optional(CONF_FIRE_HA_TAG_EVENTS, default=False): bool,
                }
            ),
            description_placeholders={"name": name},
        )

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the user step for manual configuration."""
        errors: dict[str, str] = {}

        if user_input is not None:
            address = user_input[CONF_ADDRESS].upper()
            await self.async_set_unique_id(address)
            self._abort_if_unique_id_configured()

            return self.async_create_entry(
                title=f"DS8100 Scanner ({address[-8:]})",
                data={CONF_ADDRESS: address},
                options={
                    CONF_DECODE_PREFIX: user_input.get(CONF_DECODE_PREFIX, False),
                    CONF_FIRE_HA_TAG_EVENTS: user_input.get(CONF_FIRE_HA_TAG_EVENTS, False),
                },
            )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_ADDRESS): str,
                    vol.Optional(CONF_DECODE_PREFIX, default=False): bool,
                    vol.Optional(CONF_FIRE_HA_TAG_EVENTS, default=False): bool,
                }
            ),
            errors=errors,
        )


class DS8100OptionsFlow(OptionsFlow):
    """Handle options flow for DS8100."""

    def __init__(self, config_entry) -> None:
        """Initialize options flow."""
        self.config_entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage the options."""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Optional(
                        CONF_DECODE_PREFIX,
                        default=self.config_entry.options.get(CONF_DECODE_PREFIX, False),
                    ): bool,
                    vol.Optional(
                        CONF_FIRE_HA_TAG_EVENTS,
                        default=self.config_entry.options.get(CONF_FIRE_HA_TAG_EVENTS, False),
                    ): bool,
                }
            ),
        )
