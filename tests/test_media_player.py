"""Tests for hardware-independent Yamaha media player behavior."""

import pytest
import voluptuous as vol

from custom_components.yamaha_soundbar import DOMAIN, SOUND_SERVICE_SCHEMA
from custom_components.yamaha_soundbar.media_player import (
    CONF_VOLUME_STEP,
    PLATFORM_SCHEMA,
    _as_bool_or_raw,
    _as_int_or_raw,
    _normalize_sound_value,
)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("1", True),
        ("0", False),
        ("true", True),
        ("OFF", False),
        ("2", "2"),
        ("unknown", "unknown"),
        (None, None),
    ],
)
def test_as_bool_or_raw(value, expected):
    """Convert supported device boolean values and preserve unknown values."""
    assert _as_bool_or_raw(value) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("12", 12),
        (12, 12),
        ("unknown", "unknown"),
        (None, None),
    ],
)
def test_as_int_or_raw(value, expected):
    """Convert integer-like device values and preserve unknown values."""
    assert _as_int_or_raw(value) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (True, "1"),
        (False, "0"),
        (4, "4"),
        ("TRUE", "1"),
        ("off", "0"),
        ("Normal", "Normal"),
        (None, "None"),
    ],
)
def test_normalize_sound_value(value, expected):
    """Normalize sound-setting values for Yamaha API commands."""
    assert _normalize_sound_value(value) == expected


def test_sound_settings_schema_accepts_power_saving_and_mute():
    """Validate the power-saving and mute service fields."""
    settings = SOUND_SERVICE_SCHEMA(
        {
            "entity_id": "media_player.yamaha_soundbar",
            "power_saving": True,
            "mute": False,
        }
    )

    assert settings["power_saving"] is True
    assert settings["mute"] is False


def test_yaml_platform_schema_defaults_and_volume_step_range():
    """Keep the legacy YAML configuration defaults and bounds stable."""
    config = PLATFORM_SCHEMA(
        {
            "platform": DOMAIN,
            "host": "192.0.2.1",
            "name": "Test soundbar",
        }
    )

    assert config[CONF_VOLUME_STEP] == 5

    with pytest.raises(vol.Invalid):
        PLATFORM_SCHEMA(
            {
                "platform": DOMAIN,
                "host": "192.0.2.1",
                "name": "Test soundbar",
                CONF_VOLUME_STEP: 26,
            }
        )
