"""Sound setting switches for Yamaha soundbars."""
from homeassistant.components.switch import SwitchEntity

from .entity import YamahaSoundControl, get_player
from .media_player import _as_bool_or_raw

SWITCHES = (
    ('clear_voice', 'clear voice', 'mdi:account-voice'),
    ('surround', '3D surround', 'mdi:surround-sound'),
    ('bass_extension', 'bass extension', 'mdi:speaker'),
    ('mute', 'mute', 'mdi:volume-off'),
)


async def async_setup_entry(hass, entry, async_add_entities):
    """Set up the switches."""
    player = get_player(hass, entry)
    if player is not None:
        async_add_entities(YamahaSwitch(player, *switch) for switch in SWITCHES)


class YamahaSwitch(YamahaSoundControl, SwitchEntity):
    """Switch for an on/off sound setting."""

    def __init__(self, player, key, data_key, icon):
        """Initialize the switch."""
        super().__init__(player, key, data_key)
        self._attr_icon = icon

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
