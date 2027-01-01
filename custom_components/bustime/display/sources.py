"""Fetches feeds and converts each to the shape the widgets expect."""
import json
import math
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

LONDON = ZoneInfo("Europe/London")


def request(url, body=None, timeout=10, headers=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data, {"Content-Type": "application/json",
                                             "User-Agent": "led-dashboard", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode()


def request_json(url):
    return json.loads(request(url, timeout=5))


def parse_time(value):
    """Accepts a datetime, ISO 8601, a Unix timestamp, or HH:MM meaning its nearest occurrence."""
    if isinstance(value, datetime):
        return value.astimezone(LONDON)
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value, LONDON)
    if len(value) == 5 and value[2] == ":":
        now = datetime.now(LONDON)
        t = now.replace(hour=int(value[:2]), minute=int(value[3:]), second=0, microsecond=0)
        return t + timedelta(days=round((now - t).total_seconds() / 86400))
    t = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return (t if t.tzinfo else t.replace(tzinfo=LONDON)).astimezone(LONDON)


def times(rows):
    return sorted(({**r, "at": parse_time(r["at"])} for r in rows), key=lambda r: r["at"])


def tfl_arrivals(cfg):
    rows = json.loads(request(f"https://api.tfl.gov.uk/StopPoint/{cfg['stop']}/Arrivals"))
    return times({"at": r["expectedArrival"]} for r in rows if r["lineId"] == cfg["line"].lower())


# TfL severity numbers, worst first. Any others are notices, which rank just above good service.
WORST_FIRST = (1, 20, 16, 4, 2, 3, 11, 5, 8, 6, 7, 9)


def _badness(severity):
    if severity in WORST_FIRST:
        return WORST_FIRST.index(severity)
    return 99 if severity in (10, 18) else 50


def tfl_status(cfg):
    rows = json.loads(request(f"https://api.tfl.gov.uk/Line/{','.join(cfg['lines'])}/Status"))
    return {r["id"]: min((s["statusSeverity"] for s in r["lineStatuses"]), key=_badness) for r in rows}


def open_meteo(cfg):
    query = urllib.parse.urlencode({
        "latitude": cfg["latitude"], "longitude": cfg["longitude"], "forecast_days": 2,
        "timezone": "Europe/London", "wind_speed_unit": "mph",
        "current": "temperature_2m,weather_code,is_day",
        "hourly": "temperature_2m,apparent_temperature,precipitation_probability,"
                  "precipitation,uv_index,wind_gusts_10m,weather_code"})
    r = json.loads(request("https://api.open-meteo.com/v1/forecast?" + query))
    c, h = r["current"], r["hourly"]
    keys = {"temp": "temperature_2m", "feels": "apparent_temperature",
            "rain_chance": "precipitation_probability", "rain_mm": "precipitation",
            "uv": "uv_index", "gust_mph": "wind_gusts_10m",
            "code": "weather_code"}
    return {"now": {"temp": c["temperature_2m"], "code": c["weather_code"], "is_day": bool(c["is_day"])},
            "hours": [{"at": parse_time(t), **{k: h[v][i] or 0 for k, v in keys.items()}}
                      for i, t in enumerate(h["time"])]}


def number(cfg, state, attributes):
    """Reads any numeric sensor."""
    try:
        value = float(state)
    except ValueError:  # "unknown"
        return None
    return value if math.isfinite(value) else None


RTT = "https://data.rtt.io"
_access = {}  # the token from the form -> (access token, expiry)


def _rtt(path, token):
    return json.loads(request(RTT + path, headers={"Authorization": f"Bearer {token}"}) or "{}")


def _rtt_access(token):
    """Swaps a refresh token for a short-lived access token, and keeps it until it expires."""
    access, expires = _access.get(token, (None, 0))
    if time.time() > expires - 60:
        try:
            r = _rtt("/api/get_access_token", token)
            access, expires = r["token"], parse_time(r["validUntil"]).timestamp()
        except urllib.error.HTTPError as e:
            if e.code not in (400, 401, 403):
                raise
            access, expires = token, time.time() + 3600  # it may already be an access token
        _access[token] = access, expires
    return access


def rtt_services(cfg):
    """Passenger trains between two stations, from an hour ago so that late ones are included."""
    start = datetime.now(LONDON).replace(microsecond=0) - timedelta(hours=1)
    query = urllib.parse.urlencode({"code": f"gb-nr:{cfg['from'].upper()}", "filterTo": f"gb-nr:{cfg['to'].upper()}",
                                    "timeFrom": start.isoformat(), "timeWindow": 240})
    try:
        r = _rtt("/rtt/location?" + query, _rtt_access(cfg["token"]))
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            _access.pop(cfg["token"], None)
        raise
    return [s for s in r.get("services") or []
            if s["scheduleMetadata"].get("inPassengerService", True)
            and s["scheduleMetadata"].get("modeType", "TRAIN") == "TRAIN"]


def run_by(service, operators):
    """Matches an operator's name or code. No operators means any."""
    operator = service["scheduleMetadata"].get("operator") or {}
    return not operators or not {o.strip().lower() for o in operators}.isdisjoint(
        str(operator.get(k)).lower() for k in ("name", "code"))


def realtime_trains(cfg):
    out = []
    for s in rtt_services(cfg):
        times_here = s.get("temporalData") or {}
        departure = times_here.get("departure") or {}
        if not run_by(s, cfg.get("operators")) or not departure.get("scheduleAdvertised"):
            continue
        scheduled = parse_time(departure["scheduleAdvertised"])
        if departure.get("isCancelled") or times_here.get("displayAs") in ("CANCELLED", "DIVERTED"):
            out.append({"at": scheduled, "status": "cancelled"})
        elif not departure.get("realtimeActual"):  # not left yet
            at = parse_time(departure.get("realtimeForecast") or departure["scheduleAdvertised"])
            out.append({"at": at, "status": "delayed" if at - scheduled >= timedelta(minutes=1) else "on_time"})
    return times(out)


def normalise(value):
    """Lists from templates hold rows with an "at" time."""
    return times(value) if isinstance(value, list) else value


REMOTE = {f.__name__: f for f in (tfl_arrivals, tfl_status, open_meteo, realtime_trains)}
ENTITY = {f.__name__: f for f in (number,)}
