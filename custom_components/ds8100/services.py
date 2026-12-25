"""Actions for the DS8100 scanner integration."""
from __future__ import annotations

import voluptuous as vol

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_DEVICE_ID
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv, device_registry as dr

from .const import (
    ATTR_COMMAND,
    ATTR_FRAMED,
    ATTR_PATTERN,
    BEEP_PATTERNS,
    DOMAIN,
    MAX_COMMAND_LENGTH,
    SERVICE_BEEP,
    SERVICE_SEND_COMMAND,
)
from .coordinator import DS8100Coordinator

SERVICE_BEEP_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_DEVICE_ID): cv.string,
        vol.Optional(ATTR_PATTERN, default="1_high_short"): vol.In(BEEP_PATTERNS),
    }
)

SERVICE_SEND_COMMAND_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_DEVICE_ID): cv.string,
        vol.Required(ATTR_COMMAND): vol.All(
            cv.string, vol.Length(min=1, max=MAX_COMMAND_LENGTH)
        ),
        vol.Optional(ATTR_FRAMED, default=True): cv.boolean,
    }
)


@callback
def _async_get_coordinator(call: ServiceCall) -> DS8100Coordinator:
    """Return the coordinator for the device an action targets."""
    device_id = call.data[CONF_DEVICE_ID]
    device = dr.async_get(call.hass).async_get(device_id)
    for entry_id in device.config_entries if device else ():
        entry = call.hass.config_entries.async_get_entry(entry_id)
        if entry is None or entry.domain != DOMAIN:
            continue
        if entry.state is not ConfigEntryState.LOADED:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="entry_not_loaded"
            )
        return entry.runtime_data
    raise ServiceValidationError(
        translation_domain=DOMAIN,
        translation_key="device_not_found",
        translation_placeholders={"device_id": device_id},
    )


async def _async_handle_beep(call: ServiceCall) -> None:
    """Handle the beep action."""
    await _async_get_coordinator(call).send_beep(call.data[ATTR_PATTERN])


async def _async_handle_send_command(call: ServiceCall) -> None:
    """Handle the send_command action."""
    await _async_get_coordinator(call).send_raw_command(
        call.data[ATTR_COMMAND], framed=call.data[ATTR_FRAMED]
    )


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register the integration's actions."""
    hass.services.async_register(
        DOMAIN, SERVICE_BEEP, _async_handle_beep, schema=SERVICE_BEEP_SCHEMA
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SEND_COMMAND,
        _async_handle_send_command,
        schema=SERVICE_SEND_COMMAND_SCHEMA,
    )
