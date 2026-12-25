"""Select platform for DS8100 scanner."""
from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import ID_PREFIX_OPTIONS, SCAN_MODE_OPTIONS, SLEEP_TIME_OPTIONS
from .coordinator import DS8100ConfigEntry, DS8100Coordinator
from .entity import DS8100Entity

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DS8100ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the DS8100 select entities."""
    coordinator = entry.runtime_data
    async_add_entities(
        [
            DS8100SleepTimeSelect(coordinator, entry),
            DS8100ScanModeSelect(coordinator, entry),
            DS8100IdPrefixSelect(coordinator, entry),
        ]
    )


class DS8100Select(DS8100Entity, SelectEntity):
    """Base class for DS8100 settings."""

    _attr_entity_category = EntityCategory.CONFIG

    @callback
    def _on_update(self, option: str) -> None:
        """Handle a changed setting."""
        self._attr_current_option = option
        self.async_write_ha_state()


class DS8100SleepTimeSelect(DS8100Select):
    """Select entity for the auto-sleep timeout."""

    _attr_options = list(SLEEP_TIME_OPTIONS)

    def __init__(
        self, coordinator: DS8100Coordinator, entry: DS8100ConfigEntry
    ) -> None:
        """Initialize the select entity."""
        super().__init__(coordinator, entry, "sleep_time")
        self._attr_current_option = coordinator.sleep_time

    async def async_added_to_hass(self) -> None:
        """Subscribe to sleep time updates."""
        await super().async_added_to_hass()
        self.async_on_remove(
            self._coordinator.register_sleep_time_callback(self._on_update)
        )

    async def async_select_option(self, option: str) -> None:
        """Change the sleep time setting."""
        await self._coordinator.set_sleep_time(option)


class DS8100ScanModeSelect(DS8100Select):
    """Select entity for reading barcodes only, RFID only, or both.

    The scanner can't report this setting, so it is unknown until set here.
    """

    _attr_options = list(SCAN_MODE_OPTIONS)

    def __init__(
        self, coordinator: DS8100Coordinator, entry: DS8100ConfigEntry
    ) -> None:
        """Initialize the select entity."""
        super().__init__(coordinator, entry, "scan_mode")
        self._attr_current_option = coordinator.scan_mode

    async def async_added_to_hass(self) -> None:
        """Subscribe to scan mode updates."""
        await super().async_added_to_hass()
        self.async_on_remove(
            self._coordinator.register_scan_mode_callback(self._on_update)
        )

    async def async_select_option(self, option: str) -> None:
        """Change the scan mode setting."""
        await self._coordinator.set_scan_mode(option)


class DS8100IdPrefixSelect(DS8100Select):
    """Select entity for the UID:/COD: prefixes on scanned data.

    The scanner can't report this setting, so it is unknown until set here.
    """

    _attr_options = list(ID_PREFIX_OPTIONS)

    def __init__(
        self, coordinator: DS8100Coordinator, entry: DS8100ConfigEntry
    ) -> None:
        """Initialize the select entity."""
        super().__init__(coordinator, entry, "id_prefix")
        self._attr_current_option = coordinator.id_prefix

    async def async_added_to_hass(self) -> None:
        """Subscribe to ID prefix updates."""
        await super().async_added_to_hass()
        self.async_on_remove(
            self._coordinator.register_id_prefix_callback(self._on_update)
        )

    async def async_select_option(self, option: str) -> None:
        """Change the ID prefix setting."""
        await self._coordinator.set_id_prefix(option)
