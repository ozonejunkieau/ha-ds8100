"""Tests for the DS8100 integration."""
import asyncio
from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant_custom_component.common import (
    mock_restore_cache_with_extra_data,
)

from homeassistant.core import State
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import device_registry as dr, issue_registry as ir

NAME = "ds8100_scanner_dd_ee_ff"
ENABLED = "Enabled (UID:/COD:)"


async def receive(scanner, data: bytes, size: int = 20, gap: float = 0.01) -> None:
    """Deliver data as BLE notifications, then wait for it to be processed."""
    for i in range(0, len(data), size):
        scanner.coordinator._on_notification(0, bytearray(data[i : i + size]))
        await asyncio.sleep(gap)
    await asyncio.sleep(0.15)


def device_id(hass, scanner) -> str:
    registry = dr.async_get(hass)
    return dr.async_entries_for_config_entry(registry, scanner.entry.entry_id)[0].id


def state(hass, platform: str, key: str) -> State:
    return hass.states.get(f"{platform}.{NAME}_{key}")


async def test_long_scan_is_joined(hass, scanner):
    text = "BEGIN:VCARD\r\nN:é日本\r\n" + "x€" * 300 + "\r\nEND"
    data = text.encode() + b"\r"
    notify = scanner.coordinator._on_notification
    notify(0, bytearray(data[:20]))
    notify(0, bytearray(b"\x0b\x0b"))  # keep-alive
    notify(0, bytearray(b"BAT_VOL=4.14V 100%\r"))  # poll reply
    await receive(scanner, data[20:])

    assert [e.data["data"] for e in scanner.events] == [text]
    assert state(hass, "sensor", "battery").state == "100"
    last = state(hass, "sensor", "last_scan")
    assert last.state == text[:255]
    assert last.attributes["truncated"] is True
    assert state(hass, "event", "scan").attributes["data"] == text


async def test_repeat_scan_fires_event_again(hass, scanner):
    await receive(scanner, b"111\r")
    first = state(hass, "event", "scan").state
    await receive(scanner, b"111\r")
    assert state(hass, "event", "scan").state != first
    assert len(scanner.events) == 2


@pytest.mark.parametrize(
    ("raw", "event_type", "data"),
    [
        (b"COD:123", "barcode", "123"),
        (b"UID:E0001234", "nfc", "E0001234"),
        (b"123", "unknown", "123"),
    ],
)
async def test_event_type(hass, scanner, raw, event_type, data):
    await receive(scanner, raw)
    attributes = state(hass, "event", "scan").attributes
    assert (attributes["event_type"], attributes["data"]) == (event_type, data)


async def test_sleeping_scanner_keeps_values(hass, scanner):
    await receive(scanner, b"BAT_VOL=4.00V 67%\r")
    await receive(scanner, b"111\r")
    assert state(hass, "binary_sensor", "connected").state == "on"
    scanner.coordinator._should_reconnect = False
    scanner.coordinator._on_notification(0, bytearray(b"partial"))
    await scanner.disconnect()
    await asyncio.sleep(0.15)

    assert state(hass, "binary_sensor", "connected").state == "off"
    assert state(hass, "sensor", "battery").state == "67"
    assert state(hass, "sensor", "last_scan").state == "111"
    assert state(hass, "select", "scan_mode").state == "unavailable"
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            "ds8100", "beep", {"device_id": device_id(hass, scanner)}, blocking=True
        )


async def test_stale_connection_is_closed(hass, scanner):
    with (
        patch("custom_components.ds8100.coordinator.HEARTBEAT_CHECK_INTERVAL", 0.05),
        patch("custom_components.ds8100.coordinator.HEARTBEAT_TIMEOUT", 0.01),
    ):
        scanner.coordinator._stop_heartbeat_monitor()
        await asyncio.sleep(0)
        scanner.coordinator._start_heartbeat_monitor()
        await asyncio.sleep(0.2)
    assert scanner.coordinator._client is None
    assert not scanner.coordinator._reconnect_task.done()


