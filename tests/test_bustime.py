import json
import sys
import unittest
import urllib.error
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "custom_components/bustime"))
from display import demo, sources
from display.defaults import AWAY_RULE, LEVELS, RULES, build
from display.modes import Steady, auto_level, choose, room_light, validate
import display.render as render_module
from display.render import clothing, render
from display.sources import LONDON, parse_time
from display.wled import packets

CONFIG = build({**demo.OPTIONS, "rules": [AWAY_RULE, *RULES]}, 51.5, -0.1)
NOW = datetime(2027, 1, 4, 7, 50, tzinfo=LONDON)  # a Monday


class Modes(unittest.TestCase):
    def mode(self, when, home="1"):
        return choose(CONFIG, when, {"zone.home": home})

    def test_schedule(self):
        validate(CONFIG)
        self.assertEqual(self.mode(NOW), "morning")
        self.assertEqual(self.mode(NOW.replace(day=3)), "day")  # Sunday
        self.assertEqual(self.mode(NOW.replace(hour=23)), "night")
        self.assertEqual(self.mode(NOW.replace(hour=3)), "night")
        self.assertEqual(self.mode(NOW.replace(hour=8, minute=59)), "morning")
        self.assertEqual(self.mode(NOW.replace(hour=9, minute=0)), "day")
        self.assertEqual(self.mode(NOW.replace(hour=19, minute=59)), "day")
        self.assertEqual(self.mode(NOW.replace(hour=20, minute=0)), "night")

    def test_nobody_home(self):
        self.assertEqual(self.mode(NOW, home="0"), "off")


class Brightness(unittest.TestCase):
    def test_room_light_only_changes_past_a_threshold(self):
        for previous, between in ((None, "low"), ("low", "low"), ("high", "high")):
            got = [room_light(v, LEVELS, previous) for v in (None, 0, 9.9, 10, 20, 20.1)]
            self.assertEqual(got, [None, "low", "low", between, between, "high"])

    def test_night_is_dimmer_than_other_modes(self):
        def levels(name, **mode):
            return [auto_level(name, mode, light) for light in (None, "low", "high")]
        for name in ("morning", "day"):
            self.assertEqual(levels(name), [None, "medium", "full"])
        self.assertEqual(levels("night"), [None, "min", "medium"])
        self.assertEqual(levels("bedtime", dim=True), [None, "min", "medium"])

    def test_brief_changes_are_ignored(self):
        steady = Steady(hold=5)
        seen = [steady.update(v, t) for t, v in enumerate(["low", "high", "low", *["high"] * 7])]
        self.assertEqual(seen, ["low"] * 8 + ["high"] * 2)


