"""Input source and sound program selection for Yamaha soundbars."""
from homeassistant.components.select import SelectEntity

from .entity import YamahaControl, YamahaSoundControl, get_player

SOUND_PROGRAMS = ['music', 'sports', 'tv program', 'game', 'movie', 'stereo']


async def async_setup_entry(hass, entry, async_add_entities):
    """Set up the selects."""
    player = get_player(hass, entry)
    if player is not None:
        async_add_entities([YamahaInputSource(player), YamahaSoundProgram(player)])


class YamahaInputSource(YamahaControl, SelectEntity):
    """Input source."""

    _attr_icon = 'mdi:import'

    def __init__(self, player):
        """Initialize the select."""
        super().__init__(player, 'input_source')

    @property
    def options(self):
        """Return the configured source labels."""
        return self._player.source_list or []

    @property
    def current_option(self):
        """Return the active source, if it is one of the configured ones."""
        source = self._player.source
        return source if source in self.options else None

    async def async_select_option(self, option):
        """Switch to a source."""
        await self._player.async_select_source(option)


class YamahaSoundProgram(YamahaSoundControl, SelectEntity):
    """Sound program."""

    _attr_icon = 'mdi:equalizer'
    _attr_options = SOUND_PROGRAMS

    def __init__(self, player):
        """Initialize the select."""
        super().__init__(player, 'sound_program', 'sound program')

    @property
    def current_option(self):
        """Return the active sound program."""
        return self._value if self._value in SOUND_PROGRAMS else None

    async def async_select_option(self, option):
        """Select a sound program."""
        await self._async_set(option)
