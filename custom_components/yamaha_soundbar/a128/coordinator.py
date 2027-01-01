"""Koordinator: liest den Zustand und wendet Befehle an."""
from __future__ import annotations

import logging
from collections.abc import Awaitable
from datetime import datetime
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import SrX40aClient, SrX40aError
from .const import DOMAIN, REFRESH_DELAY, SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)

type SrX40aConfigEntry = ConfigEntry[SrX40aCoordinator]


class SrX40aCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Holt regelmäßig alle Einstellungen der Soundbar."""

    config_entry: SrX40aConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: SrX40aConfigEntry,
        client: SrX40aClient,
        info: dict[str, Any],
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=SCAN_INTERVAL,
        )
        self.client = client
        self.info = info
        self._cancel_refresh: CALLBACK_TYPE | None = None

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            return await self.client.get_state()
        except SrX40aError as err:
            raise UpdateFailed(f"Soundbar nicht lesbar: {err}") from err

    async def async_apply(
        self,
        key: str,
        value: Any,
        command: Awaitable[None],
        refresh_delay: float = REFRESH_DELAY,
    ) -> None:
        """Befehl senden, Wert sofort anzeigen und kurz danach neu lesen."""
        try:
            await command
        except SrX40aError as err:
            raise HomeAssistantError(f"Befehl fehlgeschlagen: {err}") from err
        self.async_set_updated_data({**(self.data or {}), key: value})
        self.async_cancel_refresh()
        self._cancel_refresh = async_call_later(
            self.hass, refresh_delay, self._delayed_refresh
        )

    async def _delayed_refresh(self, _now: datetime) -> None:
        self._cancel_refresh = None
        await self.async_refresh()

    @callback
    def async_cancel_refresh(self) -> None:
        """Geplantes Nachlesen abbrechen."""
        if self._cancel_refresh is not None:
            self._cancel_refresh()
            self._cancel_refresh = None
