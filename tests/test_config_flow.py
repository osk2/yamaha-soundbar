"""Tests for setup, discovery and options."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest
import voluptuous as vol
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.yamaha_soundbar import DOMAIN, media_player
from custom_components.yamaha_soundbar.config_flow import YamahaSoundbarOptionsFlow
from custom_components.yamaha_soundbar.media_player import (
    YamahaDeviceConnectionError,
    YamahaUnsupportedModelError,
)

HOST = "192.0.2.1"
INFO = {
    "uuid": "abc",
    "DeviceName": "Test bar",
    "project": "YAS_109",
    "yamaha_model_name": "YAS_109",
}
SSDP = SimpleNamespace(ssdp_location=f"http://{HOST}:49152/description.xml")
ZEROCONF = SimpleNamespace(host=HOST)


@pytest.fixture(autouse=True)
def skip_entry_setup():
    """Keep created entries from contacting a device."""
    with patch(
        "custom_components.yamaha_soundbar.async_setup_entry", return_value=True
    ):
        yield


async def start(hass, source, data, **device):
    """Start a flow with a fixed device response."""
    with patch(
        "custom_components.yamaha_soundbar.config_flow.async_get_device_info",
        AsyncMock(**device),
    ):
        return await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": source}, data=data
        )


async def test_user_setup_creates_entry(hass):
    """Set up a supported soundbar by address."""
    result = await start(hass, "user", {"host": HOST}, return_value=INFO)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Test bar"


async def test_user_setup_explains_unsupported_model(hass):
    """Point A128 owners to the other integration."""
    result = await start(
        hass, "user", {"host": HOST}, side_effect=YamahaUnsupportedModelError
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "unsupported_model"
    assert "ha-yamaha-srx40a" in result["description_placeholders"]["url"]


async def test_user_setup_connection_error(hass):
    """Let the user correct the address."""
    result = await start(
        hass, "user", {"host": HOST}, side_effect=YamahaDeviceConnectionError
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}


@pytest.mark.parametrize(("source", "data"), [("ssdp", SSDP), ("zeroconf", ZEROCONF)])
async def test_discovery_confirms_then_creates_entry(hass, source, data):
    """Offer a discovered Yamaha soundbar."""
    result = await start(hass, source, data, return_value=INFO)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["host"] == HOST


@pytest.mark.parametrize(("source", "data"), [("ssdp", SSDP), ("zeroconf", ZEROCONF)])
@pytest.mark.parametrize(
    "device",
    [
        {"return_value": {"uuid": "abc", "project": "WiiM_Pro"}},
        {"side_effect": YamahaUnsupportedModelError},
        {"side_effect": YamahaDeviceConnectionError},
    ],
)
async def test_discovery_ignores_other_devices(hass, source, data, device):
    """Do not offer other LinkPlay speakers or unsupported models."""
    result = await start(hass, source, data, **device)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "not_supported"


async def test_discovery_updates_known_device(hass):
    """Follow a configured soundbar to a new address."""
    entry = MockConfigEntry(domain=DOMAIN, unique_id="abc", data={"host": "192.0.2.9"})
    entry.add_to_hass(hass)
    result = await start(hass, "ssdp", SSDP, return_value=INFO)
    assert result["reason"] == "already_configured"
    assert entry.data["host"] == HOST


class Reply:
    """Minimal HTTP response."""

    def __init__(self, status):
        self.status = status

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None


@pytest.mark.parametrize(
    ("a128_status", "error"),
    [(200, YamahaUnsupportedModelError), (404, YamahaDeviceConnectionError)],
)
async def test_a128_detection(hass, a128_status, error):
    """Tell an A128 soundbar apart from an unrelated web server."""
    session = SimpleNamespace(get=Mock(side_effect=[Reply(404), Reply(a128_status)]))
    with (
        patch.object(media_player, "async_get_clientsession", return_value=session),
        patch.object(media_player, "_async_get_device_ssl_context", AsyncMock()),
        pytest.raises(YamahaDeviceConnectionError) as raised,
    ):
        await media_player.async_get_device_info(hass, HOST)
    assert raised.type is error


async def test_options_flow_opens(hass):
    """Open the Configure screen."""
    entry = MockConfigEntry(domain=DOMAIN, unique_id="abc", data={"host": HOST})
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM


async def save_options(hass, data, **changes):
    """Submit the Configure screen the way the frontend does."""
    entry = MockConfigEntry(domain=DOMAIN, unique_id="abc", data={"host": HOST, **data})
    entry.add_to_hass(hass)
    form = await hass.config_entries.options.async_init(entry.entry_id)
    schema = form["data_schema"].schema
    submitted = {
        str(key): key.default() for key in schema if isinstance(key, vol.Required)
    }
    # The frontend refuses to submit a blank required field.
    assert "" not in submitted.values()
    result = await hass.config_entries.options.async_configure(
        form["flow_id"], {**submitted, **changes}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    return result["data"]


async def test_options_save_with_blank_optional_fields(hass):
    """Change the volume step without entering any optional value."""
    options = await save_options(hass, {}, volume_step=1)
    assert options["volume_step"] == 1
    assert options["sources"] == media_player.SOURCES
    assert options["common_sources"] == {}
    assert options["source_ignore"] == []
    assert options["lastfm_api_key"] is None


async def test_options_save_multiple_sources(hass):
    """Accept one source per line."""
    options = await save_options(
        hass,
        {},
        sources="HDMI: Apple TV\noptical: TV",
        common_sources="wifi: Wi-Fi\nudisk: USB",
        source_ignore="one\ntwo",
    )
    assert options["sources"] == {"HDMI": "Apple TV", "optical": "TV"}
    assert options["common_sources"] == {"wifi": "Wi-Fi", "udisk": "USB"}
    assert options["source_ignore"] == ["one", "two"]


async def test_options_optional_fields_can_be_cleared(hass):
    """Do not restore old values when optional fields are cleared."""
    options = await save_options(
        hass,
        {
            "common_sources": {"wifi": "Wi-Fi"},
            "lastfm_api_key": "key",
            "source_ignore": ["one"],
        },
    )
    assert options["common_sources"] == {}
    assert options["lastfm_api_key"] is None
    assert options["source_ignore"] == []


async def test_options_empty_sources_show_built_in_sources(hass):
    """Show the sources the player uses when the saved mapping is empty."""
    options = await save_options(hass, {"sources": {}})
    assert options["sources"] == media_player.SOURCES


async def test_options_source_fields_are_multiline(hass):
    """Show text areas for the fields that take one item per line."""
    entry = MockConfigEntry(domain=DOMAIN, unique_id="abc", data={"host": HOST})
    entry.add_to_hass(hass)
    form = await hass.config_entries.options.async_init(entry.entry_id)
    fields = {str(key): value for key, value in form["data_schema"].schema.items()}
    for name in ("sources", "common_sources", "source_ignore"):
        assert fields[name].config["multiline"] is True
    assert fields["lastfm_api_key"].config["type"] == "password"


def test_options_flow_allows_read_only_config_entry():
    """Newer Home Assistant versions define config_entry without a setter."""

    class ReadOnly(YamahaSoundbarOptionsFlow):
        config_entry = property(lambda self: None)

    ReadOnly(MockConfigEntry(domain=DOMAIN))
