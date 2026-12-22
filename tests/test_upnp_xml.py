"""Regression tests for the UPnP XML handling methods, without HA runtime."""

import ast
import logging
import sys
import types
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

SOURCE = Path(__file__).parents[1] / "custom_components/yamaha_soundbar/media_player.py"
METHODS = {
    "async_update_via_upnp",
    "async_tracklist_via_upnp",
    "async_preset_snap_via_upnp",
}


def load_methods():
    tree = ast.parse(SOURCE.read_text())
    methods = [
        node
        for item in tree.body
        if isinstance(item, ast.ClassDef)
        for node in item.body
        if isinstance(node, ast.AsyncFunctionDef) and node.name in METHODS
    ]
    assert len(methods) == len(METHODS)
    module = ast.fix_missing_locations(ast.Module(body=methods, type_ignores=[]))
    namespace = {
        "ET": ET,
        "_LOGGER": logging.getLogger(__name__),
        "ROOTDIR_USB": "/usb/",
    }
    exec(compile(module, str(SOURCE), "exec"), namespace)
    return namespace


class Service:
    def __init__(self, replies):
        self.replies = replies
        self.calls = []

    def action(self, name):
        self.name = name
        return self

    async def async_call(self, **kwargs):
        self.calls.append(self.name)
        return self.replies[self.name]


class Device:
    def __init__(self, service):
        self._service = service

    def service(self, _):
        return self._service


class UpnpXmlTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        methods = load_methods()
        self.player = types.SimpleNamespace(
            entity_id="media_player.test",
            _playing_spotify=True,
            _media_title="old",
            _media_album="album",
            _media_artist="artist",
            _media_image_url="old-image",
            _trackq=["old-track"],
        )
        self.methods = methods

    def use_service(self, replies):
        service = Service(replies)
        self.player._upnp_device = Device(service)
        return service

    async def test_malformed_metadata_preserves_previous_media(self):
        self.use_service({"GetMediaInfo": {"CurrentURIMetaData": "<broken"}})
        with patch.dict(
            sys.modules, {"validators": types.SimpleNamespace(url=lambda value: True)}
        ):
            await self.methods["async_update_via_upnp"](self.player)
        self.assertEqual(self.player._media_title, "old")
        self.assertEqual(self.player._media_album, "album")
        self.assertEqual(self.player._media_artist, "artist")
        self.assertEqual(self.player._media_image_url, "old-image")

    async def test_malformed_queue_preserves_previous_queue(self):
        self.use_service({"BrowseQueue": {"QueueContext": "<broken"}})
        await self.methods["async_tracklist_via_upnp"](self.player, "USB")
        self.assertEqual(self.player._trackq, ["old-track"])

    async def test_malformed_preset_does_not_write_mapping(self):
        service = self.use_service(
            {
                "SetSpotifyPreset": {"Result": "OK"},
                "GetKeyMapping": {"QueueContext": "<broken"},
            }
        )
        await self.methods["async_preset_snap_via_upnp"](self.player, "1")
        self.assertEqual(service.calls, ["SetSpotifyPreset", "GetKeyMapping"])

    async def test_incomplete_media_clears_missing_fields_without_error(self):
        xml = (
            '<DIDL-Lite xmlns="urn:schemas-upnp-org:metadata-1-0/DIDL-Lite/" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/">'
            "<item><dc:title>Song</dc:title></item></DIDL-Lite>"
        )
        self.use_service({"GetMediaInfo": {"CurrentURIMetaData": xml}})
        with patch.dict(
            sys.modules,
            {"validators": types.SimpleNamespace(url=lambda value: bool(value))},
        ):
            await self.methods["async_update_via_upnp"](self.player)
        self.assertEqual(
            (
                self.player._media_title,
                self.player._media_artist,
                self.player._media_album,
                self.player._media_image_url,
            ),
            ("Song", None, None, None),
        )

    async def test_empty_queue_url_is_ignored(self):
        self.use_service(
            {
                "BrowseQueue": {
                    "QueueContext": "<root><playlist><tracks><URL /></tracks></playlist></root>"
                }
            }
        )
        await self.methods["async_tracklist_via_upnp"](self.player, "USB")
        self.assertEqual(self.player._trackq, ["old-track"])

    async def test_valid_media_is_processed(self):
        xml = (
            '<DIDL-Lite xmlns="urn:schemas-upnp-org:metadata-1-0/DIDL-Lite/" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/" '
            'xmlns:upnp="urn:schemas-upnp-org:metadata-1-0/upnp/">'
            "<item><dc:title>Song</dc:title><upnp:artist>Artist</upnp:artist>"
            "<upnp:album>Album</upnp:album>"
            "<upnp:albumArtURI>https://example.com/image</upnp:albumArtURI>"
            "</item></DIDL-Lite>"
        )
        service = self.use_service({"GetMediaInfo": {"CurrentURIMetaData": xml}})
        with patch.dict(
            sys.modules, {"validators": types.SimpleNamespace(url=lambda value: True)}
        ):
            await self.methods["async_update_via_upnp"](self.player)
        self.assertEqual(service.calls, ["GetMediaInfo"])
        self.assertEqual(
            (
                self.player._media_title,
                self.player._media_artist,
                self.player._media_album,
                self.player._media_image_url,
            ),
            ("Song", "Artist", "Album", "https://example.com/image"),
        )

    async def test_valid_queue_is_processed(self):
        service = self.use_service(
            {
                "BrowseQueue": {
                    "QueueContext": "<root><playlist><tracks><URL>/usb/song.mp3</URL></tracks></playlist></root>"
                }
            }
        )
        await self.methods["async_tracklist_via_upnp"](self.player, "USB")
        self.assertEqual(service.calls, ["BrowseQueue"])
        self.assertEqual(self.player._trackq, ["song.mp3"])

    async def test_valid_preset_map_is_written(self):
        service = self.use_service(
            {
                "SetSpotifyPreset": {"Result": "OK"},
                "GetKeyMapping": {"QueueContext": "<root><Key1 /></root>"},
                "SetKeyMapping": {},
            }
        )
        await self.methods["async_preset_snap_via_upnp"](self.player, "1")
        self.assertEqual(
            service.calls, ["SetSpotifyPreset", "GetKeyMapping", "SetKeyMapping"]
        )


if __name__ == "__main__":
    unittest.main()
