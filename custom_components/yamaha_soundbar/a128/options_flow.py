"""Options for A128 soundbars.

Based on ha-yamaha-srx40a by @SpaceRichard (MIT License, see LICENSE in this folder):
https://github.com/SpaceRichard/ha-yamaha-srx40a
"""
from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlowResult, OptionsFlow

from .const import CONF_EXTRA_ENTITIES, extra_entities_enabled


class SrX40aOptionsFlow(OptionsFlow):
    """Offer the simple extra entities."""

    def __init__(self, config_entry: ConfigEntry) -> None:
        # Newer Home Assistant versions make config_entry read-only.
        self._entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Use a separate step, because init describes the A118 options."""
        return await self.async_step_a128()

    async def async_step_a128(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the options."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        return self.async_show_form(
            step_id="a128",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_EXTRA_ENTITIES, default=extra_entities_enabled(self._entry)
                    ): bool
                }
            ),
        )
