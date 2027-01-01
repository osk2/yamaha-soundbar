"""Yamaha SR-X40A (lokale Steuerung über das Netzwerkmodul der Soundbar)."""
from __future__ import annotations

import ssl

from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryError, ConfigEntryNotReady

from .api import SrX40aClient, SrX40aError, create_ssl_context
from homeassistant.helpers import entity_registry as er

from .const import (
    CERT_FILENAME,
    DOMAIN,
    PLATFORMS,
    USER_CERT_FILENAME,
    extra_entities_enabled,
    find_certificate,
)
from .coordinator import SrX40aConfigEntry, SrX40aCoordinator


async def async_setup_entry(hass: HomeAssistant, entry: SrX40aConfigEntry) -> bool:
    """Eintrag einrichten."""
    cert = await hass.async_add_executor_job(find_certificate, hass)
    if cert is None:
        raise ConfigEntryError(
            f"Client-Zertifikat fehlt: bitte {USER_CERT_FILENAME} in den "
            f"Konfigurationsordner oder {CERT_FILENAME} in den Integrationsordner legen"
        )
    try:
        ssl_context = await hass.async_add_executor_job(create_ssl_context, cert)
    except (ssl.SSLError, OSError) as err:
        raise ConfigEntryError(f"Client-Zertifikat nicht lesbar: {err}") from err

    client = SrX40aClient(entry.data[CONF_HOST], ssl_context)
    entry.async_on_unload(client.close)
    try:
        info = await client.get_info()
    except SrX40aError as err:
        raise ConfigEntryNotReady(f"Soundbar nicht erreichbar: {err}") from err

    coordinator = SrX40aCoordinator(hass, entry, client, info)
    entry.async_on_unload(coordinator.async_cancel_refresh)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    if not extra_entities_enabled(entry):
        _remove_extra_entities(hass, entry)

    entry.async_on_unload(entry.add_update_listener(_async_reload))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


def _remove_extra_entities(hass: HomeAssistant, entry: SrX40aConfigEntry) -> None:
    """Zusatz-Entities aus früheren Versionen entfernen, wenn sie nicht gewünscht sind."""
    registry = er.async_get(hass)
    for platform, key in (("switch", "power"), ("number", "volume"), ("select", "source")):
        entity_id = registry.async_get_entity_id(
            platform, DOMAIN, f"{entry.unique_id}_{key}"
        )
        if entity_id:
            registry.async_remove(entity_id)


async def _async_reload(hass: HomeAssistant, entry: SrX40aConfigEntry) -> None:
    """Optionen geändert: Eintrag neu laden."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: SrX40aConfigEntry) -> bool:
    """Eintrag entladen."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
