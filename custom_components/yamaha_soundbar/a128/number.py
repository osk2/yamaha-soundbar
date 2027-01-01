"""Lautstärke sowie Pegel für Subwoofer und die beiden Surround-Lautsprecher."""
from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import extra_entities_enabled
from .coordinator import SrX40aConfigEntry, SrX40aCoordinator
from .entity import SrX40aEntity

# (Schlüssel, Methode im Client)
LEVELS = (
    ("subwoofer_volume", "set_subwoofer_volume"),
    ("surround_left_volume", "set_surround_left_volume"),
    ("surround_right_volume", "set_surround_right_volume"),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SrX40aConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    entities = [
        SrX40aNumber(coordinator, key, setter, -10, 10) for key, setter in LEVELS
    ]
    if extra_entities_enabled(entry):
        entities.insert(0, SrX40aNumber(coordinator, "volume", "set_volume", 0, 100))
    async_add_entities(entities)


class SrX40aNumber(SrX40aEntity, NumberEntity):
    """Regler: Hauptlautstärke 0 bis 100, Pegel -10 bis 10."""

    _attr_native_step = 1
    _attr_mode = NumberMode.SLIDER

    def __init__(
        self,
        coordinator: SrX40aCoordinator,
        key: str,
        setter: str,
        minimum: int,
        maximum: int,
    ) -> None:
        super().__init__(coordinator, key)
        self._setter = setter
        self._attr_native_min_value = minimum
        self._attr_native_max_value = maximum

    @property
    def native_value(self) -> float | None:
        value = self.coordinator.data.get(self._key)
        return None if value is None else float(value)

    async def async_set_native_value(self, value: float) -> None:
        level = int(round(value))
        command = getattr(self.coordinator.client, self._setter)(level)
        await self.coordinator.async_apply(self._key, level, command)
