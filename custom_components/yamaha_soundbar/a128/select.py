"""Quelle und Klangprogramm."""
from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import PROGRAMS, SOURCES
from .const import extra_entities_enabled
from .coordinator import SrX40aConfigEntry, SrX40aCoordinator
from .entity import SrX40aEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SrX40aConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    entities: list[SelectEntity] = [SoundProgramSelect(coordinator)]
    if extra_entities_enabled(entry):
        entities.insert(0, SourceSelect(coordinator))
    async_add_entities(entities)


class SourceSelect(SrX40aEntity, SelectEntity):
    """Quelle: TV, HDMI oder Bluetooth."""

    _attr_options = SOURCES

    def __init__(self, coordinator: SrX40aCoordinator) -> None:
        super().__init__(coordinator, "source")

    @property
    def current_option(self) -> str | None:
        return self.coordinator.data.get("source")

    async def async_select_option(self, option: str) -> None:
        await self.coordinator.async_apply(
            "source", option, self.coordinator.client.set_source(option)
        )


class SoundProgramSelect(SrX40aEntity, SelectEntity):
    """Klangprogramm der Soundbar."""

    _attr_options = PROGRAMS

    def __init__(self, coordinator: SrX40aCoordinator) -> None:
        super().__init__(coordinator, "sound_program")

    @property
    def current_option(self) -> str | None:
        return self.coordinator.data.get("sound_program")

    async def async_select_option(self, option: str) -> None:
        await self.coordinator.async_apply(
            "sound_program", option, self.coordinator.client.set_sound_program(option)
        )
