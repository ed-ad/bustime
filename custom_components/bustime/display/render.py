"""Draws widgets on the canvas. Data shapes are described in the README."""
import math
from datetime import datetime, timedelta

from PIL import Image, ImageDraw

from .font import big_digit, text, width
from .icons import icon, weather_icon

SIZE = (256, 64)
WHITE, GREY, DIM = (255, 255, 255), (130, 140, 155), (60, 65, 75)
GREEN, AMBER, RED, BLUE = (0, 210, 70), (255, 140, 0), (255, 30, 20), (40, 120, 255)
SNOW_CODES = (71, 73, 75, 77, 85, 86)
WIDGETS = {}


def widget(fn):
    WIDGETS[fn.__name__] = fn
    return fn


def minutes_until(at, now):
    return math.floor((at - now).total_seconds() / 60)


@widget
def clock(d, x, y, now, data, color=WHITE, date=True):
    color = tuple(color)
    for dx, ch in zip((2, 16, 36, 50), now.strftime("%H%M")):
        big_digit(d, x + dx, y + 8, ch, color)
    for dy in (16, 26) if now.second % 2 == 0 else ():  # blinks to show the display is live
        d.rectangle((x + 31, y + dy, x + 32, y + dy + 2), fill=color)
    if date:
        s = f"{now:%a} {now.day} {now:%b}"
        text(d, x + (64 - width(s)) // 2, y + 47, s, GREY if color == WHITE else color)


@widget
def weather(d, x, y, now, data, heading=None, high_low=True):
    if heading:
        text(d, x + 1, y, heading, GREY)
        y += 14
    w = data.get("weather")
    if not w:
        return text(d, x + 20, y + 5, "--", DIM)
    weather_icon(d, x + 1, y, w["now"]["code"], w["now"]["is_day"])
    temp = f"{round(w['now']['temp'])}°"
    text(d, x + 23, y + 2, temp, WHITE, scale=2)
    today = [h["temp"] for h in w["hours"] if h["at"].date() == now.date()]
    if high_low and today and len(temp) < 4:
        for value, color, dy in ((max(today), AMBER, 2), (min(today), BLUE, 10)):
            s = str(round(value))
            text(d, x + 63 - width(s, small=True), y + dy, s, color, small=True)


def upcoming(w, now, hours):
    start = now.replace(minute=0, second=0, microsecond=0)
    return [h for h in w["hours"] if start <= h["at"] < start + timedelta(hours=hours)]


@widget
def rain(d, x, y, now, data, hours=12):
    """Hourly bars: height is the chance of rain (blue) or snow (grey), brightness is how heavy."""
    d.line((x + 1, y + 14, x + 62, y + 14), fill=DIM)
    if not data.get("weather"):
        return
    step = 62 // hours
    for i, h in enumerate(upcoming(data["weather"], now, hours)):
        left = x + 1 + i * step
        height = round(h["rain_chance"] / 100 * 13)
        light, heavy = ((60, 60, 60), (190, 190, 190)) if h["code"] in SNOW_CODES else ((15, 45, 100), BLUE)
        color = heavy if h["rain_mm"] >= 0.2 else light
        if height:
            d.rectangle((left, y + 14 - height, left + step - 2, y + 13), fill=color)
        if h["at"].hour % 6 == 0:
            d.line((left, y + 14, left, y + 15), fill=WHITE)


def clothing(w, now, hours=11):
    """Icon names for what to wear over the next few hours."""
    ahead = upcoming(w, now, hours)
    if not ahead:
        return []
    feels = min(h["feels"] for h in ahead)
    out = ["coat" if feels < 8 else "jumper" if feels < 16 else "tshirt"]
    if feels < 3:
        out.append("hat")
    if any(h["rain_chance"] >= 40 and h["rain_mm"] >= 0.2 for h in ahead):
        out.append("umbrella")
    if max(h["uv"] for h in ahead) >= 3:
        out.append("sun_care")
    if max(h["gust_mph"] for h in ahead) >= 40:
        out.append("windy")
    return out[:4]


@widget
def clothes(d, x, y, now, data, hours=11):
    for i, name in enumerate(clothing(data["weather"], now, hours) if data.get("weather") else []):
        icon(d, x + 1 + i * 16, y, name)


@widget
def water(d, x, y, now, data):
    """16 pixels wide: a drop above the hot water temperature. It covers the fourth clothes icon."""
    temp = data.get("water")
    color = DIM if temp is None else RED if temp > 58 else BLUE if temp < 50 else AMBER
    d.rectangle((x, y, x + 15, y + 15), fill=(0, 0, 0))
    for dy, half in enumerate((0, 1, 2, 3, 3, 2, 1)):
        d.line((x + 7 - half, y + dy, x + 7 + half, y + dy), fill=color)
    s = "--" if temp is None else str(math.floor(temp))
    text(d, x + 8 - math.ceil(width(s) / 2), y + 8, s, color)


@widget
def tomorrow(d, x, y, now, data):
    """128 pixels wide: the next day's weather, rain and clothes, for 07:00 to 19:00."""
    day = now if now.hour < 12 else now + timedelta(days=1)  # after midnight, the day ahead
    start = day.replace(hour=7, minute=0, second=0, microsecond=0)
    text(d, x + 1, y, f"{start:%A}", GREY)
    w = data.get("weather")
    hours = upcoming(w, start, 12) if w else []
    if not hours:
        return text(d, x + 1, y + 14, "--", DIM)
    weather_icon(d, x + 1, y + 22, max(h["code"] for h in hours), True)
    temps = [h["temp"] for h in hours]
    for value, color, dy in ((max(temps), AMBER, 14), (min(temps), BLUE, 32)):
        text(d, x + 28, y + dy, f"{round(value)}°"[:3], color, scale=2)
    rain(d, x + 64, y + 6, start, data)
    clothes(d, x + 64, y + 32, start, data, hours=12)


# Pixels from home for each minute mark. Near minutes get more room, so the scale is not even.
TIMELINE = ((0, 0), (1, 8), (2, 15), (5, 23), (10, 33), (20, 50))


def timeline_offset(minutes, length):
    minutes = min(minutes, TIMELINE[-1][0])
    for (m0, p0), (m1, p1) in zip(TIMELINE, TIMELINE[1:]):
        if minutes <= m1:
            return round((p0 + (p1 - p0) * (minutes - m0) / (m1 - m0)) * length / TIMELINE[-1][1])


COMMA = 4  # width of a comma and the gaps around it


def group_times(buses, left, right):
    """Place times above their buses, joining any too close to read apart into one list.

    Takes (x, minutes) pairs, nearest first. Returns (start x, [minutes from left to right]) pairs.
    If even a joined list is too wide, the furthest times are left out.
    """
    def size(group):
        return sum(width(m) for _, m in group) + COMMA * (len(group) - 1)

    def start(group):
        middle = (group[0][0] + group[-1][0]) // 2
        return max(left, min(middle - size(group) // 2, right + 1 - size(group)))

    leftward = bool(buses) and buses[-1][0] < buses[0][0]
    while size(buses) > right + 1 - left:
        buses = buses[:-1]
    groups = [[b] for b in (reversed(buses) if leftward else buses)]
    i = 0
    while i < len(groups) - 1:
        if start(groups[i]) + size(groups[i]) + 6 > start(groups[i + 1]):
            groups[i:i + 2] = [groups[i] + groups[i + 1]]
            i = max(0, i - 1)  # the wider group may now be too close to the one before
        else:
            i += 1
    return [(start(g), [m for _, m in g]) for g in groups]


@widget
def bus(d, x, y, now, data, stop=1, label="BUS", heading="", walk=0, home="left", joined=False):
    """Buses on a line, by minutes from home. home is the end the house is at.

    joined puts the house across the edge of the widget, so two widgets side by side share it.
    """
    if home not in ("left", "right"):
        raise ValueError("home must be left or right")
    edge, way = (x, 1) if home == "left" else (x + (62 if joined else 63), -1)
    house, zero, length = (-1, 8, 50) if joined else (5, 14, 45)
    line = y + 32

    def at(offset):
        return edge + way * offset

    def color(m):
        return DIM if m < walk else AMBER if m < walk + 3 else GREEN if m < walk + 5 else WHITE

    left = x + 1 if home == "right" else max(x, x + 63 - width(f"{label} {heading}".strip()))
    end = text(d, left, y + 2, label, WHITE)
    text(d, end + 5, y + 2, heading, GREY)

    d.line((at(house), line, at(zero + length + 4), line), fill=DIM)
    for m in (1, 2, 5, 10):
        tick = at(zero + timeline_offset(m, length))
        d.line((tick, line, tick, line + 2), fill=GREY)
        text(d, tick - width(m, small=True) // 2, line + 4, m, GREY, small=True)

    buses = data.get(f"buses_{stop}")
    mins = sorted(m for m in (minutes_until(b["at"], now) for b in buses or []) if m >= 0)
    # Later buses are off the end of the line, unless the next one you can catch is among them.
    shown = [m for m in mins if m <= TIMELINE[-1][0]]
    if not any(m >= walk for m in shown):
        shown += [m for m in mins[len(shown):] if m >= walk][:1]
    mins = shown or mins[:1]
    if buses is None:
        text(d, x + 27, y + 15, "--", DIM)
    elif not mins:
        text(d, x + 8, y + 15, "NO BUSES", GREY)

    # Keep part of every bus in sight when they bunch up: push later ones out, then pull back
    # any that went past the end.
    offsets = [timeline_offset(m, length) for m in mins]
    for i in range(1, len(offsets)):
        offsets[i] = max(offsets[i], offsets[i - 1] + 3)
    limit = length
    for i in reversed(range(len(offsets))):
        offsets[i] = max(0, min(offsets[i], limit))
        limit = offsets[i] - 3
    placed = list(zip(offsets, mins))
    for offset, _ in reversed(placed):  # nearest in front, with a dark edge to separate them
        cx = at(zero + offset)
        d.rectangle((cx - 5, line - 8, cx + 5, line - 2), fill=(0, 0, 0))
        icon(d, cx - 4, line - 8, "bus", flip=home == "left")
    icon(d, at(house) - 4, line - 8, "home")

    near_gap = (2, 0) if home == "left" else (0, 2)
    spots = [(at(zero + offset), m) for offset, m in placed]
    for tx, times in group_times(spots, x + near_gap[0], x + 63 - near_gap[1]):
        for i, m in enumerate(times):
            if i:
                d.line((tx + 1, y + 20, tx + 1, y + 21), fill=GREY)
                d.point((tx, y + 22), fill=GREY)
                tx += COMMA - 1
            tx = text(d, tx, y + 15, m, color(m))


@widget
def trains(d, x, y, now, data, label="TRAINS", walk=0, rows=3):
    icon(d, x, y + 2, "train")
    small = width(label) > 48  # too long to fit beside the icon
    text(d, x + 16, y + (5 if small else 4), label, WHITE, small=small)
    if data.get("trains") is None:
        return text(d, x + 1, y + 16, "--", DIM)
    due = [t for t in data["trains"] if minutes_until(t["at"], now) >= walk]
    if not due:
        return text(d, x + 1, y + 16, "NONE", GREY)
    for i, t in enumerate(due[:rows]):
        ty = y + 16 + i * 9
        status = t.get("status", "on_time")
        color = {"cancelled": RED, "delayed": AMBER}.get(status, WHITE)
        text(d, x + 1, ty, f"{t['at']:%H:%M}", color)
        if status == "cancelled":
            text(d, x + 46, ty, "X", RED)
        else:
            s = str(minutes_until(t["at"], now))
            text(d, x + 63 - width(s), ty, s, GREEN if status == "on_time" else AMBER)


LINES = {"northern": ("N", (0, 0, 0)), "jubilee": ("J", (110, 120, 130)),
         "bakerloo": ("B", (150, 75, 10)), "central": ("C", (220, 30, 20)),
         "circle": ("O", (220, 180, 0)), "district": ("D", (0, 120, 50)),
         "hammersmith-city": ("H", (220, 120, 150)), "metropolitan": ("M", (130, 0, 80)),
         "piccadilly": ("P", (0, 30, 170)), "victoria": ("V", (0, 140, 210)),
         "waterloo-city": ("W", (100, 190, 170)), "elizabeth": ("E", (100, 60, 160)),
         "thameslink": ("T", (230, 40, 130))}
SHORT = {1: "CLOSED", 2: "SUSP", 3: "PT SUSP", 4: "CLOSED", 5: "PART", 6: "SEVERE", 7: "REDUCED",
         8: "BUS SVC", 9: "MINOR", 11: "PART", 16: "CLOSED", 20: "CLOSED"}
MILD = (5, 7, 9, 11)


@widget
def status(d, x, y, now, data, lines=("northern", "jubilee", "thameslink")):
    """128 pixels wide: a tick per line, or a symbol with the problem below it."""
    for i, line in enumerate(lines):
        left = x + 1 + i * 43
        letter, color = LINES[line]
        d.rectangle((left, y, left + 8, y + 8), fill=color, outline=color if any(color) else WHITE)
        text(d, left + 2, y + 1, letter, WHITE)
        severity = (data.get("status") or {}).get(line)
        if severity is None:
            text(d, left + 13, y + 1, "--", DIM)
        elif severity in (10, 18):
            icon(d, left + 12, y + 1, "tick")
        elif severity in SHORT:
            color = AMBER if severity in MILD else RED
            text(d, left + 13, y + 1, "!" if severity in MILD else "X", color)
            text(d, left, y + 11, SHORT[severity], color)
        else:  # a notice, such as planned works elsewhere on the line
            icon(d, left + 12, y + 1, "tick")
            text(d, left + 21, y + 1, "I", BLUE)


def render(mode, now: datetime, data):
    img = Image.new("RGB", SIZE)
    d = ImageDraw.Draw(img)
    for spec in mode.get("widgets", []):
        opts = dict(spec)
        WIDGETS[opts.pop("type")](d, opts.pop("x", 0), opts.pop("y", 0), now, data, **opts)
    return img


def led_preview(img, scale=6):
    """Enlarge a frame so each pixel looks like an LED."""
    out = Image.new("RGB", (img.width * scale, img.height * scale), (12, 12, 12))
    d = ImageDraw.Draw(out)
    for y in range(img.height):
        for x in range(img.width):
            c = img.getpixel((x, y))
            d.ellipse((x * scale, y * scale, (x + 1) * scale - 2, (y + 1) * scale - 2),
                      fill=c if any(c) else (24, 24, 24))
    return out
