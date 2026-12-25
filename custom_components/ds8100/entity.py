"""Base entity for the DS8100 scanner."""
from __future__ import annotations

from homeassistant.const import CONF_ADDRESS
from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import DOMAIN
from .coordinator import DS8100ConfigEntry, DS8100Coordinator


class DS8100Entity(Entity):
    """Common behaviour for DS8100 entities."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    # The scanner sleeps after a few minutes. Entities that report the last
    # known value stay available while it does.
    _available_while_disconnected = False

    def __init__(
        self, coordinator: DS8100Coordinator, entry: DS8100ConfigEntry, key: str
    ) -> None:
        """Initialize the entity."""
        address = entry.data[CONF_ADDRESS]
        self._coordinator = coordinator
        self._entry = entry
        self._attr_unique_id = f"{address}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, address)},
            connections={(CONNECTION_BLUETOOTH, address)},
            name=f"DS8100 Scanner ({address[-8:]})",
            manufacturer="Netum",
            model="DS8100",
        )

    async def async_added_to_hass(self) -> None:
        """Update availability as soon as the connection changes."""
        self.async_on_remove(
            self._coordinator.register_connection_callback(self.async_write_ha_state)
        )

    @property
    def available(self) -> bool:
        """Return if the entity can be used."""
        return self._available_while_disconnected or self._coordinator.connected
