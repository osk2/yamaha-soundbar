"""Hauptgerät: An/Aus, Lautstärke, Quelle und Wiedergabeinfo."""
from __future__ import annotations

from homeassistant.components.media_player import (
    MediaPlayerDeviceClass,
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import SOURCE_COMMANDS
from .const import POWER_REFRESH_DELAY
from .coordinator import SrX40aConfigEntry, SrX40aCoordinator
from .entity import SrX40aEntity

_STATES = {
    "PLAYING": MediaPlayerState.PLAYING,
    "PAUSED_PLAYBACK": MediaPlayerState.PAUSED,
    "PAUSED_RECORDING": MediaPlayerState.PAUSED,
}
# Anzeigename -> Option
_SOURCE_BY_LABEL = {label: key for key, label in SOURCE_COMMANDS.items()}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SrX40aConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([SrX40aMediaPlayer(entry.runtime_data)])


class SrX40aMediaPlayer(SrX40aEntity, MediaPlayerEntity):
    """Die Soundbar als Lautsprecher."""

    _attr_name = None  # Hauptentity trägt den Gerätenamen
    _attr_device_class = MediaPlayerDeviceClass.SPEAKER
    _attr_supported_features = (
        MediaPlayerEntityFeature.TURN_ON
        | MediaPlayerEntityFeature.TURN_OFF
        | MediaPlayerEntityFeature.SELECT_SOURCE
        | MediaPlayerEntityFeature.VOLUME_SET
        | MediaPlayerEntityFeature.VOLUME_STEP
        | MediaPlayerEntityFeature.VOLUME_MUTE
    )
    _attr_source_list = list(SOURCE_COMMANDS.values())
    _attr_volume_step = 0.02

    def __init__(self, coordinator: SrX40aCoordinator) -> None:
        super().__init__(coordinator, "media_player")

    @property
    def state(self) -> MediaPlayerState | None:
        data = self.coordinator.data
        if data.get("power") is False:
            return MediaPlayerState.OFF
        return _STATES.get(data.get("transport_state") or "", MediaPlayerState.ON)

    @property
    def source(self) -> str | None:
        key = self.coordinator.data.get("source")
        return SOURCE_COMMANDS.get(key) if key else None

    @property
    def volume_level(self) -> float | None:
        volume = self.coordinator.data.get("volume")
        return None if volume is None else volume / 100

    @property
    def is_volume_muted(self) -> bool | None:
        return self.coordinator.data.get("muted")

    @property
    def media_title(self) -> str | None:
        return self.coordinator.data.get("media_title")

    @property
    def media_artist(self) -> str | None:
        return self.coordinator.data.get("media_artist")

    @property
    def media_album_name(self) -> str | None:
        return self.coordinator.data.get("media_album")

    async def async_turn_on(self) -> None:
        await self.coordinator.async_apply(
            "power",
            True,
            self.coordinator.client.set_power(True),
            POWER_REFRESH_DELAY,
        )

    async def async_turn_off(self) -> None:
        await self.coordinator.async_apply(
            "power",
            False,
            self.coordinator.client.set_power(False),
            POWER_REFRESH_DELAY,
        )

    async def async_select_source(self, source: str) -> None:
        key = _SOURCE_BY_LABEL.get(source)
        if key is None:
            return
        await self.coordinator.async_apply(
            "source", key, self.coordinator.client.set_source(key)
        )

    async def async_set_volume_level(self, volume: float) -> None:
        level = max(0, min(100, round(volume * 100)))
        await self.coordinator.async_apply(
            "volume", level, self.coordinator.client.set_volume(level)
        )

    async def async_mute_volume(self, mute: bool) -> None:
        await self.coordinator.async_apply(
            "muted", mute, self.coordinator.client.set_mute(mute)
        )