async def test_actions(hass, scanner):
    device = device_id(hass, scanner)
    write = scanner.client.write_gatt_char
    write.reset_mock()
    await hass.services.async_call(
        "ds8100", "beep", {"device_id": device, "pattern": "high_low"}, blocking=True
    )
    write.assert_awaited_once()
    assert write.call_args.args[1][3:-3] == b"$BUZZ#BF"
    assert write.call_args.kwargs == {"response": True}

    await hass.services.async_call(
        "ds8100",
        "send_command",
        {"device_id": device, "command": "$SW#VER", "framed": False},
        blocking=True,
    )
    assert write.call_args.args[1] == b"$SW#VER"
    await receive(scanner, b"VER:1")
    assert not scanner.events

    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            "ds8100", "beep", {"device_id": "nope"}, blocking=True
        )


async def test_vibration(hass, scanner):
    entity = {"entity_id": f"switch.{NAME}_vibration"}
    assert state(hass, "switch", "vibration").state == "unknown"
    for action, command in (("turn_on", b"$MOTO#1"), ("turn_off", b"$MOTO#0")):
        await hass.services.async_call("switch", action, entity, blocking=True)
        assert scanner.client.write_gatt_char.call_args.args[1][3:-3] == command
        assert state(hass, "switch", "vibration").state == action.removeprefix("turn_")


async def test_scan_resembling_reply_is_kept(hass, scanner):
    await receive(scanner, b"OK-1234")
    assert scanner.events[0].data["data"] == "OK-1234"


async def test_tag_events_and_repair_issue(hass, scanner):
    issue = ("ds8100", f"tag_events_need_prefix_{scanner.entry.entry_id}")
    issues = ir.async_get(hass)
    await receive(scanner, b"E0001234")
    assert not issues.async_get_issue(*issue)

    result = await hass.config_entries.options.async_init(scanner.entry.entry_id)
    await hass.config_entries.options.async_configure(
        result["flow_id"], {"decode_prefix": False, "fire_ha_tag_events": True}
    )
    await hass.async_block_till_done()
    assert issues.async_get_issue(*issue)

    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": f"select.{NAME}_id_prefix", "option": ENABLED},
        blocking=True,
    )
    assert not issues.async_get_issue(*issue)

    with patch(
        "custom_components.ds8100.sensor.tag.async_scan_tag", AsyncMock()
    ) as scan_tag:
        await receive(scanner, b"UID:E0001234")
        await asyncio.sleep(0)
    assert scan_tag.call_args.args[1:] == ("E0001234", device_id(hass, scanner))

    scanner.coordinator._command_reply_deadline = 0
    await receive(scanner, b"E0001234")
    assert issues.async_get_issue(*issue)


@pytest.fixture
def saved_states(hass):
    """Save states as if Home Assistant stopped while the scanner was asleep."""

    def sensor(key, value, attributes=None):
        return (
            State(f"sensor.{NAME}_{key}", str(value), attributes),
            {"native_value": value, "native_unit_of_measurement": None},
        )

    def select(key, option):
        return State(f"select.{NAME}_{key}", "unavailable"), {"option": option}

    mock_restore_cache_with_extra_data(
        hass,
        [
            sensor("battery", 55),
            sensor("last_scan", "old", {"truncated": False}),
            select("scan_mode", "Both"),
            select("id_prefix", ENABLED),
            (State(f"switch.{NAME}_vibration", "unavailable"), {"is_on": False}),
        ],
    )


async def test_values_are_restored(hass, saved_states, scanner):
    assert state(hass, "sensor", "battery").state == "55"
    assert state(hass, "sensor", "last_scan").state == "old"
    assert state(hass, "select", "scan_mode").state == "Both"
    assert state(hass, "select", "id_prefix").state == ENABLED
    assert state(hass, "switch", "vibration").state == "off"
