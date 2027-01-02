# Bustime

A Home Assistant integration that turns a 256 × 64 LED matrix running [WLED](https://kno.wled.ge) into a London travel and weather display. Home Assistant draws the picture and streams it to WLED once a second, so there is nothing else to host and no firmware to change.

Built for four Apollo M-1 panels in a row.

```
Realtime Trains ─┐
TfL ─────────────┼─> Home Assistant (bustime) ── DDP, UDP 4048 ──> WLED on the M-1
Open-Meteo ──────┘
```

**Morning:** weather, buses in one direction, trains and line statuses

![Morning mode](images/morning.png)

**Day:** buses in both directions, meeting at home, instead of trains

![Day mode](images/day.png)

**Night:** dimmed, with the weather now and the forecast for the day ahead

![Night mode](images/night.png)

These pictures use sample data.

## What it shows

| Item | How to read it |
|---|---|
| Weather | Conditions now, temperature, and today's high (amber) and low (blue) |
| Rain and snow bars | One bar per hour for 12 hours. Height is the chance of rain or snow, from 0 to 100%. Blue: rain. Grey: snow. Bright bars mean 0.2 mm or more, with snow measured as melted water. White ticks mark 00:00, 06:00, 12:00 and 18:00 |
| Clothes | Coat, jumper or T-shirt by "feels like" temperature for the next 11 hours, plus a hat (below 3°), umbrella, sun protection (UV 3+) or wind (gusts of 40 mph+) |
| Day ahead | High, low, rain and clothes for 07:00 to 19:00. Shows tomorrow in the evening, and today after midnight |
| Hot water | A drop above the temperature in °C. Red: above 58. Orange: 50 to 58. Blue: below 50 |
| Buses | Each bus on a line leading to your home, with its minutes above. Marks show 1, 2, 5 and 10 minutes, and the line ends at 20. If you can't catch any bus on the line, the next one you can catch waits at its end. Near minutes get more room. Times too close to fit separately share a list, such as `4,5`. Dim: too late. Amber: hurry. Green: time to go. White: a longer wait. With a 1-minute walk, green is 4 to 5 minutes and white is 6 or more |
| Trains | Departure time and minutes. Amber: delayed. Red X: cancelled |
| Line statuses | Tick: good service. Amber `!` or red `X`: a problem, named below. Blue `I`: a notice, such as planned works |

The clock's colon blinks every second while the display is live. `--` means there is no recent data.

Clothes show up to four icons, or three when the hot water is shown.

## Install

Tested with Home Assistant 2026.12.4 and WLED 16.0.1.

1. Add this repository:
   - **Home Assistant 2026.11 or later:** go to **Settings > Marketplace**, select **Add from link** and paste this repository's address. You may be asked to connect a GitHub account.
   - **Earlier versions:** in HACS, open the three-dot menu, select **Custom repositories** and add the address with the type **Integration**.
2. Install **Bustime** and restart Home Assistant.
3. Go to **Settings > Devices & services > Add integration** and choose **Bustime**.

Home Assistant must be able to reach the panel on TCP 80 and UDP 4048. In WLED, **2D Configuration** must be 256 × 64.

### What the form asks for

- **Bus stop IDs:** TfL's ID for one side of the road. Open `https://api.tfl.gov.uk/Line/ROUTE/StopPoints` with your route, find your stop by `commonName` and direction, and copy its `naptanId`. Add the stop across the road as the second stop for day mode.
- **Realtime Trains token:** sign in at the [Realtime Trains API portal](https://api-portal.rtt.io/) and request one. It is free for personal, non-commercial use. Enter it with both station codes to show trains.
- **Only trains run by:** the train company's name, such as `Southern`. Leave it empty to show every company.
- **Line statuses:** Tube lines, the Elizabeth line and Thameslink, from TfL.
- **Hot water sensor:** any sensor in °C.
- **Light sensor:** any numeric sensor. It sets the brightness; see [Brightness](#brightness).
- **Weather** uses Home Assistant's home location, rounded to about 1 km, and comes from Open-Meteo.

To change anything later, select **Configure** on the integration. Changes apply straight away.

## Modes

The integration adds `select.bustime_mode`. Set it from a dashboard, an automation or the Home Assistant API:

```yaml
action: select.select_option
target: {entity_id: select.bustime_mode}
data: {option: night}
```

`auto` follows the rules. Edit modes and rules under **Configure > Modes and layout**. They are checked before saving.

A mode has a brightness (0 to 255, where 0 is off) and a list of widgets. Most widgets are 64 pixels wide, so `x` values of 0, 64, 128 and 192 line up with the panels. For example, to add a bedtime mode:

```yaml
bedtime:
  brightness: 30
  dim: true  # use night's levels with a light sensor
  widgets:
    - {type: clock, x: 0}
    - {type: weather, x: 64, y: 20}
```

The widgets are `clock`, `weather`, `rain`, `clothes`, `water`, `bus` (with `stop: 1` or `stop: 2`), `trains`, `status` and `tomorrow`. The last two are 128 pixels wide, and `water` is 16. For `bus`, `home: left` or `home: right` sets which end the house is at, and `joined: true` on two neighbours makes them share one house. Widgets for anything you haven't set up are left blank.

The first matching rule wins, and the last must be a plain fallback. Rules can test an entity's state, days and times:

```yaml
- {entity: input_boolean.bedtime, state: "on", mode: bedtime}
- {days: [sat, sun], from: "08:00", to: "10:00", mode: morning}
- {mode: day}
```

If anyone in Home Assistant has a tracked device during setup, a rule is included that turns the display off when nobody is home.

To add a widget, write a function in `custom_components/bustime/display/render.py` marked `@widget`.

## Brightness

`select.bustime_brightness` has four options: `auto`, `min`, `medium` and `full`. `min` is 1 (the lowest WLED supports), `medium` is 90 and `full` is 255. `auto` follows the light sensor and the mode:

| Mode | Dark room (below 10) | Bright room (above 20) |
|---|---|---|
| `night`, and modes with `dim: true` | `min` | `medium` |
| All others | `medium` | `full` |

Between 10 and 20 the level stays as it was, and a change in the light must last five seconds before it applies. Change the readings and brightness values in **Brightness levels** under **Modes and layout**. They compare with the sensor's own number, whether it reports % or lx.

Without a light sensor reading, `auto` uses the mode's own brightness. A mode with brightness 0 always stays off.

## Feeds

To use your own Home Assistant data, add it to **Extra data feeds** under **Modes and layout**. Write a template that returns JSON in the shape below:

```yaml
buses_1:
  source: ha_template
  every: 30
  template: "{{ [{'at': states('sensor.next_bus')}] | to_json }}"
```

| Feed | Shape |
|---|---|
| `buses_1`, `buses_2` | `[{"at": time}]` |
| `trains` | `[{"at": time, "status": "on_time" \| "delayed" \| "cancelled"}]` |
| `status` | `{"northern": 10, "jubilee": 9}`, using TfL severity numbers |
| `water`, `light` | A number |
| `weather` | `now`: `temp`, `code` (WMO), `is_day`. `hours`: list of `at`, `code`, `temp`, `feels`, `rain_chance`, `rain_mm`, `uv`, `gust_mph` |

Times can be ISO 8601, Unix timestamps or `HH:MM`.

### Trains

- Times update every minute while trains are on the display, and not at all otherwise. When trains first appear, `--` may show for a moment while they load.
- The free API allows 100 requests an hour and 1,000 a day. The default morning mode uses about 165 on a weekday, plus a few to renew access. Showing trains for more than about 15 hours a day would reach the limit.
- Late trains stay listed until they leave, for up to an hour after their scheduled time.
- Cancellations are for your departure station. If a train runs but will skip your destination, it may still be listed.

## If something fails

- **A data source:** that item changes to `--` after five missed updates. Everything else carries on.
- **Home Assistant stops or restarts:** WLED returns to its own preset after 2.5 seconds. Set a plain preset in WLED if you don't want an effect to appear.
- **WLED restarts:** the brightness is set again within a minute.

## Development

```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -t .
.venv/bin/python preview.py morning out.png   # sample data, no panel needed
```

For a new version, set `version` in `manifest.json` and publish a GitHub release with the same tag.
