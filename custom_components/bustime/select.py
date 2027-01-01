"""The mode selector: "auto", or any mode from the settings."""
from homeassistant.components.select import SelectEntity
from homeassistant.helpers.restore_state import RestoreEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([ModeSelect(entry.runtime_data)])


class ModeSelect(SelectEntity, RestoreEntity):
    _attr_name = "Bustime mode"
    _attr_unique_id = "bustime_mode"
    _attr_icon = "mdi:bus-clock"
    _attr_should_poll = False

    def __init__(self, display):
        self.display = display

    @property
    def options(self):
        return ["auto", *(str(m) for m in self.display.config["modes"])]

    @property
    def current_option(self):
        return self.display.selected if self.display.selected in self.options else "auto"

    async def async_added_to_hass(self):
        last = await self.async_get_last_state()
        if last and last.state in self.options:
            self.display.selected = last.state

    async def async_select_option(self, option):
        self.display.selected = option
        self.async_write_ha_state()
