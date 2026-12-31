"""Gemeinsame Basis der Entitäten."""

from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity

from . import hardware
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


class PartEntity(LiveEntity):
    """Wert eines eigenen Bauteils."""

    def __init__(self, terminal, i, k):
        self.hw, self.i, self.k = terminal.hw, i, k
        self.part = self.hw.part(i)
        self.what = hardware.VALUES[self.part["kind"]][k]
        super().__init__(terminal, hardware.key(i, self.part, k))
        self._attr_name = self.hw.name(i, k)

    @property
    def current(self):
        p = self.hw.part(self.i)
        return bool(p) and p["kind"] == self.part["kind"]

    @property
    def available(self):
        return self.current and self.hw.ready

    @property
    def value(self):
        return self.hw.value(self.i, self.k) if self.current else None


def track_parts(hass, entry, domain, cls, add):
    """Legt Entitäten für eigene Bauteile an und entfernt die nicht mehr vorhandenen."""
    t = entry.runtime_data
    prefix = f"{entry.unique_id}_"
    live = {}

    @callback
    def sync():
        layout = t.hw.active
        if layout is None:
            return  # Solange die Belegung unbekannt ist, bleibt alles bestehen.
        want = {prefix + hardware.key(i, layout["parts"][i], k): (i, k)
                for (i, k), d in hardware.entities(layout).items() if d == domain}
        registry = er.async_get(hass)
        for item in er.async_entries_for_config_entry(registry, entry.entry_id):
            if item.domain == domain and item.unique_id.startswith(prefix + "hw") and item.unique_id not in want:
                registry.async_remove(item.entity_id)
        for uid in [u for u in live if u not in want]:
            del live[uid]
        new = []
        for uid, (i, k) in want.items():
            if uid in live:
                ent, name = live[uid], t.hw.name(i, k)
                if ent.name != name:
                    ent._attr_name = name
                    if ent.registry_entry:
                        registry.async_update_entity(ent.entity_id, original_name=name)
                        ent.async_write_ha_state()
            else:
                live[uid] = cls(t, i, k)
                new.append(live[uid])
        if new:
            add(new)

    sync()
    t.listeners.add(sync)
    entry.async_on_unload(lambda: t.listeners.discard(sync))
