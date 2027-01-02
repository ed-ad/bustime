"""Draws the hallway LED display and streams it to WLED from inside Home Assistant."""
import asyncio
import json
import logging
import time
from datetime import datetime

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.template import Template

from .display import sources
from .display.defaults import RULES, build
from .display.modes import Steady, auto_level, choose, room_light
from .display.render import render
from .display.wled import Wled

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    config = build(entry.options, hass.config.latitude, hass.config.longitude)
    entry.runtime_data = display = Display(hass, config)
    # The selector restores the last mode, so it loads before drawing starts.
    await hass.config_entries.async_forward_entry_setups(entry, [Platform.SELECT])
    display.start()
    entry.async_on_unload(display.stop)
    return True


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """1.2 changed the default times, which are saved at setup. 1.3 replaced the train sensor."""
    if entry.version == 1 and entry.minor_version < 3:
        night, morning, _ = RULES
        options = {k: v for k, v in entry.options.items() if k not in ("train_sensor", "train_terminus")}
        if "rules" in options and entry.minor_version < 2:
            options["rules"] = [night if r == {**night, "from": "21:30"}
                                else morning if r == {**morning, "to": "09:15"} else r
                                for r in options["rules"]]
        hass.config_entries.async_update_entry(entry, options=options, minor_version=3)
    return entry.version == 1


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, [Platform.SELECT])


class Display:
    def __init__(self, hass, config):
        self.hass, self.config = hass, config
        self.wled = Wled(config["wled"]["host"])
        self.selected = {"mode": "auto", "brightness": "auto"}
        self.light = Steady()
        self.values, self.tasks = {}, []
        self.showing = set()  # widget types on the display now

    def start(self):
        run = self.hass.async_create_background_task
        self.tasks = [run(self._poll(name, feed), f"bustime {name}")
                      for name, feed in self.config["feeds"].items()
                      if feed["source"] not in sources.ENTITY]
        self.tasks.append(run(self._draw(), "bustime draw"))

    def stop(self):
        for t in self.tasks:
            t.cancel()

    async def _fetch(self, feed):
        if feed["source"] == "ha_template":
            text = Template(feed["template"], self.hass).async_render(parse_result=False)
            return sources.normalise(json.loads(text))
        return await self.hass.async_add_executor_job(sources.REMOTE[feed["source"]], feed)

    async def _poll(self, name, feed):
        every = feed.get("every", 60)
        while True:
            if feed.get("only_with") and feed["only_with"] not in self.showing:
                await asyncio.sleep(1)
                continue
            try:
                value = await self._fetch(feed)
                self.values[name] = (time.monotonic() + feed.get("max_age", every * 5), value)
            except Exception as e:  # one broken feed must not stop the others
                _LOGGER.warning("%s: %s", name, e)
            await asyncio.sleep(every)

    def _data(self):
        """Current values. Stale or unavailable feeds are left out and draw as '--'."""
        data = {k: v for k, (expires, v) in self.values.items() if time.monotonic() < expires}
        for name, feed in self.config["feeds"].items():
            if feed["source"] in sources.ENTITY:
                state = self.hass.states.get(feed["entity"])
                if state and state.state != "unavailable":
                    data[name] = sources.ENTITY[feed["source"]](feed, state.state, state.attributes)
        return data

    def _mode(self, now):
        if self.selected["mode"] in self.config["modes"]:
            return self.selected["mode"]
        states = {s.entity_id: s.state for r in self.config["rules"]
                  if "entity" in r and (s := self.hass.states.get(r["entity"]))}
        return choose(self.config, now, states)

    def _brightness(self, name, mode, data):
        """The room's light and the mode set the brightness, unless the mode is off or there is no reading."""
        levels = self.config["levels"]
        light = self.light.update(room_light(data.get("light"), levels, self.light.value), time.monotonic())
        level = self.selected["brightness"]
        if level == "auto":
            level = auto_level(name, mode, light)
        return levels[level] if level and mode["brightness"] else mode["brightness"]

    async def _draw(self):
        run = self.hass.async_add_executor_job
        applied, uptime, next_check, failing = None, 0, 0, False
        while True:
            try:
                now = datetime.now(sources.LONDON)
                name = self._mode(now)
                mode = self.config["modes"][name]
                self.showing = {w["type"] for w in mode["widgets"]} if mode["brightness"] else set()
                data = self._data()
                brightness = self._brightness(name, mode, data)
                if time.monotonic() >= next_check:
                    up = await run(self.wled.uptime)
                    next_check = time.monotonic() + 60
                    if up < uptime:
                        applied = None  # WLED restarted, so its brightness was reset
                    uptime = up
                if applied != brightness:
                    await run(self.wled.brightness, brightness)
                    applied = brightness
                if brightness:
                    await run(self.wled.frame, await run(render, mode, now, data))
                failing = False
            except Exception as e:  # keep the clock running whatever goes wrong
                if not failing:
                    _LOGGER.warning("display: %r", e)
                failing = True
            # Once a second: WLED leaves live mode after 2.5 seconds without a frame.
            await asyncio.sleep(1 - time.time() % 1)
