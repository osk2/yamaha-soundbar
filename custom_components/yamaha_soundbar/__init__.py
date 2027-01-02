"""
Support for Yamaha soundbars with a Linkplay A118 or A128 module

For more details about this platform, please refer to the documentation at
https://github.com/osk2/yamaha_soundbar
"""
import logging
import voluptuous as vol

from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.service import async_register_admin_service

from . import a128
from .a128.const import is_a128
from .coordinator import YamahaCoordinator

DOMAIN = 'yamaha_soundbar'
CONTROL_PLATFORMS = ['number', 'select', 'switch']


def get_players(hass):
    """Return the enabled media players of all loaded config entries."""
    players = (
        entry.runtime_data.player
        for entry in hass.config_entries.async_loaded_entries(DOMAIN)
    )
    return [player for player in players if player is not None]


SERVICE_JOIN = 'join'
SERVICE_UNJOIN = 'unjoin'
SERVICE_PRESET = 'preset'
SERVICE_CMD = 'command'
SERVICE_SNAP = 'snapshot'
SERVICE_REST = 'restore'
SERVICE_LIST = 'get_tracks'
SERVICE_PLAY = 'play_track'
SERVICE_SOUND = 'sound_settings'

ATTR_MASTER = 'master'
ATTR_PRESET = 'preset'
ATTR_CMD = 'command'
ATTR_NOTIF = 'notify'
ATTR_SNAP = 'switchinput'
ATTR_SELECT = 'input_select'
ATTR_SOURCE = 'source'
ATTR_TRACK = 'track'
ATTR_SOUND = 'sound_program'
ATTR_SUB = 'subwoofer_volume'
ATTR_SURROUND = 'surround'
ATTR_VOICE = 'clear_voice'
ATTR_BASS = 'bass_extension'
ATTR_MUTE = 'mute'
ATTR_POWER_SAVING = 'power_saving'


SERVICE_SCHEMA = vol.Schema({
    vol.Optional(ATTR_ENTITY_ID): cv.comp_entity_ids
})

JOIN_SERVICE_SCHEMA = SERVICE_SCHEMA.extend({
    vol.Required(ATTR_MASTER): cv.entity_id
})

PRESET_BUTTON_SCHEMA = vol.Schema({
    vol.Required(ATTR_ENTITY_ID): cv.comp_entity_ids,
    vol.Required(ATTR_PRESET): cv.positive_int
})

CMND_SERVICE_SCHEMA = vol.Schema({
    vol.Required(ATTR_ENTITY_ID): cv.comp_entity_ids,
    vol.Required(ATTR_CMD): cv.string,
    vol.Optional(ATTR_NOTIF, default=True): cv.boolean
})

REST_SERVICE_SCHEMA = vol.Schema({
    vol.Required(ATTR_ENTITY_ID): cv.comp_entity_ids
})

SNAP_SERVICE_SCHEMA = vol.Schema({
    vol.Required(ATTR_ENTITY_ID): cv.comp_entity_ids,
    vol.Optional(ATTR_SNAP, default=True): cv.boolean
})

PLYTRK_SERVICE_SCHEMA = vol.Schema({
    vol.Required(ATTR_ENTITY_ID): cv.comp_entity_ids,
    vol.Required(ATTR_TRACK): cv.template
})

SOUND_SERVICE_SCHEMA = vol.Schema({
    vol.Required(ATTR_ENTITY_ID): cv.comp_entity_ids,
    vol.Optional(ATTR_SOUND): cv.string,
    vol.Optional(ATTR_SUB): int,
    vol.Optional(ATTR_SURROUND): cv.boolean,
    vol.Optional(ATTR_VOICE): cv.boolean,
    vol.Optional(ATTR_BASS): cv.boolean,
    vol.Optional(ATTR_MUTE): cv.boolean,
    vol.Optional(ATTR_POWER_SAVING): cv.boolean
})

_LOGGER = logging.getLogger(__name__)

