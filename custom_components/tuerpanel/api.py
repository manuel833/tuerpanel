"""WebSocket-Schnittstelle für das Verwaltungspanel. Nur für Administratoren."""

import re
from datetime import timedelta

import probatio

from homeassistant.components import websocket_api
from homeassistant.core import callback

from .i18n import HomeAssistantError
from . import blueprints, hardware, model
from . import protocol as P
from .registry import DOMAIN

COMMANDS = {"coming": P.CMD_COMING, "decline": P.CMD_DECLINE, "status": P.CMD_STATUS, "wake": P.CMD_WAKE,
            "cancel": P.CMD_CANCEL, "calibrate": P.CMD_CALIBRATE, "stop": P.CMD_STOP, "unblock": P.CMD_UNBLOCK,
            "hide": P.CMD_HIDE, **{f"reply{k + 1}": P.CMD_REPLY + k for k in range(P.REPLIES)}}
SLOT_COMMANDS = {"enroll": P.CMD_ENROLL, "pin": P.CMD_PIN, "delete_rfid": P.CMD_DEL_RFID, "delete_pin": P.CMD_DEL_PIN}


def _terminal(hass, msg):
    for entry in hass.config_entries.async_loaded_entries(DOMAIN):
        if entry.entry_id == msg["entry_id"]:
            return entry.runtime_data
    raise HomeAssistantError("Das Gerät wurde nicht gefunden.")


def _live(t):
    return {
        "rev": t.rev, "muted": t.muted, "limits": {str(k): v for k, v in t.limits.items()},
        "online": t.connected, "link": t.link, "version": t.version, "status": t.status_view(), "tags": t.tag_list(), "codes": t.code_list(), "ident": t.ident, "activity": t.activity_view(), "motion": t.motion, "hardware": t.hw.view(), "firmware": t.firmware_view(), "sync": t.sync,
        "ringing": t.ringing, "channels": t.channel_states(), "approval": t.approval_view(),
        "log": list(t.log), "names": [t.display_name(u) for u in t.cfg["users"]],
        "problems": [t.identity(u)[2] if u["kind"] else None for u in t.cfg["users"]],
    }


def _schema(name, /, **fields):
    return websocket_api.websocket_command({
        probatio.Required("type"): f"{DOMAIN}/{name}",
        **{probatio.Required(k): v for k, v in fields.items()},
    })


@_schema("list")
@websocket_api.require_admin
@callback
def ws_list(hass, connection, msg):
    connection.send_result(msg["id"], [
        {"entry_id": e.entry_id, "title": e.title} for e in hass.config_entries.async_loaded_entries(DOMAIN)])


@_schema("get", entry_id=str)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_get(hass, connection, msg):
    t = _terminal(hass, msg)
    await t.load_accounts()
    persons = {s.attributes.get("user_id"): s.entity_id for s in hass.states.async_all("person")}
    connection.send_result(msg["id"], {
        "title": t.entry.title, "config": t.cfg, "schemes": model.SCHEMES, "blueprints": blueprints.available(hass), "live": _live(t), "catalog": P.CATALOG,
        "empty_user": model.empty_user(), "empty_code": model.empty_code(), "empty_prefix": model.empty_prefix(), "empty_key": model.empty_key(), "ports": t.own_entities(),
        "grid": {"tiles": model.default_grid(), "kinds": [*P.TILE_KINDS, "info"], "info": list(P.INFO_WHAT), "chan": P.TILE_CHAN, "sensor": P.TILE_SENSOR,
                 "entities": model.GRID_ENTITIES, "layout": P.GRID},
        "domains": {"toggle": list(model.TOGGLE), "trigger": list(model.TRIGGER), "sensor": model.SENSOR_DOMAINS,
                    "condition": model.CONDITION_DOMAINS, "notify": model.NOTIFY_DOMAINS},
        "accounts": sorted(({"id": u.id, "name": u.name or "?", "active": u.is_active, "admin": u.is_admin,
                             "person": persons.get(u.id)} for u in t.accounts.values()),
                           key=lambda a: a["name"].lower()),
    })


@_schema("config", entry_id=str)
@websocket_api.require_admin
@callback
def ws_config(hass, connection, msg):
    t = _terminal(hass, msg)
    connection.send_result(msg["id"], {"rev": t.rev, "config": t.cfg})