class Drawing(unittest.TestCase):
    def test_colon_blinks(self):
        lit = [render(CONFIG["modes"]["day"], NOW.replace(second=s), {}).getpixel((31, 16)) != (0, 0, 0)
               for s in range(4)]
        self.assertEqual(lit, [True, False, True, False])

    def test_snow_bars_are_grey(self):
        def bar(code, mm):
            hour = {"at": NOW.replace(minute=0), "code": code, "rain_mm": mm, "rain_chance": 100}
            return render({"widgets": [{"type": "rain"}]}, NOW, {"weather": {"hours": [hour]}}).getpixel((1, 5))
        self.assertEqual([bar(61, 1), bar(61, 0), bar(73, 1), bar(73, 0)],
                         [render_module.BLUE, (15, 45, 100), (190, 190, 190), (60, 60, 60)])

    def test_bus_colors(self):
        mode = {"widgets": [{"type": "bus", "walk": 1}]}
        names = {getattr(render_module, n): n for n in ("DIM", "AMBER", "GREEN", "WHITE")}
        got = []
        for m in (0, 1, 3, 4, 5, 6, 12):
            img = render(mode, NOW, {"buses_1": [{"at": NOW + timedelta(minutes=m)}]}).crop((0, 15, 64, 22))
            got += [names[c] for _, c in img.getcolors() if c != (0, 0, 0)]
        self.assertEqual(got, ["DIM", "AMBER", "AMBER", "GREEN", "GREEN", "WHITE", "WHITE"])

    def test_close_bus_times_are_joined_not_hidden(self):
        group = render_module.group_times
        self.assertEqual(group([(10, 1), (40, 8)], 0, 63), [(8, [1]), (38, [8])])
        self.assertEqual([m for _, m in group([(29, 8), (40, 14)], 0, 63)], [[8, 14]])  # would read as 814
        self.assertEqual([m for _, m in group([(20, 4), (23, 5), (50, 13)], 0, 63)], [[4, 5], [13]])
        self.assertEqual([m for _, m in group([(40, 4), (37, 5), (10, 13)], 0, 63)], [[13], [5, 4]])

    def test_bus_times_stay_inside_the_widget(self):
        for home in ("left", "right"):
            for joined in (False, True):
                mode = {"widgets": [{"type": "bus", "x": 64, "home": home, "joined": joined}]}
                for mins in ([0] * 9, [20] * 9, [0, 4, 5, 13], list(range(21)), [45]):
                    buses = [{"at": NOW + timedelta(minutes=m)} for m in mins]
                    left, _, right, _ = render(mode, NOW, {"buses_1": buses}).crop((0, 15, 256, 23)).getbbox()
                    self.assertTrue(64 <= left and right <= 128, (home, joined, mins))

    def test_both_directions_share_one_home(self):
        west, east = ({"widgets": [w for w in CONFIG["modes"]["day"]["widgets"] if w.get("stop") == n]} for n in (1, 2))
        house = (187, 24, 196, 32)
        self.assertEqual(render(west, NOW, {}).crop(house).tobytes(), render(east, NOW, {}).crop(house).tobytes())

    def test_a_distant_bus_shows_when_it_is_the_only_one(self):
        def times(*mins, walk=0):
            with patch("display.render.group_times", wraps=render_module.group_times) as group:
                render({"widgets": [{"type": "bus", "walk": walk}]}, NOW,
                       {"buses_1": [{"at": NOW + timedelta(minutes=m)} for m in mins]})
            return [m for _, m in group.call_args.args[0]]
        self.assertEqual((times(25, 40), times(8, 25)), ([25], [8]))
        self.assertEqual(times(2, 24, 30, walk=5), [2, 24])  # 2 is too late, so show the next one too
        self.assertEqual(times(2, 22, 35, walk=30), [2, 35])

    def test_bunched_buses_at_the_end_stay_apart_and_in_order(self):
        for home, order in (("left", [18, 19, 20]), ("right", [20, 19, 18])):
            for joined in (False, True):
                mode = {"widgets": [{"type": "bus", "home": home, "joined": joined}]}
                buses = [{"at": NOW + timedelta(minutes=m)} for m in (18, 19, 20)]
                with patch("display.render.group_times", wraps=render_module.group_times) as group:
                    render(mode, NOW, {"buses_1": buses})
                xs = sorted(x for x, _ in group.call_args.args[0])
                self.assertTrue(all(b - a >= 3 for a, b in zip(xs, xs[1:])), xs)
                self.assertEqual([m for _, g in render_module.group_times(*group.call_args.args) for m in g], order)

    def test_hot_water_colors(self):
        mode = {"widgets": [{"type": "water"}]}
        for temp, color in ((58.1, render_module.RED), (58, render_module.AMBER), (50, render_module.AMBER),
                            (49.9, render_module.BLUE), (None, render_module.DIM)):
            self.assertEqual(render(mode, NOW, {"water": temp}).getpixel((7, 3)), color)

    def test_every_mode_draws_with_and_without_data(self):
        for mode in CONFIG["modes"].values():
            for data in ({}, demo.data(NOW), {"buses_1": [], "buses_2": [], "trains": [], "status": {}}):
                self.assertEqual(render(mode, NOW, data).size, (256, 64))

    def test_night_forecast_is_for_the_day_ahead(self):
        for now, day in ((NOW.replace(hour=22), "Tuesday"), (NOW.replace(hour=1), "Monday")):
            with patch("display.render.text", wraps=render_module.text) as text:
                render(CONFIG["modes"]["night"], now, demo.data(now))
            self.assertIn(day, [c.args[3] for c in text.call_args_list])

    def test_clothing(self):
        def wear(**kw):
            hour = {"temp": 20, "feels": 20, "rain_chance": 0, "rain_mm": 0, "uv": 0, "gust_mph": 0, **kw}
            return clothing({"hours": [{"at": NOW + timedelta(hours=1), **hour}]}, NOW)
        self.assertEqual(wear(), ["tshirt"])
        self.assertEqual(wear(feels=12), ["jumper"])
        self.assertEqual(wear(feels=0, rain_chance=80, rain_mm=1), ["coat", "hat", "umbrella"])
        self.assertEqual(wear(uv=5), ["tshirt", "sun_care"])


class Options(unittest.TestCase):
    def test_form_answers_reach_the_widgets(self):
        widgets = {w["type"]: w for w in CONFIG["modes"]["morning"]["widgets"]}
        self.assertEqual((widgets["bus"]["label"], widgets["bus"]["heading"]), ("42", "WEST"))
        self.assertEqual(widgets["trains"]["walk"], 15)

    def test_only_the_panel_address_is_needed(self):
        config = build({"host": "x"}, 51.5, -0.1)
        validate(config)
        self.assertEqual(list(config["feeds"]), ["weather"])
        for mode in config["modes"].values():
            render(mode, NOW, {})


    def test_bad_layout_is_rejected(self):
        for widget in ({"type": "nope"}, {"type": "clock", "colour": "red"}):
            with self.assertRaises((ValueError, TypeError)):
                validate(build({"host": "x", "modes": {"day": {"brightness": 9, "widgets": [widget]}},
                                "rules": [{"mode": "day"}]}, 0, 0))


