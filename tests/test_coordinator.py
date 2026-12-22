"""Tests for the coordinator shared by all entities of a config entry."""

import json
from datetime import timedelta
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.helpers import entity_registry as er
from homeassistant.util.dt import utcnow
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.yamaha_soundbar import DOMAIN, get_players
from custom_components.yamaha_soundbar.media_player import YamahaDevice

STATUS = {
    "type": "0",
    "mode": "0",
    "loop": "0",
    "eq": "0",
    "status": "stop",
    "curpos": "0",
    "totlen": "0",
    "vol": "60",
    "mute": "0",
}
SOUND = {
    "power saving": "1",
    "mute": "0",
    "subwoofer volume": "4",
    "sound program": "music",
    "3D surround": "0",
    "clear voice": "1",
    "bass extension": "1",
}
ENTITY_COUNT = 8


class Soundbar:
    """Fake soundbar that counts its status requests."""

    def __init__(self):
        self.online = True
        self.status = dict(STATUS)
        self.sound = dict(SOUND)
        self.polls = 0

    async def answer(self, cmd):
        if cmd == "getPlayerStatus":
            self.polls += 1
        if not self.online:
            return False
        if cmd == "getPlayerStatus":
            return dict(self.status)
        if cmd == "YAMAHA_DATA_GET":
            return dict(self.sound)
        if cmd.startswith("setPlayerCmd:vol:"):
            self.status["vol"] = cmd.rsplit(":", 1)[1]
            return "OK"
        if cmd.startswith("setPlayerCmd:"):
            return "OK"
        return False


