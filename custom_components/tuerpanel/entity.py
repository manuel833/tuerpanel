"""Gemeinsame Basis der Entitäten."""

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity

from .registry import DOMAIN


class PanelEntity(Entity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, terminal, key, **placeholders):
        self.terminal = terminal
        self._attr_unique_id = f"{terminal.entry.unique_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, terminal.entry.unique_id)},
            name=terminal.entry.title if terminal.wifi else f"{terminal.entry.title} · Türpanel",
            manufacturer="Türpanel",
            model="Türterminal",
            configuration_url=f"homeassistant://{DOMAIN}",
        )
        if board := terminal.board():
            self._attr_device_info.hw_version = board
        if terminal.wifi and terminal.installed():
            self._attr_device_info.sw_version = terminal.installed()
        if placeholders:
            self._attr_translation_placeholders = placeholders


class LiveEntity(PanelEntity):
    async def async_added_to_hass(self):
        self.terminal.listeners.add(self.async_write_ha_state)
        self.async_on_remove(lambda: self.terminal.listeners.discard(self.async_write_ha_state))