@_schema("save", entry_id=str, config=dict, base=dict)
@websocket_api.require_admin
@callback
def ws_save(hass, connection, msg):
    t = _terminal(hass, msg)
    try:
        # Änderungen durch Automationen, die inzwischen eingetroffen sind, bleiben erhalten.
        cfg = model.validate(model.merge(msg["base"], msg["config"], t.cfg), t.own_entities(), bool(t.wifi))
    except (model.Invalid, TypeError, AttributeError, KeyError) as err:
        connection.send_error(msg["id"], "invalid", t.tr(str(err)))
        return
    t.save(cfg)
    connection.send_result(msg["id"], {"rev": t.rev, "config": cfg})


@_schema("command", entry_id=str, command=str, slot=int)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_command(hass, connection, msg):
    t = _terminal(hass, msg)
    cmd, slot = msg["command"], msg["slot"]
    if cmd == "sync":
        t.reconnect()
    elif cmd == "resync":
        t.synced, t.failures, t.version = None, 0, 0
        t.apply()
    elif cmd == "clear_log":
        t.log.clear()
        t.persist()
        t.notify_listeners()
    elif cmd == "play" and 1 <= slot <= 999:
        await t.send_command(P.PLAY_BASE + slot, admin=True)
    elif cmd == "preview" and 0 <= slot <= 100999 and slot % 1000:
        await t.send_command(P.PREVIEW_BASE + slot, admin=True)
    elif cmd == "test_media":
        bell = t.cfg["bell"]
        if not bell["players"] or not bell["media"]:
            raise HomeAssistantError("Bitte wähle zuerst einen Lautsprecher aus und gib die Adresse einer Audiodatei an.")
        await t.play_media(bell["players"], bell["media"])
    elif cmd == "check_updates":
        await t.check_updates()
    elif cmd == "update":
        await t.install_update()
    elif cmd == "hw_release":
        await t.hw.release()
    elif cmd == "hw_refresh":
        await t.hw.refresh()
    elif cmd == "identify":
        await t.identify()
    elif cmd in ("mute_bell", "mute_all"):
        t.set_mute(cmd, bool(slot))
    elif cmd in ("block_tag", "unblock_tag"):
        t.block_tag(slot, cmd == "block_tag")
    elif cmd in ("approve", "refuse"):
        if not t.decide(cmd == "approve"):
            raise HomeAssistantError("Es wartet gerade niemand auf eine Freigabe.")
    elif cmd == "delete_tag" and 1 <= slot <= P.TAGS:
        await t.delete_tag(slot)
    elif cmd == "enter_code" and 1 <= slot <= P.CODES:
        await t.enter_code(slot)
    elif cmd == "delete_code" and 1 <= slot <= P.CODES:
        await t.delete_code(slot)
    elif cmd in COMMANDS:
        await t.send_command(COMMANDS[cmd], admin=True)
    elif cmd in SLOT_COMMANDS and 1 <= slot <= model.SLOTS:
        await t.send_command(SLOT_COMMANDS[cmd] + slot, admin=True)
    else:
        connection.send_error(msg["id"], "invalid", "Unbekannter Befehl.")
        return
    connection.send_result(msg["id"])


@_schema("set_pin", entry_id=str, slot=int, pin=str)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_set_pin(hass, connection, msg):
    t = _terminal(hass, msg)
    if not 1 <= msg["slot"] <= model.SLOTS or not re.fullmatch(r"[0-9]{4}|[0-9]{6}", msg["pin"]):
        connection.send_error(msg["id"], "invalid", "Die PIN muss aus 4 oder 6 Ziffern bestehen.")
        return
    await t.set_pin(msg["slot"], msg["pin"])
    connection.send_result(msg["id"])


@_schema("set_code", entry_id=str, code=int, pin=str)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_set_code(hass, connection, msg):
    t = _terminal(hass, msg)
    if not 1 <= msg["code"] <= P.CODES or not re.fullmatch(r"[0-9]{4}|[0-9]{6}", msg["pin"]):
        connection.send_error(msg["id"], "invalid", "Die PIN muss aus 4 oder 6 Ziffern bestehen.")
        return
    await t.set_code(msg["code"], msg["pin"])
    connection.send_result(msg["id"])


