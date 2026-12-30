"""Laufzeit eines Terminals: Zutrittsprüfung, Synchronisierung und Aktionen."""

import asyncio
import base64
import binascii
import copy
import logging
import secrets
import time
from collections import deque
from datetime import timedelta

from homeassistant.auth import EVENT_USER_REMOVED, EVENT_USER_UPDATED
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Context, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_call_later, async_track_point_in_utc_time, async_track_state_change_event, async_track_time_interval
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from homeassistant.util import slugify

from .i18n import HomeAssistantError
from . import i18n, link, model, releases
from . import protocol as P
from .registry import DOMAIN, is_wifi, own_ports, resolve_ports

_LOGGER = logging.getLogger(__name__)
FRAME_GAP = 0.4
ECHO_TIMEOUT = 4.0
ACK_TIMEOUT = 8.0
PIN_TIMEOUT = 30.0
SILENCE = 300  # Sekunden ohne Nachricht, bevor die Verbindung geprüft wird
RETRY_OLD = 300  # Abstand für Geräte ohne Lebenszeichen
LOG_SIZE = 500
INFO_EVERY = 900  # Sekunden, nach denen Uhrzeit und Wetter erneut gesendet werden
ANSWERS = (P.CMD_COMING, P.CMD_DECLINE, *range(P.CMD_REPLY, P.CMD_REPLY + P.REPLIES))
DENIAL_WINDOW = timedelta(minutes=10)
MUTES = {"mute_bell": ["vol_ring"], "mute_all": model.SOUNDS}
OFFLINE_TEXT = "Das Gerät ist nicht verbunden. Bitte warte, bis die Verbindung wieder steht."
UPDATING_TEXT = "Gerade läuft ein Firmware-Update. Bitte warte, bis es abgeschlossen ist."
REBOOT_WAIT = 120  # Sekunden, die das Gerät nach einem Update zum Neustart hat
UPDATE_ERRORS = {
    "busy": "Das Gerät wird gerade benutzt. Bitte versuche es erneut, wenn es die Startseite anzeigt.",
    "space": "Auf dem Gerät ist nicht genug Speicher für dieses Update frei.",
    "model": "Diese Firmware passt nicht zu diesem Gerät.",
    "checksum": "Die Firmware ist beschädigt angekommen. Bitte versuche es erneut.",
}
UPDATE_FAILED = "Das Update ist fehlgeschlagen. Das Gerät behält die bisherige Firmware."

REASONS = {
    "unassigned": "Dem Platz ist kein Benutzer zugeordnet", "disabled": "Der Benutzer ist gesperrt", "tag_blocked": "Dieser Schlüssel ist gesperrt", "method": "Diese Anmeldeart ist nicht erlaubt",
    "no_access": "Kein Zutrittsrecht", "no_channels": "Keine Kanäle freigegeben", "expired": "Der Zugang ist abgelaufen",
    "time": "Außerhalb des erlaubten Zeitfensters", "day": "An diesem Wochentag nicht erlaubt", "missing": "Benutzer nicht gefunden",
    "inactive": "Das Home-Assistant-Konto ist deaktiviert", "condition": "Die Bedingung ist nicht erfüllt",
    "twofa": "Schlüssel und PIN sind beide nötig",
    "unknown_card": "Unbekannter Schlüssel", "wrong_pin": "Falsche PIN", "lockout": "PIN-Eingabe gesperrt",
}


class Interrupted(Exception):
    pass


