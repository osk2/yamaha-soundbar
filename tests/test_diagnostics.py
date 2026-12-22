"""Tests for the diagnostics download and command messages."""

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.yamaha_soundbar import DOMAIN
from custom_components.yamaha_soundbar.diagnostics import (
    async_get_config_entry_diagnostics,
)
from custom_components.yamaha_soundbar.media_player import (
    YamahaDevice,
    YamahaDeviceConnectionError,
)

MODULE = "custom_components.yamaha_soundbar"
INFO = f"{MODULE}.diagnostics.async_get_device_info"


def add_entry(hass):
    """Add an entry whose private values all contain the word secret."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="secret title",
        data={"host": "secret-host", "name": "secret name", "uuid": "secret-uuid"},
        options={
            "lastfm_api_key": "secret-key",
            "sources": {"http://user:secret@radio.example": "secret radio"},
            "common_sources": {"http://secret.example": "x"},
            "volume_step": 5,
        },
    )
    entry.add_to_hass(hass)
    return entry


async def test_diagnostics_leave_out_private_values(hass):
    """Keep useful fields and drop everything that identifies the user."""
    entry = add_entry(hass)
    player = SimpleNamespace(
        state="playing",
        _player_statdata={"mode": "10", "Title": "secret", "uri": "secret"},
        _sound_statdata={"power saving": "0", "unknown": "secret"},
    )
    entry.runtime_data = SimpleNamespace(player=player)
    info = {"firmware": "3.6", "MAC": "secret", "essid": "secret", "uuid": "secret"}
    with patch(INFO, AsyncMock(return_value=info)):
        result = await async_get_config_entry_diagnostics(hass, entry)

    assert "secret" not in json.dumps(result)
    assert result["device"] == {"firmware": "3.6"}
    assert result["entry"]["options"]["volume_step"] == 5
    assert result["media_player"] == {
        "enabled": True,
        "state": "playing",
        "status": {"mode": "10"},
        "sound": {"power saving": "0"},
    }


async def test_diagnostics_when_device_is_offline(hass):
    """Still produce a file when the soundbar does not answer."""
    entry = add_entry(hass)
    with patch(INFO, AsyncMock(side_effect=YamahaDeviceConnectionError)):
        result = await async_get_config_entry_diagnostics(hass, entry)
    assert result["device"] == {"error": "YamahaDeviceConnectionError"}
    assert result["media_player"] is None


async def test_diagnostics_when_player_is_disabled(hass):
    """Say that the media player is disabled."""
    entry = add_entry(hass)
    entry.runtime_data = SimpleNamespace(player=None)
    with patch(INFO, AsyncMock(return_value={})):
        result = await async_get_config_entry_diagnostics(hass, entry)
    assert result["media_player"] == {"enabled": False}


async def test_command_without_name_reports_problem(hass):
    """An empty name used to fail on an unassigned variable."""
    player = SimpleNamespace(hass=hass, entity_id="media_player.test")
    for command in ("SetApSSIDName:", "WriteDeviceNameToUnit:"):
        with patch(
            f"{MODULE}.media_player.persistent_notification.async_create"
        ) as create:
            await YamahaDevice.async_execute_command(player, command, True)
        assert "not specified correctly" in create.call_args.args[1]
