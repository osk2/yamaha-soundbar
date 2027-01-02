"""Constants for Linkplay A128 soundbars such as the SR-X40A.

Based on ha-yamaha-srx40a by @SpaceRichard (MIT License, see LICENSE in this folder):
https://github.com/SpaceRichard/ha-yamaha-srx40a
"""
from __future__ import annotations

from datetime import timedelta
from pathlib import Path

from homeassistant.const import Platform

DOMAIN = "yamaha_soundbar"
PLATFORMS = [
    Platform.MEDIA_PLAYER,
    Platform.SWITCH,
    Platform.SELECT,
    Platform.NUMBER,
    Platform.BINARY_SENSOR,
]

# Stored in the config entry. Entries without it use the A118 code.
CONF_BACKEND = "backend"
BACKEND_A128 = "a128"

SCAN_INTERVAL = timedelta(seconds=15)
# The soundbar still reports the old state right after a command,
# so wait a moment before reading it again.
REFRESH_DELAY = 2.0
# The wireless speakers need a few seconds after power on.
POWER_REFRESH_DELAY = 5.0

CERT_FILE = str(Path(__file__).parent.parent / "client.pem")

# Option: simple extra entities (power, volume, source) next to the media player
CONF_EXTRA_ENTITIES = "extra_entities"


def is_a128(entry) -> bool:
    """Return whether the config entry belongs to an A128 soundbar."""
    return entry.data.get(CONF_BACKEND) == BACKEND_A128


def extra_entities_enabled(entry) -> bool:
    """Return whether the simple extra entities are wanted."""
    return bool(entry.options.get(CONF_EXTRA_ENTITIES, False))
