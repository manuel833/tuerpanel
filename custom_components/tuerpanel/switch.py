"""Freigabe je Benutzerplatz, Stummschaltung und Kanäle des WLAN-Modells."""

from datetime import timedelta

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import callback

from .i18n import HomeAssistantError
from . import model
from .entity import LiveEntity


async def async_setup_entry(hass, entry, async_add_entities):
    t = entry.runtime_data
    added = set()

    @callback
    def add():
        # Die ersten sechs Plätze gibt es immer, weitere erst, wenn sie belegt sind.
        new = [i for i in range(model.SLOTS) if i not in added and (i < 6 or t.cfg["users"][i]["kind"])]
        if new:
            added.update(new)
            async_add_entities(UserSwitch(t, i) for i in new)

    async_add_entities([MuteSwitch(t, "mute_bell", "mdi:bell-off"), MuteSwitch(t, "mute_all", "mdi:volume-off")])
    if t.wifi:
        async_add_entities(ChannelSwitch(t, i) for i in (1, 2, 3))
    add()
    t.listeners.add(add)
    entry.async_on_unload(lambda: t.listeners.discard(add))


class UserSwitch(LiveEntity, SwitchEntity):
    _attr_translation_key = "user_enabled"
    _attr_icon = "mdi:account-key"
    _attr_capability_attributes = {"tuerpanel_role": "user"}

    def __init__(self, terminal, index):
        super().__init__(terminal, f"enabled_{index + 1}", slot=str(index + 1))
        self.index = index

    @property
    def is_on(self):
        return self.terminal.cfg["users"][self.index]["enabled"]

    @property
    def extra_state_attributes(self):
        limit = self.terminal.limits.get(self.index + 1) or {}
        return {"user": self.terminal.identity(self.terminal.cfg["users"][self.index])[0] or None,
                "slot": self.index + 1, "uses_left": limit.get("uses") or None, "valid_until": limit.get("until") or None}

    async def _require_admin(self):
        if self._context and self._context.user_id:
            user = await self.hass.auth.async_get_user(self._context.user_id)
            if not user or not user.is_admin:
                raise HomeAssistantError("Nur Administratoren können Benutzer freigeben.")

    async def async_turn_on(self, **kwargs):
        await self._require_admin()
        # Eine dauerhafte Freigabe hebt eine Befristung auf.
        self.terminal.drop_limit(self.index + 1)
        self.terminal.set_enabled(self.index + 1, True)

    async def async_turn_off(self, **kwargs):
        self.terminal.set_enabled(self.index + 1, False)

    async def async_grant_limited(self, uses=0, duration=None):
        await self._require_admin()
        self.terminal.grant_limited(self.index + 1, uses, duration if duration and duration > timedelta(0) else None)


class MuteSwitch(LiveEntity, SwitchEntity):
    def __init__(self, terminal, key, icon):
        super().__init__(terminal, key)
        self.key = self._attr_translation_key = key
        self._attr_icon = icon
        self._attr_capability_attributes = {"tuerpanel_role": key}

    @property
    def is_on(self):
        return self.terminal.muted[self.key]

    async def async_turn_on(self, **kwargs):
        self.terminal.set_mute(self.key, True)

    async def async_turn_off(self, **kwargs):
        self.terminal.set_mute(self.key, False)


class ChannelSwitch(LiveEntity, SwitchEntity):
    _attr_translation_key = "channel"

    def __init__(self, terminal, number):
        super().__init__(terminal, f"light{number}", number=str(number))
        self.key = f"light{number}"

    @property
    def available(self):
        return self.terminal.wifi.available

    @property
    def is_on(self):
        return self.terminal.wifi.state.get(self.key)

    async def async_turn_on(self, **kwargs):
        await self.terminal.wifi_set(self.key, True)

    async def async_turn_off(self, **kwargs):
        await self.terminal.wifi_set(self.key, False)
