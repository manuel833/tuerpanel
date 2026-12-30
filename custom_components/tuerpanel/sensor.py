"""Letzter Zutritt und Übertragungsstatus."""

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import EntityCategory

from .entity import LiveEntity


async def async_setup_entry(hass, entry, async_add_entities):
    t = entry.runtime_data
    async_add_entities([LastUser(t, "last_user"), SyncSensor(t, "sync_state")])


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
        return {k: last.get(k) for k in ("slot", "method", "tag", "time", "user_id")} if last else None


class SyncSensor(LiveEntity, SensorEntity):
    _attr_translation_key = "sync_state"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["idle", "connecting", "syncing", "done", "error", "offline"]

    @property
    def native_value(self):
        return self.terminal.sync["state"]
