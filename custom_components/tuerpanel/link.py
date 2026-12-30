"""Verschlüsselte Direktverbindung zum WLAN-Modell. Gegenstück: components/panel_link der Firmware."""

import asyncio
import contextlib
import hashlib
import hmac
import json
import logging
import re
import secrets
import struct
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305

from . import protocol as P

_LOGGER = logging.getLogger(__name__)
PORT = 47810
SERVICE = "_tuerpanel._tcp.local."
SINCE = "0.12.0"  # erste Firmware mit Direktverbindung
HOTSPOT_SINCE = "0.14.0"  # erste Firmware mit eigenem Hotspot-Passwort
RESUME, PAIR = 1, 2
STATUS = {1: "closed", 2: "unpaired", 3: "wait", 4: "busy", 5: "wrong"}
AUTH, FRAMES, SET, PING, BEGIN, WRITE, FINISH, ABORT, UNPAIR, HOTSPOT = range(1, 11)
R_AUTH, R_UP, R_STATE, R_REPLY = range(1, 5)
BITS = ("motion", "grant", "bell", "light1", "light2", "light3")
SETTABLE = ("light1", "light2", "light3", "ring", "dim")
CHUNK = 8 * 1024
BATCH = 64
TIMEOUT = 15.0
CONNECT_TIMEOUT = 8.0
KEEPALIVE = 20.0
FOLDER = Path(__file__).parent / "firmware"


class Refused(Exception):
    """Das Gerät hat den Aufruf abgelehnt."""


class Lost(Exception):
    """Das Gerät ist nicht erreichbar."""


class Denied(Exception):
    """Anmeldung oder Kopplung abgelehnt. Das Argument nennt den Grund."""


def bundled(model):
    """Beschreibung des mitgelieferten Abbilds für dieses Modell oder None."""
    try:
        info = json.loads((FOLDER / "index.json").read_text(encoding="utf-8")).get(model)
        return info if info and (FOLDER / info["file"]).is_file() else None
    except (OSError, ValueError, KeyError, AttributeError):
        return None


def load(info, model):
    data = (FOLDER / info["file"]).read_bytes()
    if hashlib.sha256(data).hexdigest() != info["sha256"] or P.firmware_info(data) != (model, info["version"]):
        raise ValueError("checksum")
    return data


def _mac(key, *parts):
    return hmac.new(key, b"".join(parts), hashlib.sha256).digest()


def _nonce(n):
    return bytes(4) + n.to_bytes(8, "big")


def parse_state(data):
    if len(data) != 5:
        raise Lost
    bits, ring, dim = struct.unpack(">BHH", data)
    return {**{k: bool(bits >> i & 1) for i, k in enumerate(BITS)}, "ring": ring, "dim": dim, "hotspot": bool(bits & 64)}


def has_hotspot(version):
    return (P.parse_version(version) or (0,)) >= P.parse_version(HOTSPOT_SINCE)


def hotspot_problem(password):
    """Prüft ein Hotspot-Passwort wie die Firmware. Liefert den Fehler oder None."""
    if not 8 <= len(password) <= 63:
        return "length"
    # WPA2 erlaubt nur druckbare ASCII-Zeichen.
    if not all(" " <= c <= "~" for c in password):
        return "chars"
    if password != password.strip(" "):
        return "spaces"
    return None


