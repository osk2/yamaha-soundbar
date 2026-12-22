"""Tests for power state and commands."""

import json
from datetime import timedelta
from unittest.mock import patch
from urllib.parse import unquote

import pytest
from homeassistant.components.media_player import MediaPlayerState
from homeassistant.util.dt import utcnow
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.yamaha_soundbar import DOMAIN
from custom_components.yamaha_soundbar.media_player import YamahaDevice, _is_standby

STATUS = {
    "type": "0",
    "ch": "0",
    "mode": "0",
    "loop": "0",
    "eq": "0",
    "status": "stop",
    "curpos": "0",
    "totlen": "0",
    "plicount": "0",
    "plicurr": "0",
    "vol": "60",
    "mute": "0",
}
MODELS = [
    ("YAS-109", "1", "0"),
    ("ATS-1090", "1", "0"),
    ("YAS-209", "1", "0"),
    ("ATS-2090", "1", "0"),
]


@pytest.fixture
async def bar(hass):
    """Set up a soundbar backed by editable responses."""
    status = dict(STATUS)
    sound = {"Model name": "YAS-109", "power saving": "0", "mute": "0"}

    async def call(self, cmd, jsn):
        if cmd.startswith("YAMAHA_DATA_SET:"):
            sound.update(json.loads(unquote(cmd.split(":", 1)[1])))
            return "OK"
        if cmd == "YAMAHA_DATA_GET":
            return dict(sound)
        if cmd == "getPlayerStatus":
            return dict(status)
        if cmd.startswith("setPlayerCmd:switchmode:"):
            target = cmd.split(":", 2)[2]
            mode = {"bluetooth": "41", "optical": "43", "HDMI": "49"}.get(target, "0")
            status["mode"] = mode
            sound["power saving"] = "1"
            return "OK"
        if cmd.startswith("setPlayerCmd:play:"):
            status["mode"] = "10"
            status["status"] = "play"
            sound["power saving"] = "1"
            return "OK"
        return False

    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="abc",
        data={"host": "192.0.2.1", "name": "Test bar", "uuid": "abc"},
    )
    entry.add_to_hass(hass)
    with patch.object(YamahaDevice, "async_call_yamaha_httpapi", call):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        player = hass.data[DOMAIN].players[entry.entry_id]
        yield player, status, sound


async def refresh(player):
    """Update the player without waiting for its refresh and idle timers."""
    player._idletime_updated_at = utcnow() - timedelta(minutes=1)
    player._sound_statdata_updated_at = None
    await player.async_update()


@pytest.mark.parametrize(("model", "on", "standby"), MODELS)
async def test_power_commands_and_state(hass, bar, model, on, standby):
    """Use the value that matches the model."""
    player, _, sound = bar
    sound.update({"Model name": model, "power saving": standby})
    await refresh(player)
    assert player.state == MediaPlayerState.OFF

    for service, value, is_off in (
        ("turn_on", on, False),
        ("turn_off", standby, True),
        ("toggle", on, False),
        ("toggle", standby, True),
    ):
        await hass.services.async_call(
            "media_player", service, {"entity_id": player.entity_id}, blocking=True
        )
        assert sound["power saving"] == value
        await refresh(player)
        assert (player.state == MediaPlayerState.OFF) is is_off


@pytest.mark.parametrize("mode", ["0", "10", "41", "43", "49"])
async def test_standby_wins_over_selected_input(bar, mode):
    """A selected input must not look active while the soundbar is off."""
    player, status, sound = bar
    status["mode"] = mode
    await refresh(player)
    assert player.state == MediaPlayerState.OFF

    sound["power saving"] = "1"
    await refresh(player)
    assert player.state != MediaPlayerState.OFF


