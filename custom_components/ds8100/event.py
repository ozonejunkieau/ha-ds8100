"""Event platform for DS8100 scanner."""
from __future__ import annotations

from homeassistant.components.event import EventEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import PREFIX_BARCODE, PREFIX_NFC
from .coordinator import DS8100ConfigEntry, DS8100Coordinator
from .entity import DS8100Entity

PARALLEL_UPDATES = 0

EVENT_TYPE_BARCODE = "barcode"
EVENT_TYPE_NFC = "nfc"
EVENT_TYPE_UNKNOWN = "unknown"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DS8100ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the DS8100 scan event."""
    async_add_entities([DS8100ScanEvent(entry.runtime_data, entry)])


class DS8100ScanEvent(DS8100Entity, EventEntity):
    """Fires for every scan, including repeats of the same code."""

    _attr_event_types = [EVENT_TYPE_BARCODE, EVENT_TYPE_NFC, EVENT_TYPE_UNKNOWN]
    _available_while_disconnected = True

    def __init__(
        self, coordinator: DS8100Coordinator, entry: DS8100ConfigEntry
    ) -> None:
        """Initialize the event."""
        super().__init__(coordinator, entry, "scan")

    async def async_added_to_hass(self) -> None:
        """Subscribe to scans."""
        await super().async_added_to_hass()
        self.async_on_remove(self._coordinator.register_scan_callback(self._on_scan))

    @callback
    def _on_scan(self, data: str) -> None:
        """Handle scan data. The type is only known if the scanner adds a prefix."""
        event_type = EVENT_TYPE_UNKNOWN
        for prefix, prefix_type in (
            (PREFIX_BARCODE, EVENT_TYPE_BARCODE),
            (PREFIX_NFC, EVENT_TYPE_NFC),
        ):
            if data.startswith(prefix):
                data = data.removeprefix(prefix)
                event_type = prefix_type
                break
        self._trigger_event(event_type, {"data": data})
        self.async_write_ha_state()
