"""Tests for Linkplay A128 soundbars such as the SR-X40A."""

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.yamaha_soundbar import DOMAIN, get_players
from custom_components.yamaha_soundbar.a128.api import (
    SrX40aClient,
    SrX40aConnectionError,
)
from custom_components.yamaha_soundbar.diagnostics import (
    async_get_config_entry_diagnostics,
)
from custom_components.yamaha_soundbar.media_player import YamahaA128ModelError

HOST = "192.0.2.1"
PLAYER = "media_player.test_bar"
SPEAKER = {
    "connected": True,
    "paired": True,
    "power_info": True,
    "model_name": "Speaker",
    "fw_version": "1.0",
    "wifi_signal": -40,
}


class Soundbar:
    """Fake SR-X40A that answers at the request level."""

    def __init__(self):
        self.online = True
        self.accepts = True
        self.soundbar = True
        self.sound = {
            "powerSaving": True,
            "soundPath": "HDMI",
            "soundProgram": "ALL_MODE",
            "clearVoice": False,
            "bassExtension": True,
        }
        self.upnp = {"volume": "30", "mute": "0"}
        self.commands = []

    async def request(self, params):
        if not self.online:
            raise SrX40aConnectionError("offline")
        method = params["method"]
        if method == "getInfo":
            return {
                "uuid": "abc",
                "name": "Test bar",
                "fw_version": "1.8.010000",
                "essid": "secret",
            }
        if not self.soundbar:
            return {"status": "failed"}
        if method == "getSoundSetting":
            return {"soundSetting": dict(self.sound)}
        if method == "getAllplaySetting":
            return {
                "allplaySetting": {
                    "subwooferVolume": 2,
                    "surroundInfo": {
                        "surroundL": {**SPEAKER, "volume": -1},
                        "surroundR": {**SPEAKER, "volume": 1, "connected": False},
                        "subwoofer": SPEAKER,
                    },
                }
            }
        self.commands.append((method, json.loads(params["payload"])))
        return {"status": "ok" if self.accepts else "failed"}

    async def soap(self, service, action, args):
        if action == "SetVolume":
            self.upnp["volume"] = args["DesiredVolume"]
        return {
            "GetVolume": {"CurrentVolume": self.upnp["volume"]},
            "GetMute": {"CurrentMute": self.upnp["mute"]},
            "GetTransportInfo": {"CurrentTransportState": "STOPPED"},
        }.get(action, {})


@pytest.fixture
def soundbar():
    """Replace the network with a fake soundbar."""
    device = Soundbar()
    with (
        patch(
            "custom_components.yamaha_soundbar.config_flow.async_get_device_info",
            AsyncMock(side_effect=YamahaA128ModelError),
        ),
        patch.object(SrX40aClient, "_request", side_effect=device.request),
        patch.object(SrX40aClient, "_soap", side_effect=device.soap),
    ):
        yield device


