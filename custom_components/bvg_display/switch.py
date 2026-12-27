"""Switches of the display."""

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .display import DisplayEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Set up the display's switches."""
    async_add_entities([DisplayNightModeSwitch(entry.runtime_data, "sleep_enabled")])


class DisplayNightModeSwitch(DisplayEntity, SwitchEntity):
    """The night mode. Its hours are set on the display's own page."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_translation_key = "night_mode"

    @property
    def is_on(self) -> bool:
        """Return whether the night mode is active."""
        return bool(self.coordinator.data.get("sleep_enabled"))

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Follow the hours of the night."""
        await self._async_switch(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Stay lit around the clock."""
        await self._async_switch(False)

    async def _async_switch(self, on: bool) -> None:
        await self.coordinator.async_set(sleep_enabled=on)
        # Whether the display is lit may change with it.
        await self.coordinator.async_request_refresh()