class Data(unittest.TestCase):
    def test_worst_tube_status_wins(self):
        body = '[{"id":"northern","lineStatuses":[{"statusSeverity":10},{"statusSeverity":9},{"statusSeverity":6}]}]'
        with patch.object(sources, "request", return_value=body):
            self.assertEqual(sources.tfl_status({"lines": ["northern"]}), {"northern": 6})

    def test_notices_do_not_hide_delays(self):
        body = '[{"id":"thameslink","lineStatuses":[{"statusSeverity":0},{"statusSeverity":9},{"statusSeverity":10}]}]'
        with patch.object(sources, "request", return_value=body):
            self.assertEqual(sources.tfl_status({"lines": ["thameslink"]}), {"thameslink": 9})

    def test_clock_times_pick_nearest_day(self):
        class Clock(datetime):
            @classmethod
            def now(cls, tz=None):
                return cls.fixed

        with patch.object(sources, "datetime", Clock):
            Clock.fixed = datetime(2027, 1, 31, 23, 50, tzinfo=LONDON)
            self.assertEqual(parse_time("00:10"), datetime(2027, 2, 1, 0, 10, tzinfo=LONDON))
            Clock.fixed = datetime(2027, 2, 1, 0, 5, tzinfo=LONDON)
            self.assertEqual(parse_time("23:58"), datetime(2027, 1, 31, 23, 58, tzinfo=LONDON))

    def test_number(self):
        self.assertEqual([sources.number({}, s, {}) for s in ("57.5", "unknown", "nan")], [57.5, None, None])

    def test_realtime_trains(self):
        def train(scheduled, forecast=None, operator="Thameslink", display="CALL", passenger=True, **extra):
            departure = {"scheduleAdvertised": f"2027-01-04T{scheduled}:00Z", **extra}
            if forecast:
                departure["realtimeForecast"] = f"2027-01-04T{forecast}Z"
            return {"scheduleMetadata": {"operator": {"code": operator[:2], "name": operator},
                                         "inPassengerService": passenger, "modeType": "TRAIN"},
                    "temporalData": {"departure": departure, "displayAs": display}}
        services = [train("07:40", "08:20:00"), train("07:45", realtimeActual="2027-01-04T07:46:00Z"),
                    train("08:10", "08:10:30"), train("08:12"), train("08:15", isCancelled=True),
                    train("08:16", display="CANCELLED"), train("08:17", operator="Southern"), train("08:18", passenger=False)]
        cfg = {"token": "x", "from": "vic", "to": "btn"}
        with patch.object(sources, "_rtt_access", return_value="a"), \
                patch.object(sources, "request", return_value=json.dumps({"services": services})) as request:
            got = sources.realtime_trains({**cfg, "operators": ["thameslink "]})
            everyone = sources.realtime_trains(cfg)
        self.assertEqual([(f"{t['at']:%H:%M}", t["status"]) for t in got],
                         [("08:10", "on_time"), ("08:12", "on_time"), ("08:15", "cancelled"),
                          ("08:16", "cancelled"), ("08:20", "delayed")])
        self.assertEqual(len(everyone), 6)
        self.assertIn("code=gb-nr%3AVIC&filterTo=gb-nr%3ABTN", request.call_args.args[0])
        with patch.object(sources, "_rtt_access", return_value="a"), patch.object(sources, "request", return_value=""):
            self.assertEqual(sources.realtime_trains(cfg), [])  # 204: no trains

    def test_realtime_trains_tokens(self):
        calls = []

        def request(url, headers):
            calls.append((url.split("/")[-1].split("?")[0], headers["Authorization"]))
            if "access" in url:
                if "long" in headers["Authorization"]:
                    raise urllib.error.HTTPError(url, 401, "", {}, None)
                return '{"token": "short", "validUntil": "2099-01-01T00:00:00Z"}'
            return "{}"
        with patch.object(sources, "request", request), patch.dict(sources._access, clear=True):
            for token in ("refresh", "refresh", "long", "long"):
                sources.rtt_services({"token": token, "from": "VIC", "to": "BTN"})
        self.assertEqual(calls, [("get_access_token", "Bearer refresh"), ("location", "Bearer short"),
                                 ("location", "Bearer short"), ("get_access_token", "Bearer long"),
                                 ("location", "Bearer long"), ("location", "Bearer long")])


class Ddp(unittest.TestCase):
    def test_frame_is_rebuilt_from_packets(self):
        rgb = render(CONFIG["modes"]["morning"], NOW, demo.data(NOW)).tobytes()
        sent, out = list(packets(rgb)), bytearray(len(rgb))
        for p in sent:
            at, size = int.from_bytes(p[4:8], "big"), int.from_bytes(p[8:10], "big")
            self.assertEqual(len(p) - 10, size)
            out[at:at + size] = p[10:]
        self.assertEqual(bytes(out), rgb)
        self.assertEqual([p[0] & 1 for p in sent], [0] * (len(sent) - 1) + [1])


if __name__ == "__main__":
    unittest.main()
