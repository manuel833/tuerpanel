"""Verbindungszustand und Zustände des WLAN-Modells."""

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.const import EntityCategory

from .entity import LiveEntity, PartEntity, track_parts


async def async_setup_entry(hass, entry, async_add_entities):
    t = entry.runtime_data
    entities = [LinkSensor(t, "link")]
    if t.wifi:
        entities += [StateSensor(t, "motion", BinarySensorDeviceClass.MOTION, None),
                     StateSensor(t, "grant", None, "mdi:lock-open-variant"),
                     StateSensor(t, "bell", None, "mdi:bell-ring")]
    async_add_entities(entities)
    track_parts(hass, entry, "binary_sensor", PartInput, async_add_entities)


class LinkSensor(LiveEntity, BinarySensorEntity):
    _attr_translation_key = "link"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def is_on(self):
        return self.terminal.connected


class StateSensor(LiveEntity, BinarySensorEntity):
    def __init__(self, terminal, key, device_class, icon):
        super().__init__(terminal, key)
        self.key = self._attr_translation_key = key
        self._attr_device_class = device_class
        if icon:
            self._attr_icon = icon

    @property
    def available(self):
        return self.terminal.wifi.available

    @property
    def is_on(self):
        return self.terminal.wifi.state.get(self.key)


class PartInput(PartEntity, BinarySensorEntity):
    def __init__(self, terminal, i, k):
        super().__init__(terminal, i, k)
        if self.what == "contact":
            self._attr_device_class = BinarySensorDeviceClass.OPENING
        else:
            self._attr_icon = "mdi:gesture-tap-button"

    @property
    def is_on(self):
        return self.value
