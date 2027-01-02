"""Config flow for Yamaha Soundbar."""

import logging
from urllib.parse import urlparse

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, OptionsFlow
from homeassistant.const import CONF_HOST, CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from . import DOMAIN, a128
from .a128.api import SrX40aError
from .a128.const import BACKEND_A128, CONF_BACKEND, is_a128
from .a128.options_flow import SrX40aOptionsFlow
from .media_player import (
    CONF_ANNOUNCE_VOLUME_INCREASE,
    CONF_COMMONSOURCES,
    CONF_ICECAST_METADATA,
    CONF_LASTFM_API_KEY,
    CONF_LEDOFF,
    CONF_MULTIROOM_WIFIDIRECT,
    CONF_SOURCE_IGNORE,
    CONF_SOURCES,
    CONF_UUID,
    CONF_VOLUME_STEP,
    DEFAULT_ANNOUNCE_VOLUME_INCREASE,
    DEFAULT_ICECAST_UPDATE,
    DEFAULT_LEDOFF,
    DEFAULT_MULTIROOM_WIFIDIRECT,
    DEFAULT_VOLUME_STEP,
    SOURCES,
    YamahaA128ModelError,
    YamahaDeviceConnectionError,
    async_get_device_info,
)

_LOGGER = logging.getLogger(__name__)

ICECAST_METADATA_OPTIONS = ['Off', 'StationName', 'StationNameSongTitle']
OPTION_KEYS = (
    CONF_ANNOUNCE_VOLUME_INCREASE,
    CONF_COMMONSOURCES,
    CONF_ICECAST_METADATA,
    CONF_LASTFM_API_KEY,
    CONF_LEDOFF,
    CONF_MULTIROOM_WIFIDIRECT,
    CONF_SOURCE_IGNORE,
    CONF_SOURCES,
    CONF_VOLUME_STEP,
)

MULTILINE_TEXT = TextSelector(TextSelectorConfig(multiline=True))
PASSWORD_TEXT = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))

USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST): cv.string,
        vol.Optional(CONF_NAME): cv.string,
    }
)


def _is_yamaha_soundbar(device_info):
    """Return whether a LinkPlay status response comes from a Yamaha soundbar."""
    if device_info.get('yamaha_model_name'):
        return True
    return str(device_info.get('project', '')).upper().startswith(('YAS', 'ATS'))


def _mapping_to_text(mapping):
    """Convert a source mapping to editable one-per-line text."""
    if isinstance(mapping, list):
        merged = {}
        for item in mapping:
            if isinstance(item, dict):
                merged.update(item)
        mapping = merged
    if not isinstance(mapping, dict):
        return ''
    return '\n'.join('{0}: {1}'.format(key, value) for key, value in mapping.items())


def _text_to_mapping(text):
    """Parse one source key and label per line."""
    mapping = {}
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        key, separator, label = line.partition(':')
        if not separator or not key.strip() or not label.strip():
            raise ValueError('Each source must be written as key: label')
        mapping[key.strip()] = label.strip()
    return mapping


def _lines_to_list(text):
    """Parse one ignored source per line."""
    return [line.strip() for line in text.splitlines() if line.strip()]


class YamahaSoundbarConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle Yamaha Soundbar setup."""

    VERSION = 1

    def __init__(self):
        """Initialize flow state."""
        self._host = None
        self._name = None
        self._uuid = None
        self._backend_data = {}

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        """Return the options flow."""
        if is_a128(config_entry):
            return SrX40aOptionsFlow(config_entry)
        return YamahaSoundbarOptionsFlow(config_entry)

    async def _async_identify(self, host):
        """Return the device identity and remember which backend it needs."""
        self._backend_data = {}
        try:
            return await async_get_device_info(self.hass, host)
        except YamahaA128ModelError:
            try:
                device_info = await a128.async_get_device_info(self.hass, host)
            except SrX40aError as error:
                raise YamahaDeviceConnectionError(str(error)) from error
        self._backend_data = {CONF_BACKEND: BACKEND_A128}
        return device_info

    async def async_step_user(self, user_input=None):
        """Handle manual setup."""
        errors = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            abort_result = self._abort_if_host_configured(host)
            if abort_result is not None:
                return abort_result
            try:
                device_info = await self._async_identify(host)
            except YamahaDeviceConnectionError as error:
                _LOGGER.debug("Could not validate Yamaha device at %s: %s", host, error)
                errors['base'] = 'cannot_connect'
            else:
                return await self._async_create_device_entry(
                    host,
                    device_info,
                    user_input.get(CONF_NAME),
                    errors,
                )

        return self.async_show_form(
            step_id='user',
            data_schema=USER_SCHEMA,
            errors=errors,
        )

    async def async_step_zeroconf(self, discovery_info):
        """Handle a LinkPlay Zeroconf discovery."""
        return await self._async_handle_discovery(discovery_info.host)

    async def async_step_ssdp(self, discovery_info):
        """Handle a UPnP discovery."""
        host = urlparse(discovery_info.ssdp_location or '').hostname
        if not host:
            return self.async_abort(reason='not_supported')
        return await self._async_handle_discovery(host)

    async def _async_handle_discovery(self, host):
        """Validate a discovered device and ask for confirmation."""
        try:
            device_info = await self._async_identify(host)
        except YamahaDeviceConnectionError as error:
            _LOGGER.debug("Ignoring unsupported device discovered at %s: %s", host, error)
            return self.async_abort(reason='not_supported')
        # Reading the A128 sound settings already proved that it is a soundbar.
        if not self._backend_data and not _is_yamaha_soundbar(device_info):
            return self.async_abort(reason='not_supported')

        device_uuid = device_info.get('uuid')
        if not device_uuid:
            return self.async_abort(reason='no_unique_id')

        self._host = host
        self._name = device_info.get('DeviceName') or 'Yamaha Soundbar'
        self._uuid = str(device_uuid)
        self.context['title_placeholders'] = {'name': self._name}
        await self.async_set_unique_id(self._uuid)
        self._abort_if_unique_id_configured(
            updates={CONF_HOST: host, CONF_UUID: self._uuid}
        )
        abort_result = self._abort_if_host_configured(host)
        if abort_result is not None:
            return abort_result
        return await self.async_step_zeroconf_confirm()

    async def async_step_zeroconf_confirm(self, user_input=None):
        """Ask the user to confirm a discovered soundbar."""
        if user_input is not None:
            return self.async_create_entry(
                title=self._name,
                data={
                    CONF_HOST: self._host,
                    CONF_NAME: self._name,
                    CONF_UUID: self._uuid,
                    **self._backend_data,
                },
            )

        return self.async_show_form(
            step_id='zeroconf_confirm',
            description_placeholders={'name': self._name},
            data_schema=vol.Schema({}),
        )

    async def async_step_import(self, user_input):
        """Import existing YAML configuration into a config entry."""
        host = user_input[CONF_HOST]
        abort_result = self._abort_if_host_configured(host)
        if abort_result is not None:
            return abort_result
        device_uuid = user_input.get(CONF_UUID)
        name = user_input.get(CONF_NAME)

        if not device_uuid:
            try:
                device_info = await self._async_identify(host)
            except YamahaDeviceConnectionError as error:
                _LOGGER.warning(
                    "Importing YAML-configured Yamaha device %s without API identity: %s",
                    host,
                    error,
                )
            else:
                device_uuid = device_info.get('uuid')
                name = name or device_info.get('DeviceName')

        name = name or 'Yamaha Soundbar'
        unique_id = str(device_uuid) if device_uuid else 'yaml:{0}'.format(host)
        await self.async_set_unique_id(unique_id)
        self._abort_if_unique_id_configured()
        abort_result = self._abort_if_host_configured(host)
        if abort_result is not None:
            return abort_result

        entry_data = {
            CONF_HOST: host,
            CONF_NAME: name,
            CONF_UUID: str(device_uuid) if device_uuid else '',
            **self._backend_data,
        }
        for key in OPTION_KEYS:
            if key in user_input:
                entry_data[key] = user_input[key]
        _LOGGER.info("Importing legacy YAML configuration for %s", host)
        return self.async_create_entry(title=name, data=entry_data)

    async def _async_create_device_entry(self, host, device_info, requested_name, errors):
        """Create a config entry for a validated Yamaha device."""
        device_uuid = device_info.get('uuid')
        if not device_uuid:
            errors['base'] = 'no_unique_id'
            return self.async_show_form(
                step_id='user',
                data_schema=USER_SCHEMA,
                errors=errors,
            )

        unique_id = str(device_uuid)
        await self.async_set_unique_id(unique_id)
        self._abort_if_unique_id_configured(
            updates={CONF_HOST: host, CONF_UUID: unique_id}
        )
        abort_result = self._abort_if_host_configured(host)
        if abort_result is not None:
            return abort_result

        name = requested_name or device_info.get('DeviceName') or 'Yamaha Soundbar'
        return self.async_create_entry(
            title=name,
            data={
                CONF_HOST: host,
                CONF_NAME: name,
                CONF_UUID: unique_id,
                **self._backend_data,
            },
        )

    def _abort_if_host_configured(self, host):
        """Abort duplicate setup for an existing host."""
        for entry in self._async_current_entries():
            if entry.data.get(CONF_HOST) != host:
                continue
            return self.async_abort(reason='already_configured')
        return None


class YamahaSoundbarOptionsFlow(OptionsFlow):
    """Manage Yamaha Soundbar options."""

    def __init__(self, config_entry):
        """Initialize the options flow."""
        # Newer Home Assistant versions make config_entry read-only.
        self._entry = config_entry

    async def async_step_init(self, user_input=None):
        """Manage integration options."""
        current = dict(self._entry.data)
        current.update(self._entry.options)
        errors = {}

        if user_input is not None:
            try:
                sources = _text_to_mapping(user_input[CONF_SOURCES])
                common_sources = _text_to_mapping(
                    user_input.get(CONF_COMMONSOURCES, '')
                )
            except ValueError:
                errors['base'] = 'invalid_sources'
            else:
                return self.async_create_entry(
                    title='',
                    data={
                        CONF_ANNOUNCE_VOLUME_INCREASE: user_input[
                            CONF_ANNOUNCE_VOLUME_INCREASE
                        ],
                        CONF_COMMONSOURCES: common_sources,
                        CONF_ICECAST_METADATA: user_input[CONF_ICECAST_METADATA],
                        # None turns cover art lookups off.
                        CONF_LASTFM_API_KEY: user_input.get(CONF_LASTFM_API_KEY)
                        or None,
                        CONF_LEDOFF: user_input[CONF_LEDOFF],
                        CONF_MULTIROOM_WIFIDIRECT: user_input[
                            CONF_MULTIROOM_WIFIDIRECT
                        ],
                        CONF_SOURCE_IGNORE: _lines_to_list(
                            user_input.get(CONF_SOURCE_IGNORE, '')
                        ),
                        CONF_SOURCES: sources,
                        CONF_VOLUME_STEP: user_input[CONF_VOLUME_STEP],
                    },
                )

        defaults = {
            CONF_ANNOUNCE_VOLUME_INCREASE: current.get(
                CONF_ANNOUNCE_VOLUME_INCREASE, DEFAULT_ANNOUNCE_VOLUME_INCREASE
            ),
            CONF_COMMONSOURCES: _mapping_to_text(
                current.get(CONF_COMMONSOURCES, {})
            ),
            CONF_ICECAST_METADATA: current.get(
                CONF_ICECAST_METADATA, DEFAULT_ICECAST_UPDATE
            ),
            CONF_LASTFM_API_KEY: current.get(CONF_LASTFM_API_KEY) or '',
            CONF_LEDOFF: current.get(CONF_LEDOFF, DEFAULT_LEDOFF),
            CONF_MULTIROOM_WIFIDIRECT: current.get(
                CONF_MULTIROOM_WIFIDIRECT, DEFAULT_MULTIROOM_WIFIDIRECT
            ),
            CONF_SOURCE_IGNORE: '\n'.join(
                current.get(CONF_SOURCE_IGNORE, [])
            ),
            # The media player uses the built-in sources when this is empty.
            CONF_SOURCES: _mapping_to_text(current.get(CONF_SOURCES) or SOURCES),
            CONF_VOLUME_STEP: current.get(CONF_VOLUME_STEP, DEFAULT_VOLUME_STEP),
        }
        # Home Assistant rejects blank required fields. Optional fields use a
        # suggested value because a default would undo clearing them.
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_ANNOUNCE_VOLUME_INCREASE,
                    default=defaults[CONF_ANNOUNCE_VOLUME_INCREASE],
                ): vol.All(int, vol.Range(min=0, max=50)),
                vol.Optional(
                    CONF_COMMONSOURCES,
                    description={'suggested_value': defaults[CONF_COMMONSOURCES]},
                ): MULTILINE_TEXT,
                vol.Required(
                    CONF_ICECAST_METADATA,
                    default=defaults[CONF_ICECAST_METADATA],
                ): vol.In(ICECAST_METADATA_OPTIONS),
                vol.Optional(
                    CONF_LASTFM_API_KEY,
                    description={'suggested_value': defaults[CONF_LASTFM_API_KEY]},
                ): PASSWORD_TEXT,
                vol.Required(
                    CONF_LEDOFF,
                    default=defaults[CONF_LEDOFF],
                ): cv.boolean,
                vol.Required(
                    CONF_MULTIROOM_WIFIDIRECT,
                    default=defaults[CONF_MULTIROOM_WIFIDIRECT],
                ): cv.boolean,
                vol.Optional(
                    CONF_SOURCE_IGNORE,
                    description={'suggested_value': defaults[CONF_SOURCE_IGNORE]},
                ): MULTILINE_TEXT,
                vol.Required(
                    CONF_SOURCES,
                    default=defaults[CONF_SOURCES],
                ): MULTILINE_TEXT,
                vol.Required(
                    CONF_VOLUME_STEP,
                    default=defaults[CONF_VOLUME_STEP],
                ): vol.All(int, vol.Range(min=1, max=25)),
            }
        )
        return self.async_show_form(
            step_id='init',
            data_schema=schema,
            errors=errors,
        )
