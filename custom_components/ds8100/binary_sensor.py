"""Binary sensor platform for DS8100 scanner."""
from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import DS8100ConfigEntry, DS8100Coordinator
from .entity import DS8100Entity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DS8100ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the DS8100 connection sensor."""
    async_add_entities([DS8100ConnectedSensor(entry.runtime_data, entry)])


class DS8100ConnectedSensor(DS8100Entity, BinarySensorEntity):
    """Shows whether the scanner is awake and connected."""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _available_while_disconnected = True

    def __init__(
        self, coordinator: DS8100Coordinator, entry: DS8100ConfigEntry
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, entry, "connected")

    @property
    def is_on(self) -> bool:
        """Return if the scanner is connected."""
        return self._coordinator.connected
