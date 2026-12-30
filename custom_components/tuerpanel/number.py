"""Lautstärke des Terminals."""

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import PERCENTAGE

from . import model
from .entity import LiveEntity


async def async_setup_entry(hass, entry, async_add_entities):
    t = entry.runtime_data
    async_add_entities([Volume(t, "vol_ring", "mdi:bell-ring"), Volume(t, "volume", "mdi:volume-high")])


class Volume(LiveEntity, NumberEntity):
    _attr_native_min_value = 0
    _attr_native_max_value = 100
    _attr_native_step = 5
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_mode = NumberMode.SLIDER

    def __init__(self, terminal, key, icon):
        super().__init__(terminal, key)
        self.key = self._attr_translation_key = key
        self._attr_icon = icon
        self._attr_capability_attributes = {"tuerpanel_role": key}

    @property
    def native_value(self):
        return model.volume(self.terminal.cfg, self.key)

    async def async_set_native_value(self, value):
        self.terminal.change_settings({self.key: max(0, min(100, round(value)))})
