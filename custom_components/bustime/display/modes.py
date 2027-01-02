"""Chooses the display mode and brightness from Home Assistant states and the clock."""
from datetime import datetime

from . import demo
from .render import WIDGETS, render
from .sources import ENTITY, LONDON, REMOTE

DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def _in_window(now, start, end):
    t = now.strftime("%H:%M")
    return start <= t < end if start <= end else t >= start or t < end


def matches(rule, now, states):
    if "entity" in rule and states.get(rule["entity"]) != str(rule["state"]):
        return False
    if "days" in rule and DAYS[now.weekday()] not in rule["days"]:
        return False
    if "from" in rule and not _in_window(now, rule["from"], rule["to"]):
        return False
    return True


def choose(config, now, states):
    return next(r["mode"] for r in config["rules"] if matches(r, now, states))


def room_light(value, levels, previous):
    """Whether the room is "low" or "high". Readings between the two thresholds change nothing."""
    if value is None:
        return None
    if value > levels["bright_above"]:
        return "high"
    return "low" if value < levels["dark_below"] else previous or "low"


def auto_level(name, mode, light):
    """Night, and any mode marked dim, runs one brightness level below the others."""
    dark, bright = ("min", "medium") if mode.get("dim", name == "night") else ("medium", "full")
    return {"low": dark, "high": bright}.get(light)


class Steady:
    """Passes on a new value once it has lasted a few seconds, so the brightness doesn't flicker."""

    def __init__(self, hold=5):
        self.hold, self.value, self.since = hold, None, None

    def update(self, new, clock):
        if new == self.value:
            self.since = None
        elif self.since is None and self.value is not None:
            self.since = clock
        elif self.value is None or clock - self.since >= self.hold:
            self.value, self.since = new, None
        return self.value


def validate(config):
    levels = config["levels"]
    for name in ("min", "medium", "full"):
        if not 1 <= levels[name] <= 255:
            raise ValueError(f"brightness level {name} must be 1 to 255")
    if not levels["dark_below"] <= levels["bright_above"]:
        raise ValueError("dark_below must not be higher than bright_above")
    for name, feed in config["feeds"].items():
        if feed["source"] not in {*REMOTE, *ENTITY, "ha_template"}:
            raise ValueError(f"feed {name}: unknown source {feed['source']!r}")
    for name, mode in config["modes"].items():
        if not isinstance(name, str):
            raise ValueError('put quotes around "off" in modes and rules')
        if not 0 <= mode["brightness"] <= 255:
            raise ValueError(f"mode {name}: brightness must be 0 to 255")
        for w in mode.get("widgets", []):
            if w.get("type") not in WIDGETS:
                raise ValueError(f"mode {name}: unknown widget {w.get('type')!r}")
    for r in config["rules"]:
        if r["mode"] not in config["modes"]:
            raise ValueError(f"rule uses unknown mode {r['mode']!r}")
        for key in ("from", "to"):
            # An unquoted 23:00 is the number 1380 in YAML.
            if key in r and not (isinstance(r[key], str) and len(r[key]) == 5):
                raise ValueError(f"write rule times as quoted \"HH:MM\", got {r[key]!r}")
    if set(config["rules"][-1]) != {"mode"}:
        raise ValueError("the last rule must be a plain fallback such as {mode: day}")
    now = datetime.now(LONDON)
    for mode in config["modes"].values():  # catches misspelt or bad widget options
        render(mode, now, demo.data(now))
    for r in config["rules"]:
        matches(r, now, {})
