"""The mode and brightness selectors. Each offers "auto" or a fixed choice."""
from homeassistant.components.select import SelectEntity
from homeassistant.helpers.restore_state import RestoreEntity


async def async_setup_entry(hass, entry, async_add_entities):
    display = entry.runtime_data
    async_add_entities([
        Choice(display, "mode", "mdi:bus-clock", [str(m) for m in display.config["modes"]]),
        Choice(display, "brightness", "mdi:brightness-6", ["min", "medium", "full"])])


class Choice(SelectEntity, RestoreEntity):
    _attr_should_poll = False

    def __init__(self, display, key, icon, options):
        self.display, self.key = display, key
        self._attr_name = f"Bustime {key}"
        self._attr_unique_id = f"bustime_{key}"
        self._attr_icon = icon
        self._attr_options = ["auto", *options]

    @property
    def current_option(self):
        return self.display.selected[self.key]

    async def async_added_to_hass(self):
        last = await self.async_get_last_state()
        if last and last.state in self.options:
            self.display.selected[self.key] = last.state

    async def async_select_option(self, option):
        self.display.selected[self.key] = option
        self.async_write_ha_state()
