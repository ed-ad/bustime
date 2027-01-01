"""Setup form, and the options for settings and layout."""
from urllib.error import HTTPError

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, OptionsFlowWithReload
from homeassistant.core import callback
from homeassistant.helpers import selector as sel

from .const import DOMAIN
from .display.defaults import AWAY_RULE, LEVELS, MODES, RULES, TRAIN_KEYS, build
from .display.modes import validate
from .display.render import LINES, SIZE
from .display.sources import request_json, rtt_services, run_by

MINUTES = sel.NumberSelector(sel.NumberSelectorConfig(
    min=0, max=90, mode=sel.NumberSelectorMode.BOX, unit_of_measurement="min"))
SENSOR = sel.EntitySelector(sel.EntitySelectorConfig(domain="sensor"))
SETTINGS = vol.Schema({
    vol.Required("host"): str,
    vol.Optional("bus_line"): str,
    vol.Optional("bus_stop_1"): str,
    vol.Optional("bus_heading_1"): str,
    vol.Optional("bus_stop_2"): str,
    vol.Optional("bus_heading_2"): str,
    vol.Optional("bus_walk", default=1): MINUTES,
    vol.Optional("rtt_token"): sel.TextSelector(sel.TextSelectorConfig(type=sel.TextSelectorType.PASSWORD)),
    vol.Optional("train_from"): str,
    vol.Optional("train_to"): str,
    vol.Optional("train_operators"): sel.TextSelector(sel.TextSelectorConfig(multiple=True)),
    vol.Optional("train_label"): str,
    vol.Optional("train_walk", default=15): MINUTES,
    vol.Optional("status_lines"): sel.SelectSelector(sel.SelectSelectorConfig(
        multiple=True, mode=sel.SelectSelectorMode.DROPDOWN,
        options=[sel.SelectOptionDict(value=x, label=x.replace("-", " & ").title()) for x in LINES])),
    vol.Optional("water_sensor"): SENSOR,
    vol.Optional("light_sensor"): SENSOR,
})
LAYOUT = vol.Schema({
    vol.Required("modes"): sel.ObjectSelector(),
    vol.Required("rules"): sel.ObjectSelector(),
    vol.Required("levels"): sel.ObjectSelector(),
    vol.Optional("feeds"): sel.ObjectSelector(),
})


async def check_settings(hass, data):
    """Returns form errors, after contacting the panel, TfL and Realtime Trains."""
    run = hass.async_add_executor_job
    try:
        info = await run(request_json, f"http://{data['host']}/json/info")
        matrix = info["leds"].get("matrix") or {}
        if (matrix.get("w"), matrix.get("h")) != SIZE:
            return {"host": "wrong_size"}
    except (OSError, ValueError, KeyError):
        return {"host": "cannot_connect"}
    stops = [k for k in ("bus_stop_1", "bus_stop_2") if data.get(k)]
    if stops and not data.get("bus_line"):
        return {"bus_line": "line_needed"}
    for key in stops:
        try:
            lines = await run(request_json, f"https://api.tfl.gov.uk/StopPoint/{data[key]}/Route")
        except (OSError, ValueError):
            return {key: "unknown_stop"}
        if data["bus_line"].lower() not in {r["lineId"] for r in lines}:
            return {key: "not_at_stop"}
    return await run(check_trains, data)


def check_trains(data):
    missing = [k for k in TRAIN_KEYS if not data.get(k)]
    if missing:
        return {missing[0]: "train_details_needed"} if len(missing) < 3 else {}
    try:
        services = rtt_services({"token": data["rtt_token"], "from": data["train_from"], "to": data["train_to"]})
    except HTTPError as e:
        if e.code in (401, 403):
            return {"rtt_token": "bad_token"}
        return {"train_from": "unknown_station"} if e.code in (400, 404) else {"rtt_token": "no_trains_service"}
    except (OSError, ValueError, KeyError):
        return {"rtt_token": "no_trains_service"}
    if services and not any(run_by(s, data.get("train_operators")) for s in services):
        return {"train_operators": "unknown_operator"}
    return {}


def default_rules(hass):
    """Turn off when everyone is out, but only if somebody's location is tracked."""
    tracked = any(p.attributes.get("device_trackers") for p in hass.states.async_all("person"))
    return [AWAY_RULE, *RULES] if tracked else RULES


class BustimeConfigFlow(ConfigFlow, domain=DOMAIN):
    MINOR_VERSION = 3

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            errors = await check_settings(self.hass, user_input)
            if not errors:
                return self.async_create_entry(title="Bustime", data={}, options={
                    **user_input, "rules": default_rules(self.hass)})
        return self.async_show_form(step_id="user", errors=errors, data_schema=(
            self.add_suggested_values_to_schema(SETTINGS, user_input)))

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return BustimeOptionsFlow()


class BustimeOptionsFlow(OptionsFlowWithReload):
    async def async_step_init(self, user_input=None):
        return self.async_show_menu(step_id="init", menu_options=["settings", "layout"])

    def _save(self, schema, user_input):
        kept = {k: v for k, v in self.config_entry.options.items() if k not in schema.schema}
        return {**kept, **user_input}

    async def async_step_settings(self, user_input=None):
        errors = {}
        if user_input is not None:
            errors = await check_settings(self.hass, user_input)
            if not errors:
                return self.async_create_entry(data=self._save(SETTINGS, user_input))
        return self.async_show_form(step_id="settings", errors=errors, data_schema=(
            self.add_suggested_values_to_schema(SETTINGS, user_input or self.config_entry.options)))

    async def async_step_layout(self, user_input=None):
        errors, problem = {}, ""
        if user_input is not None:
            options = self._save(LAYOUT, user_input)
            try:
                validate(build(options, 0, 0))
                for key, default in (("modes", MODES), ("levels", LEVELS)):
                    if options[key] == default:
                        del options[key]  # unchanged, so keep following the defaults
                return self.async_create_entry(data=options)
            except (ValueError, KeyError, TypeError, AttributeError, IndexError) as e:
                errors, problem = {"base": "invalid_layout"}, f"{type(e).__name__}: {e}"
        return self.async_show_form(
            step_id="layout", errors=errors, description_placeholders={"problem": problem},
            data_schema=self.add_suggested_values_to_schema(
                LAYOUT, user_input or {"modes": MODES, "levels": LEVELS, **self.config_entry.options}))
