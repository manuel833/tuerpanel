"""Freigabe je Benutzerplatz, Stummschaltung und Kanäle des WLAN-Modells."""

from datetime import timedelta

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import callback

from .i18n import HomeAssistantError
from . import model
from .entity import LiveEntity, PartEntity, track_parts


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
        # Schalter für Codes und Vorwahlen entstehen, sobald diese eingerichtet sind.
        more = [("code", k) for k, c in enumerate(t.cfg["codes"]) if c["owner"]] + \
               [("prefix", d) for d, p in enumerate(t.cfg["prefixes"]) if p["on"]]
        more = [m for m in more if m not in added]
        if more:
            added.update(more)
            async_add_entities(EntrySwitch(t, *m) for m in more)

    async_add_entities([MuteSwitch(t, "mute_bell", "mdi:bell-off"), MuteSwitch(t, "mute_all", "mdi:volume-off"), TwoFactorSwitch(t, "twofa_all")])
    if t.wifi:
        async_add_entities(ChannelSwitch(t, i) for i in (1, 2, 3))
    track_parts(hass, entry, "switch", PartRelay, async_add_entities)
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
                "slot": self.index + 1, "uses_left": limit.get("uses") or None, "valid_until": limit.get("until") or None,
                "two_factor": self.terminal.cfg["users"][self.index]["twofa"]}

    async def _require_admin(self):
        await require_admin(self)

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


    async def async_two_factor(self, on):
        if not on:
            await self._require_admin()
        self.terminal.set_twofa(self.index + 1, on)

    async def async_personal_message(self, message="", once=True):
        self.terminal.set_message(self.index + 1, message, once)


async def require_admin(entity):
    if entity._context and entity._context.user_id:
        user = await entity.hass.auth.async_get_user(entity._context.user_id)
        if not user or not user.is_admin:
            raise HomeAssistantError("Nur Administratoren können Benutzer freigeben.")


class EntrySwitch(LiveEntity, SwitchEntity):
    """Gibt einen einzelnen Code oder eine Vorwahl frei."""

    def __init__(self, terminal, kind, index):
        self.kind, self.index = kind, index
        number = str(index + 1 if kind == "code" else index)
        super().__init__(terminal, f"{kind}_{number}", number=number)
        self._attr_translation_key = f"{kind}_enabled"
        self._attr_icon = "mdi:dialpad" if kind == "code" else "mdi:door-open"

    @property
    def entry(self):
        return self.terminal.cfg["codes" if self.kind == "code" else "prefixes"][self.index]

    @property
    def available(self):
        return bool(self.entry["owner" if self.kind == "code" else "on"])

    @property
    def is_on(self):
        return self.entry["enabled"]

    @property
    def extra_state_attributes(self):
        e = self.entry
        if self.kind == "prefix":
            return {"access": e["name"] or None, "prefix": self.index}
        owner = self.terminal.identity(self.terminal.cfg["users"][e["owner"] - 1])[0] if e["owner"] else None
        return {"code": e["name"] or None, "code_id": self.index + 1, "user": owner or None, "uses_left": e["uses"] or None}

    def _set(self, on):
        if self.kind == "code":
            self.terminal.set_code_enabled(self.index + 1, on)
        else:
            self.terminal.set_prefix_enabled(self.index, on)

    async def async_turn_on(self, **kwargs):
        await require_admin(self)
        self._set(True)

    async def async_turn_off(self, **kwargs):
        self._set(False)


class TwoFactorSwitch(LiveEntity, SwitchEntity):
    _attr_translation_key = "twofa_all"
    _attr_icon = "mdi:two-factor-authentication"

    @property
    def is_on(self):
        return self.terminal.cfg["access"]["twofa_all"]

    async def async_turn_on(self, **kwargs):
        self.terminal.set_twofa_all(True)

    async def async_turn_off(self, **kwargs):
        await require_admin(self)
        self.terminal.set_twofa_all(False)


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


class PartRelay(PartEntity, SwitchEntity):
    _attr_icon = "mdi:electric-switch"

    @property
    def is_on(self):
        return self.value

    async def async_turn_on(self, **kwargs):
        await self.hw.set(self.i, 1)

    async def async_turn_off(self, **kwargs):
        await self.hw.set(self.i, 0)