def add_entry(hass, unique_id="abc"):
    """Add a config entry for a soundbar."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Test bar",
        unique_id=unique_id,
        data={"host": "192.0.2.1", "name": "Test bar", "uuid": unique_id},
    )
    entry.add_to_hass(hass)
    return entry


@pytest.fixture
async def bar(hass):
    """Set up a soundbar and complete its first poll."""
    device = Soundbar()

    async def call(self, cmd, jsn):
        return await device.answer(cmd)

    entry = add_entry(hass)
    with patch.object(YamahaDevice, "async_call_yamaha_httpapi", call):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
        device.polls = 0
        yield entry, device
        await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


def states(hass, entry):
    """Return the state of every entity of the entry."""
    entities = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    assert len(entities) == ENTITY_COUNT
    return {entity.entity_id: hass.states.get(entity.entity_id) for entity in entities}


async def test_one_scheduled_poll_updates_all_entities(hass, bar):
    """The timer polls once, whatever the number of entities."""
    entry, device = bar
    device.status["vol"] = "25"
    device.sound["clear voice"] = "0"
    player = entry.runtime_data.player
    player._sound_statdata_updated_at = None

    async_fire_time_changed(hass, utcnow() + timedelta(seconds=5))
    await hass.async_block_till_done()

    assert device.polls == 1
    current = states(hass, entry)
    assert current[player.entity_id].attributes["volume_level"] == 0.25
    voice = er.async_get(hass).async_get_entity_id(
        "switch", DOMAIN, f"{player.unique_id}_clear_voice"
    )
    assert current[voice].state == "off"
    assert DOMAIN not in hass.data


@pytest.mark.parametrize("online", [True, False])
async def test_setup_polls_before_the_first_interval(hass, online):
    """Entities reflect the soundbar as soon as the entry is set up."""
    device = Soundbar()
    device.online = online

    async def call(self, cmd, jsn):
        return await device.answer(cmd)

    entry = add_entry(hass)
    with patch.object(YamahaDevice, "async_call_yamaha_httpapi", call):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        assert device.polls == 1
        unavailable = {
            state.state == STATE_UNAVAILABLE for state in states(hass, entry).values()
        }
        assert unavailable == {not online}
        await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


async def test_failure_and_recovery(hass, bar):
    """All entities follow the connection to the soundbar."""
    entry, device = bar
    coordinator = entry.runtime_data
    assert coordinator.last_update_success
    before = {
        entity_id: state.state for entity_id, state in states(hass, entry).items()
    }
    assert STATE_UNAVAILABLE not in before.values()

    device.online = False
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert not coordinator.last_update_success
    offline = states(hass, entry)
    assert {state.state for state in offline.values()} == {STATE_UNAVAILABLE}
    # The player has always kept its attributes while offline.
    assert "source_list" in offline[coordinator.player.entity_id].attributes

    device.online = True
    # Skip the 20 second pause between attempts to reach an offline soundbar.
    coordinator.player._unav_throttle = False
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert coordinator.last_update_success
    after = {entity_id: state.state for entity_id, state in states(hass, entry).items()}
    assert STATE_UNAVAILABLE not in after.values()


async def test_command_refreshes_before_the_call_returns(hass, bar):
    """A service call still ends with one refresh, as it did with polling."""
    entry, device = bar
    player = entry.runtime_data.player
    await hass.services.async_call(
        "media_player",
        "volume_set",
        {"entity_id": player.entity_id, "volume_level": 0.3},
        blocking=True,
    )
    assert device.polls == 1
    assert hass.states.get(player.entity_id).attributes["volume_level"] == 0.3


async def test_nested_command_refreshes_once(hass, bar):
    """Toggle runs turn_off, which must not refresh a second time."""
    entry, device = bar
    player = entry.runtime_data.player
    with patch.object(YamahaDevice, "async_set_sound", AsyncMock()):
        await player.async_toggle()
    assert device.polls == 1
    assert not player._command_tasks


async def test_command_run_by_poll_does_not_poll_again(hass, bar):
    """A poll that sends a command must not wait for another poll."""
    entry, device = bar
    player = entry.runtime_data.player
    original = YamahaDevice.async_poll

    async def poll(self):
        await original(self)
        await self.async_set_volume_level(0.4)

    with patch.object(YamahaDevice, "async_poll", poll):
        await entry.runtime_data.async_refresh()
    assert device.polls == 1
    assert device.status["vol"] == "40"
    assert not player._command_tasks


async def test_disabled_player_is_not_polled(hass):
    """Without its media player an entry has no controls and no polling."""
    entry = add_entry(hass)
    er.async_get(hass).async_get_or_create(
        "media_player",
        DOMAIN,
        "yamaha_media_abc",
        config_entry=entry,
        disabled_by=er.RegistryEntryDisabler.USER,
    )
    with patch.object(YamahaDevice, "async_poll", AsyncMock()) as poll:
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        async_fire_time_changed(hass, utcnow() + timedelta(seconds=5))
        await hass.async_block_till_done()
    poll.assert_not_awaited()
    assert entry.runtime_data.player is None
    assert get_players(hass) == []
    assert not hass.states.async_all()


async def test_each_entry_has_its_own_coordinator(hass):
    """Service targets come from the loaded entries."""
    entries = [add_entry(hass, unique_id) for unique_id in ("one", "two")]
    with patch.object(YamahaDevice, "async_poll", AsyncMock()):
        # The first setup of a domain sets up all of its entries.
        assert await hass.config_entries.async_setup(entries[0].entry_id)
        await hass.async_block_till_done()
        assert [entry.state for entry in entries] == [ConfigEntryState.LOADED] * 2
        players = [entry.runtime_data.player for entry in entries]
        assert players[0] is not players[1]
        assert get_players(hass) == players

        assert await hass.config_entries.async_unload(entries[0].entry_id)
        await hass.async_block_till_done()
        assert get_players(hass) == [players[1]]


def test_every_control_has_an_icon():
    """Every translated control also has an icon."""
    folder = Path(__file__).parents[1] / "custom_components/yamaha_soundbar"
    icons = json.loads((folder / "icons.json").read_text())["entity"]
    names = json.loads((folder / "translations/en.json").read_text())["entity"]
    assert {key: set(value) for key, value in icons.items()} == {
        key: set(value) for key, value in names.items()
    }
