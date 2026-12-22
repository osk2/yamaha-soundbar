"""Regression tests for Icecast metadata and stream redirects."""

import http.client
import socket
import threading
from types import SimpleNamespace
from unittest.mock import Mock, patch

import aiohttp
import pytest

from custom_components.yamaha_soundbar import media_player
from custom_components.yamaha_soundbar.media_player import YamahaDevice

MODULE = "custom_components.yamaha_soundbar.media_player"
TITLE = b"StreamTitle='some artist - some song';"


@pytest.fixture
def stream(socket_enabled):
    """Serve one canned response from a local socket."""
    servers = []

    def serve(status_line, metadata=TITLE):
        block = metadata.ljust(-(-len(metadata) // 16) * 16, b"\0")
        payload = (
            status_line
            + b"\r\nicy-name: Test Radio\r\nicy-metaint: 8\r\n\r\n"
            + b"x" * 8
            + bytes([len(block) // 16])
            + block
        )
        server = socket.create_server(("127.0.0.1", 0))
        server.settimeout(5)

        def answer():
            connection, _ = server.accept()
            with connection:
                connection.recv(4096)
                connection.sendall(payload)

        thread = threading.Thread(target=answer)
        thread.start()
        servers.append((server, thread))
        return "http://127.0.0.1:{}/".format(server.getsockname()[1])

    yield serve
    for server, thread in servers:
        thread.join(5)
        server.close()


@pytest.mark.parametrize("status_line", [b"ICY 200 OK", b"HTTP/1.0 200 OK"])
def test_reads_station_and_title(stream, status_line):
    """Accept both status lines without patching http.client."""
    original = http.client.HTTPResponse._read_status
    url = stream(status_line)
    assert media_player._read_icecast(url, True) == ("Test Radio", TITLE)
    assert http.client.HTTPResponse._read_status is original


def test_station_name_only_skips_title(stream):
    """Do not read audio data when only the station name is wanted."""
    url = stream(b"ICY 200 OK")
    assert media_player._read_icecast(url, False) == ("Test Radio", None)


def icecast_player(hass):
    """Provide the state used by the Icecast update."""
    return SimpleNamespace(
        hass=hass,
        _name="Test",
        _icecast_meta="StationNameSongTitle",
        _icecast_name=None,
        _media_uri_final="http://192.0.2.1/stream",
        _media_title="old",
        _media_artist="old",
        _media_image_url="old",
    )


@pytest.mark.parametrize(
    ("result", "expected"),
    [
        (("Test Radio", TITLE), ("Some Song", "Some Artist")),
        (("Test Radio", b"StreamTitle='news';"), ("News", "[Test Radio]")),
        (("Test Radio", None), ("Test Radio", None)),
    ],
)
async def test_icecast_updates_title_and_artist(hass, result, expected):
    """Split the stream title the same way as before."""
    player = icecast_player(hass)
    with patch(f"{MODULE}._read_icecast", return_value=result):
        await YamahaDevice.async_update_from_icecast.__wrapped__(player)
    assert (player._media_title, player._media_artist) == expected


async def test_icecast_error_clears_metadata(hass):
    """An unreachable stream must not raise."""
    player = icecast_player(hass)
    with patch(f"{MODULE}._read_icecast", side_effect=OSError("refused")):
        await YamahaDevice.async_update_from_icecast.__wrapped__(player)
    assert (player._media_title, player._media_artist) == (None, None)


class Head:
    """Minimal response for a HEAD request."""

    def __init__(self, status, location=None):
        self.status = status
        self.headers = {"Location": location} if location else {}

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None


async def resolve(hass, **kwargs):
    """Run redirect detection with a fake session."""
    session = SimpleNamespace(head=Mock(**kwargs))
    player = SimpleNamespace(hass=hass, _name="Test", _announce=False)
    with patch(f"{MODULE}.async_get_clientsession", return_value=session):
        url = await YamahaDevice.async_detect_stream_url_redirection(
            player, "http://radio.example/a"
        )
    return url, session.head.call_count


async def test_redirects_are_followed(hass):
    """Follow absolute and relative redirects to the final stream."""
    replies = [Head(302, "https://cdn.example/b"), Head(301, "/c"), Head(200)]
    assert await resolve(hass, side_effect=replies) == ("https://cdn.example/c", 3)


async def test_redirect_loop_stops(hass):
    """A redirect loop must end."""
    _, calls = await resolve(hass, return_value=Head(302, "http://radio.example/a"))
    assert calls == media_player.MAX_STREAM_REDIRECTS


async def test_redirect_error_keeps_original_url(hass):
    """Play the original address if the check fails."""
    url, _ = await resolve(hass, side_effect=aiohttp.ClientConnectionError())
    assert url == "http://radio.example/a"


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("https://example.com/a.jpg", True),
        ("http://192.0.2.1:8080/a.jpg", True),
        ("un_known", False),
        ("http://", False),
        ("http://[bad", False),
    ],
)
def test_is_http_url(value, expected):
    """Accept only absolute HTTP addresses for artwork."""
    assert media_player._is_http_url(value) is expected
