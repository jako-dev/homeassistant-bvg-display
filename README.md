# BVG Departure Display for Home Assistant

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)

A custom Home Assistant integration that shows real-time Berlin public transport (BVG/VBB) departures — complete with a pixel-art LED matrix Lovelace card.

![LED Matrix Card Preview](docs/card-preview.png)

## Features

- **Real-time departures** from any BVG/VBB station, or any stop in Germany via [Transitous](https://transitous.org/)
- **Automatic Transitous fallback** when the BVG API is down
- **Multi-station support** — combine multiple stations in one card
- **Per-station walk time** — hide departures you can't reach in time
- **Custom Lovelace card** with authentic LED matrix panel look
- **Selectable display styles** — colorful LED matrix, or an amber BVG U-Bahn platform display
- **Per-station line filter** — show only the lines you care about at each station
- **UI config flow** — add stations via Settings > Integrations
- **Visual card editor** — configure everything from the dashboard UI, with an
  autocomplete station picker that only lists your BVG departure sensors
- **Transport filters** — show/hide S-Bahn, U-Bahn, Tram, Bus, Ferry, IC/ICE, Regional
- **Configurable departure count** (1, 3, 6, 9, 12, 15)
- **Auto-scrolling** through departures (pauses when card is not visible)
- **Color-coded lines** by transport type
- **Delay indicators** — green (on time), orange (delayed), red (cancelled)
- **Unavailable sensor detection** — shows error state on the LED display
- **Control of the LED display** built from
  [abfahrtsmonitor](https://github.com/jako-dev/abfahrtsmonitor): on and off, brightness,
  design, night mode (see [The LED display](#the-led-display))
- **Options flow** — reconfigure filters and count without removing the integration

## Installation

### HACS (Recommended)

1. Open HACS in Home Assistant
2. Click the three dots menu → **Custom repositories**
3. Add this repository URL: `https://github.com/jako-dev/homeassistant-bvg-display`
4. Category: **Integration**
5. Click **Add** → find "BVG Departure Display" → **Download**
6. Restart Home Assistant

### Manual

1. Copy the `custom_components/bvg_display` folder into your `config/custom_components/` directory
2. Restart Home Assistant

## Setup

1. Go to **Settings → Devices & Services → Add Integration**
2. Search for **"BVG Departure Display"**
3. Choose **Station** (for the LED display itself see [The LED display](#the-led-display))
4. Pick a data source (see [Data sources](#data-sources)) and enter a station name (e.g. "Alexanderplatz")
5. Select your station from the results
6. Configure departure count and transport filters (BVG stations also get the Transitous fallback toggle)
7. Done! Two sensor entities are created per station.

## Entities

Each station creates two sensors:

| Entity | Description |
|--------|-------------|
| `sensor.bvg_<station>_next` | Next departure time (timestamp); line/direction/platform/delay/minutes in attributes |
| `sensor.bvg_<station>_departures` | All departures with full details in attributes |

### Attributes of `*_departures` sensor

```yaml
station_name: "S+U Alexanderplatz"
departures:
  - line: "U2"
    direction: "Pankow"
    product: "subway"
    delay: 0                              # seconds
    platform: "1"
    cancelled: false
    departure_time: "2026-08-18T10:05:00+02:00"
    minutes: 2
  - line: "S7"
    direction: "Ahrensfelde"
    product: "suburban"
    delay: 60                             # seconds (1 min late)
    platform: "3"
    cancelled: false
    departure_time: "2026-08-18T10:08:00+02:00"
    minutes: 5
```

`departure_time` is the absolute departure instant — the card counts down from
it locally, so the display stays accurate between the 30 s polls. `minutes` is
recomputed on every update (i.e. accurate to within the 30 s polling interval)
and is the convenient value for templates and automations; for anything that
needs to be exact, derive it from `departure_time`.

## Lovelace Card

### Register the card resource

The card is registered automatically when the integration loads — both as a frontend
module and, on storage-mode dashboards, as an entry under **Settings → Dashboards →
Resources**. You should not need to do anything here, and you will see a
`/bvg-display/bvg-display-card.js?v=…` resource appear by itself. The integration keeps
that entry's version up to date rather than adding a second one.

> **Do not add it manually as well.** A second entry with a different URL (for example
> without the `?v=` suffix) makes the browser load the card module twice.

If automatic registration ever fails, you can add it manually:

**Settings → Dashboards → Resources → Add Resource:**

```
URL: /bvg-display/bvg-display-card.js
Type: JavaScript Module
```

### Basic card configuration

```yaml
type: custom:bvg-display-card
entities:
  - sensor.bvg_alexanderplatz_departures
rows: 3
scroll_speed: 3000
scroll_enabled: true
```

### Multi-station with walk time

```yaml
type: custom:bvg-display-card
entities:
  - entity: sensor.bvg_bersarinplatz_berlin_departures
    walk_time: 5
  - entity: sensor.bvg_u_weberwiese_berlin_departures
    walk_time: 9
  - entity: sensor.bvg_am_friedrichshain_berlin_departures
    walk_time: 18
rows: 6
scroll_speed: 3000
scroll_enabled: false
show_platform: false
show_header: false
frame_style: flat
```

Departures from all stations are merged and sorted by time. Each station's `walk_time` (in minutes) filters out departures you can no longer reach on foot.

### Display styles

| `style` | Look |
|---------|------|
| `led_matrix` (default) | Pixel LED panel with colored line badges and colored delay times |
| `bvg_platform` | Replica of the amber LED train destination display on BVG U-Bahn platforms: printed "Linie / Ziel / Abfahrt" labels, big line and minute digits, and a "Gleis" strip below |

![BVG platform style](docs/card-preview-platform.png)

The `bvg_platform` style comes with color themes (`bvg`: original BVG look,
black with signal yellow; `bvg_white`: black with white; `amber`: classic amber LEDs). In the visual editor you can pick a theme and adjust the frame,
background and LED color with color pickers; choosing a theme again resets them.

```yaml
type: custom:bvg-display-card
style: bvg_platform
theme: bvg             # color preset (default: BVG original)
entities:
  - entity: sensor.bvg_u_hermannplatz_departures
    walk_time: 4
    lines: [U7]
rows: 3
show_platform: true    # "Gleis 2" in the strip below the display
show_header: true      # station name in that strip as well
```

### Card Options

| Option | Default | Description |
|--------|---------|-------------|
| `entities` | (required) | List of `*_departures` sensor entities (string or `{entity, walk_time, lines}` object) |
| `style` | `led_matrix` | Display style: `led_matrix` or `bvg_platform` (see above) |
| `theme` | `bvg` | Color preset of the `bvg_platform` style (`bvg` = original BVG look) |
| `frame_color` | from theme | Housing color of the `bvg_platform` style (hex) |
| `background_color` | from theme | LED field background of the `bvg_platform` style (hex) |
| `led_color` | from theme | Color of the lit LEDs of the `bvg_platform` style (hex) |
| `entity` | — | Single entity (legacy, use `entities` instead) |
| `rows` | `3` | Number of departure rows to display (1–6) |
| `scroll_enabled` | `true` | Enable/disable auto-scrolling through departures |
| `scroll_speed` | `3000` | Auto-scroll interval in milliseconds |
| `show_platform` | `true` | Show platform/track number |
| `show_header` | `false` | Display station name(s) above the panel |
| `blink_arriving` | `false` | Make the row of a train departing now ("sofort") blink once per second, like on BVG platforms |
| `frame_style` | `panel` | Panel border style for `led_matrix`: `panel` (3D frame) or `flat` (minimal) |

### Entity format

In the visual editor you do not need to type entity ids — the station field is an
autocomplete picker filtered to sensors that actually expose departures, so only your
BVG stations are offered. The detection is based on the sensor's attributes, not its
name, so renamed entities still show up.

In YAML, entities can be specified as plain strings (no walk time filtering) or objects:

```yaml
entities:
  # Simple (no walk time filtering)
  - sensor.bvg_alexanderplatz_departures

  # With walk time
  - entity: sensor.bvg_alexanderplatz_departures
    walk_time: 5

  # Only certain lines from this station (case-insensitive)
  - entity: sensor.bvg_alexanderplatz_departures
    walk_time: 5
    lines: [U2, M4]
```

In the visual editor, the line filter is the text field below each station
(comma-separated, empty = all lines).

## The LED display

The same integration controls the physical LED display from
[jako-dev/abfahrtsmonitor](https://github.com/jako-dev/abfahrtsmonitor). It does not need
any station here: the display fetches its own departures.

1. The display has to be set up and on the same network, with a firmware that knows the
   button for switching the display off on its configuration page.
2. **Settings → Devices & Services → Add Integration → "BVG Departure Display" → LED display**
3. Enter its address and the device password that was chosen when it was set up.

| Entity | Description |
|--------|-------------|
| `light.abfahrtsmonitor` | On, off and brightness. Off stays off until it is switched on again. Dark because of the night mode also shows as off; switched on then, it stays lit until the morning |
| `select.abfahrtsmonitor_design` | The design |
| `select.abfahrtsmonitor_led_colour` | The LED colour. It shows with the two one-colour BVG designs, `bvg_platform` and `bvg_compact` |
| `switch.abfahrtsmonitor_night_mode` | Whether the display follows its night hours. The hours themselves are set on its configuration page |
| `sensor.abfahrtsmonitor_wifi_signal` | WiFi signal in dBm |

The entity ids depend on the language of Home Assistant. For example, light the display
while somebody is in the hallway:

```yaml
automation:
  - alias: Departures while somebody is in the hallway
    triggers:
      - trigger: state
        entity_id: binary_sensor.hallway_motion
        to: ["on", "off"]
    actions:
      - action: "light.turn_{{ trigger.to_state.state }}"
        target:
          entity_id: light.abfahrtsmonitor
```

Home Assistant asks the display every 30 seconds, so a change made on the device itself
takes that long to show up. The password is sent over plain HTTP inside your network, as
it is by a browser. If the address or the password changes, use **Reconfigure** in the
menu of the entry. Give the display a fixed address in the router if you use its IP
address.

## Options / Reconfiguration

To change filters or departure count after setup:

1. Go to **Settings → Devices & Services**
2. Find **BVG Departure Display**
3. Click **Configure** on the station entry
4. Adjust settings and save

## Data sources

Each station uses one of two sources, chosen when it is added. The sensors look
the same either way, so the card needs no changes.

| Source | Coverage | Polling |
|--------|----------|---------|
| **BVG/VBB** ([v6.bvg.transport.rest](https://v6.bvg.transport.rest/)) | Berlin & Brandenburg | every 30 s |
| **Transitous** ([transitous.org](https://transitous.org/)) | All of Germany and much of Europe, realtime where the operator publishes it (VBB/BVG included) | every 60 s |

**Transitous fallback:** the community-run BVG API sometimes times out. BVG
stations therefore switch to Transitous automatically while the BVG API is
failing and back as soon as it answers again. The fallback can be turned off per
station under **Configure**. While it is active, Transitous is queried at most
once a minute; the `*_departures` sensor shows which source is live in its
`data_source` attribute (`bvg` or `transitous`).

Notes:
- No API key needed for either source.
- Every Transitous request sends a User-Agent with the integration name, version
  and this repository's URL, as the [Transitous usage policy](https://transitous.org/api/)
  requires. Transitous is a volunteer-run service for non-commercial open-source
  use; please keep the number of Transitous stations reasonable.
- All requests go through Home Assistant's shared HTTP session.

Departure data from Transitous comes from many open data providers, see
[transitous.org/sources](https://transitous.org/sources/). The sensors carry this
attribution whenever they show Transitous data.

## Troubleshooting

| Problem | Solution |
|---------|----------|
| "Config entry already been setup" | Fixed — the entry no longer keeps state in `hass.data`, so reloads can't collide. |
| Error / "Sensor nicht verfuegbar" after changing options | Fixed — option changes are applied in place instead of reloading the entry, so entities are never torn down. |
| Brief "Sensor nicht verfuegbar" on HA restart | Expected while the integration loads. The card keeps showing the last departures for up to 2 minutes to bridge the gap. |
| No departures shown | BVG API may be temporarily down; with the Transitous fallback on (default) the station switches over automatically. Short outages (up to 3 failed polls) are bridged with cached data; longer ones mark the entities unavailable and auto-retry. |
| Card not rendering | Make sure the resource is registered (usually automatic). Check browser console. |
| Entity unavailable | Check HA logs for API errors; verify internet connectivity |
| Card shows "Sensor nicht verfuegbar" | The configured entity doesn't exist or is in `unavailable` state |
| Stale data | The coordinator polls every 30s. Check `last_updated` on the entity |
| "The display does not answer to this name" | The display only answers under its IP address and `abfahrtsmonitor.local`. Router names like `abfahrtsmonitor.fritz.box` do not work |
| `abfahrtsmonitor.local` is not found | Home Assistant cannot resolve mDNS names in every installation (Docker without host networking). Use the IP address |

## Tests

```bash
pip install -r requirements_test.txt
pytest
```

They run the LED display part of the integration in a real Home Assistant core against a
stand-in for the display.

## Brand icon

The integration ships its own icon in `custom_components/bvg_display/brand/`
(`icon.png` 256×256 and `icon@2x.png` 512×512). Home Assistant **2026.3+** serves brand
images from that directory, checking it before the brands CDN, so the icon shows up on
Settings → Devices & Services and in the HACS list with no separate submission. On older
cores the directory is simply ignored.

The artwork is the departure board itself, drawn with the same 5×7 pixel font as the
Lovelace card. Regenerate it after changing the font with:

```bash
pip install Pillow
python3 scripts/generate_icon.py
```

> The HACS **browse** list, for repositories you have not downloaded yet, has no local
> directory to read and still falls back to the CDN. Only a pull request to
> [home-assistant/brands](https://github.com/home-assistant/brands) (under
> `custom_integrations/bvg_display/`) changes that listing.

## License

MIT, see [LICENSE](LICENSE).
