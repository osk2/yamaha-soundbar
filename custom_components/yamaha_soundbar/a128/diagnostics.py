"""Diagnose-Daten für Fehlermeldungen (Adressen, Kennungen und Titel werden geschwärzt)."""
from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from .coordinator import SrX40aConfigEntry

TO_REDACT = {
    "host",
    "uuid",
    "mac",
    "session_uuid",
    "wlan_mac",
    "eth_mac",
    "wlan_ip",
    "eth_ip",
    "hostAddress",
    "sid",
    "name",
    "name_with_mac",
    "deviceName",
    "essid",
    "media_title",
    "media_artist",
    "media_album",
}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: SrX40aConfigEntry
) -> dict[str, Any]:
    """Diagnose für einen Eintrag."""
    coordinator = entry.runtime_data
    return {
        "entry": async_redact_data(dict(entry.data), TO_REDACT),
        "options": dict(entry.options),
        "device_info": async_redact_data(coordinator.info, TO_REDACT),
        "state": async_redact_data(coordinator.data, TO_REDACT),
    }
