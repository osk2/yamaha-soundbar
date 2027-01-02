"""Shared base for all A128 entities."""
from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import SrX40aCoordinator


class SrX40aEntity(CoordinatorEntity[SrX40aCoordinator]):
    """Entity of the soundbar, named by the translations."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: SrX40aCoordinator, key: str) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._key = key
        self._attr_translation_key = key
        self._attr_unique_id = f"{entry.unique_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.unique_id)},
            manufacturer="Yamaha",
            model="Linkplay A128 soundbar",
            name=entry.title,
            sw_version=coordinator.info.get("fw_version"),
        )
