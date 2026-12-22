"""Regression tests for Yamaha grouping service target selection."""

import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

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
        self.is_master = False
        self.async_join = AsyncMock()
        self.async_unjoin_me = AsyncMock()
        self.async_unjoin_all = AsyncMock()


class GroupTargetsTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.hass = type("Hass", (), {})()
        self.hass.config_entries = ConfigEntries()
        self.hass.services = Services()
        await async_setup(self.hass, {})
        self.master = Entity("media_player.master")
        self.client = Entity("media_player.client")
        self.hass.config_entries.players = [self.master, self.client]

    async def test_empty_unjoin_selects_nobody(self):
        await self.hass.services.call("unjoin", {"entity_id": []})
        self.master.async_unjoin_me.assert_not_awaited()
        self.client.async_unjoin_me.assert_not_awaited()

    async def test_empty_join_does_not_change_master(self):
        await self.hass.services.call(
            "join", {"master": self.master.entity_id, "entity_id": []}
        )
        self.master.async_join.assert_not_awaited()

    async def test_join_with_no_matching_clients_does_not_change_master(self):
        for target in ("none", "media_player.missing", self.master.entity_id):
            with self.subTest(target=target):
                self.master.async_join.reset_mock()
                await self.hass.services.call(
                    "join", {"master": self.master.entity_id, "entity_id": target}
                )
                self.master.async_join.assert_not_awaited()

    async def test_join_with_master_as_only_registered_entity_does_not_change_master(
        self,
    ):
        self.hass.config_entries.players = [self.master]
        await self.hass.services.call("join", {"master": self.master.entity_id})
        self.master.async_join.assert_not_awaited()

    async def test_omitted_join_targets_all_other_entities(self):
        await self.hass.services.call("join", {"master": self.master.entity_id})
        self.master.async_join.assert_awaited_once_with([self.client])

    async def test_omitted_unjoin_targets_all_entities(self):
        await self.hass.services.call("unjoin", {})
        self.master.async_unjoin_me.assert_awaited_once()
        self.client.async_unjoin_me.assert_awaited_once()

    async def test_all_join_targets_all_other_entities(self):
        await self.hass.services.call(
            "join", {"master": self.master.entity_id, "entity_id": "all"}
        )
        self.master.async_join.assert_awaited_once_with([self.client])

    async def test_all_unjoin_targets_all_entities(self):
        await self.hass.services.call("unjoin", {"entity_id": "all"})
        self.master.async_unjoin_me.assert_awaited_once()
        self.client.async_unjoin_me.assert_awaited_once()
