"""Config-entry forwarding and unload lifecycle regression tests."""

import asyncio
from importlib.metadata import version
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from homeassistant.config_entries import ConfigEntries

from custom_components.yamaha_soundbar import (
    DOMAIN,
    async_reload_entry,
    async_setup_entry,
    async_unload_entry,
)


def test_installed_home_assistant_provides_expected_forwarding_api():
    major, minor = (int(part) for part in version("homeassistant").split(".")[:2])
    if (major, minor) < (2022, 8):
        assert callable(getattr(ConfigEntries, "async_setup_platforms", None))
    else:
        assert callable(getattr(ConfigEntries, "async_forward_entry_setups", None))
    assert callable(getattr(ConfigEntries, "async_unload_platforms", None))


@pytest.mark.asyncio
async def test_modern_setup_awaits_platform_before_registering_listener():
    started, finish = asyncio.Event(), asyncio.Event()

    async def forward(entry, platforms):
        assert platforms == ["media_player"]
        started.set()
        await finish.wait()

    manager = SimpleNamespace(async_forward_entry_setups=AsyncMock(side_effect=forward))
    hass = SimpleNamespace(data={}, config_entries=manager)
    entry = SimpleNamespace(
        entry_id="one", add_update_listener=Mock(return_value=Mock())
    )
    task = asyncio.create_task(async_setup_entry(hass, entry))
    await asyncio.wait_for(started.wait(), timeout=1)
    assert not task.done()
    entry.add_update_listener.assert_not_called()
    finish.set()
    assert await task is True
    manager.async_forward_entry_setups.assert_awaited_once_with(entry, ["media_player"])
    entry.add_update_listener.assert_called_once_with(async_reload_entry)


@pytest.mark.asyncio
async def test_legacy_setup_schedules_forward_without_waiting():
    manager = SimpleNamespace(async_setup_platforms=Mock())
    hass = SimpleNamespace(data={}, config_entries=manager)
    entry = SimpleNamespace(
        entry_id="one", add_update_listener=Mock(return_value=Mock())
    )
    assert await async_setup_entry(hass, entry) is True
    manager.async_setup_platforms.assert_called_once_with(entry, ["media_player"])
    entry.add_update_listener.assert_called_once_with(async_reload_entry)


@pytest.mark.asyncio
@pytest.mark.parametrize("success", [True, False])
async def test_unload_only_removes_listener_after_success(success):
    unsubscribe = Mock()
    manager = SimpleNamespace(async_unload_platforms=AsyncMock(return_value=success))
    hass = SimpleNamespace(
        data={DOMAIN: SimpleNamespace(update_unsubscribers={"one": unsubscribe})},
        config_entries=manager,
    )
    entry = SimpleNamespace(entry_id="one")
    assert await async_unload_entry(hass, entry) is success
    manager.async_unload_platforms.assert_awaited_once_with(entry, ["media_player"])
    assert ("one" in hass.data[DOMAIN].update_unsubscribers) is not success
    assert unsubscribe.call_count == int(success)
