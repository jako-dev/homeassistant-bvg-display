"""The LED display as a device: setup, entities, changed passwords."""

import asyncio
import json
from datetime import timedelta
from pathlib import Path

import pytest
from homeassistant.config_entries import (
    SOURCE_REAUTH,
    SOURCE_RECONFIGURE,
    SOURCE_USER,
    ConfigEntryState,
)
from homeassistant.const import CONF_HOST, CONF_PASSWORD
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError

from custom_components.bvg_display.const import CONF_KIND, DOMAIN, KIND_DISPLAY
from custom_components.bvg_display.display import normalize_host
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from .conftest import PASSWORD

LIGHT = "light.abfahrtsmonitor"
STYLE = "select.abfahrtsmonitor_design"
THEME = "select.abfahrtsmonitor_led_colour"
NIGHT = "switch.abfahrtsmonitor_night_mode"
WIFI = "sensor.abfahrtsmonitor_wifi_signal"


async def _start(hass):
    menu = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert menu["type"] is FlowResultType.MENU
    assert menu["menu_options"] == ["station", "display"]
    return await hass.config_entries.flow.async_configure(
        menu["flow_id"], {"next_step_id": "display"}
    )


@pytest.fixture
async def entry(hass, display):
    """A display that is set up."""
    form = await _start(hass)
    result = await hass.config_entries.flow.async_configure(
        form["flow_id"], {CONF_HOST: f" http://{display.host}/ ", CONF_PASSWORD: PASSWORD}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    return result["result"]


def test_host_is_reduced_to_what_is_needed():
    assert normalize_host("192.168.1.5") == "192.168.1.5"
    assert normalize_host(" http://192.168.1.5/ ") == "192.168.1.5"
    assert normalize_host("Abfahrtsmonitor.local/api/status") == "abfahrtsmonitor.local"
    assert normalize_host("http://admin:x@10.0.0.2:81/") == "10.0.0.2:81"


async def test_setup_creates_the_entities(hass, entry):
    assert entry.state is ConfigEntryState.LOADED
    assert entry.unique_id == "aa:bb:cc:dd:ee:01"
    assert not entry.supports_options
    light = hass.states.get(LIGHT)
    assert light.state == "on"
    assert light.attributes["brightness"] == 89  # 80 of 230
    assert hass.states.get(STYLE).state == "bvg_platform"
    assert hass.states.get(THEME).state == "amber"
    assert hass.states.get(NIGHT).state == "off"
    assert hass.states.get(WIFI).state == "-61"


async def test_station_flow_still_starts(hass, display):
    menu = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    form = await hass.config_entries.flow.async_configure(
        menu["flow_id"], {"next_step_id": "station"}
    )
    assert form["type"] is FlowResultType.FORM
    assert form["step_id"] == "station"


async def test_light(hass, entry, display):
    await hass.services.async_call("light", "turn_off", {"entity_id": LIGHT}, blocking=True)
    assert display.posts[-1] == {"display_on": "0"}
    assert hass.states.get(LIGHT).state == "off"

    await hass.services.async_call(
        "light", "turn_on", {"entity_id": LIGHT, "brightness": 255}, blocking=True
    )
    assert display.posts[-1] == {"display_on": "1", "brightness": "230"}
    assert hass.states.get(LIGHT).attributes["brightness"] == 255

    await hass.services.async_call(
        "light", "turn_on", {"entity_id": LIGHT, "brightness": 1}, blocking=True
    )
    assert display.posts[-1]["brightness"] == "5"


async def test_design_and_night_mode(hass, entry, display):
    async def choose(entity, option):
        await hass.services.async_call(
            "select", "select_option", {"entity_id": entity, "option": option}, blocking=True
        )

    await choose(THEME, "green")
    assert display.posts[-1] == {"theme": "green"}
    await choose(STYLE, "london")
    assert display.posts[-1] == {"style": "london"}
    # London has colours of its own. The choice stays open all the same: a
    # scene may set the colour before the design it belongs to.
    assert hass.states.get(THEME).state == "green"
    await choose(THEME, "amber")
    assert display.posts[-1] == {"theme": "amber"}

    await hass.services.async_call("switch", "turn_on", {"entity_id": NIGHT}, blocking=True)
    assert display.posts[-1] == {"sleep_enabled": "1"}
    assert hass.states.get(NIGHT).state == "on"


async def test_night_mode_shows_what_follows(hass, entry, display):
    await hass.services.async_call("switch", "turn_on", {"entity_id": NIGHT}, blocking=True)
    assert hass.states.get(LIGHT).state == "on"
    # It is night: a moment later the display goes dark.
    display.status["display_on"] = display.settings["display_on"] = False
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=3))
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get(LIGHT).state == "off"


