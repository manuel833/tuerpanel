"""Farbschema und Ansicht des Displays."""

from homeassistant.components.select import SelectEntity

from . import model
from .entity import LiveEntity


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([Scheme(entry.runtime_data, "scheme"), Layout(entry.runtime_data, "layout")])


LAYOUTS = ["classic", "round", "grid"]


class Scheme(LiveEntity, SelectEntity):
    _attr_translation_key = "scheme"
    _attr_icon = "mdi:palette"
    _attr_capability_attributes = {"tuerpanel_role": "scheme"}

    @property
    def options(self):
        return self.terminal.schemes()

    @property
    def current_option(self):
        return model.scheme_of(self.terminal.cfg)

    async def async_select_option(self, option):
        self.terminal.set_scheme(option)


class Layout(LiveEntity, SelectEntity):
    _attr_translation_key = "layout"
    _attr_icon = "mdi:view-dashboard-outline"

    @property
    def available(self):
        return self.terminal.ext

    @property
    def options(self):
        return LAYOUTS if self.terminal.has_grid else LAYOUTS[:2]

    @property
    def current_option(self):
        option = LAYOUTS[model.setting(self.terminal.cfg, "layout")]
        return option if option in self.options else LAYOUTS[0]

    async def async_select_option(self, option):
        self.terminal.change_settings({"layout": LAYOUTS.index(option)})
