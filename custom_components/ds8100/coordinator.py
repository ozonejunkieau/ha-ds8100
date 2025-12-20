"""BLE Coordinator for DS8100 scanner."""
from __future__ import annotations

import asyncio
import logging
import re
import time
from dataclasses import dataclass
from typing import Callable

from bleak import BleakClient
from bleak.exc import BleakError
from bleak_retry_connector import establish_connection

from homeassistant.components import bluetooth
from homeassistant.components.bluetooth import BluetoothServiceInfoBleak
from homeassistant.core import HomeAssistant, callback

from .const import (
    BEEP_PATTERNS,
    CMD_BEEP_PREFIX,
    CMD_GET_BATTERY,
    CMD_GET_SLEEP_TIME,
    ETX,
    HEARTBEAT_BYTE,
    SERVICE_UUID_ALT,
    SERVICE_UUID_PRIMARY,
    SLEEP_TIME_OPTIONS,
    SLEEP_TIME_RESPONSE_MAP,
    SOC,
    STX,
)

_LOGGER = logging.getLogger(__name__)

RECONNECT_DELAY = 5.0  # seconds to wait before reconnecting
BATTERY_POLL_INTERVAL = 60.0  # seconds between battery polls (keep-alive)
HEARTBEAT_TIMEOUT = 90.0  # seconds without data before assuming disconnect
HEARTBEAT_CHECK_INTERVAL = 30.0  # how often to check for heartbeat timeout

# Pattern to match battery response: "BAT_VOL=4.00V 67%"
BATTERY_PATTERN = re.compile(r"BAT_VOL=(\d+\.?\d*)V\s+(\d+)%")

# Pattern to match sleep time response: "Sleeptime=3min" or "Sleeptime=Never"
SLEEP_TIME_PATTERN = re.compile(r"Sleeptime=(\w+)")


@dataclass
class BatteryInfo:
    """Battery information from the scanner."""

    voltage: float
    percentage: int


def calculate_checksum(payload: bytes) -> bytes:
    """Calculate checksum for command payload."""
    length_byte = len(payload) + 4
    data = bytes([length_byte, SOC]) + payload

    total = 0
    for i, byte_val in enumerate(data):
        total += byte_val * (len(data) - i)

    crc = 0x10000 - total
    return bytes([(crc >> 8) & 0xFF, crc & 0xFF])


def package_command(cmd_string: str) -> bytes:
    """Package a command string into a transmission packet."""
    payload = cmd_string.encode("utf-8")
    length = len(payload) + 4
    checksum = calculate_checksum(payload)
    return bytes([STX, length, SOC]) + payload + checksum + bytes([ETX])


