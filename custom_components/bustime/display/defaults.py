"""Default modes and rules, and the step from saved options to a full configuration."""

# Each widget is 64 pixels wide, so x = 0, 64, 128 and 192 line up with the panels.
MODES = {
    "morning": {"brightness": 120, "widgets": [
        {"type": "clock", "x": 0},
        {"type": "weather", "x": 64, "y": 2},
        {"type": "rain", "x": 64, "y": 23},
        {"type": "clothes", "x": 64, "y": 47},
        {"type": "water", "x": 112, "y": 47},
        {"type": "trains", "x": 128},
        {"type": "bus", "x": 192, "stop": 1},
        {"type": "status", "x": 128, "y": 45}]},
    "day": {"brightness": 90, "widgets": [
        {"type": "clock", "x": 0},
        {"type": "weather", "x": 64, "y": 2},
        {"type": "rain", "x": 64, "y": 23},
        {"type": "clothes", "x": 64, "y": 47},
        {"type": "water", "x": 112, "y": 47},
        {"type": "bus", "x": 128, "stop": 2, "home": "right", "joined": True},
        {"type": "bus", "x": 192, "stop": 1, "home": "left", "joined": True},
        {"type": "status", "x": 128, "y": 45}]},
    "night": {"brightness": 10, "widgets": [
        {"type": "clock", "x": 0, "color": [255, 40, 0]},
        {"type": "weather", "x": 64, "y": 8, "heading": "NOW", "high_low": False},
        {"type": "water", "x": 65, "y": 45},
        {"type": "tomorrow", "x": 128, "y": 8}]},
    "off": {"brightness": 0},
}
AWAY_RULE = {"entity": "zone.home", "state": "0", "mode": "off"}
RULES = [
    {"from": "20:00", "to": "06:15", "mode": "night"},
    {"days": ["mon", "tue", "wed", "thu", "fri"], "from": "06:15", "to": "09:00", "mode": "morning"},
    {"mode": "day"},
]
# Brightness for each level, and the light sensor readings that count as a dark or bright room.
LEVELS = {"min": 1, "medium": 90, "full": 255, "dark_below": 10, "bright_above": 20}

TRAIN_KEYS = ("rtt_token", "train_from", "train_to")  # trains need all three


def build(options, latitude, longitude):
    """Turn the form's answers into feeds, and pass walking times and labels to the widgets."""
    feeds = {"weather": {"source": "open_meteo", "every": 900,
                         "latitude": round(latitude, 2), "longitude": round(longitude, 2)}}
    settings = {}  # (widget type, stop number) -> options taken from the form
    for stop in (1, 2):
        if options.get(f"bus_stop_{stop}") and options.get("bus_line"):
            feeds[f"buses_{stop}"] = {"source": "tfl_arrivals", "every": 30,
                                      "stop": options[f"bus_stop_{stop}"], "line": options["bus_line"]}
            settings["bus", stop] = {"label": options["bus_line"], "walk": int(options.get("bus_walk", 0)),
                                     "heading": options.get(f"bus_heading_{stop}", "")}
    if all(options.get(k) for k in TRAIN_KEYS):
        feeds["trains"] = {"source": "realtime_trains", "every": 60, "only_with": "trains",
                           "token": options["rtt_token"],
                           "from": options["train_from"], "to": options["train_to"],
                           "operators": options.get("train_operators")}
        settings["trains", None] = {"label": options.get("train_label", ""),
                                    "walk": int(options.get("train_walk", 0))}
    if options.get("status_lines"):
        feeds["status"] = {"source": "tfl_status", "every": 120, "lines": options["status_lines"]}
        settings["status", None] = {"lines": options["status_lines"]}
    for name in ("water", "light"):
        if options.get(f"{name}_sensor"):
            feeds[name] = {"source": "number", "entity": options[f"{name}_sensor"]}
    feeds.update(options.get("feeds") or {})

    def fill(widget):
        kind = widget.get("type")
        stop = widget.get("stop", 1) if kind == "bus" else None
        needs = {"bus": f"buses_{stop}", "trains": "trains", "status": "status",
                 "water": "water"}.get(kind)
        if needs and needs not in feeds:
            return None  # not set up, so leave the space empty
        return {**settings.get((kind, stop), {}), **widget}

    modes = {name: {**mode, "widgets": [f for w in mode.get("widgets", []) if (f := fill(w))]}
             for name, mode in (options.get("modes") or MODES).items()}
    return {"wled": {"host": options["host"]}, "feeds": feeds, "modes": modes,
            "rules": options.get("rules") or RULES, "levels": options.get("levels") or LEVELS}
