"""Saves a picture of a default mode with sample data, without Home Assistant or the panel."""
import argparse
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "custom_components/bustime"))
from display import demo  # noqa: E402
from display.defaults import MODES, build  # noqa: E402
from display.render import led_preview, render  # noqa: E402
from display.sources import LONDON  # noqa: E402

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("mode", choices=MODES)
p.add_argument("output")
p.add_argument("--at", help="time to show, e.g. 2027-01-04T07:50")
a = p.parse_args()
now = (datetime.fromisoformat(a.at) if a.at else datetime.now()).replace(tzinfo=LONDON)
led_preview(render(build(demo.OPTIONS, 0, 0)["modes"][a.mode], now, demo.data(now))).save(a.output)
