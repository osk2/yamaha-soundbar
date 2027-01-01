"""Diagnostics for A128 soundbars."""
from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from .coordinator import SrX40aConfigEntry

TO_REDACT = {"host", "uuid", "name", "media_title", "media_artist", "media_album"}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: SrX40aConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    # The entry has no coordinator while it is not loaded.
    coordinator = getattr(entry, "runtime_data", None)
    device = state = None
    if coordinator is not None:
        # The device also reports addresses and network names, so only the
        # names of its fields are listed.
        device = {
            "fw_version": coordinator.info.get("fw_version"),
            "fields": sorted(coordinator.info),
        }
        state = async_redact_data(coordinator.data, TO_REDACT)
    return {
        "entry": {
            "data": async_redact_data(dict(entry.data), TO_REDACT),
            "options": dict(entry.options),
        },
        "device": device,
        "state": state,
    }
