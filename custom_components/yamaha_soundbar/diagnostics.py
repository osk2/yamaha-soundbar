"""Diagnostics for Yamaha soundbars."""
from homeassistant.components.diagnostics import async_redact_data

from .a128 import diagnostics as a128_diagnostics
from .a128.const import is_a128
from .media_player import YamahaDeviceConnectionError, async_get_device_info

# Source mappings can contain stream addresses with credentials.
TO_REDACT = {'common_sources', 'host', 'lastfm_api_key', 'name', 'sources', 'uuid'}

# The device also reports network names, addresses and media titles, so only
# known harmless fields are included.
DEVICE_KEYS = (
    'Release', 'build', 'firmware', 'hardware', 'internet', 'mcu_ver', 'netstat',
    'preset_key', 'priv_prj', 'project', 'upnp_version', 'yamaha_model_name',
)
PLAYER_KEYS = (
    'ch', 'curpos', 'eq', 'loop', 'mode', 'mute', 'plicount', 'plicurr', 'status',
    'totlen', 'type', 'vol',
)
SOUND_KEYS = (
    '3D surround', 'A118', 'Audio Stream', 'Auto Power Stby', 'DSP(AC)', 'DSP(FW)',
    'Destination', 'Dimmer', 'HDMI', 'HDMI Control', 'MCU', 'Master volume',
    'Model name', 'NET Standby', 'System Version', 'bass extension', 'clear voice',
    'mute', 'power saving', 'sound program', 'subwoofer volume', 'voice control',
)


def _pick(data, keys):
    """Return only the listed keys."""
    if not isinstance(data, dict):
        return None
    return {key: data[key] for key in keys if key in data}


async def async_get_config_entry_diagnostics(hass, entry):
    """Return diagnostics for a config entry."""
    if is_a128(entry):
        return await a128_diagnostics.async_get_config_entry_diagnostics(hass, entry)
    try:
        device = _pick(await async_get_device_info(hass, entry.data['host']), DEVICE_KEYS)
    except YamahaDeviceConnectionError as error:
        device = {'error': type(error).__name__}

    # The entry has no coordinator while it is not loaded.
    coordinator = getattr(entry, 'runtime_data', None)
    if coordinator is None:
        media_player = None
    elif (player := coordinator.player) is None:
        media_player = {'enabled': False}
    else:
        media_player = {
            'enabled': True,
            'state': player.state,
            'status': _pick(player._player_statdata, PLAYER_KEYS),
            'sound': _pick(player._sound_statdata, SOUND_KEYS),
        }
    return {
        'entry': {
            'data': async_redact_data(dict(entry.data), TO_REDACT),
            'options': async_redact_data(dict(entry.options), TO_REDACT),
        },
        'device': device,
        'media_player': media_player,
    }
