"""Polling coordinator for Yamaha soundbars."""
import asyncio
from datetime import timedelta
import logging

from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

_LOGGER = logging.getLogger(__name__)

UPDATE_INTERVAL = timedelta(seconds=3)


class YamahaCoordinator(DataUpdateCoordinator):
    """Poll one soundbar for all entities of its config entry."""

    def __init__(self, hass, entry):
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=entry.title,
            update_interval=UPDATE_INTERVAL,
        )
        # Set while the media player is part of Home Assistant, so it stays
        # None if the user disabled that entity.
        self.player = None
        self._poll_lock = asyncio.Lock()

    async def _async_update_data(self):
        """Refresh the player and report whether the soundbar responded."""
        player = self.player
        if player is None:
            return
        # Older Home Assistant versions let refreshes overlap. Wait instead, so
        # a command never ends with the state of a poll that began before it.
        async with self._poll_lock:
            with player.command_scope():
                await player.async_poll()
        if player.state == STATE_UNAVAILABLE:
            raise UpdateFailed('The soundbar did not respond')
