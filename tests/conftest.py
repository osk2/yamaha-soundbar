"""Pytest configuration for the Yamaha Soundbar integration."""

import pytest

pytest_plugins = "pytest_homeassistant_custom_component"


@pytest.fixture(autouse=True)
def enable_custom_integrations_for_tests(enable_custom_integrations):
    """Allow Home Assistant to load the custom integration under test."""
    yield
