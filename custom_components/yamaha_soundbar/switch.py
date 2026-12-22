"""Sound setting switches for Yamaha soundbars."""
from homeassistant.components.switch import SwitchEntity

from .entity import YamahaSoundControl
from .media_player import _as_bool_or_raw

SWITCHES = (
    ('clear_voice', 'clear voice'),
    ('surround', '3D surround'),
    ('bass_extension', 'bass extension'),
    ('mute', 'mute'),
)


async def async_setup_entry(hass, entry, async_add_entities):
    """Set up the switches."""
    player = entry.runtime_data.player
    if player is not None:
        async_add_entities(YamahaSwitch(player, *switch) for switch in SWITCHES)


class YamahaSwitch(YamahaSoundControl, SwitchEntity):
    """Switch for an on/off sound setting."""

    @property
    def is_on(self):
        """Return whether the setting is on."""
        value = _as_bool_or_raw(self._value)
        return value if isinstance(value, bool) else None

    async def async_turn_on(self, **kwargs):
        """Turn the setting on."""
        await self._async_set(True)

    async def async_turn_off(self, **kwargs):
        """Turn the setting off."""
        await self._async_set(False)
