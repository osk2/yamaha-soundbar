"""Tests for the discovery declarations in the manifest."""

import json
from pathlib import Path

MANIFEST = json.loads(
    (
        Path(__file__).parent.parent
        / "custom_components"
        / "yamaha_soundbar"
        / "manifest.json"
    ).read_text()
)


def test_zeroconf_matches_service_advertised_by_yas_109():
    """A YAS-109 (firmware Linkplay.3.6.418924) advertises _yamaha-linkplay._tcp."""
    assert "_yamaha-linkplay._tcp.local." in MANIFEST["zeroconf"]


def test_zeroconf_keeps_generic_linkplay_service():
    """Keep the earlier service type for bars that advertise it."""
    assert "_linkplay._tcp.local." in MANIFEST["zeroconf"]


def test_ssdp_matches_yas_109_description():
    """The YAS-109 UPnP description reports these values."""
    assert {
        "deviceType": "urn:schemas-upnp-org:device:MediaRenderer:1",
        "manufacturer": "Yamaha Corporation",
        "modelDescription": "Yamaha soundbar",
    } in MANIFEST["ssdp"]
