"""Design and LED colour of the display."""

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .display import DisplayCoordinator, DisplayEntity

# Only these designs have one LED colour that can be chosen.
STYLES_WITH_THEME = {"bvg_platform", "bvg_compact"}


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Set up the display's choices."""
    coordinator: DisplayCoordinator = entry.runtime_data
    async_add_entities([
        DisplaySelect(coordinator, "style", "styles"),
        DisplayThemeSelect(coordinator, "theme", "themes"),
    ])


class DisplaySelect(DisplayEntity, SelectEntity):
    """One setting with a fixed list of values, which the display reports."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: DisplayCoordinator, key: str, choices: str) -> None:
        """Initialize the select."""
        super().__init__(coordinator, key)
        self._key = key
        self._choices = choices
        self._attr_translation_key = key

    @property
    def options(self) -> list[str]:
        """Return what this firmware offers."""
        return self.coordinator.data.get(self._choices, [])

    @property
    def current_option(self) -> str | None:
        """Return what is chosen."""
        return self.coordinator.data.get(self._key)

    async def async_select_option(self, option: str) -> None:
        """Choose another one."""
        await self.coordinator.async_set(**{self._key: option})


class DisplayThemeSelect(DisplaySelect):
    """The LED colour. The other designs have colours of their own."""

    @property
    def available(self) -> bool:
        """Return whether the colour makes a difference right now."""
        return super().available and self.coordinator.data.get("style") in STYLES_WITH_THEME
