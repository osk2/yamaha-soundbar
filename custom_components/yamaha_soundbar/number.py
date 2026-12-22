"""Subwoofer volume control for Yamaha soundbars."""
from homeassistant.components.number import NumberEntity

from .entity import YamahaSoundControl, get_player
from .media_player import _as_int_or_raw


async def async_setup_entry(hass, entry, async_add_entities):
    """Set up the subwoofer volume."""
    player = get_player(hass, entry)
    if player is not None:
        async_add_entities([YamahaSubwooferVolume(player)])


class YamahaSubwooferVolume(YamahaSoundControl, NumberEntity):
    """Subwoofer volume."""

    _attr_icon = 'mdi:volume-vibrate'
    _attr_native_min_value = -4
    _attr_native_max_value = 4
    _attr_native_step = 1

    def __init__(self, player):
        """Initialize the number."""
        super().__init__(player, 'subwoofer_volume', 'subwoofer volume')

    @property
    def native_value(self):
        """Return the current level."""
        value = _as_int_or_raw(self._value)
        return value if isinstance(value, int) else None

    async def async_set_native_value(self, value):
        """Set the level."""
        await self._async_set(int(value))
