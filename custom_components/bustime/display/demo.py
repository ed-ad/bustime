"""Sample data for previews. Never used when driving the panel."""
from datetime import timedelta


OPTIONS = {"host": "", "bus_line": "42", "bus_walk": 1,
           "bus_stop_1": "-", "bus_heading_1": "WEST", "bus_stop_2": "-", "bus_heading_2": "EAST", "rtt_token": "-", "train_from": "-", "train_to": "-",
           "water_sensor": "-", "light_sensor": "-",
           "train_label": "BRIGHTON", "train_walk": 15, "status_lines": ["northern", "jubilee", "thameslink"]}


def data(now):
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    m = lambda n: now + timedelta(minutes=n, seconds=20)
    return {
        "buses_1": [{"at": m(n)} for n in (3, 8, 14)],
        "buses_2": [{"at": m(n)} for n in (2, 6, 11, 19)],
        "trains": [{"at": m(26), "status": "on_time"}, {"at": m(34), "status": "delayed"},
                   {"at": m(41), "status": "cancelled"}],
        "status": {"northern": 10, "jubilee": 9, "thameslink": 6},
        "water": 61.0,
        "weather": {"now": {"temp": 4.2, "code": 61, "is_day": True},
                    "hours": [{"at": start + timedelta(hours=i), "temp": 3 + (i % 24) / 4,
                               "feels": (i % 24) / 4, "rain_chance": [5, 20, 60, 90, 70, 30][i % 6],
                               "rain_mm": [0, 0, .4, 1.5, .8, 0][i % 6], "uv": 1, "gust_mph": 18,
                               "code": [3, 3, 61, 63, 61, 3][i % 6]}
                              for i in range(48)]},
    }
