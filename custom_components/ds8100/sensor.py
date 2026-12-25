"""Sensor platform for DS8100 scanner."""
from __future__ import annotations

import logging
from datetime import datetime

from homeassistant.components import tag
from homeassistant.components.sensor import (
    RestoreSensor,
    SensorDeviceClass,
    SensorStateClass,
)
from homeassistant.const import (
    MAX_LENGTH_STATE_STATE,
    PERCENTAGE,
    UnitOfElectricPotential,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import (
    CONF_DECODE_PREFIX,
    CONF_FIRE_HA_TAG_EVENTS,
    EVENT_BARCODE_SCANNED,
    PREFIX_BARCODE,
    PREFIX_NFC,
    SCAN_TYPE_BARCODE,
    SCAN_TYPE_NFC,
    SCAN_TYPE_UNKNOWN,
)
from .coordinator import BatteryInfo, DS8100ConfigEntry, DS8100Coordinator
from .entity import DS8100Entity

_LOGGER = logging.getLogger(__name__)

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DS8100ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the DS8100 sensors."""
    coordinator = entry.runtime_data
    async_add_entities([
        DS8100ScannerSensor(coordinator, entry),
        DS8100BatteryPercentageSensor(coordinator, entry),
        DS8100BatteryVoltageSensor(coordinator, entry),
    ])


class DS8100ScannerSensor(DS8100Entity, RestoreSensor):
    """Sensor entity for DS8100 scanner last scan."""

    _available_while_disconnected = True

    def __init__(
        self, coordinator: DS8100Coordinator, entry: DS8100ConfigEntry
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, entry, "last_scan")

    async def async_added_to_hass(self) -> None:
        """Restore the last scan and subscribe to new ones."""
        await super().async_added_to_hass()
        if last := await self.async_get_last_sensor_data():
            self._attr_native_value = last.native_value
        if (state := await self.async_get_last_state()) and (
            truncated := state.attributes.get("truncated")
        ) is not None:
            self._attr_extra_state_attributes = {"truncated": truncated}
        self.async_on_remove(self._coordinator.register_scan_callback(self._on_scan))

    def _decode_scan_data(self, data: str) -> tuple[str, str | None]:
        """Decode scan data, stripping prefix and determining type."""
        decode_enabled = self._entry.options.get(CONF_DECODE_PREFIX, False)

        if not decode_enabled:
            return data, None

        if data.startswith(PREFIX_NFC):
            return data[len(PREFIX_NFC):], SCAN_TYPE_NFC
        elif data.startswith(PREFIX_BARCODE):
            return data[len(PREFIX_BARCODE):], SCAN_TYPE_BARCODE
        else:
            return data, SCAN_TYPE_UNKNOWN

    def _is_nfc_scan(self, raw_data: str) -> bool:
        """Check if this is an NFC scan based on raw data prefix."""
        return raw_data.startswith(PREFIX_NFC)

    def _get_nfc_uid(self, raw_data: str) -> str:
        """Extract NFC UID from raw data."""
        if raw_data.startswith(PREFIX_NFC):
            return raw_data[len(PREFIX_NFC):]
        return raw_data

    @callback
    def _on_scan(self, data: str) -> None:
        """Handle scan data."""
        decoded_data, scan_type = self._decode_scan_data(data)

        # Home Assistant replaces states over 255 characters with "unknown", so
        # shorten the state. The event below always carries the full data.
        self._attr_native_value = decoded_data[:MAX_LENGTH_STATE_STATE]
        self._attr_extra_state_attributes = {
            "truncated": len(decoded_data) > MAX_LENGTH_STATE_STATE
        }
        self.async_write_ha_state()

        # Build event data
        event_data = {
            "device_id": self._coordinator.address,
            "data": decoded_data,
            "timestamp": datetime.now().isoformat(),
        }

        if scan_type is not None:
            event_data["scan_type"] = scan_type

        self.hass.bus.async_fire(EVENT_BARCODE_SCANNED, event_data)

        # Fire HA tag event if enabled and this is an NFC scan
        fire_tag_events = self._entry.options.get(CONF_FIRE_HA_TAG_EVENTS, False)
        if fire_tag_events and self._is_nfc_scan(data):
            tag_id = self._get_nfc_uid(data)
            self.hass.async_create_task(self._async_fire_tag_event(tag_id))

    async def _async_fire_tag_event(self, tag_id: str) -> None:
        """Fire a Home Assistant tag scanned event."""
        try:
            await tag.async_scan_tag(
                self.hass,
                tag_id,
                self.device_entry.id if self.device_entry else None,
            )
            _LOGGER.debug("Fired HA tag event for tag: %s", tag_id)
        except Exception as err:
            _LOGGER.warning("Failed to fire HA tag event for %s: %s", tag_id, err)


class DS8100BatterySensor(DS8100Entity, RestoreSensor):
    """Base class for battery sensors."""

    _available_while_disconnected = True

    _attr_state_class = SensorStateClass.MEASUREMENT

    async def async_added_to_hass(self) -> None:
        """Restore the last value and subscribe to battery updates."""
        await super().async_added_to_hass()
        if info := self._coordinator.battery_info:
            self._attr_native_value = self._value(info)
        elif last := await self.async_get_last_sensor_data():
            self._attr_native_value = last.native_value
        self.async_on_remove(
            self._coordinator.register_battery_callback(self._on_battery_update)
        )

    @callback
    def _on_battery_update(self, battery_info: BatteryInfo) -> None:
        """Handle battery update."""
        self._attr_native_value = self._value(battery_info)
        self.async_write_ha_state()

    @staticmethod
    def _value(info: BatteryInfo) -> float:
        """Return this sensor's value from the battery info."""
        raise NotImplementedError


class DS8100BatteryPercentageSensor(DS8100BatterySensor):
    """Sensor entity for DS8100 scanner battery percentage."""

    _attr_device_class = SensorDeviceClass.BATTERY
    _attr_native_unit_of_measurement = PERCENTAGE

    def __init__(
        self, coordinator: DS8100Coordinator, entry: DS8100ConfigEntry
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, entry, "battery")

    @staticmethod
    def _value(info: BatteryInfo) -> float:
        """Return the battery percentage."""
        return info.percentage


class DS8100BatteryVoltageSensor(DS8100BatterySensor):
    """Sensor entity for DS8100 scanner battery voltage."""

    _attr_device_class = SensorDeviceClass.VOLTAGE
    _attr_native_unit_of_measurement = UnitOfElectricPotential.VOLT

    def __init__(
        self, coordinator: DS8100Coordinator, entry: DS8100ConfigEntry
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, entry, "battery_voltage")

    @staticmethod
    def _value(info: BatteryInfo) -> float:
        """Return the battery voltage."""
        return info.voltage
