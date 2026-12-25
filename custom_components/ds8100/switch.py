"""Switch platform for DS8100 scanner."""
from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import RestoredExtraData, RestoreEntity

from .const import CMD_VIBRATION_OFF, CMD_VIBRATION_ON
from .coordinator import DS8100ConfigEntry, DS8100Coordinator
from .entity import DS8100Entity

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DS8100ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the DS8100 switches."""
    async_add_entities([DS8100VibrationSwitch(entry.runtime_data, entry)])


class DS8100VibrationSwitch(DS8100Entity, SwitchEntity, RestoreEntity):
    """Switch for the vibration motor.

    There is no known command to read this setting, so the last value set is
    remembered. It is saved separately from the state, because the state is
    "unavailable" if Home Assistant stops while the scanner is asleep.
    """

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(
        self, coordinator: DS8100Coordinator, entry: DS8100ConfigEntry
    ) -> None:
        """Initialize the switch."""
        super().__init__(coordinator, entry, "vibration")

    @property
    def extra_restore_state_data(self) -> RestoredExtraData:
        """Return the setting to save."""
        return RestoredExtraData({"is_on": self._attr_is_on})

    async def async_added_to_hass(self) -> None:
        """Restore the last setting."""
        await super().async_added_to_hass()
        if extra := await self.async_get_last_extra_data():
            self._attr_is_on = extra.as_dict().get("is_on")

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn vibration on."""
        await self._async_set(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn vibration off."""
        await self._async_set(False)

    async def _async_set(self, is_on: bool) -> None:
        """Send the setting to the scanner."""
        await self._coordinator.send_command(
            CMD_VIBRATION_ON if is_on else CMD_VIBRATION_OFF, expect_reply=True
        )
        self._attr_is_on = is_on
        self.async_write_ha_state()
