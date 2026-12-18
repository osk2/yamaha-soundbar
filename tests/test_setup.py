"""Tests for integration setup and service registration."""

from homeassistant.setup import async_setup_component

from custom_components.yamaha_soundbar import (
    DOMAIN,
    SERVICE_CMD,
    SERVICE_JOIN,
    SERVICE_PLAY,
    SERVICE_PRESET,
    SERVICE_REST,
    SERVICE_SNAP,
    SERVICE_SOUND,
    SERVICE_UNJOIN,
)


def test_setup_registers_services(hass):
    """Register the integration's existing services during setup."""
    assert hass.loop.run_until_complete(async_setup_component(hass, DOMAIN, {}))

    for service in (
        SERVICE_JOIN,
        SERVICE_UNJOIN,
        SERVICE_PRESET,
        SERVICE_CMD,
        SERVICE_SNAP,
        SERVICE_REST,
        SERVICE_PLAY,
        SERVICE_SOUND,
    ):
        assert hass.services.has_service(DOMAIN, service)
