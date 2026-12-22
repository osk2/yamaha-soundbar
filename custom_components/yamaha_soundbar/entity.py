"""Shared base for controls that belong to a Yamaha soundbar."""
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.event import async_track_state_change_event

from . import DOMAIN
from .media_player import _normalize_sound_value


def get_player(hass, entry):
    """Return the entry's media player, or None if it is disabled."""
    data = hass.data[DOMAIN]
    player = data.players.get(entry.entry_id)
    return player if player in data.entities else None


class YamahaControl(Entity):
    """Control that mirrors the media player instead of polling the device."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, player, key):
        """Initialize the control."""
        self._player = player
        self._attr_translation_key = key
        self._attr_unique_id = '{0}_{1}'.format(player.unique_id, key)
        self._attr_device_info = player.device_info

    async def async_added_to_hass(self):
        """Refresh whenever the media player changes."""
        await super().async_added_to_hass()
        self.async_on_remove(
            async_track_state_change_event(
                self.hass, [self._player.entity_id], self._handle_player_change
            )
        )

    @callback
    def _handle_player_change(self, event):
        """Write the state derived from the media player."""
        self.async_write_ha_state()

    @property
    def available(self):
        """Return whether the soundbar responds."""
        return self._player.state != STATE_UNAVAILABLE


class YamahaSoundControl(YamahaControl):
    """Control for one value of the soundbar's sound settings."""

    def __init__(self, player, key, data_key):
        """Initialize the sound control."""
        super().__init__(player, key)
        self._data_key = data_key

    @property
    def _value(self):
        """Return the raw value reported by the soundbar."""
        data = self._player._sound_statdata
        return data.get(self._data_key) if isinstance(data, dict) else None

    @property
    def available(self):
        """Return whether the soundbar reports this setting."""
        return super().available and self._value is not None

    async def _async_set(self, value):
        """Change the setting and confirm that the soundbar accepted it."""
        await self._player.async_set_sound({self.translation_key: value})
        self._player.async_write_ha_state()
        self.async_write_ha_state()
        if _normalize_sound_value(self._value) != _normalize_sound_value(value):
            raise HomeAssistantError(
                'The soundbar did not accept {0}: {1}'.format(self._data_key, value)
            )
