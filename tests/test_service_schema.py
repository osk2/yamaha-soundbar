"""Tests for the integration's public service schema."""

import pytest
import voluptuous as vol

from custom_components.yamaha_soundbar import SOUND_SERVICE_SCHEMA


def test_sound_settings_schema_accepts_power_and_mute_fields():
    """Validate the boolean power-saving and mute service fields."""
    settings = SOUND_SERVICE_SCHEMA(
        {
            "entity_id": "media_player.yamaha_soundbar",
            "power_saving": True,
            "mute": False,
        }
    )

    assert settings["power_saving"] is True
    assert settings["mute"] is False


def test_sound_settings_schema_requires_entity_id():
    """Require a target entity for sound setting service calls."""
    with pytest.raises(vol.Invalid):
        SOUND_SERVICE_SCHEMA({"power_saving": True})
