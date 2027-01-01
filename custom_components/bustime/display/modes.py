"""Chooses the display mode from Home Assistant states and the clock."""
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


def validate(config):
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
