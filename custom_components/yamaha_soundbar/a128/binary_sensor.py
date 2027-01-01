"""Infos zu Subwoofer und Surround-Lautsprechern."""
from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import SPEAKERS
from .coordinator import SrX40aConfigEntry, SrX40aCoordinator
from .entity import SrX40aEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SrX40aConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities(SpeakerConnection(entry.runtime_data, key) for key in SPEAKERS)


class SpeakerConnection(SrX40aEntity, BinarySensorEntity):
    """Ist der Funk-Lautsprecher verbunden? Details stehen in den Attributen."""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: SrX40aCoordinator, speaker: str) -> None:
        super().__init__(coordinator, f"{speaker}_connection")
        self._speaker = speaker

    @property
    def _info(self) -> dict[str, Any]:
        return self.coordinator.data.get("speakers", {}).get(self._speaker, {})

    @property
    def is_on(self) -> bool | None:
        return self._info.get("connected")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        info = self._info
        return {
            "model": info.get("model"),
            "firmware": info.get("firmware"),
            "paired": info.get("paired"),
            "powered_on": info.get("power"),
            "wifi_signal": info.get("wifi_signal"),
        }
