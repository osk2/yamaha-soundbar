"""Power, Clear Voice and Bass Extension."""
from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import POWER_REFRESH_DELAY, REFRESH_DELAY, extra_entities_enabled
from .coordinator import SrX40aConfigEntry, SrX40aCoordinator
from .entity import SrX40aEntity

# (key, client method)
SWITCHES = (
    ("clear_voice", "set_clear_voice"),
    ("bass_extension", "set_bass_extension"),
)
# Only with the extra entities option: the media player can do this too
EXTRA_SWITCHES = (("power", "set_power"),)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SrX40aConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    switches = SWITCHES + (EXTRA_SWITCHES if extra_entities_enabled(entry) else ())
    async_add_entities(
        SrX40aSwitch(entry.runtime_data, key, setter) for key, setter in switches
    )


class SrX40aSwitch(SrX40aEntity, SwitchEntity):
    """On/off setting of the soundbar."""

    def __init__(self, coordinator: SrX40aCoordinator, key: str, setter: str) -> None:
        super().__init__(coordinator, key)
        self._setter = setter

    @property
    def is_on(self) -> bool | None:
        return self.coordinator.data.get(self._key)

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._set(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._set(False)

    async def _set(self, on: bool) -> None:
        command = getattr(self.coordinator.client, self._setter)(on)
        delay = POWER_REFRESH_DELAY if self._key == "power" else REFRESH_DELAY
        await self.coordinator.async_apply(self._key, on, command, delay)
