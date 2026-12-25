"""The DS8100 scanner integration."""
from __future__ import annotations

import logging

from homeassistant.const import CONF_ADDRESS, Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN
from .coordinator import DS8100ConfigEntry, DS8100Coordinator
from .issues import async_clear_prefix_issue, async_update_prefix_issue
from .services import async_setup_services

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.EVENT,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up the integration's actions."""
    async_setup_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: DS8100ConfigEntry) -> bool:
    """Set up DS8100 scanner from a config entry."""
    address = entry.data[CONF_ADDRESS]
    coordinator = DS8100Coordinator(hass, address)
    entry.runtime_data = coordinator

    @callback
    def _on_id_prefix(_: str) -> None:
        async_update_prefix_issue(hass, entry)

    entry.async_on_unload(coordinator.register_id_prefix_callback(_on_id_prefix))
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))

    # Start monitoring for device advertisements - will connect when device is seen
    entry.async_on_unload(coordinator.disconnect)
    coordinator.start_bluetooth_monitoring()
    _LOGGER.debug("Waiting for %s to advertise", address)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _async_options_updated(hass: HomeAssistant, entry: DS8100ConfigEntry) -> None:
    """Handle changed options."""
    async_update_prefix_issue(hass, entry)


async def async_unload_entry(hass: HomeAssistant, entry: DS8100ConfigEntry) -> bool:
    """Unload a config entry."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        async_clear_prefix_issue(hass, entry)
    return unloaded