@_schema("enroll", entry_id=str, slot=int, name=str)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_enroll(hass, connection, msg):
    t = _terminal(hass, msg)
    if not 1 <= msg["slot"] <= model.SLOTS:
        connection.send_error(msg["id"], "invalid", "Unbekannter Benutzerplatz.")
        return
    await t.enroll(msg["slot"], msg["name"])
    connection.send_result(msg["id"])


@_schema("rename_tag", entry_id=str, tag=int, name=str)
@websocket_api.require_admin
@callback
def ws_rename_tag(hass, connection, msg):
    _terminal(hass, msg).rename_tag(msg["tag"], msg["name"])
    connection.send_result(msg["id"])


@_schema("move_tag", entry_id=str, tag=int, slot=int)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_move_tag(hass, connection, msg):
    if not 1 <= msg["tag"] <= P.TAGS or not 1 <= msg["slot"] <= model.SLOTS:
        connection.send_error(msg["id"], "invalid", "Unbekannter Benutzerplatz.")
        return
    await _terminal(hass, msg).move_tag(msg["tag"], msg["slot"])
    connection.send_result(msg["id"])


@_schema("limit", entry_id=str, slot=int, uses=int, minutes=int)
@websocket_api.require_admin
@callback
def ws_limit(hass, connection, msg):
    t = _terminal(hass, msg)
    slot, uses, minutes = msg["slot"], msg["uses"], msg["minutes"]
    if not 1 <= slot <= model.SLOTS or not 0 <= uses <= 1000 or not 0 <= minutes <= 60 * 24 * 365:
        connection.send_error(msg["id"], "invalid", "Ungültige Befristung.")
        return
    t.grant_limited(slot, uses, timedelta(minutes=minutes) if minutes else None)
    connection.send_result(msg["id"])


@_schema("message", entry_id=str, title=str, message=str, seconds=int, style=str, sound=bool)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_message(hass, connection, msg):
    t = _terminal(hass, msg)
    if msg["style"] not in P.MSG_STYLES:
        connection.send_error(msg["id"], "invalid", "Unbekannter Befehl.")
        return
    await t.show_message(msg["message"], msg["title"], max(3, min(3600, msg["seconds"])), msg["style"], msg["sound"])
    connection.send_result(msg["id"])


@_schema("hardware", entry_id=str, layout=dict, names=list, base=int)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_hardware(hass, connection, msg):
    t = _terminal(hass, msg)
    try:
        await t.hw.apply(msg["layout"], msg["names"], msg["base"])
    except hardware.Invalid as err:
        connection.send_error(msg["id"], "invalid", t.tr(str(err)))
        return
    connection.send_result(msg["id"])


@_schema("hardware_set", entry_id=str, slot=int, value=int)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_hardware_set(hass, connection, msg):
    await _terminal(hass, msg).hw.set(msg["slot"], msg["value"])
    connection.send_result(msg["id"])


@_schema("upload_firmware", entry_id=str, data=str)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_upload_firmware(hass, connection, msg):
    await _terminal(hass, msg).install_update(msg["data"])
    connection.send_result(msg["id"])


@_schema("values", entry_id=str, entities=[str])
@websocket_api.require_admin
@callback
def ws_values(hass, connection, msg):
    """Werte für die Vorschau des Rasters."""
    t = _terminal(hass, msg)
    connection.send_result(msg["id"], {e: t.sensor_value(e) for e in msg["entities"][:model.GRID_ENTITIES]})


@_schema("set_hotspot", entry_id=str, password=str)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_set_hotspot(hass, connection, msg):
    await _terminal(hass, msg).set_hotspot(msg["password"])
    connection.send_result(msg["id"])


@_schema("subscribe", entry_id=str)
@websocket_api.require_admin
@callback
def ws_subscribe(hass, connection, msg):
    t = _terminal(hass, msg)

    @callback
    def forward():
        connection.send_event(msg["id"], _live(t))

    t.listeners.add(forward)
    if t.activity not in (None, "ready"):
        t.refresh_activity()
    connection.subscriptions[msg["id"]] = lambda: t.listeners.discard(forward)
    connection.send_result(msg["id"])


def register(hass):
    for handler in (ws_list, ws_get, ws_config, ws_save, ws_limit, ws_message, ws_command, ws_set_pin, ws_set_code, ws_enroll, ws_rename_tag, ws_move_tag, ws_upload_firmware, ws_hardware, ws_hardware_set, ws_values, ws_set_hotspot, ws_subscribe):
        websocket_api.async_register_command(hass, handler)