@pytest.fixture
async def entry(hass, soundbar):
    """Load a config entry and unload it again."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Test bar",
        unique_id="abc",
        data={"host": HOST, "name": "Test bar", "uuid": "abc", "backend": "a128"},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    yield entry
    if entry.state is ConfigEntryState.LOADED:
        assert await hass.config_entries.async_unload(entry.entry_id)


async def call(hass, domain, service, entity_id, **data):
    """Call a Home Assistant action."""
    await hass.services.async_call(
        domain, service, {"entity_id": entity_id, **data}, blocking=True
    )


@pytest.mark.parametrize(
    ("source", "data"),
    [
        ("user", {"host": HOST}),
        ("zeroconf", SimpleNamespace(host=HOST)),
        ("ssdp", SimpleNamespace(ssdp_location=f"http://{HOST}:49152/description.xml")),
        ("import", {"host": HOST}),
    ],
)
async def test_setup_selects_a128_backend(hass, soundbar, source, data):
    """Create an A128 entry instead of pointing to another integration."""
    with patch(
        "custom_components.yamaha_soundbar.async_setup_entry", return_value=True
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": source}, data=data
        )
        if result["type"] is FlowResultType.FORM:
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"], {}
            )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Test bar"
    assert result["result"].unique_id == "abc"
    assert result["data"]["backend"] == "a128"


@pytest.mark.parametrize("problem", ["online", "soundbar"])
async def test_setup_rejects_other_a128_devices(hass, soundbar, problem):
    """Do not add a device that does not report Yamaha sound settings."""
    setattr(soundbar, problem, False)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}, data={"host": HOST}
    )
    assert result["errors"] == {"base": "cannot_connect"}
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "zeroconf"}, data=SimpleNamespace(host=HOST)
    )
    assert result["reason"] == "not_supported"


async def test_entities(hass, entry):
    """Create the entities of ha-yamaha-srx40a with their states."""
    player = hass.states.get(PLAYER)
    assert player.state == "on"
    assert player.attributes["source"] == "HDMI"
    assert player.attributes["volume_level"] == 0.3
    registry = er.async_get(hass)
    states = {
        item.unique_id: hass.states.get(item.entity_id).state
        for item in er.async_entries_for_config_entry(registry, entry.entry_id)
    }
    assert states == {
        "abc_media_player": "on",
        "abc_clear_voice": "off",
        "abc_bass_extension": "on",
        "abc_sound_program": "all_mode",
        "abc_subwoofer_volume": "2.0",
        "abc_surround_left_volume": "-1.0",
        "abc_surround_right_volume": "1.0",
        "abc_subwoofer_connection": "on",
        "abc_surround_left_connection": "on",
        "abc_surround_right_connection": "off",
    }


async def test_commands(hass, entry, soundbar):
    """Send the commands that the Yamaha app uses."""
    await call(hass, "media_player", "turn_off", PLAYER)
    assert hass.states.get(PLAYER).state == "off"
    await call(hass, "media_player", "select_source", PLAYER, source="TV")
    await call(hass, "media_player", "volume_set", PLAYER, volume_level=0.42)
    await call(hass, "switch", "turn_on", "switch.test_bar_clear_voice")
    await call(
        hass,
        "select",
        "select_option",
        "select.test_bar_sound_program",
        option="all_mode",
    )
    await call(
        hass, "number", "set_value", "number.test_bar_subwoofer_volume", value=-3
    )
    assert soundbar.commands == [
        ("setPowerSaving", {"powerSaving": "0"}),
        ("setSoundPath", {"soundPath": "TV"}),
        ("setClearVoice", {"clearVoice": "1"}),
        ("setSoundProgram", {"soundProgram": "ALL MODE"}),
        ("setSubwooferVolume", {"subwooferVolume": "-3"}),
    ]
    assert soundbar.upnp["volume"] == "42"


async def test_rejected_command_raises(hass, entry, soundbar):
    """Report a command that the soundbar did not confirm."""
    soundbar.accepts = False
    with pytest.raises(HomeAssistantError):
        await call(hass, "switch", "turn_on", "switch.test_bar_clear_voice")
    assert hass.states.get("switch.test_bar_clear_voice").state == "off"


async def test_offline_and_recovery(hass, entry, soundbar):
    """Become unavailable while offline and recover with the next poll."""
    soundbar.online = False
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(PLAYER).state == "unavailable"
    soundbar.online = True
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(PLAYER).state == "on"


async def test_a118_actions_skip_a128(hass, entry, soundbar):
    """Keep the A118 actions away from an A128 soundbar."""
    assert get_players(hass) == []
    await call(hass, DOMAIN, "sound_settings", PLAYER, clear_voice=True)
    assert soundbar.commands == []


async def test_options_add_and_remove_extra_entities(hass, entry):
    """Offer only the option that applies to A128 soundbars."""
    for enabled in (True, False):
        form = await hass.config_entries.options.async_init(entry.entry_id)
        assert form["step_id"] == "a128"
        result = await hass.config_entries.options.async_configure(
            form["flow_id"], {"extra_entities": enabled}
        )
        assert result["type"] is FlowResultType.CREATE_ENTRY
        await hass.async_block_till_done()
        for entity_id in (
            "switch.test_bar_power",
            "number.test_bar_volume",
            "select.test_bar_source",
        ):
            assert (hass.states.get(entity_id) is not None) is enabled


async def test_diagnostics_leave_out_private_values(hass, entry):
    """Report the firmware and settings without identifying the user."""
    result = await async_get_config_entry_diagnostics(hass, entry)
    text = json.dumps(result)
    assert "secret" not in text
    assert HOST not in text
    assert result["device"]["fw_version"] == "1.8.010000"
    assert result["state"]["source"] == "hdmi"
