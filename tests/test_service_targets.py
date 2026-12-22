"""Regression tests for the service schema-to-handler targeting path."""

import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

import voluptuous as vol

from custom_components.yamaha_soundbar import async_setup


class Services:
    def __init__(self):
        self.registered = {}

    def async_register(self, domain, service, handler, schema):
        self.registered[service] = (handler, schema)

    async def call(self, service, data):
        handler, schema = self.registered[service]
        call = type("Call", (), {"service": service, "data": schema(data)})()
        await handler(call)


class ConfigEntries:
    """Provide one loaded config entry per player."""

    players = ()

    def async_loaded_entries(self, domain):
        return [
            SimpleNamespace(runtime_data=SimpleNamespace(player=player))
            for player in self.players
        ]


class Entity:
    def __init__(self, entity_id):
        self.entity_id = entity_id
        self.async_set_sound = AsyncMock()
        self.async_play_track = AsyncMock()
        self.async_unjoin_me = AsyncMock()
        self.is_master = False


class ServiceTargetsTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.hass = type("Hass", (), {})()
        self.hass.config_entries = ConfigEntries()
        self.hass.services = Services()
        await async_setup(self.hass, {})
        self.first = Entity("media_player.living_room")
        self.second = Entity("media_player.bedroom")
        self.hass.config_entries.players = [self.first, self.second]

    async def test_multiple_sound_targets(self):
        await self.hass.services.call(
            "sound_settings",
            {
                "entity_id": [self.first.entity_id, self.second.entity_id],
                "mute": True,
            },
        )
        self.first.async_set_sound.assert_awaited_once()
        self.second.async_set_sound.assert_awaited_once()

    async def test_one_sound_target(self):
        await self.hass.services.call(
            "sound_settings",
            {
                "entity_id": self.first.entity_id,
                "mute": True,
            },
        )
        self.first.async_set_sound.assert_awaited_once()
        self.second.async_set_sound.assert_not_awaited()

    async def test_all_sound_targets(self):
        await self.hass.services.call(
            "sound_settings",
            {
                "entity_id": "all",
                "mute": True,
            },
        )
        self.first.async_set_sound.assert_awaited_once()
        self.second.async_set_sound.assert_awaited_once()

    async def test_sound_target_is_required(self):
        with self.assertRaises(vol.Invalid):
            await self.hass.services.call("sound_settings", {"mute": True})

    async def test_exact_entity_match_not_substring(self):
        self.second.entity_id = self.first.entity_id + "_extra"
        await self.hass.services.call(
            "sound_settings",
            {
                "entity_id": self.second.entity_id,
                "mute": True,
            },
        )
        self.first.async_set_sound.assert_not_awaited()
        self.second.async_set_sound.assert_awaited_once()

    async def test_play_track_multiple_targets(self):
        await self.hass.services.call(
            "play_track",
            {
                "entity_id": [self.first.entity_id, self.second.entity_id],
                "track": "example",
            },
        )
        self.first.async_play_track.assert_awaited_once()
        self.second.async_play_track.assert_awaited_once()

    async def test_empty_and_none_targets_do_not_select_devices(self):
        for target in ([], "none"):
            for service, payload in (
                ("sound_settings", {"mute": True}),
                ("play_track", {"track": "example"}),
            ):
                with self.subTest(target=target, service=service):
                    await self.hass.services.call(
                        service, {"entity_id": target, **payload}
                    )
                    self.first.async_set_sound.assert_not_awaited()
                    self.second.async_set_sound.assert_not_awaited()
                    self.first.async_play_track.assert_not_awaited()
                    self.second.async_play_track.assert_not_awaited()

    async def test_omitted_unjoin_target_preserves_all(self):
        await self.hass.services.call("unjoin", {})
        self.first.async_unjoin_me.assert_awaited_once()
        self.second.async_unjoin_me.assert_awaited_once()