class DS8100Coordinator:
    """Coordinator for DS8100 BLE scanner."""

    def __init__(
        self,
        hass: HomeAssistant,
        address: str,
    ) -> None:
        """Initialize the coordinator."""
        self.hass = hass
        self.address = address
        self._client: BleakClient | None = None
        self._notify_char: str | None = None
        self._write_char: str | None = None
        self._connected = False
        self._scan_callbacks: list[Callable[[str], None]] = []
        self._disconnect_callbacks: list[Callable[[], None]] = []
        self._battery_callbacks: list[Callable[[BatteryInfo], None]] = []
        self._sleep_time_callbacks: list[Callable[[str], None]] = []
        self._reconnect_task: asyncio.Task | None = None
        self._heartbeat_check_task: asyncio.Task | None = None
        self._polling_task: asyncio.Task | None = None
        self._should_reconnect = True
        self._cancel_bluetooth_callback: Callable[[], None] | None = None
        self._battery_info: BatteryInfo | None = None
        self._sleep_time: str | None = None
        self._awaiting_battery_response = False
        self._awaiting_sleep_time_response = False
        self._last_heartbeat: float = 0.0

    @property
    def connected(self) -> bool:
        """Return connection status."""
        return self._connected and self._client is not None and self._client.is_connected

    @property
    def battery_info(self) -> BatteryInfo | None:
        """Return the last known battery info."""
        return self._battery_info

    @property
    def sleep_time(self) -> str | None:
        """Return the current sleep time setting."""
        return self._sleep_time

    def register_scan_callback(self, callback_fn: Callable[[str], None]) -> Callable[[], None]:
        """Register a callback for scan data."""
        self._scan_callbacks.append(callback_fn)
        return lambda: self._scan_callbacks.remove(callback_fn)

    def register_disconnect_callback(self, callback_fn: Callable[[], None]) -> Callable[[], None]:
        """Register a callback for disconnect events."""
        self._disconnect_callbacks.append(callback_fn)
        return lambda: self._disconnect_callbacks.remove(callback_fn)

    def register_battery_callback(self, callback_fn: Callable[[BatteryInfo], None]) -> Callable[[], None]:
        """Register a callback for battery updates."""
        self._battery_callbacks.append(callback_fn)
        return lambda: self._battery_callbacks.remove(callback_fn)

    def register_sleep_time_callback(self, callback_fn: Callable[[str], None]) -> Callable[[], None]:
        """Register a callback for sleep time updates."""
        self._sleep_time_callbacks.append(callback_fn)
        return lambda: self._sleep_time_callbacks.remove(callback_fn)

    def start_bluetooth_monitoring(self) -> None:
        """Start monitoring for Bluetooth advertisements from the device."""
        _LOGGER.debug("Starting Bluetooth monitoring for %s", self.address)

        @callback
        def _on_bluetooth_event(
            service_info: BluetoothServiceInfoBleak,
            change: bluetooth.BluetoothChange,
        ) -> None:
            """Handle Bluetooth advertisement."""
            _LOGGER.debug(
                "Bluetooth event: address=%s, connected=%s, should_reconnect=%s",
                service_info.address,
                self._connected,
                self._should_reconnect,
            )
            if not self._connected and self._should_reconnect:
                _LOGGER.info(
                    "Device %s seen advertising, scheduling connection", self.address
                )
                self._schedule_connect()

        self._cancel_bluetooth_callback = bluetooth.async_register_callback(
            self.hass,
            _on_bluetooth_event,
            bluetooth.BluetoothCallbackMatcher(address=self.address),
            bluetooth.BluetoothScanningMode.ACTIVE,
        )

    def _start_heartbeat_monitor(self) -> None:
        """Start the heartbeat monitoring task."""
        self._last_heartbeat = time.monotonic()
        if self._heartbeat_check_task and not self._heartbeat_check_task.done():
            return
        self._heartbeat_check_task = self.hass.async_create_task(
            self._heartbeat_monitor_loop()
        )

    def _stop_heartbeat_monitor(self) -> None:
        """Stop the heartbeat monitoring task."""
        if self._heartbeat_check_task and not self._heartbeat_check_task.done():
            self._heartbeat_check_task.cancel()

    def _start_polling(self) -> None:
        """Start the battery polling task."""
        if self._polling_task and not self._polling_task.done():
            return
        self._polling_task = self.hass.async_create_task(
            self._polling_loop()
        )

    def _stop_polling(self) -> None:
        """Stop the battery polling task."""
        if self._polling_task and not self._polling_task.done():
            self._polling_task.cancel()

    async def _polling_loop(self) -> None:
        """Poll battery level periodically as keep-alive."""
        _LOGGER.debug("Battery polling started")
        try:
            while self._connected:
                await asyncio.sleep(BATTERY_POLL_INTERVAL)

                if not self._connected:
                    break

                _LOGGER.debug("Polling battery level")
                await self.request_battery_level()

        except asyncio.CancelledError:
            _LOGGER.debug("Battery polling cancelled")
        except Exception as err:
            _LOGGER.error("Battery polling error: %s", err)

    async def _heartbeat_monitor_loop(self) -> None:
        """Monitor for heartbeat timeout."""
        _LOGGER.debug("Heartbeat monitor started")
        try:
            while self._connected:
                await asyncio.sleep(HEARTBEAT_CHECK_INTERVAL)

                if not self._connected:
                    break

                elapsed = time.monotonic() - self._last_heartbeat
                _LOGGER.debug("Heartbeat check: %.1fs since last heartbeat", elapsed)

                if elapsed > HEARTBEAT_TIMEOUT:
                    _LOGGER.warning(
                        "No heartbeat for %.1fs, assuming connection lost", elapsed
                    )
                    await self._handle_stale_connection()
                    break

        except asyncio.CancelledError:
            _LOGGER.debug("Heartbeat monitor cancelled")
        except Exception as err:
            _LOGGER.error("Heartbeat monitor error: %s", err)

    async def _handle_stale_connection(self) -> None:
        """Handle a stale/dead connection."""
        _LOGGER.info("Cleaning up stale connection to %s", self.address)

        # Stop background tasks
        self._stop_polling()

        # Force disconnect
        if self._client:
            try:
                if self._notify_char:
                    await self._client.stop_notify(self._notify_char)
            except BleakError:
                pass
            try:
                await self._client.disconnect()
            except BleakError:
                pass

        self._connected = False
        self._client = None

        # Notify listeners
        for cb in self._disconnect_callbacks:
            cb()

        # Schedule reconnect
        if self._should_reconnect:
            self._schedule_reconnect()

    def _schedule_connect(self, delay: float = 0.0) -> None:
        """Schedule a connection attempt."""
        if self._reconnect_task and not self._reconnect_task.done():
            return  # Already scheduled

        self._reconnect_task = self.hass.async_create_task(
            self._async_connect(delay)
        )

    def _schedule_reconnect(self) -> None:
        """Schedule a reconnection attempt with delay."""
        self._schedule_connect(delay=RECONNECT_DELAY)

    async def _async_connect(self, delay: float = 0.0) -> None:
        """Attempt to connect to the device."""
        if self._connected:
            return

        if delay > 0:
            _LOGGER.info("Reconnecting to DS8100 at %s in %.1fs", self.address, delay)
            await asyncio.sleep(delay)

        _LOGGER.info("Connecting to DS8100 at %s", self.address)

        if await self.connect():
            _LOGGER.info("Successfully connected to DS8100 at %s", self.address)
        else:
            _LOGGER.warning("Failed to connect to DS8100 at %s", self.address)

    async def connect(self) -> bool:
        """Connect to the scanner."""
        try:
            ble_device = bluetooth.async_ble_device_from_address(
                self.hass, self.address, connectable=True
            )
            if not ble_device:
                _LOGGER.error("Could not find BLE device %s", self.address)
                return False

            self._client = await establish_connection(
                BleakClient,
                ble_device,
                self.address,
                disconnected_callback=self._on_disconnect,
            )

            await self._discover_characteristics()

            if not self._notify_char or not self._write_char:
                _LOGGER.error("Could not find required characteristics")
                await self._client.disconnect()
                return False

            await self._client.start_notify(self._notify_char, self._on_notification)
            self._connected = True
            _LOGGER.info("Connected to DS8100 scanner at %s", self.address)

            # Start heartbeat monitoring and battery polling
            self._start_heartbeat_monitor()
            self._start_polling()

            # Request device status after connection
            self.hass.async_create_task(self._request_device_status())

            return True

        except BleakError as err:
            _LOGGER.error("Failed to connect to %s: %s", self.address, err)
            return False

    async def _discover_characteristics(self) -> None:
        """Discover and select the correct characteristics."""
        if not self._client:
            return

        for service in self._client.services:
            service_uuid = service.uuid.lower()
            if service_uuid in (SERVICE_UUID_PRIMARY, SERVICE_UUID_ALT):
                _LOGGER.debug("Found service: %s", service_uuid)
                for char in service.characteristics:
                    if "notify" in char.properties:
                        self._notify_char = char.uuid
                        _LOGGER.debug("Found notify characteristic: %s", char.uuid)
                    if "write" in char.properties or "write-without-response" in char.properties:
                        self._write_char = char.uuid
                        _LOGGER.debug("Found write characteristic: %s", char.uuid)

    def _on_disconnect(self, client: BleakClient) -> None:
        """Handle disconnection."""
        self._connected = False
        self._stop_heartbeat_monitor()
        self._stop_polling()
        _LOGGER.warning("Disconnected from DS8100 scanner")
        for cb in self._disconnect_callbacks:
            cb()

        # Schedule reconnect if we should
        if self._should_reconnect:
            self._schedule_reconnect()

    @callback
    def _on_notification(self, sender: int, data: bytearray) -> None:
        """Handle incoming notification data."""
        # Update heartbeat timestamp on any notification
        self._last_heartbeat = time.monotonic()

        if len(data) == 2 and data[1] == HEARTBEAT_BYTE:
            _LOGGER.debug("Heartbeat received")
            return

        _LOGGER.debug("Received data: %s", data.hex())

        try:
            decoded = self._parse_response(data)
            if decoded:
                # Check if this is a battery response
                if self._is_battery_response(decoded):
                    self._handle_battery_response(decoded)
                    self._awaiting_battery_response = False
                # Check if this is a sleep time response
                elif self._is_sleep_time_response(decoded):
                    self._handle_sleep_time_response(decoded)
                    self._awaiting_sleep_time_response = False
                # Filter out other command responses/acknowledgments
                elif self._is_command_response(decoded):
                    _LOGGER.debug("Filtered command response: %s", decoded)
                else:
                    _LOGGER.info("Scanned data: %s", decoded)
                    for cb in self._scan_callbacks:
                        cb(decoded)
        except Exception as err:
            _LOGGER.error("Error parsing response: %s", err)

    def _is_battery_response(self, data: str) -> bool:
        """Check if the response is a battery level response."""
        return data.startswith("BAT_VOL=")

    def _handle_battery_response(self, data: str) -> None:
        """Parse and handle battery level response.

        Expected format: "BAT_VOL=4.00V 67%"
        """
        _LOGGER.debug("Battery response: %s", data)

        match = BATTERY_PATTERN.match(data)
        if match:
            voltage = float(match.group(1))
            percentage = int(match.group(2))

            self._battery_info = BatteryInfo(voltage=voltage, percentage=percentage)
            _LOGGER.info("Battery: %.2fV, %d%%", voltage, percentage)

            for cb in self._battery_callbacks:
                cb(self._battery_info)
        else:
            _LOGGER.warning("Could not parse battery response: %s", data)

    def _is_sleep_time_response(self, data: str) -> bool:
        """Check if the response is a sleep time response."""
        return data.startswith("Sleeptime=")

    def _is_command_response(self, data: str) -> bool:
        """Check if the response is a command acknowledgment or status response.

        Filter out responses that aren't actual scanned data.
        """
        # Command prefixes used by the device
        command_prefixes = (
            "$",      # Settings commands
            "%",      # Control commands
            "OK",     # Acknowledgment
            "ERR",    # Error response
            "SET:",   # Setting confirmation
            "VER:",   # Version info
            "SN:",    # Serial number
        )
        return data.startswith(command_prefixes)

    def _handle_sleep_time_response(self, data: str) -> None:
        """Parse and handle sleep time response.

        Expected format: "Sleeptime=3min" or "Sleeptime=Never"
        """
        _LOGGER.debug("Sleep time response: %s", data)

        match = SLEEP_TIME_PATTERN.match(data)
        if match:
            response_value = match.group(1)

            # Map response value to display name
            if response_value in SLEEP_TIME_RESPONSE_MAP:
                display_name = SLEEP_TIME_RESPONSE_MAP[response_value]
                self._sleep_time = display_name
                _LOGGER.info("Sleep time: %s", display_name)

                for cb in self._sleep_time_callbacks:
                    cb(display_name)
            else:
                _LOGGER.warning("Unknown sleep time value: %s", response_value)
        else:
            _LOGGER.warning("Could not parse sleep time response: %s", data)

    def _parse_response(self, data: bytearray) -> str | None:
        """Parse response packet and extract payload."""
        try:
            if len(data) >= 5 and data[0] == STX and data[-1] == ETX:
                payload = data[3:-3]
                return payload.decode("utf-8", errors="replace").strip()
            else:
                return data.decode("utf-8", errors="replace").strip()
        except Exception:
            return data.hex()

    async def _request_device_status(self) -> None:
        """Request device status (battery and sleep time) after connection."""
        await asyncio.sleep(0.5)  # Brief delay to let connection stabilize
        await self.request_battery_level()
        await asyncio.sleep(0.2)
        await self.request_sleep_time()

    async def request_battery_level(self) -> bool:
        """Request the current battery level."""
        self._awaiting_battery_response = True
        return await self.send_command(CMD_GET_BATTERY)

    async def request_sleep_time(self) -> bool:
        """Request the current sleep time setting."""
        self._awaiting_sleep_time_response = True
        return await self.send_command(CMD_GET_SLEEP_TIME)

    async def set_sleep_time(self, option: str) -> bool:
        """Set the sleep time.

        Args:
            option: Display name like "3 min", "Never", etc.
        """
        if option not in SLEEP_TIME_OPTIONS:
            _LOGGER.error("Invalid sleep time option: %s", option)
            return False

        command, _ = SLEEP_TIME_OPTIONS[option]
        success = await self.send_command(command)
        if success:
            # Request current setting to confirm
            await asyncio.sleep(0.2)
            await self.request_sleep_time()
        return success

    async def send_beep(self, pattern: str = "1_high_short") -> bool:
        """Send a beep command to the scanner.

        Args:
            pattern: Beep pattern name from BEEP_PATTERNS.
        """
        if pattern not in BEEP_PATTERNS:
            _LOGGER.error("Invalid beep pattern: %s", pattern)
            return False

        beep_byte = BEEP_PATTERNS[pattern]
        command = CMD_BEEP_PREFIX + chr(beep_byte)
        _LOGGER.debug("Sending beep command: %s (pattern=%s)", command, pattern)
        return await self.send_command(command)

    async def send_command(self, command: str) -> bool:
        """Send a command to the scanner."""
        if not self.connected or not self._write_char:
            _LOGGER.error("Not connected or no write characteristic")
            return False

        try:
            packet = package_command(command)
            _LOGGER.debug("Sending command %s: %s", command, packet.hex())
            await self._client.write_gatt_char(self._write_char, packet, response=False)
            return True
        except BleakError as err:
            _LOGGER.error("Failed to send command: %s", err)
            return False

    async def disconnect(self) -> None:
        """Disconnect from the scanner."""
        self._should_reconnect = False

        # Stop background tasks
        self._stop_heartbeat_monitor()
        self._stop_polling()

        # Cancel bluetooth monitoring
        if self._cancel_bluetooth_callback:
            self._cancel_bluetooth_callback()
            self._cancel_bluetooth_callback = None

        # Cancel any pending reconnect
        if self._reconnect_task and not self._reconnect_task.done():
            self._reconnect_task.cancel()
            try:
                await self._reconnect_task
            except asyncio.CancelledError:
                pass

        if self._client and self._client.is_connected:
            try:
                if self._notify_char:
                    await self._client.stop_notify(self._notify_char)
            except BleakError:
                pass
            await self._client.disconnect()
        self._connected = False
