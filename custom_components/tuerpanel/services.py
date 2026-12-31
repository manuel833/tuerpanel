"""Aktionen für Automationen und Skripte."""

import voluptuous as vol

from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.service import async_register_platform_entity_service

from .i18n import ServiceValidationError
from . import protocol as P
from .registry import DOMAIN

# Das Terminal lässt sich über jede seiner Entitäten angeben.
WHERE = {vol.Optional("entry_id"): cv.string, vol.Optional("panel"): cv.entity_id}
ANSWERS = {"coming": P.CMD_COMING, "decline": P.CMD_DECLINE, **{f"reply{k + 1}": P.CMD_REPLY + k for k in range(P.REPLIES)}}


def register(hass):
    def terminals(call, single=True):
        wanted = call.data.get("entry_id")
        if panel := call.data.get("panel"):
            item = er.async_get(hass).async_get(panel)
            if not item or item.platform != DOMAIN:
                raise ServiceValidationError(f"{panel} gehört zu keinem Türpanel.")
            wanted = item.config_entry_id
        found = [e.runtime_data for e in hass.config_entries.async_loaded_entries(DOMAIN)
                 if not wanted or e.entry_id == wanted]
        if not found:
            raise ServiceValidationError("Es wurde kein passendes Türpanel gefunden.")
        if single and len(found) > 1:
            raise ServiceValidationError("Bitte gib an, welches Türpanel gemeint ist.")
        return found

    async def play_sound(call):
        track = call.data["track"]
        for t in terminals(call, single=False):
            await t.send_command(P.PLAY_BASE + track if track else P.CMD_STOP)

    async def answer_bell(call):
        await terminals(call)[0].send_command(ANSWERS[call.data["answer"]])

    async def notify_bell(call):
        data = {k: v for k, v in call.data.items() if k not in ("entry_id", "panel") and (v or k == "custom")}
        await terminals(call)[0].notify_bell(**data)

    async def show_message(call):
        seconds = int(call.data["duration"].total_seconds()) if call.data.get("duration") else 30
        for t in terminals(call, single=False):
            await t.show_message(call.data["message"], call.data.get("title", ""), max(3, min(3600, seconds)),
                                 call.data.get("style", "info"), call.data.get("sound", False))

    async def hide_message(call):
        for t in terminals(call, single=False):
            await t.send_command(P.CMD_HIDE)

    async def grant_limited(entity, call):
        if not hasattr(entity, "async_grant_limited"):
            raise ServiceValidationError("Bitte wähle einen Schalter „Freigabe Platz …“ aus.")
        await entity.async_grant_limited(call.data.get("uses", 0), call.data.get("duration"))

    def user_switch(entity):
        if not hasattr(entity, "async_grant_limited"):
            raise ServiceValidationError("Bitte wähle einen Schalter „Freigabe Platz …“ aus.")
        return entity

    async def two_factor(entity, call):
        await user_switch(entity).async_two_factor(call.data["required"])

    async def personal_message(entity, call):
        await user_switch(entity).async_personal_message(call.data.get("message", ""), call.data["once"])

    add = hass.services.async_register
    async_register_platform_entity_service(
        hass, DOMAIN, "set_two_factor", entity_domain="switch", func=two_factor,
        schema={vol.Required("required"): cv.boolean})
    async_register_platform_entity_service(
        hass, DOMAIN, "set_personal_message", entity_domain="switch", func=personal_message,
        schema={vol.Optional("message", default=""): cv.string, vol.Optional("once", default=True): cv.boolean})
    add(DOMAIN, "play_sound", play_sound, schema=vol.Schema({
        vol.Required("track"): vol.All(vol.Coerce(int), vol.Range(min=0, max=999)), **WHERE}))
    add(DOMAIN, "answer_bell", answer_bell, schema=vol.Schema({vol.Required("answer"): vol.In(ANSWERS), **WHERE}))
    add(DOMAIN, "notify_bell", notify_bell, schema=vol.Schema({
        vol.Required("targets"): vol.All(cv.entity_ids, vol.Length(min=1)),
        vol.Optional("title"): cv.string, vol.Optional("message"): cv.string,
        vol.Optional("camera"): vol.Any("", None, cv.entity_domain("camera")),
        vol.Optional("accept"): cv.string, vol.Optional("decline"): cv.string,
        vol.Optional("custom"): cv.boolean, **WHERE}))
    add(DOMAIN, "show_message", show_message, schema=vol.Schema({
        vol.Required("message"): vol.All(cv.string, vol.Length(min=1)), vol.Optional("title"): cv.string,
        vol.Optional("duration"): cv.positive_time_period, vol.Optional("style"): vol.In(P.MSG_STYLES),
        vol.Optional("sound"): cv.boolean, **WHERE}))
    add(DOMAIN, "hide_message", hide_message, schema=vol.Schema(WHERE))
    async_register_platform_entity_service(
        hass, DOMAIN, "grant_limited_access", entity_domain="switch", func=grant_limited, admin_only=True,
        schema={vol.Optional("uses", default=0): vol.All(vol.Coerce(int), vol.Range(min=0, max=1000)),
                vol.Optional("duration"): cv.positive_time_period})