async def test_change_during_a_poll_does_not_jump_back(hass, entry, display):
    display.hold = asyncio.Event()
    before = display.reads
    poll = hass.async_create_task(entry.runtime_data.async_refresh())
    while display.reads == before:
        await asyncio.sleep(0.01)
    # The display has already said "on" when it is switched off.
    await hass.services.async_call("light", "turn_off", {"entity_id": LIGHT}, blocking=True)
    display.hold.set()
    await poll
    assert hass.states.get(LIGHT).state == "off"
    assert display.reads == before + 2


@pytest.mark.parametrize("password", ["schlüssel1", "ключ-от-табло"])
async def test_password_beyond_ascii(hass, display, password):
    display.password = password
    form = await _start(hass)
    result = await hass.config_entries.flow.async_configure(
        form["flow_id"], {CONF_HOST: display.host, CONF_PASSWORD: password}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()


@pytest.mark.parametrize(
    ("spoil", "field", "error"),
    [
        (lambda d: setattr(d, "password", "anders"), CONF_PASSWORD, "invalid_auth"),
        (lambda d: setattr(d, "known_name", False), CONF_HOST, "wrong_host"),
        (lambda d: d.status.pop("mac"), "base", "firmware_too_old"),
        (lambda d: setattr(d, "host", "127.0.0.1:1"), "base", "display_unreachable"),
    ],
)
async def test_setup_says_what_is_wrong(hass, display, spoil, field, error):
    spoil(display)
    form = await _start(hass)
    result = await hass.config_entries.flow.async_configure(
        form["flow_id"], {CONF_HOST: display.host, CONF_PASSWORD: PASSWORD}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {field: error}


async def test_same_display_is_not_added_twice(hass, entry, display):
    form = await _start(hass)
    result = await hass.config_entries.flow.async_configure(
        form["flow_id"], {CONF_HOST: display.host, CONF_PASSWORD: PASSWORD}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_changed_password_asks_for_the_new_one(hass, entry, display):
    display.password = "neues-passwort"
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(LIGHT).state == "unavailable"
    flows = hass.config_entries.flow.async_progress()
    assert [f["context"]["source"] for f in flows] == [SOURCE_REAUTH]

    result = await hass.config_entries.flow.async_configure(
        flows[0]["flow_id"], {CONF_PASSWORD: "falsch-falsch"}
    )
    assert result["errors"] == {CONF_PASSWORD: "invalid_auth"}
    result = await hass.config_entries.flow.async_configure(
        flows[0]["flow_id"], {CONF_PASSWORD: "neues-passwort"}
    )
    assert result["reason"] == "reauth_successful"
    await hass.async_block_till_done()
    assert hass.states.get(LIGHT).state == "on"


async def test_new_address(hass, entry, display):
    form = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_RECONFIGURE, "entry_id": entry.entry_id}
    )
    assert form["step_id"] == "reconfigure"
    result = await hass.config_entries.flow.async_configure(
        form["flow_id"], {CONF_HOST: f"http://{display.host}"}
    )
    assert result["reason"] == "reconfigure_successful"
    assert entry.data[CONF_PASSWORD] == PASSWORD

    display.status["mac"] = "AA:BB:CC:DD:EE:02"
    form = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_RECONFIGURE, "entry_id": entry.entry_id}
    )
    result = await hass.config_entries.flow.async_configure(
        form["flow_id"], {CONF_HOST: display.host}
    )
    assert result["reason"] == "another_display"
    await hass.async_block_till_done()


async def test_unreachable_display(hass, display):
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Abfahrtsmonitor",
        data={CONF_KIND: KIND_DISPLAY, CONF_HOST: "127.0.0.1:1", CONF_PASSWORD: PASSWORD},
    )
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_failed_change_is_reported(hass, entry, display):
    display.known_name = False
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call("light", "turn_off", {"entity_id": LIGHT}, blocking=True)
    assert hass.states.get(LIGHT).state == "on"


async def test_unload(hass, entry):
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED


def test_translations_have_the_same_texts():
    folder = Path(__file__).parent.parent / "custom_components" / "bvg_display"

    def keys(node, path=""):
        if not isinstance(node, dict):
            return {path}
        return set().union(*(keys(v, f"{path}/{k}") for k, v in node.items()))

    texts = [
        keys(json.loads((folder / name).read_text(encoding="utf-8")))
        for name in ("strings.json", "translations/en.json", "translations/de.json")
    ]
    assert texts[0] == texts[1] == texts[2]