async def async_setup(hass, config):
    """Handle service configuration."""

    async def async_service_handle(service):
        """Handle services."""
        players = get_players(hass)
        _LOGGER.debug("DOMAIN: %s, entities: %s", DOMAIN, players)
        _LOGGER.debug("Service_handle from id: %s", service.data.get(ATTR_ENTITY_ID))
        entity_ids = service.data.get(ATTR_ENTITY_ID)
        entities = players

        # An explicitly empty grouping target must not mean every device.
        if service.service in (SERVICE_JOIN, SERVICE_UNJOIN) and entity_ids == []:
            return

        if entity_ids:
            if entity_ids == 'all':
                entity_ids = [e.entity_id for e in entities]
            entities = [e for e in entities if e.entity_id in entity_ids]

        if service.service == SERVICE_JOIN:
            master = [e for e in players
                      if e.entity_id == service.data[ATTR_MASTER]]
            if master:
                client_entities = [e for e in entities
                                   if e.entity_id != master[0].entity_id]
                _LOGGER.debug("**JOIN** set clients %s for master %s",
                              [e.entity_id for e in client_entities],
                              master[0].entity_id)
                if client_entities:
                    await master[0].async_join(client_entities)

        elif service.service == SERVICE_UNJOIN:
            _LOGGER.debug("**UNJOIN** entities: %s", entities)
            masters = [entities for entities in entities
                       if entities.is_master]
            if masters:
                for master in masters:
                    await master.async_unjoin_all()
            else:
                for entity in entities:
                    await entity.async_unjoin_me()

        elif service.service == SERVICE_PRESET:
            preset = service.data.get(ATTR_PRESET)
            for device in entities:
                if device.entity_id in entity_ids:
                    _LOGGER.debug("**PRESET** entity: %s; preset: %s", device.entity_id, preset)
                    await device.async_preset_button(preset)

        elif service.service == SERVICE_CMD:
            command = service.data.get(ATTR_CMD)
            notify = service.data.get(ATTR_NOTIF)
            for device in entities:
                if device.entity_id in entity_ids:
                    _LOGGER.debug("**COMMAND** entity: %s; command: %s", device.entity_id, command)
                    await device.async_execute_command(command, notify)

        elif service.service == SERVICE_SNAP:
            switchinput = service.data.get(ATTR_SNAP)
            for device in entities:
                if device.entity_id in entity_ids:
                    _LOGGER.debug("**SNAPSHOT** entity: %s;", device.entity_id)
                    await device.async_snapshot(switchinput)

        elif service.service == SERVICE_REST:
            for device in entities:
                if device.entity_id in entity_ids:
                    _LOGGER.debug("**RESTORE** entity: %s;", device.entity_id)
                    await device.async_restore()

        elif service.service == SERVICE_PLAY:
            track = service.data.get(ATTR_TRACK)
            for device in entities:
                if device.entity_id in entity_ids:
                    _LOGGER.debug("**PLAY TRACK** entity: %s; track: %s", device.entity_id, track)
                    await device.async_play_track(track)

        elif service.service == SERVICE_SOUND:
            settings = {key: service.data.get(key) for key in [ATTR_SOUND,
                                                          ATTR_SUB,
                                                          ATTR_SURROUND,
                                                          ATTR_VOICE,
                                                          ATTR_BASS,
                                                          ATTR_POWER_SAVING,
                                                          ATTR_MUTE]}
            for device in entities:
                if device.entity_id in entity_ids:
                    _LOGGER.debug("**SET SOUND** entity: %s; settings: %s", device.entity_id,
                                  settings)
                    await device.async_set_sound(settings)


    hass.services.async_register(
        DOMAIN, SERVICE_JOIN, async_service_handle, schema=JOIN_SERVICE_SCHEMA)
    hass.services.async_register(
        DOMAIN, SERVICE_UNJOIN, async_service_handle, schema=SERVICE_SCHEMA)
    hass.services.async_register(
        DOMAIN, SERVICE_PRESET, async_service_handle, schema=PRESET_BUTTON_SCHEMA)
    async_register_admin_service(
        hass, DOMAIN, SERVICE_CMD, async_service_handle, schema=CMND_SERVICE_SCHEMA)
    hass.services.async_register(
        DOMAIN, SERVICE_SNAP, async_service_handle, schema=SNAP_SERVICE_SCHEMA)
    hass.services.async_register(
        DOMAIN, SERVICE_REST, async_service_handle, schema=REST_SERVICE_SCHEMA)
    hass.services.async_register(
        DOMAIN, SERVICE_PLAY, async_service_handle, schema=PLYTRK_SERVICE_SCHEMA)
    hass.services.async_register(
        DOMAIN, SERVICE_SOUND, async_service_handle, schema=SOUND_SERVICE_SCHEMA)

    return True


async def async_setup_entry(hass, entry):
    """Set up a configured Yamaha soundbar."""
    if is_a128(entry):
        return await a128.async_setup_entry(hass, entry)
    entry.runtime_data = YamahaCoordinator(hass, entry)
    # The controls follow the media player, so it has to exist first.
    await hass.config_entries.async_forward_entry_setups(entry, ['media_player'])
    # Poll once now instead of showing default states for an interval. A soundbar
    # that does not answer stays unavailable and is polled again as usual.
    if entry.runtime_data.player is not None:
        await entry.runtime_data.async_refresh()
    await hass.config_entries.async_forward_entry_setups(entry, CONTROL_PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(async_reload_entry))
    return True


async def async_unload_entry(hass, entry):
    """Unload a configured Yamaha soundbar."""
    if is_a128(entry):
        return await a128.async_unload_entry(hass, entry)
    return await hass.config_entries.async_unload_platforms(
        entry, ['media_player', *CONTROL_PLATFORMS]
    )


async def async_reload_entry(hass, entry):
    """Reload a soundbar after its options change."""
    await hass.config_entries.async_reload(entry.entry_id)
