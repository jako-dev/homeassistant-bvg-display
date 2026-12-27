"""Fixtures: a stand-in for the LED display, with the API of its firmware."""

import asyncio
from unittest.mock import patch

import pytest
from aiohttp import BasicAuth, web

from pytest_homeassistant_custom_component.common import mock_component

PASSWORD = "geheim-123"


class FakeDisplay:
    """What the firmware answers (abfahrtsmonitor, esp32/src/main.cpp)."""

    def __init__(self) -> None:
        self.password = PASSWORD
        self.known_name = True
        self.posts: list[dict] = []
        self.status = {
            "mode": "running",
            "mac": "AA:BB:CC:DD:EE:01",
            "firmware": "1.1.0",
            "board_name": "Adafruit MatrixPortal S3",
            "wifi_rssi": -61,
            "display_on": True,
            "display_state": "on",
        }
        self.settings = {
            "brightness": 80,
            "brightness_max": 230,
            "sleep_enabled": False,
            "style": "bvg_platform",
            "theme": "amber",
            "styles": ["led_matrix", "bvg_platform", "bvg_compact", "london"],
            "themes": ["bvg", "bvg_white", "amber", "red", "green", "custom"],
            "display_on": True,
        }
        self.host = ""
        # Set by a test that wants the settings to take a while.
        self.hold: asyncio.Event | None = None
        self.reads = 0

    def _refusal(self, request: web.Request) -> web.Response | None:
        if not self.known_name:
            return web.Response(status=302, headers={"Location": "http://192.168.1.5/"})
        # The firmware compares the bytes, and keeps the password as UTF-8.
        expected = BasicAuth("admin", self.password, encoding="utf-8").encode()
        if request.headers.get("Authorization") != expected:
            return web.Response(status=401)
        return None

    async def get_status(self, request: web.Request) -> web.Response:
        return self._refusal(request) or web.json_response(self.status)

    async def get_settings(self, request: web.Request) -> web.Response:
        self.reads += 1
        answer = self._refusal(request) or web.json_response(self.settings)
        if self.hold:
            await self.hold.wait()
        return answer

    async def post_settings(self, request: web.Request) -> web.Response:
        if refusal := self._refusal(request):
            return refusal
        values = dict(await request.post())
        self.posts.append(values)
        for key, value in values.items():
            if key in ("display_on", "sleep_enabled"):
                value = value == "1"
            elif key == "brightness":
                value = int(value)
            self.settings[key] = value
            if key == "display_on":
                self.status[key] = value
        return web.json_response({"ok": True})


@pytest.fixture(autouse=True)
def _custom_integration(enable_custom_integrations, socket_enabled):
    """Load the integration from this repository, and allow local sockets."""


@pytest.fixture
async def display(hass, aiohttp_server):
    """A display on this machine, and Home Assistant without its web pages."""
    fake = FakeDisplay()
    app = web.Application()
    app.router.add_get("/api/status", fake.get_status)
    app.router.add_get("/api/settings", fake.get_settings)
    app.router.add_post("/api/settings", fake.post_settings)
    server = await aiohttp_server(app)
    fake.host = f"127.0.0.1:{server.port}"
    for component in ("http", "frontend"):
        mock_component(hass, component)
    # Registers the card with the frontend, which is not there.
    with patch("custom_components.bvg_display.async_setup", return_value=True):
        yield fake