class Session:
    """Eine einzelne TCP-Verbindung zum Gerät."""

    def __init__(self, reader, writer):
        self.reader, self.writer = reader, writer
        self.id = self.model = self.version = ""
        self.paired = self.pairable = False
        self.key = b""
        self.state = {}
        self._tx = self._rx = None
        self._tx_n = self._rx_n = 0

    @classmethod
    async def open(cls, host, port=PORT):
        try:
            async with asyncio.timeout(CONNECT_TIMEOUT):
                session = cls(*await asyncio.open_connection(host, port))
        except (OSError, TimeoutError, ValueError) as err:
            raise Lost from err
        try:
            hello = session._hello = await session._read()
            if len(hello) < 42 or hello[:3] != b"TP\x01":
                raise Lost
            session.paired, session.pairable = bool(hello[3] & 1), bool(hello[3] & 2)
            session.id = hello[4:10].hex()
            session.model, _, session.version = hello[42:].decode("ascii", "replace").partition(";")
            if not re.fullmatch(r"[a-z0-9]{1,16}", session.model) or not P.parse_version(session.version):
                raise Lost
        except BaseException:
            session.close()
            raise
        return session

    def close(self):
        self.writer.close()

    @property
    def closed(self):
        return self.writer.is_closing() or self.reader.at_eof()

    async def _read(self, timeout=TIMEOUT):
        try:
            async with asyncio.timeout(timeout):
                size = await self.reader.readexactly(2)
                return await self.reader.readexactly(int.from_bytes(size, "big"))
        except (OSError, TimeoutError, asyncio.IncompleteReadError) as err:
            self.close()
            raise Lost from err

    async def _write(self, data):
        try:
            self.writer.write(len(data).to_bytes(2, "big") + data)
            async with asyncio.timeout(TIMEOUT):
                await self.writer.drain()
        except (OSError, TimeoutError, RuntimeError) as err:
            self.close()
            raise Lost from err

    async def _ask(self, data):
        await self._write(data)
        return await self._read()

    async def _start(self, mode):
        secret = X25519PrivateKey.generate()
        mine = bytes([mode]) + secret.public_key().public_bytes_raw()
        try:
            self._shared = secret.exchange(X25519PublicKey.from_public_bytes(self._hello[10:42]))
        except ValueError as err:
            raise Lost from err
        self._hash = hashlib.sha256(self._hello + mine).digest()
        reply = await self._ask(mine)
        if len(reply) != 1:
            raise Lost
        if reply[0]:
            raise Denied(STATUS.get(reply[0], "closed"))

    def _derive(self, salt):
        prk = _mac(salt, self._shared, self._hash)
        self._tx, self._rx = ChaCha20Poly1305(_mac(prk, b"c2d")), ChaCha20Poly1305(_mac(prk, b"d2c"))
        return prk

    async def send(self, kind, data=b""):
        body = self._tx.encrypt(_nonce(self._tx_n), bytes([kind]) + data, (len(data) + 17).to_bytes(2, "big"))
        self._tx_n += 1
        await self._write(body)

    async def receive(self, timeout=TIMEOUT):
        body = await self._read(timeout)
        try:
            plain = self._rx.decrypt(_nonce(self._rx_n), body, len(body).to_bytes(2, "big"))
        except (InvalidTag, ValueError) as err:
            self.close()
            raise Lost from err
        self._rx_n += 1
        if not plain:
            raise Lost
        return plain[0], plain[1:]

    async def _auth(self):
        await self.send(AUTH)
        kind, data = await self.receive()
        if kind != R_AUTH:
            raise Lost
        self.state = parse_state(data)

    async def resume(self, key):
        await self._start(RESUME)
        self._derive(key)
        try:
            await self._auth()
        except Lost as err:
            # Ein Gerät mit anderem Schlüssel beendet die Verbindung an dieser Stelle.
            raise Denied("rejected") from err

    async def begin_pairing(self):
        """Lässt das Gerät einen neuen Code anzeigen."""
        await self._start(PAIR)

    async def finish_pairing(self, code):
        """Prüft den Code bitweise, ohne ihn zu übertragen. Liefert den gemeinsamen Schlüssel."""
        for i in range(20):
            bit = bytes([i, code >> i & 1])
            nonce = secrets.token_bytes(16)
            theirs = await self._ask(_mac(nonce, b"c", bit, self._hash))
            other = await self._ask(nonce)
            if len(theirs) != 32 or len(other) != 16 or not hmac.compare_digest(theirs, _mac(other, b"d", bit, self._hash)):
                raise Denied("wrong")
        self.key = _mac(self._derive(self._hash), b"psk")
        await self._auth()
        return self.key


@contextlib.asynccontextmanager
async def session(host, port, device_id=None):
    s = await Session.open(host, port)
    try:
        if device_id and s.id != device_id:
            raise Denied("other")
        yield s
    finally:
        s.close()


async def _request(s, kind, data=b""):
    await s.send(kind, data)
    while (reply := await s.receive())[0] != R_REPLY:
        pass
    if reply[1]:
        raise Refused(reply[1].decode("ascii", "replace"))


async def store_hotspot(host, port, device_id, key, password):
    """Hinterlegt das Hotspot-Passwort während der Einrichtung. False, wenn es später folgen muss."""
    try:
        async with asyncio.timeout(10), session(host, port, device_id) as s:
            if not has_hotspot(s.version):
                return False
            await s.resume(key)
            await _request(s, HOTSPOT, password.encode("ascii"))
            return True
    except (Lost, Denied, Refused, TimeoutError):
        return False


