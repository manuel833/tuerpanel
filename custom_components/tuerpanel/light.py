"""Dimmer und LED-Streifen unter den eigenen Bauteilen."""

from homeassistant.components.light import ATTR_BRIGHTNESS, ATTR_RGB_COLOR, ColorMode, LightEntity

from .entity import PartEntity, track_parts


async def async_setup_entry(hass, entry, async_add_entities):
    track_parts(hass, entry, "light", PartLight, async_add_entities)


class PartLight(PartEntity, LightEntity):
    def __init__(self, terminal, i, k):
        super().__init__(terminal, i, k)
        self.strip = self.what == "light"
        self._attr_color_mode = ColorMode.RGB if self.strip else ColorMode.BRIGHTNESS
        self._attr_supported_color_modes = {self._attr_color_mode}
        self._attr_icon = "mdi:led-strip-variant" if self.strip else "mdi:lightbulb-on-outline"
        self.last = 100

    @property
    def is_on(self):
        if self.value:
            self.last = self.value
        return None if self.value is None else bool(self.value)

    @property
    def brightness(self):
        return round(self.value * 2.55) if self.value else None

    @property
    def rgb_color(self):
        return tuple(self.hw.color(self.i)) if self.strip else None

    async def async_turn_on(self, **kwargs):
        level = max(1, round(kwargs[ATTR_BRIGHTNESS] / 2.55)) if ATTR_BRIGHTNESS in kwargs else self.value or self.last
        await self.hw.set(self.i, level, kwargs.get(ATTR_RGB_COLOR))

    async def async_turn_off(self, **kwargs):
        await self.hw.set(self.i, 0)
