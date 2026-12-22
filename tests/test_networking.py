"""Regression tests for soundbar connections and command notifications."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import aiohttp
import pytest

from custom_components.yamaha_soundbar import media_player
from custom_components.yamaha_soundbar.media_player import YamahaDevice

MODULE = "custom_components.yamaha_soundbar.media_player"


class Response:
    """Response whose body is only readable while it is open."""

    def __init__(self, status=200, payload=None, error=None):
        self.status = status
        self.payload = payload
        self.error = error
        self.open = False

    async def __aenter__(self):
        self.open = True
        return self

    async def __aexit__(self, *args):
        self.open = False

    async def json(self, content_type=None):
        assert self.open
        if self.error:
            raise self.error
        return self.payload

    async def text(self):
        assert self.open
        return self.payload


@pytest.fixture(autouse=True)
def reset_ssl_context():
    """Keep the cached context from leaking between tests."""
    with patch.object(media_player, "_DEVICE_SSL_CONTEXT", None, create=True):
        yield


@pytest.fixture
def player(hass):
    """Provide the state used by the connection methods."""
    return SimpleNamespace(
        hass=hass,
        entity_id="media_player.test",
        _name="Test",
        _host="192.0.2.1",
        _first_update=False,
    )


def use_session(**kwargs):
    """Patch Home Assistant's shared session."""
    session = SimpleNamespace(get=Mock(**kwargs))
    return session, patch(f"{MODULE}.async_get_clientsession", return_value=session)


async def test_concurrent_first_calls_load_certificate_once(hass):
    """Overlapping first calls must share one certificate load."""
    started = asyncio.Event()
    release = asyncio.Event()
    calls = []

    async def slow_executor(func, *args):
        calls.append(func)
        started.set()
        await release.wait()
        return func(*args)

    hass.async_add_executor_job = slow_executor
    create = Mock(return_value=object())
    with patch(f"{MODULE}._create_device_ssl_context", create):
        tasks = [
            asyncio.create_task(media_player._async_get_device_ssl_context(hass))
            for _ in range(3)
        ]
        await started.wait()
        await asyncio.sleep(0)
        release.set()
        results = await asyncio.gather(*tasks)
    create.assert_called_once()
    assert len(calls) == 1
    assert len({id(result) for result in results}) == 1


async def test_requests_share_session_and_load_certificate_once(player):
    """Polling must not reload the certificate."""
    session, patched = use_session(
        side_effect=lambda *args, **kwargs: Response(payload={"vol": "10"})
    )
    create = Mock(wraps=media_player._create_device_ssl_context)
    with patched, patch(f"{MODULE}._create_device_ssl_context", create):
        for _ in range(3):
            assert await YamahaDevice.async_call_yamaha_httpapi(
                player, "getPlayerStatus", True
            ) == {"vol": "10"}
    create.assert_called_once()
    contexts = {id(call.kwargs["ssl"]) for call in session.get.call_args_list}
    assert len(contexts) == 1


async def test_text_response_is_returned(player):
    """Return the raw body for commands that do not answer with JSON."""
    _, patched = use_session(return_value=Response(payload="OK"))
    with patched:
        assert (
            await YamahaDevice.async_call_yamaha_httpapi(player, "reboot", None) == "OK"
        )


@pytest.mark.parametrize(
    "kwargs",
    [
        {"return_value": Response(status=404)},
        {"return_value": Response(error=ValueError("not JSON"))},
        {"side_effect": aiohttp.ClientConnectionError()},
        {"side_effect": TimeoutError()},
    ],
)
async def test_failed_requests_return_false(player, kwargs):
    """Report every failed request the same way."""
    _, patched = use_session(**kwargs)
    with patched:
        assert (
            await YamahaDevice.async_call_yamaha_httpapi(
                player, "getPlayerStatus", True
            )
            is False
        )


async def test_device_info_uses_shared_session(hass):
    """Setup reads the device identity through the same path."""
    _, patched = use_session(return_value=Response(payload={"uuid": "abc"}))
    with patched:
        info = await media_player.async_get_device_info(hass, "192.0.2.1")
    assert info == {"uuid": "abc"}


async def test_tcp_uart_reads_reply_and_closes_connection(player):
    """Send the framed command and strip the reply header."""
    reader = asyncio.StreamReader()
    reader.feed_data(b"\x18\x96\x18\x20AXX+OK&\n")
    reader.feed_eof()
    writer = Mock(drain=AsyncMock())
    with patch(
        f"{MODULE}.asyncio.open_connection", AsyncMock(return_value=(reader, writer))
    ):
        reply = await YamahaDevice.async_call_yamaha_tcpuart(player, "MCU+TEST")
    assert reply == "AXX+OK&"
    assert writer.write.call_args.args[0].endswith(b"MCU+TEST")
    writer.close.assert_called_once()


async def test_tcp_uart_connection_error_returns_none(player):
    """An unreachable device must not raise."""
    with patch(
        f"{MODULE}.asyncio.open_connection", AsyncMock(side_effect=OSError("refused"))
    ):
        assert await YamahaDevice.async_call_yamaha_tcpuart(player, "MCU+TEST") is None


async def test_command_creates_notification(player):
    """The command service reports its result without hass.components."""
    with patch(f"{MODULE}.persistent_notification.async_create") as create:
        await YamahaDevice.async_execute_command(player, "Update", True)
    assert create.call_args.args[0] is player.hass
    assert "Scheduled to Update" in create.call_args.args[1]
    assert create.call_args.kwargs == {"title": "media_player.test"}


async def test_failed_spotify_preset_does_not_raise(player):
    """A rejected preset used to fail on an unassigned variable."""
    action = SimpleNamespace(async_call=AsyncMock(side_effect=RuntimeError("no")))
    service = SimpleNamespace(action=Mock(return_value=action))
    player._upnp_device = SimpleNamespace(service=Mock(return_value=service))
    player._playing_spotify = True
    await YamahaDevice.async_preset_snap_via_upnp(player, "1")
    service.action.assert_called_once_with("SetSpotifyPreset")
