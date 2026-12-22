"""Shared base for the controls that accompany the media player."""
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .media_player import _normalize_sound_value


class YamahaControl(CoordinatorEntity):
    """Control that shows the state the coordinator polls for the player."""

    _attr_has_entity_name = True

    def __init__(self, player, key):
        """Initialize the control."""
        super().__init__(player.coordinator)
        self._player = player
        self._attr_translation_key = key
        self._attr_unique_id = '{0}_{1}'.format(player.unique_id, key)
        self._attr_device_info = player.device_info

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
        self.coordinator.async_update_listeners()
        if _normalize_sound_value(self._value) != _normalize_sound_value(value):
            raise HomeAssistantError(
                'The soundbar did not accept {0}: {1}'.format(self._data_key, value)
            )
