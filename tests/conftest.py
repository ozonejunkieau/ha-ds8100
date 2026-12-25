"""Fixtures for the DS8100 tests. No Bluetooth hardware is used."""
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_capture_events,
)

# Import before the test plugin loads its own "custom_components" package.
import custom_components.ds8100.coordinator  # noqa: F401

ADDRESS = "AA:BB:CC:DD:EE:FF"
COORDINATOR = "custom_components.ds8100.coordinator"


@pytest.fixture(autouse=True)
def _custom_integrations(enable_custom_integrations):
    yield


def make_client():
    """Return a fake BLE client with the scanner's service."""
    notify = MagicMock(uuid="fff1", properties=["notify"])
    write = MagicMock(uuid="fff2", properties=["write", "write-without-response"])
    service = MagicMock(
        uuid="0000fff0-0000-1000-8000-00805f9b34fb", characteristics=[notify, write]
    )
    client = MagicMock(is_connected=True, services=[service])
    for name in ("start_notify", "stop_notify", "write_gatt_char"):
        setattr(client, name, AsyncMock())
    return client


@pytest.fixture
async def scanner(hass):
    """Set up the integration with a connected fake scanner."""
    for domain in ("bluetooth_adapters", "bluetooth", "tag"):
        hass.config.components.add(domain)
    entry = MockConfigEntry(
        domain="ds8100", title="Scanner", data={"address": ADDRESS}, unique_id=ADDRESS
    )
    entry.add_to_hass(hass)
    client = make_client()

    async def disconnect():
        client.is_connected = False
        entry.runtime_data._on_disconnect(client)

    client.disconnect = disconnect

    with (
        patch(
            f"{COORDINATOR}.bluetooth.async_register_callback",
            return_value=lambda: None,
        ),
        patch(f"{COORDINATOR}.bluetooth.async_ble_device_from_address"),
        patch(f"{COORDINATOR}.establish_connection", AsyncMock(return_value=client)),
        patch(f"{COORDINATOR}.REASSEMBLY_IDLE_TIMEOUT", 0.1),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        coordinator = entry.runtime_data
        assert await coordinator.connect()
        yield SimpleNamespace(
            entry=entry,
            coordinator=coordinator,
            client=client,
            disconnect=disconnect,
            events=async_capture_events(hass, "ds8100_barcode_scanned"),
        )
        await hass.config_entries.async_unload(entry.entry_id)
