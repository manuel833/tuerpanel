"""Ereignisse für Automationen."""

from homeassistant.components.event import EventDeviceClass, EventEntity
from homeassistant.core import callback

from .entity import PanelEntity


async def async_setup_entry(hass, entry, async_add_entities):
    t = entry.runtime_data
    async_add_entities([AccessEvent(t, "access"), BellEvent(t, "doorbell"), OutcomeEvent(t, "bell_outcome")])


class PanelEvent(PanelEntity, EventEntity):
    def __init__(self, terminal, key):
        super().__init__(terminal, key)
        self._attr_translation_key = key

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.terminal.event_listeners.add(self.handle)
        self.async_on_remove(lambda: self.terminal.event_listeners.discard(self.handle))

    @callback
    def fire(self, kind, entry):
        self._trigger_event(kind, {k: v for k, v in entry.items() if k not in ("type", "time")})
        self.async_write_ha_state()


class AccessEvent(PanelEvent):
    _attr_event_types = ["granted", "denied", "login", "requested", "failed"]
    _attr_icon = "mdi:key-chain"

    @property
    def capability_attributes(self):
        return {**(super().capability_attributes or {}), "tuerpanel_role": "access"}

    @callback
    def handle(self, entry):
        if entry["type"] in self._attr_event_types:
            self.fire(entry["type"], entry)


class BellEvent(PanelEvent):
    _attr_event_types = ["ring"]
    _attr_device_class = EventDeviceClass.DOORBELL

    @callback
    def handle(self, entry):
        if entry["type"] == "bell":
            self.fire("ring", entry)


class OutcomeEvent(PanelEvent):
    """Eigene Entität, damit Automationen, die auf jedes Klingeln reagieren, nicht doppelt auslösen."""
    _attr_event_types = ["answered", "missed"]
    _attr_icon = "mdi:bell-check"

    @callback
    def handle(self, entry):
        if entry["type"] in ("bell_answered", "bell_missed"):
            self.fire(entry["type"][5:], entry)
