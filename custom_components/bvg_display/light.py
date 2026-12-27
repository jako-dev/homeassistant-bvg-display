"""The LED display as a light: on, off and brightness."""

from typing import Any

from homeassistant.components.light import ATTR_BRIGHTNESS, ColorMode, LightEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .display import DisplayCoordinator, DisplayEntity

# The display's own scale: below this the LEDs show nothing useful, and the
# upper end is what its power supply is good for (reported by the display).
BRIGHTNESS_MIN = 5
BRIGHTNESS_MAX_DEFAULT = 230


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Set up the display's light."""
    async_add_entities([DisplayLight(entry.runtime_data, "light")])


class DisplayLight(DisplayEntity, LightEntity):
    """The display itself."""

    _attr_name = None  # goes by the device's name
    _attr_color_mode = ColorMode.BRIGHTNESS
    _attr_supported_color_modes = {ColorMode.BRIGHTNESS}

    @property
    def _maximum(self) -> int:
        return self.coordinator.data.get("brightness_max", BRIGHTNESS_MAX_DEFAULT)

    @property
    def is_on(self) -> bool:
        """Return whether the display is lit. Dark at night counts as off."""
        return bool(self.coordinator.data["display_on"])

    @property
    def brightness(self) -> int:
        """Return the brightness on Home Assistant's scale."""
        value = self.coordinator.data.get("brightness", self._maximum)
        return max(1, min(255, round(value * 255 / self._maximum)))

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Light the display. During the night it stays lit until the morning."""
        values: dict[str, Any] = {"display_on": True}
        if ATTR_BRIGHTNESS in kwargs:
            value = round(kwargs[ATTR_BRIGHTNESS] * self._maximum / 255)
            values["brightness"] = max(BRIGHTNESS_MIN, value)
        await self.coordinator.async_set(**values)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Switch the display off, until somebody switches it on."""
        await self.coordinator.async_set(display_on=False)