class Terminal:
    def __init__(self, hass, entry, device):
        self.hass, self.entry, self.device = hass, entry, device
        self.cfg = model.migrate(entry.options)
        if not entry.options and i18n.english(hass.config.language):
            model.put_setting(self.cfg, "lang", 1)  # Neue Einrichtungen übernehmen die Sprache von Home Assistant.
        self.store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
        self.ports = {}
        self.write_lock = asyncio.Lock()
        self.sync_task = self.scan_task = None
        self.unsubs, self.unsub_ports, self.unsub_watch = [], None, None
        self.retry = None
        self.listeners = set()
        self.event_listeners = set()
        self.waiters = []
        self.version = 0  # 0 = unbekannt
        self.pin_lock = asyncio.Lock()
        self.status = None
        self.synced = None
        self.sync = {"state": "idle", "done": 0, "total": 0, "error": ""}
        self.log = deque(maxlen=LOG_SIZE)
        self.rev = secrets.token_hex(4)  # ändert sich mit jeder gespeicherten Konfiguration
        self.muted = {k: False for k in MUTES}
        self.custom_colors = None
        self.limits = {}  # Platz -> {"uses", "until"}
        self.limit_timers = {}
        self.bell_token = ""
        self.bell_targets = set()
        self.accounts = {}
        self.last_sent = None
        self.menu_user = None
        self.seq = 0
        self.failures = 0
        self.acked = False  # jeden Rahmen einzeln vom Gerät bestätigen lassen
        self.echo_misses = 0
        self.tags = {}  # Nummer -> {"owner", "fp", "name", "added", "last"}
        self.pins = 0
        self.stock = None
        self.stock_task = None
        self.pending_name = {}  # Platz -> Name für den nächsten angelernten Schlüssel
        self.ident = {"active": False, "tag": None, "owner": 0, "at": ""}
        self.ident_timer = None
        self.firmware = ""
        self.display = 0
        self.motion = {"on": None, "at": ""}
        self.link = {"state": "connecting", "since": dt_util.utcnow().isoformat(), "seen": ""}
        self.seen_at = 0.0
        self.probe = True  # eine Verbindungsprüfung ist erlaubt
        self.checking = False
        self.info_sent = {}  # Art -> (Wert, Zeitpunkt)
        self.message_lock = asyncio.Lock()
        self.put_lock = asyncio.Lock()
        self.msg_sent = {}
        self.wifi = self.link_task = None
        self.model = ""
        if is_wifi(entry.unique_id):
            d = entry.data
            self.wifi = link.WifiLink(d["host"], d["port"], d["id"], bytes.fromhex(d["key"]))
            self.wifi.on_change, self.wifi.on_frames = self.wifi_changed, self.received
            self.wifi.on_state, self.wifi.on_denied = self.wifi_state, lambda: entry.async_start_reauth(hass)
            self.model = d["model"]
        self.bundled = self.release = None  # mitgeliefertes Abbild und neuestes Release auf GitHub
        self.search = {"state": "idle", "at": ""}
        self.search_task = None
        self.update = {"state": "idle", "progress": 0, "error": "", "target": ""}
        self.update_task = None

    def tr(self, text):
        return i18n.translate(text, self.hass.config.language)

    @property
    def ext(self):
        return P.has_ext(self.firmware)

    # ---- Lebenszyklus ----
    async def start(self):
        data = await self.store.async_load() or {}
        self.log.extend(data.get("log", []))
        if data.get("synced"):
            self.synced = {int(k): v for k, v in data["synced"].items()}
            if not set(self.synced) <= set(P.default_items()):
                self.synced = None
        self.tags = {int(k): v for k, v in data.get("tags", {}).items()}
        self.pins = data.get("pins", 0)
        self.version = data.get("version", 0)
        self.firmware = data.get("firmware", "")
        self.display = data.get("display", 0)
        self.muted.update({k: bool(v) for k, v in data.get("muted", {}).items() if k in MUTES})
        self.custom_colors = data.get("custom_colors")
        self.limits = {int(k): v for k, v in data.get("limits", {}).items()}
        for slot in list(self.limits):
            self.arm_limit(slot)
        if self.version != P.VERSION:
            self.version = 0
        await self.load_accounts()
        bus = self.hass.bus
        self.unsubs += [
            bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, self.registry_changed),
            bus.async_listen("mobile_app_notification_action", self.bell_action),
            bus.async_listen(EVENT_USER_UPDATED, self.accounts_changed),
            bus.async_listen(EVENT_USER_REMOVED, self.accounts_changed),
            async_at_started(self.hass, self._started),
            async_track_time_interval(self.hass, self.watchdog, timedelta(seconds=30)),
        ]
        if self.wifi:
            self.bundled = await self.hass.async_add_executor_job(link.bundled, self.model)
            self.link_task = self.spawn(self.wifi.run(), "Verbindung")
            self.search_task = self.spawn(self.watch_releases(), "Update-Suche")

    @callback
    def _started(self, _hass):
        self.refresh()
        self.watch()

    def _data(self):
        return {"log": list(self.log), "version": self.version, "firmware": self.firmware, "display": self.display,
                "tags": {str(k): v for k, v in self.tags.items()}, "pins": self.pins,
                "muted": self.muted, "custom_colors": self.custom_colors,
                "limits": {str(k): v for k, v in self.limits.items()},
                "synced": {str(k): v for k, v in self.synced.items()} if self.synced else None}

    def persist(self):
        self.store.async_delay_save(self._data, 2)

    async def close(self):
        for unsub in (*self.unsubs, self.unsub_ports, self.unsub_watch, self.retry, self.ident_timer, *self.limit_timers.values()):
            if unsub:
                unsub()
        for task in (self.scan_task, self.sync_task, self.stock_task, self.update_task, self.link_task, self.search_task):
            if task:
                task.cancel()
        await self.store.async_save(self._data())

    def spawn(self, coro, name):
        return self.entry.async_create_background_task(self.hass, coro, f"Türpanel: {name}")

    @callback
    def notify_listeners(self):
        for listener in list(self.listeners):
            listener()

    async def load_accounts(self):
        self.accounts = {u.id: u for u in await self.hass.auth.async_get_users() if not u.system_generated}

    async def accounts_changed(self, _event):
        await self.load_accounts()
        self.apply()

    @callback
    def registry_changed(self, event):
        old, new = event.data.get("old_entity_id"), event.data["entity_id"]
        if old and old != new:
            self.rename(old, new)
        if self.wifi:
            return
        item = er.async_get(self.hass).async_get(new)
        if (item and item.device_id == self.device.id) or old in self.ports.values() or new in self.ports.values():
            self.refresh()

    def rename(self, old, new):
        def swap(v):
            if isinstance(v, dict):
                return {k: swap(x) for k, x in v.items()}
            if isinstance(v, list):
                return [swap(x) for x in v]
            return new if v == old else v
        cfg = swap(self.cfg)
        if cfg != self.cfg:
            self.save(cfg)

    @callback
    def refresh(self):
        if self.wifi:
            self.apply()
            return
        ports = resolve_ports(self.hass, self.device)
        if self.unsub_ports and self.ports == ports:
            return
        if self.unsub_ports:
            self.unsub_ports()
        self.ports = ports
        self.unsub_ports = async_track_state_change_event(self.hass, list(ports.values()), self.changed) if ports else None
        self.apply()

    @callback
    def watch(self):
        if self.unsub_watch:
            self.unsub_watch()
        ids = {c["target"] for c in self.cfg["channels"] if c["target"] and c["mode"] == "toggle" and c["feedback"]}
        ids |= {u["ref"] for u in self.cfg["users"] if u["kind"] == "person"}
        if self.cfg["weather"]:
            ids.add(self.cfg["weather"])
        self.unsub_watch = async_track_state_change_event(self.hass, list(ids), self.watched) if ids else None

    @callback
    def watched(self, event):
        entity, old, new = event.data["entity_id"], event.data["old_state"], event.data["new_state"]
        if entity.startswith("weather."):
            if self.connected and not (self.sync_task and not self.sync_task.done()):
                self.spawn(self.send_info(), "Wetter")
            return
        if entity.startswith("person."):
            if (old and old.name) != (new and new.name):
                self.apply()
            return
        if not new or (old and old.state == new.state):
            return
        self.spawn(self.feedback(entity), "Rückmeldung")

    async def feedback(self, only=None):
        if not self.connected:
            return
        for i, ch in enumerate(self.cfg["channels"], 1):
            target, key = ch["target"], f"light{i}"
            if not target or ch["mode"] != "toggle" or not ch["feedback"] or (only and only != target):
                continue
            state = self.hass.states.get(target)
            if not state or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN) or not self.available(key):
                continue
            want = STATE_ON if model.is_on(target, state.state) else STATE_OFF
            if self.port_state(key) == want:
                continue
            if self.wifi:
                await self.wifi_set(key, want == STATE_ON)
            else:
                await self.call("switch", f"turn_{want}", {"entity_id": self.ports[key]})

    def save(self, cfg):
        if model.scheme_of(self.cfg) == model.CUSTOM:
            self.custom_colors = model.colors(self.cfg)
            self.persist()
        for slot in list(self.limits):
            old, new = self.cfg["users"][slot - 1], cfg["users"][slot - 1]
            if not new["enabled"] or (old["kind"], old["ref"]) != (new["kind"], new["ref"]):
                self.drop_limit(slot)
        self.cfg = cfg
        self.rev = secrets.token_hex(4)
        self.hass.config_entries.async_update_entry(self.entry, options=cfg)
        self.watch()
        self.failures = 0
        self.apply()
        self.notify_listeners()

    # ---- Steuerung über Entitäten ----
    def change_settings(self, values):
        cfg = copy.deepcopy(self.cfg)
        for key, value in values.items():
            model.put_setting(cfg, key, value)
        if cfg != self.cfg:
            self.save(cfg)

    def set_mute(self, key, on):
        if self.muted[key] == on:
            return
        self.muted[key] = on
        self.persist()
        self.failures = 0
        self.apply()
        self.notify_listeners()

    def schemes(self):
        custom = self.custom_colors or model.scheme_of(self.cfg) == model.CUSTOM
        return [*model.SCHEMES, *([model.CUSTOM] if custom else [])]

    def set_scheme(self, key):
        if key == model.CUSTOM:
            if model.scheme_of(self.cfg) == model.CUSTOM or not self.custom_colors:
                return
            colors = self.custom_colors
        else:
            colors = model.SCHEMES[key]["colors"]
        self.change_settings(dict(zip(model.COLORS, colors)))

    def set_enabled(self, slot, on):
        cfg = copy.deepcopy(self.cfg)
        if not cfg["users"][slot - 1]["kind"]:
            raise HomeAssistantError("Diesem Platz ist kein Benutzer zugeordnet.")
        cfg["users"][slot - 1]["enabled"] = on
        self.save(cfg)

    # ---- Befristete Freigabe ----
    def grant_limited(self, slot, uses=0, duration=None):
        if not uses and not duration:
            raise HomeAssistantError("Bitte gib eine Anzahl an Zutritten oder eine Dauer an.")
        if not self.cfg["users"][slot - 1]["kind"]:
            raise HomeAssistantError("Diesem Platz ist kein Benutzer zugeordnet.")
        self.drop_limit(slot)
        self.set_enabled(slot, True)
        self.limits[slot] = {"uses": uses, "until": (dt_util.utcnow() + duration).isoformat() if duration else ""}
        self.persist()
        self.arm_limit(slot)
        self.notify_listeners()

    def drop_limit(self, slot):
        if timer := self.limit_timers.pop(slot, None):
            timer()
        if self.limits.pop(slot, None) is not None:
            self.persist()

    def limit_over(self, slot):
        until = (self.limits.get(slot) or {}).get("until")
        return bool(until) and dt_util.utcnow() >= dt_util.parse_datetime(until)

    def arm_limit(self, slot):
        user = self.cfg["users"][slot - 1]
        if not user["kind"] or not user["enabled"]:
            self.drop_limit(slot)
            return
        until = self.limits[slot]["until"]
        if not until:
            return

        @callback
        def expire(_now):
            self.limit_timers.pop(slot, None)
            self.end_limit(slot)
        self.limit_timers[slot] = async_track_point_in_utc_time(self.hass, expire, dt_util.parse_datetime(until))

    def end_limit(self, slot):
        self.drop_limit(slot)
        if self.cfg["users"][slot - 1]["kind"]:
            self.set_enabled(slot, False)

    def use_limit(self, slot):
        limit = self.limits.get(slot)
        if not limit or not limit["uses"]:
            return
        limit["uses"] -= 1
        if limit["uses"]:
            self.persist()
        else:
            self.end_limit(slot)

    # ---- Benutzer ----
    def identity(self, user):
        """(Name, HA-Benutzer-ID, Fehlergrund)."""
        kind, ref = user["kind"], user["ref"]
        if kind == "guest":
            return user["name"], None, None
        uid, name = None, ""
        if kind == "person":
            state = self.hass.states.get(ref)
            if not state:
                return "", None, "missing"
            name, uid = state.name, state.attributes.get("user_id")
        elif kind == "user":
            uid = ref
        else:
            return "", None, "unassigned"
        if uid:
            account = self.accounts.get(uid)
            if not account:
                return name, None, "missing"
            name = name or account.name or self.tr("Benutzer")
            if not account.is_active:
                return name, uid, "inactive"
        return name, uid, None

    def display_name(self, user):
        name, _, _ = self.identity(user)
        if not name:
            return ""
        return user["name"] or name.split(maxsplit=1)[0]

    def channel_name(self, i):
        ch = self.cfg["channels"][i]
        if ch["label"]:
            return ch["label"]
        state = self.hass.states.get(ch["target"]) if ch["target"] else None
        if state:
            return state.name
        return f"Channel {i + 1}" if self.cfg["settings"].get("lang") else model.DEFAULT_LABELS[i]

    def items(self):
        blocked = [k for k, t in self.tags.items() if t.get("blocked")]
        items = model.device_items(self.cfg, [self.display_name(u) for u in self.cfg["users"]],
                                   [self.channel_name(i) for i in range(model.CHANNELS)], self.ext, blocked, P.missing(self.firmware))
        for key, sounds in MUTES.items():
            if self.muted[key]:
                model.silence(items, sounds)
        return items

    # ---- Transport ----
    def available(self, key):
        if self.wifi:
            return self.wifi.available
        return self.port_state(key) not in (None, STATE_UNAVAILABLE, STATE_UNKNOWN)

    def port_state(self, key):
        if self.wifi:
            value = self.wifi.state.get(key) if self.wifi.available else None
            return (STATE_ON if value else STATE_OFF) if isinstance(value, bool) else value
        state = self.hass.states.get(self.ports.get(key, ""))
        return state.state if state else None

    def own_entities(self):
        """Entitäten, die nicht als Ziel einer Aktion taugen."""
        return list((own_ports(self.hass, self.entry.unique_id) if self.wifi else self.ports).values())

    async def wifi_set(self, key, value):
        try:
            await self.wifi.set(key, value)
        except (link.Lost, link.Refused):
            raise HomeAssistantError(OFFLINE_TEXT) from None

    # ---- Verbindung ----
    @property
    def connected(self):
        return self.link["state"] == "online"

    def set_link(self, state):
        if state == self.link["state"]:
            return
        self.link = {**self.link, "state": state, "since": dt_util.utcnow().isoformat()}
        if state == "offline":
            self.motion = {**self.motion, "on": None}
            self.ident = {**self.ident, "active": False}
        self.notify_listeners()

    def require_link(self):
        if self.updating:
            raise HomeAssistantError(UPDATING_TEXT)
        if not self.connected:
            raise HomeAssistantError(OFFLINE_TEXT)

    def reconnect(self):
        """Prüft die Verbindung einmal und gleicht danach ab."""
        self.failures = 0
        self.probe = True
        self.apply()

    def heard(self):
        self.seen_at = time.monotonic()
        self.link = {**self.link, "seen": dt_util.utcnow().isoformat()}

    @callback
    def watchdog(self, _now):
        if self.updating:
            return
        if self.wifi and self.connected and not self.wifi.available:
            self.go_offline()
            return
        if self.wifi and self.link["state"] == "offline" and self.wifi.available and not (self.sync_task and not self.sync_task.done()):
            self.reconnect()
            return
        if self.connected and self.ext and self.sync["state"] == "done" and not self.busy():
            self.spawn(self.send_info(), "Uhrzeit und Wetter")
        if not self.connected or self.checking or not self.beats():
            return
        if time.monotonic() - self.seen_at > SILENCE and not self.busy() and not (self.sync_task and not self.sync_task.done()):
            self.checking = True
            self.spawn(self.check_link(), "Verbindung prüfen")

    def beats(self):
        return (P.parse_version(self.firmware) or (0,)) >= P.parse_version(P.ALIVE_SINCE)

    async def check_link(self):
        try:
            for _ in range(2):
                try:
                    await self.exchange([P.CMD_HELLO], lambda k, v: k == "hello")
                    return True
                except TimeoutError:
                    continue
                except HomeAssistantError:
                    break
            self.go_offline()
            return False
        except Interrupted:
            return True
        finally:
            self.checking = False

    def go_offline(self):
        self.probe = False
        self.set_link("offline")
        self.set_sync("offline")
        # Neuere Geräte melden sich selbst. Nur ältere werden gelegentlich angefragt.
        if self.available("reply") and (self.firmware or self.version) and not self.beats():
            self.later(RETRY_OLD, probe=True)

    async def send_frames(self, frames, probe=False):
        if not probe:
            self.require_link()
        if self.updating:
            raise HomeAssistantError(UPDATING_TEXT)
        try:
            await self.wifi.send(frames)
        except link.Refused as err:
            raise HomeAssistantError(UPDATING_TEXT if str(err) == "updating" else UPDATE_ERRORS.get(str(err), OFFLINE_TEXT)) from None
        except link.Lost:
            raise HomeAssistantError(OFFLINE_TEXT) from None

    async def set_number(self, key, value, probe=False):
        if self.wifi and key == "reply":
            await self.send_frames([value], probe)
            return
        if not probe:
            self.require_link()
        if not self.available(key):
            raise HomeAssistantError(OFFLINE_TEXT)
        if self.wifi:
            await self.wifi_set(key, value)
            return
        if key == "reply":
            if value == self.last_sent:
                await self.hass.services.async_call(
                    "number", "set_value", {"entity_id": self.ports[key], "value": P.CMD_NOP}, blocking=True)
                await asyncio.sleep(FRAME_GAP)
            self.last_sent = value
        await self.hass.services.async_call(
            "number", "set_value", {"entity_id": self.ports[key], "value": value}, blocking=True)

    def busy(self):
        return self.scan_task is not None and not self.scan_task.done()

    async def write_paced(self, value):
        """Sendet einen Wert und wartet, bis Zigbee2MQTT ihn bestätigt hat."""
        async with self.write_lock:
            await self.set_number("reply", value)
            if self.echo_misses < 3:
                for _ in range(int(ECHO_TIMEOUT / 0.05)):
                    state = self.hass.states.get(self.ports.get("reply", ""))
                    if state and P.integer(state.state) == value:
                        self.echo_misses = 0
                        break
                    await asyncio.sleep(0.05)
                else:
                    self.echo_misses += 1
            await asyncio.sleep(FRAME_GAP)

    async def exchange(self, frames, expect, timeout=ACK_TIMEOUT, probe=False):
        """Sendet Rahmen und wartet auf die passende Antwort."""
        future = self.hass.loop.create_future()
        waiter = (expect, future)
        self.waiters.append(waiter)
        try:
            if self.wifi:
                # Über WLAN gehen alle Rahmen in einem Aufruf an das Gerät.
                async with self.write_lock:
                    if self.busy():
                        raise Interrupted
                    await self.send_frames(frames, probe)
                frames = ()
            for frame in frames:
                if self.busy():
                    raise Interrupted
                if len(frames) > 1:
                    await self.write_paced(frame)
                else:
                    async with self.write_lock:
                        await self.set_number("reply", frame, probe)
            async with asyncio.timeout(timeout):
                return await future
        finally:
            self.waiters.remove(waiter)
            if future.done() and not future.cancelled():
                future.exception()

    async def query(self, command, kind):
        for attempt in range(3):
            try:
                return await self.exchange([command], lambda k, v: k == kind)
            except TimeoutError:
                if attempt == 2 or not await self.check_link():
                    raise

    @property
    def ringing(self):
        return self.port_state("bell") == STATE_ON

    async def send_command(self, command, admin=False):
        self.require_link()
        if command in ANSWERS[2:] or command == P.CMD_HIDE:
            self.require_ext()
        if command in ANSWERS:
            if not self.ringing:
                raise HomeAssistantError("Es klingelt gerade niemand.")
        base, slot = command - command % 100, command % 100
        if base in (P.CMD_ENROLL, P.CMD_PIN, P.CMD_DEL_RFID, P.CMD_DEL_PIN) and 1 <= slot <= model.SLOTS:
            self.require_version()
            if base == P.CMD_ENROLL:
                self.pending_name.pop(slot, None)
            if base == P.CMD_ENROLL and len(self.tags) >= P.TAGS:
                raise HomeAssistantError(f"Es sind bereits {P.TAGS} Schlüssel gespeichert. Bitte lösche zuerst einen.")
            if base in (P.CMD_ENROLL, P.CMD_PIN):
                if not admin and self.cfg["users"][slot - 1]["enabled"]:
                    raise HomeAssistantError("Bitte sperre diesen Benutzer zuerst.")
                self.require_calibrated()
        elif command >= P.CMD_STATUS:
            self.require_version()
        async with self.write_lock:
            await self.set_number("reply", command)

    # ---- Schlüssel und Bestand ----
    def tag_name(self, tag):
        return (self.tags.get(tag) or {}).get("name") or self.tr(f"Schlüssel {tag}")

    def status_view(self):
        if self.status is None:
            return None
        owners = {t["owner"] for t in self.tags.values()}
        return {**self.status, "rfid": [i + 1 in owners for i in range(model.SLOTS)],
                "pin": [bool(self.pins >> i & 1) for i in range(model.SLOTS)]}

    def tag_list(self):
        return [{"id": k, **v} for k, v in sorted(self.tags.items())]

    def local_stock(self):
        return P.stock({k: (v["owner"], v["fp"]) for k, v in self.tags.items()}, self.pins)

    def store_tag(self, tag, owner, fp):
        old = self.tags.get(tag)
        if not owner:
            self.tags.pop(tag, None)
        elif old and old["owner"] == owner and old["fp"] == fp:
            return
        else:
            name = old["name"] if old and old["fp"] == fp else self.pending_name.pop(owner, "")
            self.tags[tag] = {"owner": owner, "fp": fp, "name": name, "added": dt_util.utcnow().isoformat(), "last": ""}
            if old and old["fp"] == fp and old.get("blocked"):
                self.tags[tag]["blocked"] = True
        if old and old.get("blocked") and not self.tags.get(tag, {}).get("blocked"):
            self.later(2)
        self.persist()
        self.notify_listeners()

    async def enroll(self, slot, name):
        await self.send_command(P.CMD_ENROLL + slot, admin=True)
        self.pending_name[slot] = name.strip()[:40]

    def rename_tag(self, tag, name):
        if tag not in self.tags:
            raise HomeAssistantError("Dieser Schlüssel ist nicht mehr vorhanden.")
        self.tags[tag]["name"] = name.strip()[:40]
        self.persist()
        self.notify_listeners()

    def block_tag(self, tag, blocked):
        if tag not in self.tags:
            raise HomeAssistantError("Dieser Schlüssel ist nicht mehr vorhanden.")
        self.tags[tag]["blocked"] = blocked
        self.persist()
        if self.ext:
            self.failures = 0
            self.apply()
        self.notify_listeners()

    async def ask_tag(self, command, tag):
        for attempt in range(3):
            try:
                return await self.exchange([command + tag], lambda k, v: k == "tag" and v[0] == tag, 5)
            except TimeoutError:
                if attempt == 2:
                    raise

    async def delete_tag(self, tag):
        self.require_version()
        try:
            await self.ask_tag(P.CMD_DEL_TAG, tag)
        except (TimeoutError, Interrupted):
            raise HomeAssistantError("Das Gerät hat das Löschen nicht bestätigt. Bitte versuche es erneut.") from None

    async def identify(self):
        self.require_version()
        self.require_calibrated()
        try:
            await self.exchange([P.CMD_IDENT], lambda k, v: k == "event" and v == "ident_on", 6)
        except (TimeoutError, Interrupted):
            raise HomeAssistantError("Das Gerät konnte die Prüfung nicht starten. Es muss dafür die Startseite anzeigen.") from None
        self.set_ident(None, 0, "")

    def set_ident(self, tag, owner, at):
        self.ident = {"active": True, "tag": tag, "owner": owner, "at": at}
        if self.ident_timer:
            self.ident_timer()

        @callback
        def expire(_now):
            # Falls die Meldung über das Ende verloren ging.
            self.ident_timer = None
            self.ident = {**self.ident, "active": False}
            self.notify_listeners()
        self.ident_timer = async_call_later(self.hass, 65, expire)
        self.notify_listeners()

    async def sync_stock(self):
        """Liest den Bestand nur aus, wenn er vom bekannten Stand abweicht."""
        for _ in range(2):
            if self.stock is None or self.stock == self.local_stock():
                return
            for attempt in range(3):
                try:
                    await self.exchange([P.CMD_PINS], lambda k, v: k == "pins" and v[0] == 1)
                    break
                except TimeoutError:
                    if attempt == 2:
                        raise
            for tag in range(1, P.TAGS + 1):
                if self.stock == self.local_stock():
                    return
                self.set_sync("syncing", tag - 1, P.TAGS)
                await self.ask_tag(P.CMD_GET_TAG, tag)

    async def restock(self):
        # Nach einer Änderung meldet das Gerät den geänderten Schlüssel selbst.
        await asyncio.sleep(1.5)
        if self.stock != self.local_stock() and not (self.sync_task and not self.sync_task.done()):
            self.apply()

    def require_version(self):
        self.require_link()
        if self.version != P.VERSION:
            raise HomeAssistantError(f"Diese Funktion benötigt die Firmware {P.APP_VERSION} auf dem Gerät.")

    def require_ext(self):
        self.require_version()
        if not self.ext:
            raise HomeAssistantError(f"Diese Funktion benötigt die Firmware {P.EXT_SINCE} auf dem Gerät.")

    # ---- Uhrzeit, Wetter und Nachrichten ----
    def weather(self):
        state = self.hass.states.get(self.cfg["weather"]) if self.cfg["weather"] else None
        return P.weather_frame(state.state, state.attributes.get("temperature")) if state else P.weather_frame()

    async def send_info(self, force=False):
        if not self.ext or not self.connected:
            return
        if force:
            self.info_sent = {}
        now = time.monotonic()
        try:
            for kind, value in (("clock", None), ("weather", self.weather())):
                if kind == "clock" and not self.cfg["settings"].get("show_clock"):
                    self.info_sent.pop(kind, None)
                    continue
                last, at = self.info_sent.get(kind, (-1, 0))
                if last == value and (now - at < INFO_EVERY or value == P.weather_frame()):
                    continue
                if self.busy():
                    return
                self.info_sent[kind] = (value, now)
                async with self.write_lock:
                    await self.set_number("reply", P.clock_frame(dt_util.now()) if kind == "clock" else value)
        except HomeAssistantError:
            self.info_sent = {}

    async def show_message(self, message, title="", seconds=30, style="info", sound=False):
        self.require_ext()
        self.require_calibrated()
        message, title = " ".join(message.split())[:P.MAX_TEXT], " ".join(title.split())[:P.MAX_TEXT]
        if not message:
            raise HomeAssistantError("Bitte gib einen Text für die Nachricht ein.")
        async with self.message_lock:
            for attempt in range(3):
                try:
                    for item, value in ((P.MSG_TITLE, title), (P.MSG_BODY, message)):
                        if self.msg_sent.get(item) != value:
                            self.msg_sent.pop(item, None)
                            await self.put(item, value)
                            self.msg_sent[item] = value
                    break
                except Interrupted:
                    if attempt == 2:
                        raise HomeAssistantError("Das Gerät ist gerade beschäftigt. Bitte versuche es erneut.") from None
                    await asyncio.sleep(2)
                    while self.busy():
                        await asyncio.sleep(0.5)
                except (TimeoutError, HomeAssistantError):
                    raise HomeAssistantError("Die Nachricht konnte nicht übertragen werden.") from None
            async with self.write_lock:
                await self.set_number("reply", P.message_frame(seconds, style, sound))

    def require_calibrated(self):
        if self.status and not self.status["calibrated"]:
            raise HomeAssistantError("Bitte kalibriere zuerst den Touchscreen am Gerät.")

    async def set_pin(self, slot, pin):
        """Überträgt eine PIN an das Terminal. Die Integration speichert sie nicht."""
        self.require_version()
        self.require_calibrated()
        if len(pin) == 4 and (P.parse_version(self.firmware) or (0,)) < P.parse_version(P.SHORT_PIN_SINCE):
            raise HomeAssistantError(f"Vierstellige PINs benötigen die Firmware {P.SHORT_PIN_SINCE} auf dem Gerät.")
        item = P.PIN_ITEM + slot
        if self.pin_lock.locked():
            raise HomeAssistantError("Es wird bereits eine PIN übertragen.")
        async with self.pin_lock:
            try:
                first, second = P.pin_frames(slot, pin)
                await self.query(first, "echo")
                result = await self.exchange(
                    [second],
                    lambda k, v: (k == "ack" and v[0] == item) or (k == "nack" and v == item), PIN_TIMEOUT)
            except (TimeoutError, Interrupted):
                raise HomeAssistantError("Das Gerät hat die PIN nicht bestätigt. Bitte versuche es erneut.") from None
            finally:
                # Die PIN-Hälfte soll nicht als aktueller Wert stehen bleiben.
                try:
                    async with self.write_lock:
                        await self.set_number("reply", P.CMD_NOP)
                except HomeAssistantError:
                    pass
        if result == item:
            raise HomeAssistantError(
                "Die PIN wurde abgelehnt. Entweder ist sie bereits vergeben, oder das Gerät zeigt gerade nicht die Startseite.")

    # ---- Synchronisierung ----
    def set_sync(self, state, done=0, total=0, error=""):
        self.sync = {"state": state, "done": done, "total": total, "error": self.tr(error)}
        self.notify_listeners()

    @callback
    def apply(self):
        if self.retry:
            self.retry()
            self.retry = None
        if self.sync_task and not self.sync_task.done():
            self.sync_task.cancel()
        self.sync_task = self.spawn(self.run_sync(), "Einstellungen übertragen")

    def later(self, delay, probe=False):
        @callback
        def again(_now):
            self.retry = None
            self.probe = self.probe or probe
            self.apply()
        if self.retry:
            self.retry()
        self.retry = async_call_later(self.hass, delay, again)

    async def run_sync(self):
        await asyncio.sleep(0.5)
        if self.updating:
            return  # Nach dem Update wird ohnehin abgeglichen.
        try:
            while self.busy():
                await asyncio.sleep(1)
            if not self.available("reply") or not (self.connected or self.probe):
                self.go_offline()
                return
            self.echo_misses = 0
            if not await self.detect():
                self.go_offline()
                return
            self.require_version()
            await self.query(P.CMD_FIRMWARE, "firmware")
            if (P.parse_version(self.firmware) or (0,)) >= P.parse_version(P.DISPLAY_SINCE):
                await self.query(P.CMD_DISPLAY, "display")
            for key in ("ring", "dim"):
                if self.available(key) and key in self.entry.options:
                    if float(self.port_state(key)) != self.cfg[key]:
                        await self.set_number(key, self.cfg[key])
            await self.sync_config()
            await self.send_info()
            await self.feedback()
            self.failures = 0
            self.set_sync("done")
            if self.stock is not None and self.stock != self.local_stock():
                self.later(3)
        except Interrupted:
            self.later(3)
        except (TimeoutError, HomeAssistantError) as err:
            if not self.connected:
                self.go_offline()
                return
            self.failures += 1
            _LOGGER.warning("Türpanel: Übertragung fehlgeschlagen: %s", err or "keine Antwort")
            self.set_sync("error", error=str(err) or "Das Gerät antwortet nicht. Die Übertragung wird automatisch wiederholt.")
            self.later(min(600, 15 * 2 ** min(self.failures, 6)))

    async def detect(self):
        self.set_sync("connecting")
        if not self.connected:
            self.set_link("connecting")
        for _ in range(3):
            try:
                self.version = await self.exchange([P.CMD_HELLO], lambda k, v: k == "hello", probe=True)
            except TimeoutError:
                continue
            except HomeAssistantError:
                return False
            if self.version != P.VERSION:
                self.firmware = ""
            self.probe = False
            if not self.connected:
                self.info_sent, self.msg_sent = {}, {}
            self.set_link("online")
            self.persist()
            return True
        return False

    async def send_acked(self, frames):
        for frame in frames:
            want = P.echo_for(frame)
            for attempt in range(4):
                try:
                    await self.exchange([frame], lambda k, v: k == "echo" and v == want)
                    break
                except TimeoutError:
                    if attempt == 3:
                        raise

    async def put(self, item, value):
        async with self.put_lock:  # Nachrichten und Einstellungen teilen sich den Empfangspuffer.
            await self._put(item, value)

    async def _put(self, item, value):
        self.seq += 1
        problem = "keine Antwort"
        expected = None
        volatile = item in (P.MSG_TITLE, P.MSG_BODY)
        if self.synced and item != P.RESET_ITEM and not volatile:
            expected = P.config_hash({**self.synced, item: value})
        for attempt in range(4):
            acked = not self.wifi and (self.acked or attempt > 0)
            frames, crc = P.reset_frames() if item == P.RESET_ITEM else P.item_frames(item, value, self.seq, acked)
            try:
                if acked and len(frames) > 1:
                    await self.send_acked(frames[:-1])
                    frames = frames[-1:]
                result = await self.exchange(
                    frames, lambda k, v: (k == "ack" and v[0] == item) or (k == "nack" and v == item))
            except TimeoutError:
                problem = "keine Antwort"
                if not await self.check_link():
                    raise
                # Möglicherweise ging nur die Bestätigung verloren.
                if expected is not None and await self.query(P.CMD_HASH, "hash") == expected:
                    return
                continue
            if result == (item, crc):
                if attempt > 0 and item != P.RESET_ITEM and not P.is_setting(item):
                    self.acked = True
                return
            problem = "unvollständig angekommen"
            _LOGGER.debug("Türpanel: %s abgelehnt (%s)", P.item_name(item), result)
        name = "Zurücksetzen" if item == P.RESET_ITEM else P.item_name(item)
        raise HomeAssistantError(f"„{name}“ konnte nicht übertragen werden ({problem}). "
                                 "Die Übertragung wird automatisch wiederholt.")

    async def sync_config(self):
        await self.query(P.CMD_STATUS, "status")
        await self.sync_stock()
        current = await self.query(P.CMD_HASH, "hash")
        base = P.default_items(self.ext, P.missing(self.firmware))
        if self.synced:
            # Neu hinzugekommene Einträge haben auf dem Gerät ihre Vorgabe.
            self.synced = {**base, **{k: v for k, v in self.synced.items() if k in base}}
        if current == P.config_hash(base):
            self.synced = base
        elif not self.synced or P.config_hash(self.synced) != current:
            await self.put(P.RESET_ITEM, None)
            self.synced = base
        wanted = self.items()
        # Einstellungen zuerst: Sie brauchen nur einen Rahmen.
        todo = sorted((i for i in wanted if wanted[i] != self.synced[i]), key=lambda i: (not P.is_setting(i), i))
        for n, item in enumerate(todo):
            self.set_sync("syncing", n, len(todo))
            await self.put(item, wanted[item])
            self.synced[item] = wanted[item]
            self.persist()
        self.persist()
        if todo and await self.query(P.CMD_HASH, "hash") != P.config_hash(wanted):
            self.synced = None
            raise HomeAssistantError("Die übertragenen Einstellungen stimmen nicht überein. "
                                     "Sie werden automatisch erneut übertragen.")

    # ---- Ereignisse ----
    @callback
    def received(self, values):
        for value in values:
            self.incoming(value, True)

    @callback
    def wifi_changed(self, up):
        if up:
            # Ein inzwischen wieder passender Schlüssel erledigt die Aufforderung zum Koppeln.
            for flow in self.entry.async_get_active_flows(self.hass, {"reauth"}):
                self.hass.config_entries.flow.async_abort(flow["flow_id"])
            registry = dr.async_get(self.hass)
            device = registry.async_get_device_by_identifier((DOMAIN, self.entry.unique_id), self.entry.entry_id)
            if device and device.sw_version != self.wifi.version():
                registry.async_update_device(device.id, sw_version=self.wifi.version())
            if device and (board := P.board_of(self.wifi.model)) and device.hw_version != board:
                registry.async_update_device(device.id, hw_version=board)
            if self.wifi.model != self.model:
                # Per USB wurde die Firmware für eine andere Displaygröße aufgespielt.
                self.model, self.bundled = self.wifi.model, None
                self.hass.config_entries.async_update_entry(self.entry, data={**self.entry.data, "model": self.model})
                self.spawn(self.load_offer(), "Firmware suchen")
            if self.entry.data.get("hotspot") and link.has_hotspot(self.wifi.version()):
                self.spawn(self.deliver_hotspot(), "Hotspot-Passwort")
            if not self.updating:
                self.reconnect()
        else:
            self.end_bell()
            if not self.updating:
                if self.sync_task and not self.sync_task.done():
                    self.sync_task.cancel()
                self.go_offline()
        self.notify_listeners()

    def drop_hotspot(self):
        if "hotspot" in self.entry.data:
            self.hass.config_entries.async_update_entry(
                self.entry, data={k: v for k, v in self.entry.data.items() if k != "hotspot"})

    async def deliver_hotspot(self):
        """Reicht das Passwort aus der Einrichtung nach."""
        password = self.entry.data.get("hotspot", "")
        try:
            if not link.hotspot_problem(password):
                await self.wifi.set_hotspot(password)
        except link.Lost:
            return
        except link.Refused:
            pass  # Die Verwaltung fragt erneut danach.
        if self.entry.data.get("hotspot") == password:
            self.drop_hotspot()
        self.notify_listeners()

    async def set_hotspot(self, password):
        if not self.wifi:
            raise HomeAssistantError("Das Hotspot-Passwort gibt es nur beim WLAN-Modell.")
        if problem := link.hotspot_problem(password):
            raise HomeAssistantError({
                "length": "Das Passwort muss 8 bis 63 Zeichen lang sein.",
                "chars": "Bitte verwende nur Buchstaben ohne Umlaute, Ziffern und übliche Sonderzeichen.",
                "spaces": "Das Passwort darf nicht mit einem Leerzeichen beginnen oder enden."}[problem])
        if self.updating:
            raise HomeAssistantError(UPDATING_TEXT)
        if not self.wifi.available:
            raise HomeAssistantError(OFFLINE_TEXT)
        if not link.has_hotspot(self.wifi.version()):
            raise HomeAssistantError(f"Diese Funktion benötigt die Firmware {link.HOTSPOT_SINCE} auf dem Gerät.")
        try:
            await self.wifi.set_hotspot(password)
        except link.Lost:
            raise HomeAssistantError(OFFLINE_TEXT) from None
        except link.Refused:
            raise HomeAssistantError("Das Gerät konnte das Passwort nicht speichern.") from None
        self.drop_hotspot()
        self.notify_listeners()

    def hotspot_view(self):
        if self.entry.data.get("hotspot"):
            state = "pending"
        elif not link.has_hotspot(self.installed()):
            state = "unsupported"
        elif not self.wifi.state:
            state = "unknown"
        else:
            state = "set" if self.wifi.state.get("hotspot") else "missing"
        return {"state": state, "since": link.HOTSPOT_SINCE, "ready": self.wifi.available and not self.updating}

    async def load_offer(self):
        model = self.model
        offer = await self.hass.async_add_executor_job(link.bundled, model)
        if model == self.model:
            self.bundled = offer
            self.notify_listeners()

    def board(self):
        return P.board_of(self.model) if self.model or not self.wifi else ""

    @property
    def offer(self):
        return P.best_offer(self.bundled, self.release, self.model)[0]

    async def watch_releases(self):
        while True:
            ok = await self.find_release()
            await asyncio.sleep(releases.EVERY if ok else releases.RETRY)

    async def find_release(self, force=False):
        self.search = {**self.search, "state": "searching"}
        self.notify_listeners()
        found = await releases.latest(self.hass, force)
        if found:
            self.release = found
            self.search = {"state": "done", "at": dt_util.utcnow().isoformat()}
        else:
            # Ein früher gefundenes Update bleibt verfügbar.
            self.search = {**self.search, "state": "error"}
        self.notify_listeners()
        return bool(found)

    async def check_updates(self):
        if not self.wifi:
            raise HomeAssistantError("Dieses Gerät unterstützt keine Updates über Funk.")
        if not await self.find_release(force=True):
            raise HomeAssistantError("Die Suche nach Updates ist fehlgeschlagen. Bitte prüfe die Internetverbindung von Home Assistant.")

    @callback
    def wifi_state(self, old, new):
        self.heard()
        if old["bell"] != new["bell"]:
            self.bell_changed(new["bell"], True)
        for i, ch in enumerate(self.cfg["channels"]):
            key = f"light{i + 1}"
            if old[key] != new[key]:
                self.channel_changed(i, ch, new[key])
        self.notify_listeners()

    def incoming(self, value, fresh):
        if fresh and (P.request_number(value) or P.parse_uplink(value)):
            self.heard()
            if self.link["state"] == "offline":
                if P.request_number(value):
                    self.set_link("online")
                    self.later(3)
                elif P.parse_uplink(value)[0] != "hello":
                    self.reconnect()
        if request := P.request_number(value):
            if self.busy():
                self.scan_task.cancel()
            for _, fut in self.waiters:
                if not fut.done():
                    fut.set_exception(Interrupted())
            self.scan_task = self.spawn(self.reply_to_scan(request), "Zutritt prüfen")
        elif (up := P.parse_uplink(value)) and (fresh or up[0] != "event"):
            self.uplink(*up)

    @callback
    def changed(self, event):
        entity, old, new = event.data["entity_id"], event.data["old_state"], event.data["new_state"]
        if not new or (old and old.state == new.state):
            return
        fresh = old is not None and old.state not in (STATE_UNKNOWN, STATE_UNAVAILABLE)
        if entity == self.ports.get("scan"):
            if old is not None and old.state == STATE_UNAVAILABLE:
                return
            self.incoming(new.state, fresh)
        elif entity in (self.ports.get("ring"), self.ports.get("dim"), self.ports.get("reply")):
            if not fresh and new.state not in (STATE_UNKNOWN, STATE_UNAVAILABLE):
                self.reconnect()
            elif new.state == STATE_UNAVAILABLE and not self.available("reply"):
                if self.sync_task and not self.sync_task.done():
                    self.sync_task.cancel()
                self.go_offline()
        elif entity == self.ports.get("bell"):
            if fresh:
                self.heard()
                if self.link["state"] == "offline":
                    self.set_link("online")
                    self.later(3)
            self.bell_changed(new.state == STATE_ON, fresh)
        elif fresh and new.state in (STATE_ON, STATE_OFF) and old.state in (STATE_ON, STATE_OFF):
            for i, ch in enumerate(self.cfg["channels"]):
                if entity == self.ports.get(f"light{i + 1}"):
                    self.channel_changed(i, ch, new.state == STATE_ON)

    def bell_changed(self, on, fresh):
        self.notify_listeners()
        if not on:
            self.end_bell()
        elif fresh:
            self.bell_token = secrets.token_hex(6)
            bell = self.cfg["bell"]
            self.record("bell", granted=None)
            self.spawn(self.run_actions(bell["actions"]), "Klingel")
            if bell["players"] and bell["media"]:
                self.spawn(self.play_media(bell["players"], bell["media"]), "Klingelton")
            self.spawn(self.push(bell["notify"], self.tr(bell["title"]), self.tr(bell["message"])), "Benachrichtigung")

    def channel_changed(self, i, ch, on):
        self.notify_listeners()
        target = ch["target"]
        if not target or target in self.own_entities():
            return
        d = model.domain(target)
        context = self.context(self.menu_user) if self.cfg["settings"].get("light_login") else None
        if ch["mode"] == "trigger":
            service = model.TRIGGER.get(d)
        else:
            state = self.hass.states.get(target)
            if ch["feedback"] and state and state.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN) \
                    and model.is_on(target, state.state) == on:
                return
            service = model.TOGGLE[d][0 if on else 1] if d in model.TOGGLE else None
        if service:
            self.spawn(self.call(d, service, {"entity_id": target}, context), "Kanal schalten")

    def uplink(self, kind, value):
        handled = False
        for expect, fut in self.waiters:
            if not fut.done() and expect(kind, value):
                fut.set_result(value)
                handled = True
        self.heard()
        if kind == "status":
            self.status = value
            self.set_motion(value["motion"], fresh=False)
            self.notify_listeners()
        elif kind == "firmware":
            if value != self.firmware:
                self.firmware = value
                self.persist()
                self.notify_listeners()
        elif kind == "display":
            if value != self.display:
                self.display = value
                self.persist()
                self.notify_listeners()
        elif kind == "event" and value in ("motion_on", "motion_off"):
            self.set_motion(value == "motion_on")
            self.notify_listeners()
        elif kind == "stock":
            self.stock = value
            if value != self.local_stock() and not (self.stock_task and not self.stock_task.done()):
                self.stock_task = self.spawn(self.restock(), "Bestand abgleichen")
        elif kind == "pins":
            half, bits = value
            self.pins = (self.pins & ~(1023 << (10 * half))) | bits << (10 * half)
            self.persist()
            self.notify_listeners()
        elif kind == "tag":
            self.store_tag(*value)
        elif kind == "seen":
            self.set_ident(*value, dt_util.utcnow().isoformat())
        elif kind == "event" and value in ("ident_on", "ident_off"):
            if value == "ident_off":
                self.ident = {**self.ident, "active": False}
                self.notify_listeners()
        elif kind == "hello" and not handled:
            self.version = value
            self.info_sent, self.msg_sent = {}, {}
            self.persist()
            self.reconnect()
        elif kind == "event":
            self.record("denied", reason=value, granted=False)
            self.denied(self.tr(REASONS.get(value, value)))

    def set_motion(self, on, fresh=True):
        at = self.motion["at"]
        if on and fresh:
            at = dt_util.utcnow().isoformat()
        elif not on and self.motion["on"] and not at:
            at = dt_util.utcnow().isoformat()
        self.motion = {"on": on, "at": at}
        if on and fresh and self.cfg["motion"]["actions"]:
            self.spawn(self.run_actions(self.cfg["motion"]["actions"]), "Bewegung")

    # ---- Firmware ----
    @property
    def updating(self):
        return self.update["state"] in ("sending", "rebooting")

    def set_update(self, state, progress=0, error="", target=None):
        new = {"state": state, "progress": progress, "error": self.tr(error),
               "target": self.update["target"] if target is None else target}
        if new != self.update:
            self.update = new
            self.notify_listeners()

    def installed(self):
        return (self.wifi.version() if self.wifi else "") or self.firmware

    async def install_update(self, upload=None, wait=False):
        """Überträgt das angebotene oder ein hochgeladenes Abbild per WLAN."""
        if not self.wifi:
            raise HomeAssistantError("Dieses Gerät unterstützt keine Updates über Funk.")
        if self.updating:
            raise HomeAssistantError(UPDATING_TEXT)
        if not self.wifi.available:
            raise HomeAssistantError(OFFLINE_TEXT)
        if self.busy() or self.ringing or self.pin_lock.locked():
            raise HomeAssistantError(UPDATE_ERRORS["busy"])
        if upload is None:
            offer = self.offer
            if not offer or not P.newer(offer["version"], self.installed()):
                raise HomeAssistantError("Es ist kein neueres Update verfügbar.")
            if offer.get("remote"):
                try:
                    image = await releases.download(self.hass, offer, self.model)
                except ValueError:
                    raise HomeAssistantError("Das heruntergeladene Update ist beschädigt. Bitte versuche es erneut.") from None
                except releases.ERRORS:
                    raise HomeAssistantError("Das Update konnte nicht heruntergeladen werden. Bitte prüfe die Internetverbindung von Home Assistant.") from None
            else:
                try:
                    image = await self.hass.async_add_executor_job(link.load, offer, self.model)
                except (OSError, ValueError):
                    raise HomeAssistantError("Die mitgelieferte Firmware ist beschädigt. Bitte installiere die Integration neu.") from None
        else:
            try:
                image = base64.b64decode(upload, validate=True)
            except (binascii.Error, ValueError):
                image = b""
        info = P.firmware_info(image)
        if not info:
            raise HomeAssistantError("Diese Datei ist keine Update-Datei für das Türpanel.")
        if info[0] != self.model:
            raise HomeAssistantError(UPDATE_ERRORS["model"])
        if P.newer(link.SINCE, info[1]):
            raise HomeAssistantError("Diese Firmware ist zu alt für die direkte Verbindung. Bitte wähle Version 0.12.0 oder neuer.")
        if self.updating:
            raise HomeAssistantError(UPDATING_TEXT)
        self.set_update("sending", 0, target=info[1])
        self.update_task = self.spawn(self.run_update(image, info[1]), "Firmware-Update")
        if wait:
            await asyncio.shield(self.update_task)
            if self.update["state"] == "error":
                raise HomeAssistantError(self.update["error"])

    async def run_update(self, image, target):
        error = ""
        try:
            if self.sync_task and not self.sync_task.done():
                self.sync_task.cancel()
            before = self.wifi.count
            async with self.write_lock:
                await self.wifi.flash(image, lambda p: self.set_update("sending", p))
            self.set_update("rebooting", 100)
            error = await self.await_reboot(target, before)
        except link.Refused as err:
            _LOGGER.warning("Türpanel: Update abgelehnt (%s)", err)
            error = UPDATE_ERRORS.get(str(err), UPDATE_FAILED)
        except link.Lost:
            error = "Die Verbindung ist während des Updates abgebrochen. Das Gerät behält die bisherige Firmware."
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001
            _LOGGER.exception("Türpanel: Update fehlgeschlagen")
            error = UPDATE_FAILED
        if error:
            self.set_update("error", 0, error)
        else:
            self.firmware = target
            self.persist()
            self.set_update("done", 100)
        self.reconnect()

    async def await_reboot(self, target, before):
        end = time.monotonic() + REBOOT_WAIT
        while time.monotonic() < end:
            await asyncio.sleep(1)
            if self.wifi.available and self.wifi.count != before:
                if self.wifi.version() == target:
                    return ""
                return "Das Gerät ist mit der bisherigen Firmware gestartet. Das Update wurde nicht übernommen."
        return "Das Gerät hat sich nach dem Update noch nicht wieder gemeldet."

    def firmware_view(self):
        installed = self.installed()
        if not installed and self.device and self.version and self.version != P.VERSION:
            # Ältere Firmware meldet ihre Version nicht selbst.
            device = dr.async_get(self.hass).async_get(self.device.id) or self.device
            known = device.sw_version or ""
            installed = known if P.parse_version(known) else ""
        view = {"installed": installed, "integration": P.APP_VERSION, "protocol": P.VERSION, "ext": self.ext, "ext_since": P.EXT_SINCE, "missing": P.missing_keys(installed),
                "wifi": bool(self.wifi), "board": self.board(), "display": P.display_of(installed, self.display, self.model)}
        if self.wifi:
            best, blocked = P.best_offer(self.bundled, self.release, self.model)
            offer = (best or {}).get("version", "")
            offer = offer if P.newer(offer, installed) else ""
            view["update"] = {**self.update, "available": offer, "ready": self.wifi.available,
                              "notes": releases.notes(offer) if offer and best.get("remote") else "",
                              "blocked": blocked if P.newer(blocked, installed) else "", "search": self.search}
            view["hotspot"] = self.hotspot_view()
        return view

    def context(self, uid):
        return Context(user_id=uid) if uid and self.cfg["access"]["as_user"] else None

    def record(self, kind, granted=None, context=None, **data):
        entry = {"time": dt_util.utcnow().isoformat(), "type": kind, **data}
        if granted is not None:
            entry["granted"] = granted
        if kind == "denied":
            since = dt_util.utcnow() - DENIAL_WINDOW
            entry["denials_10min"] = 1 + sum(
                1 for e in self.log if e["type"] == "denied" and (dt_util.parse_datetime(e["time"]) or since) > since)
        if data.get("reason"):
            entry["reason_text"] = self.tr(REASONS.get(data["reason"], data["reason"]))
        self.log.appendleft(entry)
        self.persist()
        self.hass.bus.async_fire(f"{DOMAIN}_event", {"entry_id": self.entry.entry_id, **entry}, context=context)
        for listener in list(self.event_listeners):
            listener(entry)
        self.notify_listeners()

    async def reply_to_scan(self, request):
        slot, tag, method, purpose = P.decode_request(request)
        both = P.two_factor(request)
        await self.load_accounts()
        name, uid, problem = self.identity(self.cfg["users"][slot - 1])
        if self.limit_over(slot):
            self.end_limit(slot)
            user = self.cfg["users"][slot - 1]
            reason = "expired"
        else:
            user = self.cfg["users"][slot - 1]
            reason = model.check_rules(user, method, purpose, dt_util.now()) or problem
        if not reason and both:
            reason = model.check_rules(user, "rfid", purpose, dt_util.now()) or (None if tag else "twofa")
        if not reason and tag and self.tags.get(tag, {}).get("blocked"):
            reason = "tag_blocked"
        if not reason and user["twofa"] and purpose == "access" and not both:
            reason = "twofa"
            if self.ext:
                self.later(2)  # Das Gerät kennt die Vorgabe offenbar noch nicht.
        if not reason and user["condition"]:
            state = self.hass.states.get(user["condition"])
            if not state or state.state != STATE_ON:
                reason = "condition"
        info = {"slot": slot, "name": name or self.tr(f"Platz {slot}"), "method": method, "purpose": purpose}
        if both:
            info["two_factor"] = True
        if uid:
            info["user_id"] = uid
        if tag:
            info["tag_id"], info["tag"] = tag, self.tag_name(tag)
            if tag in self.tags and self.tags[tag]["owner"] == slot:
                self.tags[tag]["last"] = dt_util.utcnow().isoformat()
        try:
            async with self.write_lock:
                if reason:
                    await self.set_number("reply", P.deny(request, reason))
                elif purpose == "menu":
                    await self.set_number("reply", P.menu_grant(request, sum(1 << (c - 1) for c in user["channels"])))
                else:
                    if user["track"] >= 0:
                        await self.set_number("reply", P.GRANT_TRACK + user["track"])
                        if not self.wifi:
                            await asyncio.sleep(FRAME_GAP)
                    await self.set_number("reply", request)
        except HomeAssistantError as error:
            _LOGGER.warning("Türpanel konnte eine Anfrage nicht beantworten: %s", error)
            return
        if reason:
            self.record("denied", granted=False, reason=reason, **info)
            self.denied(f"{info['name']}: {self.tr(REASONS[reason])}")
            return
        context = self.context(uid)
        if purpose == "menu":
            self.menu_user = uid
            self.record("login", granted=True, context=context, **info)
            return
        # Vor dem Ereignis verbuchen, damit Automationen den neuen Stand sehen.
        self.use_limit(slot)
        self.record("granted", granted=True, context=context, **info)
        self.spawn(self.run_actions(self.cfg["access"]["actions"] + user["actions"], context), "Aktionen")
        self.spawn(self.push(user["notify"], self.entry.title, self.tr(f"{name} hat Zutritt erhalten.")), "Benachrichtigung")

    def denied(self, text):
        access = self.cfg["access"]
        self.spawn(self.run_actions(access["denied_actions"]), "Aktionen")
        self.spawn(self.push(access["denied_notify"], self.tr(f"{self.entry.title}: Zutritt verweigert"), text), "Benachrichtigung")

    async def call(self, domain, service, data, context=None):
        try:
            await self.hass.services.async_call(domain, service, data, blocking=True, context=context)
        except Exception as err:  # noqa: BLE001 - eine fehlgeschlagene Aktion stoppt die übrigen nicht
            _LOGGER.warning("Türpanel: %s.%s für %s fehlgeschlagen: %s", domain, service, data.get("entity_id"), err)

    async def play_media(self, players, media):
        await self.call("media_player", "play_media",
                        {"entity_id": players, "media_content_id": media, "media_content_type": "music"})

    async def run_actions(self, actions, context=None):
        for action in actions:
            if call := model.service_for(action["entity"], action["op"]):
                await self.call(*call, {"entity_id": action["entity"]}, context)

    async def push(self, targets, title, message):
        if targets:
            await self.call("notify", "send_message",
                            {"entity_id": targets, "title": title or "Türpanel", "message": message or "Türpanel"})

    # ---- Antwort vom Handy ----
    def phone_service(self, entity):
        """Sucht zu einer Benachrichtigungs-Entität die Aktion, die Tasten und Bilder unterstützt."""
        item = er.async_get(self.hass).async_get(entity)
        entry = self.hass.config_entries.async_get_entry(item.config_entry_id) if item and item.config_entry_id else None
        if not entry or entry.domain != "mobile_app":
            return None
        name = slugify(f"mobile_app_{entry.data.get('device_name', '')}")
        return name if self.hass.services.has_service("notify", name) else None

    def replies(self):
        """Eigene Antworten, die eingeschaltet sind: {Befehl: Titel}."""
        if not self.ext:
            return {}
        return {P.CMD_REPLY + k: model.text(self.cfg, f"reply{k + 1}")
                for k, r in enumerate(self.cfg["bell"]["replies"]) if r["on"]}

    async def notify_bell(self, targets, title="", message="", camera="", accept="", decline="", custom=True):
        if not self.ringing or not self.bell_token:
            raise HomeAssistantError("Es klingelt gerade niemand.")
        bell = self.cfg["bell"]
        title, message = title or self.tr(bell["title"]) or "Türpanel", message or self.tr(bell["message"]) or "Türpanel"
        accept, decline = accept or self.tr("Ich komme"), decline or self.tr("Gerade nicht")
        data = {"tag": f"{DOMAIN}_{self.entry.entry_id}", "actions": [
            {"action": f"TUERPANEL_{self.bell_token}_{P.CMD_COMING}", "title": accept},
            {"action": f"TUERPANEL_{self.bell_token}_{P.CMD_DECLINE}", "title": decline}]}
        if custom:
            data["actions"] += [{"action": f"TUERPANEL_{self.bell_token}_{c}", "title": label} for c, label in self.replies().items()]
        if camera:
            data["image"] = f"/api/camera_proxy/{camera}"
        plain = []
        for entity in targets:
            if service := self.phone_service(entity):
                self.bell_targets.add(service)
                await self.call("notify", service, {"title": title, "message": message, "data": data})
            else:
                plain.append(entity)
        await self.push(plain, title, message)

    async def bell_action(self, event):
        action = str(event.data.get("action", ""))
        if not self.bell_token or not action.startswith(f"TUERPANEL_{self.bell_token}_"):
            return
        command = P.integer(action.rsplit("_", 1)[1])
        if command in ANSWERS:
            try:
                await self.send_command(command)
            except HomeAssistantError as err:
                _LOGGER.warning("Türpanel: Antwort vom Handy nicht zugestellt: %s", err)

    def end_bell(self):
        self.bell_token = ""
        for service in self.bell_targets:
            self.spawn(self.call("notify", service, {"message": "clear_notification",
                                                     "data": {"tag": f"{DOMAIN}_{self.entry.entry_id}"}}), "Benachrichtigung entfernen")
        self.bell_targets = set()
