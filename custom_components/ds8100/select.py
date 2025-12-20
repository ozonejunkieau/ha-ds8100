"""Select platform for DS8100 scanner."""
from __future__ import annotations

import logging
from typing import Callable

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, SLEEP_TIME_OPTIONS
from .coordinator import DS8100Coordinator

_LOGGER = logging.getLogger(__name__)

type DS8100ConfigEntry = ConfigEntry[DS8100Coordinator]


def _get_device_info(entry: ConfigEntry) -> dict:
    """Get device info for entities."""
    return {
        "identifiers": {(DOMAIN, entry.data["address"])},
        "name": f"DS8100 Scanner ({entry.data['address'][-8:]})",
        "manufacturer": "Netum",
        "model": "DS8100",
    }


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DS8100ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the DS8100 select entities."""
    coordinator = entry.runtime_data
    async_add_entities([
        DS8100SleepTimeSelect(coordinator, entry),
    ])


class DS8100SleepTimeSelect(SelectEntity):
    """Select entity for DS8100 scanner sleep time configuration."""

    _attr_has_entity_name = True
    _attr_name = "Sleep Time"
    _attr_icon = "mdi:sleep"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(
        self,
        coordinator: DS8100Coordinator,
        entry: ConfigEntry,
    ) -> None:
        """Initialize the select entity."""
        self._coordinator = coordinator
        self._attr_unique_id = f"{entry.data['address']}_sleep_time"
        self._attr_device_info = _get_device_info(entry)
        self._attr_options = list(SLEEP_TIME_OPTIONS.keys())
        self._unregister_callback: Callable[[], None] | None = None

        # Set initial value if available
        if coordinator.sleep_time:
            self._attr_current_option = coordinator.sleep_time

    async def async_added_to_hass(self) -> None:
        """Run when entity is added to hass."""
        self._unregister_callback = self._coordinator.register_sleep_time_callback(
            self._on_sleep_time_update
        )

    async def async_will_remove_from_hass(self) -> None:
        """Run when entity is removed from hass."""
        if self._unregister_callback:
            self._unregister_callback()

    @callback
    def _on_sleep_time_update(self, sleep_time: str) -> None:
        """Handle sleep time update."""
        self._attr_current_option = sleep_time
        self.async_write_ha_state()

    async def async_select_option(self, option: str) -> None:
        """Change the sleep time setting."""
        _LOGGER.debug("Setting sleep time to: %s", option)
        success = await self._coordinator.set_sleep_time(option)
        if not success:
            _LOGGER.error("Failed to set sleep time to %s", option)

    @property
    def available(self) -> bool:
        """Return if entity is available."""
        return self._coordinator.connected