@pytest.mark.parametrize("status_value", ["play", "load", "pause"])
@pytest.mark.parametrize("mode", ["0", "10", "41"])
async def test_standby_wins_over_player_status(bar, mode, status_value):
    """Standby must show as off whatever the player status is."""
    player, status, sound = bar
    status["mode"] = mode
    status["status"] = status_value
    sound["power saving"] = "0"
    await refresh(player)
    assert player.state == MediaPlayerState.OFF

    sound["power saving"] = "1"
    await refresh(player)
    assert player.state != MediaPlayerState.OFF


async def test_first_update_without_device_details(hass):
    """An idle soundbar must not fail when its details are unavailable."""

    async def call(self, cmd, jsn):
        if cmd == "getPlayerStatus":
            return dict(STATUS)
        # Device details (YAMAHA_DATA_GET) and everything else fail.
        return False

    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="abc",
        data={"host": "192.0.2.1", "name": "Test bar", "uuid": "abc"},
    )
    entry.add_to_hass(hass)
    with patch.object(YamahaDevice, "async_call_yamaha_httpapi", call):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        player = hass.data[DOMAIN].players[entry.entry_id]
        assert player._idletime_updated_at is not None

        player._idletime_updated_at = utcnow() - timedelta(minutes=1)
        player._sound_statdata_updated_at = None
        await player.async_update()

    assert player._sound_statdata == {}
    assert player.state == MediaPlayerState.IDLE


@pytest.mark.parametrize("data", [{}, {"power saving": "unknown"}])
def test_missing_power_value_is_not_standby(data):
    """Do not report off when the soundbar does not say so."""
    assert _is_standby(data) is False


@pytest.mark.parametrize(
    ("mode", "status_value"),
    [
        ("41", "stop"),
        ("43", "stop"),
        ("10", "play"),
    ],
)
async def test_yas_209_active_keeps_volume_level(hass, bar, mode, status_value):
    """An active YAS-209 must not be forced off or lose volume_level."""
    player, status, sound = bar
    sound.update({"Model name": "YAS-209", "power saving": "1"})
    status.update({"mode": mode, "status": status_value})
    await refresh(player)
    player.async_write_ha_state()
    await hass.async_block_till_done()

    assert player.state == MediaPlayerState.PLAYING
    state = hass.states.get(player.entity_id)
    assert state.state == MediaPlayerState.PLAYING
    assert state.attributes["volume_level"] == 0.6


async def test_select_source_refreshes_stale_standby_state(hass, bar):
    """Switching source from standby must bypass stale cached sound data."""
    player, _, sound = bar
    sound.update({"Model name": "YAS-209", "power saving": "0"})
    await refresh(player)
    assert player.state == MediaPlayerState.OFF

    player._sound_statdata_updated_at = utcnow()
    await hass.services.async_call(
        "media_player",
        "select_source",
        {"entity_id": player.entity_id, "source": "Bluetooth"},
        blocking=True,
    )
    await hass.async_block_till_done()

    state = hass.states.get(player.entity_id)
    assert state.state == MediaPlayerState.PLAYING
    assert "volume_level" in state.attributes


async def test_play_media_refreshes_stale_standby_state(hass, bar):
    """Starting media from standby must bypass stale cached sound data."""
    player, _, sound = bar
    sound.update({"Model name": "YAS-209", "power saving": "0"})
    await refresh(player)
    assert player.state == MediaPlayerState.OFF

    player._icecast_meta = "Off"
    player._sound_statdata_updated_at = utcnow()

    async def no_redirect(self, url):
        return url

    with patch.object(YamahaDevice, "async_detect_stream_url_redirection", no_redirect):
        await hass.services.async_call(
            "media_player",
            "play_media",
            {
                "entity_id": player.entity_id,
                "media_content_type": "music",
                "media_content_id": "http://example.com/stream.mp3",
            },
            blocking=True,
        )
    await player.async_update()
    player.async_write_ha_state()
    await hass.async_block_till_done()

    state = hass.states.get(player.entity_id)
    assert player.state == MediaPlayerState.PLAYING
    assert "volume_level" in state.attributes
