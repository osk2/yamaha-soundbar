"""Tests for the switch, number and select controls."""

import json
from unittest.mock import AsyncMock, patch
from urllib.parse import unquote

import pytest
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.yamaha_soundbar import DOMAIN, get_players
from custom_components.yamaha_soundbar.media_player import YamahaDevice

SOUND = {
    "power saving": "0",
    "mute": "0",
    "subwoofer volume": "4",
    "sound program": "music",
    "3D surround": "0",
    "clear voice": "1",
    "bass extension": "1",
}
PREFIX = "yamaha_media_abc"


@pytest.fixture
async def bar(hass):
    """Set up a soundbar whose settings live in a dictionary."""
    device = dict(SOUND)

    async def call(self, cmd, jsn):
        if cmd.startswith("YAMAHA_DATA_SET:"):
            device.update(json.loads(unquote(cmd.split(":", 1)[1])))
            return "OK"
        return dict(device)

    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="abc",
        data={"host": "192.0.2.1", "name": "Test bar", "uuid": "abc"},
    )
    entry.add_to_hass(hass)
    with (
        patch.object(YamahaDevice, "async_poll", AsyncMock()),
        patch.object(YamahaDevice, "async_call_yamaha_httpapi", call),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        player = entry.runtime_data.player
        player._sound_statdata = dict(SOUND)
        player.coordinator.async_update_listeners()
        await hass.async_block_till_done()
        yield player, device, entry


def entity_id(hass, domain, key):
    """Look up a control by its unique ID."""
    found = er.async_get(hass).async_get_entity_id(domain, DOMAIN, f"{PREFIX}_{key}")
    assert found
    return found


async def test_controls_follow_player(hass, bar):
    """Show the values the player already polls."""
    player, _, entry = bar
    expected = {
        ("switch", "clear_voice"): "on",
        ("switch", "surround"): "off",
        ("switch", "bass_extension"): "on",
        ("switch", "mute"): "off",
        ("number", "subwoofer_volume"): "4",
        ("select", "sound_program"): "music",
    }
    for (domain, key), state in expected.items():
        assert hass.states.get(entity_id(hass, domain, key)).state == state

    player._sound_statdata = {**SOUND, "clear voice": "0"}
    player.coordinator.async_update_listeners()
    await hass.async_block_till_done()
    assert hass.states.get(entity_id(hass, "switch", "clear_voice")).state == "off"

    devices = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    assert len(devices) == 1


@pytest.mark.parametrize(
    ("domain", "service", "key", "data", "data_key", "raw", "state"),
    [
        ("switch", "turn_on", "surround", {}, "3D surround", "1", "on"),
        ("switch", "turn_off", "clear_voice", {}, "clear voice", "0", "off"),
        ("switch", "turn_on", "mute", {}, "mute", "1", "on"),
        (
            "number",
            "set_value",
            "subwoofer_volume",
            {"value": -2},
            "subwoofer volume",
            "-2",
            "-2",
        ),
        (
            "select",
            "select_option",
            "sound_program",
            {"option": "tv program"},
            "sound program",
            "tv program",
            "tv program",
        ),
    ],
)
async def test_controls_change_device(
    hass, bar, domain, service, key, data, data_key, raw, state
):
    """Send a change and show the confirmed value."""
    _, device, _ = bar
    target = entity_id(hass, domain, key)
    await hass.services.async_call(
        domain, service, {"entity_id": target, **data}, blocking=True
    )
    await hass.async_block_till_done()
    assert device[data_key] == raw
    assert hass.states.get(target).state == state


async def test_rejected_change_raises(hass, bar):
    """Report a change the soundbar did not accept."""
    with (
        patch.object(YamahaDevice, "async_set_sound", AsyncMock()),
        pytest.raises(HomeAssistantError),
    ):
        await hass.services.async_call(
            "switch",
            "turn_on",
            {"entity_id": entity_id(hass, "switch", "surround")},
            blocking=True,
        )


async def test_input_source(hass, bar):
    """Use the player's source list and selection."""
    player, _, _ = bar
    target = entity_id(hass, "select", "input_source")
    assert hass.states.get(target).attributes["options"] == player.source_list
    with patch.object(YamahaDevice, "async_select_source", AsyncMock()) as select:
        await hass.services.async_call(
            "select",
            "select_option",
            {"entity_id": target, "option": "HDMI"},
            blocking=True,
        )
    select.assert_awaited_once_with("HDMI")


async def test_missing_setting_is_unavailable(hass, bar):
    """Only the setting a model does not report becomes unavailable."""
    player, _, _ = bar
    player._sound_statdata = {k: v for k, v in SOUND.items() if k != "3D surround"}
    player.coordinator.async_update_listeners()
    await hass.async_block_till_done()
    surround = hass.states.get(entity_id(hass, "switch", "surround"))
    voice = hass.states.get(entity_id(hass, "switch", "clear_voice"))
    assert (surround.state, voice.state) == (STATE_UNAVAILABLE, "on")


async def test_unload_removes_player(hass, bar):
    """Unload every platform."""
    player, _, entry = bar
    coordinator = player.coordinator
    assert get_players(hass) == [player]
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert coordinator.player is None
    assert get_players(hass) == []
