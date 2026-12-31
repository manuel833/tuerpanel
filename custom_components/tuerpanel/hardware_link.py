"""Gleicht die Hardware-Belegung mit dem Gerät ab und hält die Werte der eigenen Bauteile."""

import asyncio
import time

from homeassistant.helpers import entity_registry as er

from . import hardware as H
from . import protocol as P
from .i18n import HomeAssistantError
from .registry import DOMAIN

NO_ANSWER = "Das Gerät hat den Befehl nicht bestätigt. Bitte versuche es erneut."
ERRORS = {
    "crc": "Die Belegung ist unvollständig angekommen. Bitte versuche es erneut.",
    "invalid": "Das Gerät hat diese Belegung abgelehnt.",
    "busy": "Das Gerät wird gerade benutzt. Bitte versuche es erneut, wenn es die Startseite anzeigt.",
    "store": "Das Gerät konnte die Belegung nicht speichern.",
}
REBOOT_WAIT = 90


class Hardware:
    def __init__(self, terminal, interrupted):
        self.t, self.interrupted = terminal, interrupted
        self.board = None
        self.layout = None  # zuletzt vom Gerät bestätigte Belegung
        self.held = False
        self.names = [""] * H.PARTS
        self.colors = {}  # Platz -> RGB565
        self.values = {}  # (Platz, Messwert) -> Rohwert
        self.words = {}
        self.live = False  # Meldungen sind eingeschaltet
        self.rebooting = False
        self.pending = None  # (Prüfsumme, Namen) bis zur Bestätigung nach dem Neustart
        self.lock = asyncio.Lock()
        self.task = None

    # ---- Speicher ----
    def load(self, data):
        data = data or {}
        board = data.get("board")
        if isinstance(board, int) and 0 <= board < len(H.BOARDS):
            try:
                self.layout, self.board = H.validate(board, data["layout"]), board
            except (H.Invalid, KeyError):
                return
            self.held = bool(data.get("held"))
            self.names = self.clean(data.get("names"))
            self.colors = {int(k): v for k, v in data.get("colors", {}).items()}
            if data.get("pending"):
                self.pending = (data["pending"][0], self.clean(data["pending"][1]))

    def dump(self):
        if self.layout is None:
            return None
        return {"board": self.board, "layout": self.layout, "held": self.held, "names": self.names,
                "colors": {str(k): v for k, v in self.colors.items()}, "pending": list(self.pending) if self.pending else None}

    @staticmethod
    def clean(names):
        names = names if isinstance(names, list) else []
        return [(str(names[i] or "").strip()[:40] if i < len(names) else "") for i in range(H.PARTS)]

    # ---- Abfragen ----
    @property
    def supported(self):
        return P.has_hw(self.t.firmware)

    @property
    def active(self):
        return self.layout if self.supported else None

    def has(self, what):
        return H.has(self.active, what)

    def require(self, what):
        if not self.has(what):
            raise HomeAssistantError({"reader": "Das Lesegerät ist unter Hardware ausgeschaltet.",
                                      "audio": "Der DFPlayer ist unter Hardware ausgeschaltet."}[what])

    def part(self, i):
        return self.active["parts"][i] if self.active and 0 <= i < H.PARTS else None

    def raw(self, i, k=0):
        return self.values.get((i, k))

    def value(self, i, k=0):
        p = self.part(i)
        return H.decode_value(p, k, self.raw(i, k)) if p else None

    def color(self, i):
        if i in self.colors:
            return list(H.to_rgb(self.colors[i]))
        return self.value(i, 1) or [255, 255, 255]

    def name(self, i, k=0):
        return H.name(self.part(i), i, self.names[i], k, self.t.tr)

    @property
    def ready(self):
        return bool(self.active) and self.t.connected and not self.held and not self.rebooting

    def view(self):
        out = {"supported": self.supported, "since": P.HW_SINCE, "layout": self.active, "entities": self.entities()}
        if self.active:
            out.update(board=self.board, held=self.held, rebooting=self.rebooting, names=self.names, crc=self.crc(),
                       values=[[self.value(i, k) for k in range(len(H.VALUES[p["kind"]]))] if p else []
                               for i, p in enumerate(self.layout["parts"])])
        return out

    def entities(self):
        """Entitäten eigener Bauteile aller Geräte. Sie stehen als Ziel und Bedingung zur Auswahl."""
        registry, out = er.async_get(self.t.hass), []
        for entry in self.t.hass.config_entries.async_loaded_entries(DOMAIN):
            hw = entry.runtime_data.hw
            for (i, k), domain in H.entities(hw.active).items():
                found = registry.async_get_entity_id(domain, DOMAIN, f"{entry.unique_id}_{H.key(i, hw.active['parts'][i], k)}")
                if found:
                    out.append(found)
        return out

    def crc(self):
        return H.crc(H.encode(self.layout))

    # ---- Abgleich ----
    def lost(self):
        self.live = False
        self.values = {}

    def uplink(self, kind, value):
        if kind == "hw_word":
            self.words[value[0]] = value[1]
        elif kind == "hw_value":
            i, k, v = value
            self.values[i, k] = v
            self.t.notify_listeners()

    def adopt(self, board, held, layout):
        crc = H.crc(H.encode(layout))
        if self.pending and self.pending[0] == crc:
            self.names = self.pending[1]
        elif self.layout and layout != self.layout:
            self.names = [n if o and p and o["kind"] == p["kind"] else ""
                          for n, o, p in zip(self.names, self.layout["parts"], layout["parts"])]
        self.pending = None
        self.colors = {i: c for i, c in self.colors.items() if layout["parts"][i] and layout["parts"][i]["kind"] == "ws2812"}
        if (board, held, layout) != (self.board, self.held, self.layout):
            self.values = {}
        self.board, self.held, self.layout = board, held, layout
        self.t.persist()
        self.t.notify_listeners()

    async def sync(self):
        if not self.supported:
            self.lost()
            return
        async with self.lock:
            await self.read()

    async def read(self):
        board, held, crc = await self.t.query(P.hw_command("head"), "hw_head")
        layout = self.layout if self.layout and board == self.board and crc == self.crc() else None
        if layout is None and crc == H.crc(H.encode(H.defaults(board))):
            layout = H.defaults(board)
        for attempt in range(3):
            if layout:
                break
            self.words = {}
            board, held, crc = await self.ask([P.hw_command("dump")], "hw_head", 15)
            words = [self.words.get(i, 0) for i in range(P.HW_WORDS)]
            if all(i in self.words for i in range(6)) and H.crc(words) == crc:
                try:
                    layout = H.validate(board, H.decode(words))
                except H.Invalid:
                    raise HomeAssistantError(ERRORS["invalid"]) from None
        if not layout:
            raise TimeoutError
        fresh = not self.live or layout != self.layout or held != self.held
        self.adopt(board, held, layout)
        if fresh and not held and any(layout["parts"]):
            for i, c in self.colors.items():
                await self.send(H.color_frame(layout, i, c))
            await self.send(P.hw_command("states"))
        self.live = True

    async def send(self, frame):
        if self.t.wifi:
            async with self.t.write_lock:
                await self.t.send_frames([frame])
        else:
            await self.t.write_paced(frame)

    async def ask(self, frames, kind, timeout=8.0, match=lambda v: True):
        return await self.t.exchange(frames, lambda k, v: k == kind and match(v), timeout)

    def require_hw(self):
        self.t.require_version()
        if not self.supported:
            raise HomeAssistantError(f"Diese Funktion benötigt die Firmware {P.HW_SINCE} auf dem Gerät.")
        if not self.layout:
            raise HomeAssistantError("Die Hardware des Geräts wird noch gelesen. Bitte warte einen Moment.")
        if self.rebooting:
            raise HomeAssistantError("Das Gerät startet gerade neu. Bitte warte einen Moment.")

    # ---- Befehle ----
    async def apply(self, raw, names, base):
        self.require_hw()
        layout, names = H.validate(self.board, raw), self.clean(names)
        old, new = H.encode(self.layout), H.encode(layout)
        if base != H.crc(old):
            raise HomeAssistantError("Die Belegung wurde inzwischen geändert. Bitte prüfe sie erneut.")
        if old == new:
            self.names = names
            self.t.persist()
            self.t.notify_listeners()
            return
        if self.lock.locked():
            raise HomeAssistantError("Das Gerät bearbeitet bereits einen Befehl. Bitte warte einen Moment.")
        async with self.lock:
            crc = H.crc(new)
            self.pending = (crc, names)
            self.t.persist()
            try:
                for attempt in range(3):
                    await self.ask([P.hw_command("begin")], "hw_echo")
                    result = await self.ask(H.frames(old, new), "hw_result")
                    if result != "crc":
                        break
            except (TimeoutError, self.interrupted):
                # Die Antwort kann fehlen, obwohl das Gerät übernommen hat. Der nächste Abgleich klärt das.
                self.t.later(5)
                raise HomeAssistantError(NO_ANSWER) from None
            if result == "same":
                await self.read()
                return
            if result != "ok":
                self.pending = None
                if result == "crc":
                    self.t.later(2)
                raise HomeAssistantError(ERRORS[result])
            self.rebooting = True
            self.lost()
            self.t.notify_listeners()
            self.task = self.t.spawn(self.await_reboot(crc), "Neustart abwarten")

    async def await_reboot(self, crc):
        end = time.monotonic() + REBOOT_WAIT
        try:
            await asyncio.sleep(3)
            while time.monotonic() < end and self.crc() != crc:
                sync = self.t.sync_task
                if self.t.connected and not (sync and not sync.done()):
                    try:
                        await self.sync()
                    except (TimeoutError, self.interrupted, HomeAssistantError):
                        pass
                await asyncio.sleep(1)
        finally:
            self.rebooting = False
            self.t.notify_listeners()

    async def release(self):
        self.require_hw()
        async with self.lock:
            try:
                board, held, crc = await self.ask([P.hw_command("release")], "hw_head")
                if crc != self.crc() or board != self.board:
                    await self.read()
                else:
                    self.adopt(board, held, self.layout)
            except (TimeoutError, self.interrupted):
                raise HomeAssistantError(NO_ANSWER) from None
        if self.held:
            raise HomeAssistantError(ERRORS["store"])

    async def refresh(self):
        self.require_hw()
        try:
            await self.sync()
            await self.send(P.hw_command("states"))
        except (TimeoutError, self.interrupted):
            raise HomeAssistantError(NO_ANSWER) from None

    async def set(self, i, value, rgb=None):
        self.require_hw()
        p = self.part(i)
        if not p or p["kind"] not in H.OUTPUTS:
            raise HomeAssistantError("Dieses Bauteil lässt sich nicht schalten.")
        if self.held:
            raise HomeAssistantError("Bitte bestätige zuerst unter Hardware, dass die Verkabelung fertig ist.")
        value = (1 if value else 0) if p["kind"] == "relay" else max(0, min(100, round(value)))
        frames = [P.hw_set(i, value)]
        if rgb is not None and p["kind"] == "ws2812":
            self.colors[i] = H.to_565(rgb)
            self.t.persist()
            frames.insert(0, H.color_frame(self.layout, i, self.colors[i]))
        try:
            await self.ask(frames, "hw_value", 6, lambda v: v[:2] == (i, 0))
        except (TimeoutError, self.interrupted):
            raise HomeAssistantError(NO_ANSWER) from None
        self.t.notify_listeners()
