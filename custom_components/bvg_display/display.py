"""Talking to the LED display itself (jako-dev/abfahrtsmonitor, esp32/)."""

import asyncio
import logging
from datetime import timedelta
from urllib.parse import urlsplit

import aiohttp

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PASSWORD
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import (
    CONNECTION_NETWORK_MAC,
    DeviceInfo,
    format_mac,
)
from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
    DataUpdateCoordinator,
    UpdateFailed,
)

from .const import DISPLAY_SCAN_INTERVAL, DISPLAY_USERNAME, DOMAIN

_LOGGER = logging.getLogger(__name__)

# The display answers between two rounds of departure requests; it can take a
# moment while it is busy with one.
_TIMEOUT = aiohttp.ClientTimeout(total=15)


class DisplayError(Exception):
    """The display cannot be reached or gave an answer that makes no sense."""


class DisplayAuthError(DisplayError):
    """The device password is wrong."""


class DisplayHostError(DisplayError):
    """The display does not answer to this name."""


class DisplayTooOldError(DisplayError):
    """The display runs a firmware that cannot be controlled from here."""


def normalize_host(text: str) -> str:
    """Reduce what people paste ("http://192.168.1.5/") to host[:port]."""
    text = text.strip()
    if "//" not in text:
        text = f"//{text}"
    parts = urlsplit(text)
    return parts.netloc.rpartition("@")[2].lower()


class DisplayClient:
    """The display's HTTP API, as far as it is needed here."""

    def __init__(self, hass: HomeAssistant, host: str, password: str) -> None:
        """Initialize the client."""
        self.host = host
        self._session = async_get_clientsession(hass)
        self._auth = aiohttp.BasicAuth(DISPLAY_USERNAME, password) if password else None

    async def _request(self, method: str, path: str, data: dict | None = None) -> dict:
        try:
            async with self._session.request(
                method,
                f"http://{self.host}{path}",
                data=data,
                auth=self._auth,
                timeout=_TIMEOUT,
                # Under a name that is not its own the display redirects to
                # its address instead of answering.
                allow_redirects=False,
            ) as resp:
                if resp.status == 401:
                    raise DisplayAuthError("wrong password")
                if resp.status == 403 or 300 <= resp.status < 400:
                    raise DisplayHostError(f"the display does not go by {self.host}")
                if resp.status != 200:
                    raise DisplayError(f"HTTP {resp.status}")
                answer = await resp.json(content_type=None)
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as err:
            raise DisplayError(str(err) or type(err).__name__) from err
        if not isinstance(answer, dict):
            raise DisplayError("unexpected answer")
        return answer

    async def async_read(self) -> dict:
        """Read status and settings. Their keys do not collide."""
        # One after the other: it is a small device.
        status = await self._request("GET", "/api/status")
        settings = await self._request("GET", "/api/settings")
        state = {**status, **settings}
        if "mac" not in state or "display_on" not in state or "styles" not in state:
            raise DisplayTooOldError("firmware too old")
        return state

    async def async_set(self, **values: str | int | bool) -> None:
        """Change settings, named as in the display's /api/settings."""
        await self._request(
            "POST",
            "/api/settings",
            {
                key: str(int(value)) if isinstance(value, bool) else str(value)
                for key, value in values.items()
            },
        )


class DisplayCoordinator(DataUpdateCoordinator[dict]):
    """Keeps the state of one display."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN} {entry.title}",
            config_entry=entry,
            update_interval=timedelta(seconds=DISPLAY_SCAN_INTERVAL),
        )
        self.client = DisplayClient(
            hass, entry.data[CONF_HOST], entry.data.get(CONF_PASSWORD, "")
        )

    async def _async_update_data(self) -> dict:
        try:
            return await self.client.async_read()
        except DisplayAuthError as err:
            # Stops the polling until the new password is entered. That also
            # matters to the display: it locks everybody out for a while
            # after a few wrong passwords.
            raise ConfigEntryAuthFailed(str(err)) from err
        except DisplayError as err:
            raise UpdateFailed(f"Display {self.client.host}: {err}") from err

    async def async_set(self, **values: str | int | bool) -> None:
        """Change settings and show the new state at once."""
        try:
            await self.client.async_set(**values)
        except DisplayAuthError as err:
            self.config_entry.async_start_reauth(self.hass)
            raise HomeAssistantError("The display refused the password") from err
        except DisplayError as err:
            raise HomeAssistantError(f"The display did not take the change: {err}") from err
        self.async_set_updated_data({**self.data, **values})


class DisplayEntity(CoordinatorEntity[DisplayCoordinator]):
    """Base of the display's entities."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: DisplayCoordinator, key: str) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        mac = format_mac(coordinator.data["mac"])
        self._attr_unique_id = f"{mac}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, mac)},
            connections={(CONNECTION_NETWORK_MAC, mac)},
            name=coordinator.config_entry.title,
            manufacturer="jako-dev",
            model="Abfahrtsmonitor",
            hw_version=coordinator.data.get("board_name"),
            sw_version=coordinator.data.get("firmware"),
            configuration_url=f"http://{coordinator.client.host}/",
        )
