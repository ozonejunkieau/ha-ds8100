"""Repair issues for the DS8100 scanner integration."""
from __future__ import annotations

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir

from .const import CONF_FIRE_HA_TAG_EVENTS, DOMAIN, ID_PREFIX_DISABLED
from .coordinator import DS8100ConfigEntry


def _issue_id(entry: DS8100ConfigEntry) -> str:
    return f"tag_events_need_prefix_{entry.entry_id}"


@callback
def async_update_prefix_issue(hass: HomeAssistant, entry: DS8100ConfigEntry) -> None:
    """Report tag events being enabled while the scanner sends no ID prefix."""
    if (
        entry.options.get(CONF_FIRE_HA_TAG_EVENTS, False)
        and entry.runtime_data.id_prefix == ID_PREFIX_DISABLED
    ):
        ir.async_create_issue(
            hass,
            DOMAIN,
            _issue_id(entry),
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key="tag_events_need_prefix",
            translation_placeholders={"name": entry.title},
        )
    else:
        async_clear_prefix_issue(hass, entry)


@callback
def async_clear_prefix_issue(hass: HomeAssistant, entry: DS8100ConfigEntry) -> None:
    """Remove the issue."""
    ir.async_delete_issue(hass, DOMAIN, _issue_id(entry))
