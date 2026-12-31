"""Tests for snapshots, commands, cover art and source filtering."""

import logging
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest
from homeassistant.components.media_player import MediaPlayerState
from homeassistant.core import Context
from homeassistant.exceptions import Unauthorized
from homeassistant.util.dt import utcnow
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.yamaha_soundbar import DOMAIN
from custom_components.yamaha_soundbar.media_player import (
    LASTFM_API_BASE,
    YamahaDevice,
)

MODULE = "custom_components.yamaha_soundbar.media_player"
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


@pytest.fixture
async def bar(hass):
    """Set up a soundbar that records its commands."""
    status = dict(STATUS)
    commands = []

    async def call(self, cmd, jsn):
        commands.append(cmd)
        if cmd == "getPlayerStatus":
            return dict(status)
        if cmd == "YAMAHA_DATA_GET":
            return {"Model name": "YAS-109", "power saving": "1", "mute": "0"}
        return "OK" if cmd.startswith("setPlayerCmd:") else False

    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="abc",
        data={"host": "192.0.2.1", "name": "Test bar", "uuid": "abc"},
        options={"source_ignore": ["optical", "Apple TV"], "sources": SOURCES},
    )
    entry.add_to_hass(hass)
    with patch.object(YamahaDevice, "async_call_yamaha_httpapi", call):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        yield entry.runtime_data.player, status, commands


SOURCES = {"HDMI": "Apple TV", "optical": "TV", "bluetooth": "Bluetooth"}


async def refresh(player):
    """Update the player without waiting for its timers."""
    player._idletime_updated_at = utcnow() - timedelta(minutes=1)
    player._sound_statdata_updated_at = None
    await player.async_update()


async def test_ignored_sources_are_hidden(bar):
    """Hide sources by key or by label."""
    player, _, _ = bar
    assert player.source_list == ["Bluetooth"]


async def test_spotify_snapshot_leaves_presets_alone(bar):
    """Stop Spotify and restore the volume without touching presets."""
    player, _, commands = bar
    player._upnp_device = Mock()
    player._playing_spotify = True
    player._state = MediaPlayerState.PLAYING
    player._volume = 30
    commands.clear()

    await player.async_snapshot(False)
    player._upnp_device.service.assert_not_called()
    assert commands == ["setPlayerCmd:stop"]

    await player.async_restore()
    assert "setPlayerCmd:vol:30" in commands
    assert not [cmd for cmd in commands if "MCUKeyShortClick" in cmd]
    assert not [cmd for cmd in commands if "seek" in cmd]


async def test_seek_is_logged(bar, caplog):
    """Log the requested position when seeking."""
    player, _, commands = bar
    player._duration = 60
    commands.clear()
    with caplog.at_level(logging.DEBUG, logger=MODULE):
        await player.async_media_seek(5)
    assert "DUR: 60 POS: 5" in caplog.text
    assert "setPlayerCmd:seek:5" in commands


async def test_web_playlist_metadata_is_loaded(bar):
    """Load Tidal and Deezer track details."""
    player, status, _ = bar
    status.update({"mode": "10", "status": "play"})
    player._media_uri = "https://sp.audio.tidal.com/track"
    with patch.object(player, "async_update_via_upnp", AsyncMock()) as update:
        await refresh(player)
    update.assert_awaited_once()


@pytest.mark.parametrize(("key", "calls"), [("", 0), (None, 0), ("key", 1)])
async def test_cover_art_needs_a_key(bar, key, calls):
    """Only contact Last.fm when a key is set."""
    player, status, _ = bar
    status.update({"mode": "10", "status": "play"})
    player._lastfm_api_key = key
    with (
        patch.object(
            player, "async_is_playing_new_track", AsyncMock(return_value=True)
        ),
        patch.object(player, "async_get_lastfm_coverart", AsyncMock()) as lookup,
    ):
        await refresh(player)
    assert lookup.await_count == calls


@pytest.mark.parametrize("data", [False, {}, {"track": {"album": {"image": []}}}])
async def test_missing_cover_art_does_not_raise(data):
    """Clear the image when Last.fm has nothing usable."""
    player = SimpleNamespace(
        _media_title="Song",
        _media_artist="Artist",
        _media_image_url="old",
        call_update_lastfm=AsyncMock(return_value=data),
    )
    await YamahaDevice.async_get_lastfm_coverart(player)
    assert player._media_image_url is None


async def test_lastfm_key_is_encrypted_and_not_logged(hass, caplog):
    """Use HTTPS and keep the key out of error messages."""
    assert LASTFM_API_BASE.startswith("https://")

    class Failed:
        status = 403

        def __repr__(self):
            return "<ClientResponse(https://example.com/?api_key=secret-key)>"

    player = SimpleNamespace(hass=hass, _name="Test", _lastfm_api_key="secret-key")
    session = SimpleNamespace(get=AsyncMock(return_value=Failed()))
    with patch(f"{MODULE}.async_get_clientsession", return_value=session):
        assert (
            await YamahaDevice.call_update_lastfm(player, "track.getInfo", "x") is False
        )
    assert "403" in caplog.text
    assert "secret-key" not in caplog.text


async def test_command_action_requires_admin(hass, bar, hass_read_only_user):
    """Refuse device commands from regular users."""
    player, _, _ = bar
    data = {"entity_id": player.entity_id, "command": "TimeSync"}
    with patch.object(player, "async_execute_command", AsyncMock()) as execute:
        with pytest.raises(Unauthorized):
            await hass.services.async_call(
                DOMAIN,
                "command",
                data,
                blocking=True,
                context=Context(user_id=hass_read_only_user.id),
            )
        execute.assert_not_awaited()
        await hass.services.async_call(DOMAIN, "command", data, blocking=True)
        execute.assert_awaited_once()


@pytest.mark.parametrize("reply", ["OK", False])
async def test_new_wifi_key_is_shown_but_not_logged(hass, caplog, reply):
    """Show the new key in the notification only."""
    caplog.set_level(logging.DEBUG)
    call = AsyncMock(return_value=reply)
    player = SimpleNamespace(
        hass=hass, entity_id="media_player.test", async_call_yamaha_httpapi=call
    )
    with patch(f"{MODULE}.persistent_notification.async_create") as notify:
        await YamahaDevice.async_execute_command(player, "SetRandomWifiKey", False)
    key = call.await_args.args[0].rsplit(":", 1)[1]
    assert key in notify.call_args.args[1]
    assert "SetRandomWifiKey" in caplog.text
    assert key not in caplog.text


@pytest.mark.parametrize("status", [200, 500])
async def test_wifi_key_is_masked_in_request_logs(hass, caplog, status):
    """Mask the key whether or not the request succeeds."""
    caplog.set_level(logging.DEBUG)

    class Reply:
        def __init__(self):
            self.status = status

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def text(self):
            return "OK"

        def __repr__(self):
            return "<ClientResponse(setNetwork:1:SecretWifiKey)>"

    player = SimpleNamespace(
        hass=hass, _name="Test", _host="192.0.2.1", _first_update=False
    )
    session = SimpleNamespace(get=Mock(return_value=Reply()))
    with (
        patch(f"{MODULE}.async_get_clientsession", return_value=session),
        patch(f"{MODULE}._async_get_device_ssl_context", AsyncMock()),
    ):
        await YamahaDevice.async_call_yamaha_httpapi(
            player, "setNetwork:1:SecretWifiKey", None
        )
    assert "setNetwork:***" in caplog.text
    assert "SecretWifiKey" not in caplog.text
