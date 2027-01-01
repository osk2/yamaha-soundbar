"""Support for Linkplay A128 soundbars such as the SR-X40A.

Based on ha-yamaha-srx40a by @SpaceRichard (MIT License, see LICENSE in this folder):
https://github.com/SpaceRichard/ha-yamaha-srx40a
"""
from __future__ import annotations

from typing import Any

from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import entity_registry as er

from .api import SrX40aClient, SrX40aError, create_ssl_context
from .const import CERT_FILE, DOMAIN, PLATFORMS, extra_entities_enabled
from .coordinator import SrX40aConfigEntry, SrX40aCoordinator


async def _async_create_client(hass: HomeAssistant, host: str) -> SrX40aClient:
    """Create a client that uses the bundled certificate."""
    ssl_context = await hass.async_add_executor_job(create_ssl_context, CERT_FILE)
    return SrX40aClient(host, ssl_context)


async def async_get_device_info(hass: HomeAssistant, host: str) -> dict[str, Any]:
    """Return the identity under the names that the A118 status API uses.

    Reading the sound settings as well proves that this is a Yamaha soundbar
    and not another product with the same Linkplay module.
    """
    client = await _async_create_client(hass, host)
    try:
        info = await client.get_info()
        await client.get_state()
    finally:
        await client.close()
    return {"uuid": info.get("uuid") or info.get("mac"), "DeviceName": info.get("name")}


async def async_setup_entry(hass: HomeAssistant, entry: SrX40aConfigEntry) -> bool:
    """Set up an A128 soundbar."""
    client = await _async_create_client(hass, entry.data[CONF_HOST])
    entry.async_on_unload(client.close)
    try:
        info = await client.get_info()
    except SrX40aError as err:
        raise ConfigEntryNotReady(f"Soundbar not reachable: {err}") from err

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
    """Remove the extra entities once the option is turned off."""
    registry = er.async_get(hass)
    for platform, key in (("switch", "power"), ("number", "volume"), ("select", "source")):
        entity_id = registry.async_get_entity_id(
            platform, DOMAIN, f"{entry.unique_id}_{key}"
        )
        if entity_id:
            registry.async_remove(entity_id)


async def _async_reload(hass: HomeAssistant, entry: SrX40aConfigEntry) -> None:
    """Reload the entry after its options change."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: SrX40aConfigEntry) -> bool:
    """Unload an A128 soundbar."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