async def unpair(host, port, device_id, key):
    try:
        async with asyncio.timeout(10), session(host, port, device_id) as s:
            await s.resume(key)
            await _request(s, UNPAIR)
    except (Lost, Denied, Refused, TimeoutError):
        _LOGGER.info("Türpanel: Kopplung auf dem Gerät konnte nicht aufgehoben werden")


class WifiLink:
    """Hält die Verbindung zu einem gekoppelten Gerät."""

    def __init__(self, host, port, device_id, key):
        self.host, self.port, self.id, self.key = host, port, device_id, key
        self.session = None
        self.state = {}
        self.known = self.model = ""
        self.count = 0  # Zahl der aufgebauten Verbindungen
        self.on_change = self.on_frames = self.on_state = self.on_denied = lambda *a: None
        self._lock = asyncio.Lock()
        self._reply = None
        self._wake = asyncio.Event()

    @property
    def available(self):
        return self.session is not None

    def version(self):
        return self.known

    def move(self, host, port):
        if (host, port) != (self.host, self.port):
            self.host, self.port = host, port
            self._wake.set()

    async def run(self):
        delay, rejected = 1, 0
        while True:
            self._wake.clear()
            try:
                async with session(self.host, self.port, self.id) as s:
                    await s.resume(self.key)
                    delay, rejected = 1, 0
                    self.session, self.state, self.known, self.model = s, s.state, s.version, s.model
                    self.count += 1
                    beat = asyncio.create_task(self._keepalive(s))
                    try:
                        self.on_change(True)
                        await self._listen(s)
                    finally:
                        beat.cancel()
                        self.session = None
                        if self._reply and not self._reply.done():
                            self._reply.set_exception(Lost())
                            self._reply.exception()
                        self.on_change(False)
            except Denied as err:
                # Ein einzelner Abbruch kann auch ein Netzfehler sein.
                rejected = rejected + 1 if str(err) in ("rejected", "unpaired") else 0
                if rejected >= 3 or str(err) == "unpaired":
                    self.on_denied()
            except Lost:
                pass
            with contextlib.suppress(TimeoutError):
                async with asyncio.timeout(delay):
                    await self._wake.wait()
            delay = min(delay * 2, 30)

    async def _listen(self, s):
        while True:
            kind, data = await s.receive(None)
            if kind == R_UP and len(data) % 4 == 0:
                self.on_frames(struct.unpack(f">{len(data) // 4}I", data))
            elif kind == R_STATE:
                old, self.state = self.state, parse_state(data)
                self.on_state(old, self.state)
            elif kind == R_REPLY and self._reply and not self._reply.done():
                self._reply.set_result(data.decode("ascii", "replace"))

    async def _keepalive(self, s):
        with contextlib.suppress(Lost, Refused):
            while True:
                await asyncio.sleep(KEEPALIVE)
                await self.call(PING)

    async def call(self, kind, data=b""):
        # Läuft auch zu Ende, wenn der Aufrufer abbricht. Sonst ginge die Zuordnung der Antworten verloren.
        task = asyncio.create_task(self._call(kind, data))
        task.add_done_callback(lambda t: t.cancelled() or t.exception())
        await asyncio.shield(task)

    async def _call(self, kind, data):
        async with self._lock:
            s = self.session
            if s is None:
                raise Lost
            self._reply = asyncio.get_running_loop().create_future()
            try:
                await s.send(kind, data)
                async with asyncio.timeout(TIMEOUT):
                    error = await self._reply
            except TimeoutError as err:
                s.close()
                raise Lost from err
            finally:
                self._reply = None
        if error:
            raise Refused(error)

    async def send(self, frames):
        for i in range(0, len(frames), BATCH):
            part = [int(f) for f in frames[i:i + BATCH]]
            await self.call(FRAMES, struct.pack(f">{len(part)}I", *part))

    async def set(self, key, value):
        await self.call(SET, struct.pack(">BH", SETTABLE.index(key), int(value)))

    async def set_hotspot(self, password):
        await self.call(HOTSPOT, password.encode("ascii"))

    async def flash(self, image, progress):
        await self.call(BEGIN, struct.pack(">I", len(image)) + hashlib.sha256(image).digest())
        try:
            for pos in range(0, len(image), CHUNK):
                await self.call(WRITE, struct.pack(">I", pos) + image[pos:pos + CHUNK])
                progress(min(99, (pos + CHUNK) * 100 // len(image)))
            await self.call(FINISH)
        except BaseException:
            if self.available:
                with contextlib.suppress(Lost, Refused):
                    await self.call(ABORT)
            raise
