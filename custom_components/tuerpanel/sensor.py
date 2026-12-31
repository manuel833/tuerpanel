"""Letzter Zutritt und Übertragungsstatus."""

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import EntityCategory

from homeassistant.const import LIGHT_LUX, PERCENTAGE, UnitOfElectricPotential, UnitOfPressure, UnitOfTemperature

from .entity import LiveEntity, PartEntity, track_parts


async def async_setup_entry(hass, entry, async_add_entities):
    t = entry.runtime_data
    async_add_entities([LastUser(t, "last_user"), SyncSensor(t, "sync_state")])
    track_parts(hass, entry, "sensor", PartSensor, async_add_entities)


class LastUser(LiveEntity, SensorEntity):
    _attr_translation_key = "last_user"
    _attr_icon = "mdi:account-check"

    def _last(self):
        return next((e for e in self.terminal.log if e["type"] == "granted"), None)

    @property
    def native_value(self):
        last = self._last()
        return last["name"] if last else None

    @property
    def extra_state_attributes(self):
        last = self._last()
        return {k: last.get(k) for k in ("slot", "method", "tag", "code", "access", "time", "user_id")} if last else None


class SyncSensor(LiveEntity, SensorEntity):
    _attr_translation_key = "sync_state"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["idle", "connecting", "syncing", "done", "error", "offline"]

    @property
    def native_value(self):
        return self.terminal.sync["state"]


MEASURES = {
    "temp": (SensorDeviceClass.TEMPERATURE, UnitOfTemperature.CELSIUS, 1),
    "hum": (SensorDeviceClass.HUMIDITY, PERCENTAGE, 0),
    "press": (SensorDeviceClass.ATMOSPHERIC_PRESSURE, UnitOfPressure.HPA, 0),
    "lux": (SensorDeviceClass.ILLUMINANCE, LIGHT_LUX, 0),
    "volt": (SensorDeviceClass.VOLTAGE, UnitOfElectricPotential.VOLT, 2),
    "analog": (None, PERCENTAGE, 0),
}


class PartSensor(PartEntity, SensorEntity):
    _attr_state_class = SensorStateClass.MEASUREMENT

    def measure(self):
        p = self.hw.part(self.i) if self.current else self.part
        return MEASURES["volt" if self.what == "analog" and p["role"] else self.what]

    @property
    def device_class(self):
        return self.measure()[0]

    @property
    def native_unit_of_measurement(self):
        return self.measure()[1]

    @property
    def suggested_display_precision(self):
        return self.measure()[2]

    @property
    def icon(self):
        return "mdi:gauge" if self.what == "analog" else None

    @property
    def native_value(self):
        return self.value
