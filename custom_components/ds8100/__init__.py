"""The DS8100 scanner integration."""
from __future__ import annotations

import logging

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS, CONF_DEVICE_ID, Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import device_registry as dr

from .const import ATTR_PATTERN, BEEP_PATTERNS, DOMAIN, SERVICE_BEEP
from .coordinator import DS8100Coordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.SELECT]

type DS8100ConfigEntry = ConfigEntry[DS8100Coordinator]

SERVICE_BEEP_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_DEVICE_ID): str,
        vol.Optional(ATTR_PATTERN, default="1_high_short"): vol.In(BEEP_PATTERNS.keys()),
    }
)


async def async_setup_entry(hass: HomeAssistant, entry: DS8100ConfigEntry) -> bool:
    """Set up DS8100 scanner from a config entry."""
    address = entry.data[CONF_ADDRESS]

    coordinator = DS8100Coordinator(hass, address)

    # Start monitoring for device advertisements - will connect when device is seen
    coordinator.start_bluetooth_monitoring()
    _LOGGER.info(
        "DS8100 integration loaded for %s - waiting for device to advertise",
        address,
    )

    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    entry.async_on_unload(coordinator.disconnect)

    # Register services (only once for all entries)
    if not hass.services.has_service(DOMAIN, SERVICE_BEEP):
        async def handle_beep(call: ServiceCall) -> None:
            """Handle the beep service call."""
            device_id = call.data[CONF_DEVICE_ID]
            pattern = call.data.get(ATTR_PATTERN, "1_high_short")

            # Find the config entry for this device
            device_registry = dr.async_get(hass)
            device = device_registry.async_get(device_id)
            if not device:
                _LOGGER.error("Device not found: %s", device_id)
                return

            # Get the config entry from device identifiers
            for entry_id in device.config_entries:
                config_entry = hass.config_entries.async_get_entry(entry_id)
                if config_entry and config_entry.domain == DOMAIN:
                    coord: DS8100Coordinator = config_entry.runtime_data
                    if coord.connected:
                        await coord.send_beep(pattern)
                        return
                    else:
                        _LOGGER.warning("Scanner not connected: %s", device_id)
                        return

            _LOGGER.error("No DS8100 coordinator found for device: %s", device_id)

        hass.services.async_register(
            DOMAIN, SERVICE_BEEP, handle_beep, schema=SERVICE_BEEP_SCHEMA
        )

    return True


async def async_unload_entry(hass: HomeAssistant, entry: DS8100ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)

    # Only remove service if no more entries
    if unload_ok:
        entries = hass.config_entries.async_entries(DOMAIN)
        if len(entries) <= 1:  # This entry is being unloaded
            hass.services.async_remove(DOMAIN, SERVICE_BEEP)

    return unload_ok
