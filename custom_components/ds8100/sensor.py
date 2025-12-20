"""Sensor platform for DS8100 scanner."""
from __future__ import annotations

import logging
from datetime import datetime
from typing import Callable

from homeassistant.components import tag
from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, UnitOfElectricPotential
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    CONF_DECODE_PREFIX,
    CONF_FIRE_HA_TAG_EVENTS,
    DOMAIN,
    EVENT_BARCODE_SCANNED,
    PREFIX_BARCODE,
    PREFIX_NFC,
    SCAN_TYPE_BARCODE,
    SCAN_TYPE_NFC,
    SCAN_TYPE_UNKNOWN,
)
from .coordinator import BatteryInfo, DS8100Coordinator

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
    """Set up the DS8100 sensors."""
    coordinator = entry.runtime_data
    async_add_entities([
        DS8100ScannerSensor(coordinator, entry),
        DS8100BatteryPercentageSensor(coordinator, entry),
        DS8100BatteryVoltageSensor(coordinator, entry),
    ])


class DS8100ScannerSensor(SensorEntity):
    """Sensor entity for DS8100 scanner last scan."""

    _attr_has_entity_name = True
    _attr_name = "Last Scan"
    _attr_icon = "mdi:barcode-scan"

    def __init__(
        self,
        coordinator: DS8100Coordinator,
        entry: ConfigEntry,
    ) -> None:
        """Initialize the sensor."""
        self._coordinator = coordinator
        self._entry = entry
        self._attr_unique_id = f"{entry.data['address']}_last_scan"
        self._attr_device_info = _get_device_info(entry)
        self._unregister_callback: Callable[[], None] | None = None

    async def async_added_to_hass(self) -> None:
        """Run when entity is added to hass."""
        self._unregister_callback = self._coordinator.register_scan_callback(
            self._on_scan
        )

    async def async_will_remove_from_hass(self) -> None:
        """Run when entity is removed from hass."""
        if self._unregister_callback:
            self._unregister_callback()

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

        self._attr_native_value = decoded_data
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
                self._coordinator.address,
            )
            _LOGGER.debug("Fired HA tag event for tag: %s", tag_id)
        except Exception as err:
            _LOGGER.warning("Failed to fire HA tag event for %s: %s", tag_id, err)

    @property
    def available(self) -> bool:
        """Return if entity is available."""
        return self._coordinator.connected


class DS8100BatteryPercentageSensor(SensorEntity):
    """Sensor entity for DS8100 scanner battery percentage."""

    _attr_has_entity_name = True
    _attr_name = "Battery"
    _attr_device_class = SensorDeviceClass.BATTERY
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = PERCENTAGE

    def __init__(
        self,
        coordinator: DS8100Coordinator,
        entry: ConfigEntry,
    ) -> None:
        """Initialize the sensor."""
        self._coordinator = coordinator
        self._attr_unique_id = f"{entry.data['address']}_battery"
        self._attr_device_info = _get_device_info(entry)
        self._unregister_callback: Callable[[], None] | None = None

        # Set initial value if available
        if coordinator.battery_info:
            self._attr_native_value = coordinator.battery_info.percentage

    async def async_added_to_hass(self) -> None:
        """Run when entity is added to hass."""
        self._unregister_callback = self._coordinator.register_battery_callback(
            self._on_battery_update
        )

    async def async_will_remove_from_hass(self) -> None:
        """Run when entity is removed from hass."""
        if self._unregister_callback:
            self._unregister_callback()

    @callback
    def _on_battery_update(self, battery_info: BatteryInfo) -> None:
        """Handle battery update."""
        self._attr_native_value = battery_info.percentage
        self.async_write_ha_state()

    @property
    def available(self) -> bool:
        """Return if entity is available."""
        return self._coordinator.connected


class DS8100BatteryVoltageSensor(SensorEntity):
    """Sensor entity for DS8100 scanner battery voltage."""

    _attr_has_entity_name = True
    _attr_name = "Battery Voltage"
    _attr_device_class = SensorDeviceClass.VOLTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfElectricPotential.VOLT

    def __init__(
        self,
        coordinator: DS8100Coordinator,
        entry: ConfigEntry,
    ) -> None:
        """Initialize the sensor."""
        self._coordinator = coordinator
        self._attr_unique_id = f"{entry.data['address']}_battery_voltage"
        self._attr_device_info = _get_device_info(entry)
        self._unregister_callback: Callable[[], None] | None = None

        # Set initial value if available
        if coordinator.battery_info:
            self._attr_native_value = coordinator.battery_info.voltage

    async def async_added_to_hass(self) -> None:
        """Run when entity is added to hass."""
        self._unregister_callback = self._coordinator.register_battery_callback(
            self._on_battery_update
        )

    async def async_will_remove_from_hass(self) -> None:
        """Run when entity is removed from hass."""
        if self._unregister_callback:
            self._unregister_callback()

    @callback
    def _on_battery_update(self, battery_info: BatteryInfo) -> None:
        """Handle battery update."""
        self._attr_native_value = battery_info.voltage
        self.async_write_ha_state()

    @property
    def available(self) -> bool:
        """Return if entity is available."""
        return self._coordinator.connected
