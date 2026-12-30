"""Zahlenprotokoll zwischen Integration und Terminal. Karten-IDs und PIN-Prüfwerte liegen auf dem Terminal."""

import json
import math
import re
import unicodedata
from pathlib import Path

CATALOG = json.loads((Path(__file__).parent / "catalog.json").read_text(encoding="utf-8"))
APP_VERSION = json.loads((Path(__file__).parent / "manifest.json").read_text(encoding="utf-8"))["version"]
CHARSET = {ch: i + 1 for i, ch in enumerate(CATALOG["charset"])}
MAX_TEXT = CATALOG["max_text"]
TEXTS = {t["key"]: t for t in CATALOG["texts"]}
INTERNAL = CATALOG["internal"]
SETTINGS = {s["key"]: s for s in CATALOG["settings"]}
TEXT_COUNT = len(TEXTS) + len(INTERNAL)
USERS, TAGS = CATALOG["users"], CATALOG["tags"]
BASE_TEXTS, BASE_SETTINGS = CATALOG["base_texts"], CATALOG["base_settings"]

# Befehle
CMD_COMING, CMD_DECLINE = 1, 2
CMD_ENROLL, CMD_PIN, CMD_DEL_RFID, CMD_DEL_PIN, CMD_DEL_TAG, CMD_GET_TAG = 100, 200, 300, 400, 500, 600
CMD_PINS, CMD_FIRMWARE, CMD_IDENT = 73, 74, 83
CMD_HELLO, CMD_STATUS, CMD_HASH, CMD_WAKE, CMD_CANCEL = 70, 71, 72, 77, 78
CMD_CALIBRATE, CMD_STOP, CMD_UNBLOCK, CMD_NOP = 80, 81, 82, 99
PLAY_BASE, GRANT_TRACK, PREVIEW_BASE = 1000, 2000, 100000
# Rahmen
VERSION = 8
COLOR_BASE = 2000000
PIN_BASE = 2600000
FRAME = 3000000
MENU_GRANT = 10000000
DENY = 8000000
# Ablehnung mit eigenem Text auf dem Display: Basis + (Anfrage - 1000000)
DENY_WHY = {"time": 7200000, "day": 7200000, "expired": 7600000,
            "disabled": 8500000, "tag_blocked": 8500000, "inactive": 8500000, "condition": 9400000}
HELLO, STATUS, EVENT, NACK, ECHO, ACK, HASH = 8000000, 8100000, 8200000, 8300000, 8400000, 13000000, 15000000
STOCK, PINS, TAGINFO, SEEN, PIN_OK, FIRMWARE = 8500000, 8800000, 9000000, 9800000, 9900000, 10000000
ALIVE = 12500000
DISPLAY = 12600000  # + Diagonale des Displays in Zehntelzoll
CMD_DISPLAY = 85
DISPLAY_SINCE = "0.13.0"
LARGE, SMALL = 40, 28
SHORT_PIN_SINCE = "0.8.0"
ALIVE_SINCE = "0.7.0"  # ab hier sendet das Gerät Lebenszeichen
EXT_SINCE = "0.9.1"  # ab hier gibt es die Erweiterungen unten
# Erweiterung: Befehle 3..5 eigene Antworten, 84 Nachricht schließen
CMD_REPLY, REPLIES, CMD_HIDE = 3, 3, 84
EXT = 13300000  # + 21 Bit, hinter den Freigaben für das Menü
EXT_TEXT, EXT_SETTING = 256, 288  # Kennungen der Einträge ab 0.9.0
MSG_TITLE, MSG_BODY = 270, 271
MSG_STYLES = {"info": 0, "success": 1, "warning": 2}
WEATHER = {"sunny": 1, "clear-night": 2, "partlycloudy": 3, "cloudy": 4, "rainy": 5, "pouring": 5,
           "snowy": 6, "snowy-rainy": 6, "hail": 6, "lightning": 7, "lightning-rainy": 7,
           "fog": 8, "windy": 9, "windy-variant": 9, "exceptional": 4}
TWOFA = 1400000  # Anfrage mit Schlüssel und PIN, Aufbau wie ab 1000000
EXT_UP = 14100000
RESET_ITEM = 255
PIN_ITEM = 1000
FNV0 = 2166136261
EVENTS = {1: "unknown_card", 2: "wrong_pin", 3: "lockout", 4: "ident_on", 5: "ident_off", 6: "motion_off", 7: "motion_on"}


def parse_version(version):
    m = re.fullmatch(r"v?(\d+)\.(\d+)(?:\.(\d+))?", version or "")
    return tuple(int(x or 0) for x in m.groups()) if m else None


def display_of(version, reported=0, model=""):
    """Diagonale des Displays in Zehntelzoll, für das die Firmware gebaut ist."""
    if model:
        return SMALL if model.endswith("d28") else LARGE
    have = parse_version(version)
    if not have:
        return LARGE
    if have < (0, 10, 0):
        return SMALL
    return reported if have >= parse_version(DISPLAY_SINCE) and reported else LARGE


def has_ext(version):
    return (parse_version(version) or (0,)) >= parse_version(EXT_SINCE)


def integer(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number) or not number.is_integer():
        return None
    return int(number)


SPAN = 4 * USERS * (TAGS + 1) * 90


def request_number(value):
    request = integer(value)
    if request is None:
        return None
    return request if 1000000 <= request < 1000000 + SPAN or two_factor(request) else None


def two_factor(request):
    return TWOFA <= request < TWOFA + SPAN


def _offset(request):
    return request - (TWOFA if two_factor(request) else 1000000)


def decode_request(request):
    """(Benutzerplatz, Schlüsselnummer oder 0, Methode, Zweck)."""
    v, tag = divmod(_offset(request) // 90, TAGS + 1)
    kind, slot = divmod(v, USERS)
    return slot + 1, tag, ("pin" if kind & 1 else "rfid"), ("menu" if kind >= 2 else "access")


def request_kind(request):
    """(Methode, Zweck) einer Anfrage."""
    return decode_request(request)[2:]


def stock(tags, pins):
    """Prüfsumme des Bestands. tags: {Nummer: (Besitzer, Kennung)}, pins: Bitmaske."""
    h = FNV0
    for i in range(TAGS):
        if i + 1 in tags:
            owner, fp = tags[i + 1]
            h = fnv(h, [i, owner, fp])
    return fnv(h, pins.to_bytes(4, "little")) & 0x3FFFF


def menu_grant(request, mask):
    return MENU_GRANT + (mask & 7) * 400000 + _offset(request)


def deny(request, reason=None):
    base = DENY_WHY.get(reason)
    return base + _offset(request) if base else request + DENY


def parse_uplink(value):
    v = integer(value)
    if v is None or v < HELLO:
        return None
    if v < STATUS:
        return "hello", v - HELLO
    if v < EVENT:
        b = v - STATUS
        return "status", {"calibrated": bool(b >> 12 & 1), "reader": bool(b >> 13 & 1), "locked": bool(b >> 14 & 1), "motion": bool(b >> 15 & 1)}
    if v < NACK:
        return "event", EVENTS.get(v - EVENT, "unknown")
    if v < NACK + 2048:
        return "nack", v - NACK
    if ECHO <= v < ECHO + 256:
        return "echo", v - ECHO
    if STOCK <= v < STOCK + (1 << 18):
        return "stock", v - STOCK
    if PINS <= v < PINS + 2048:
        return "pins", divmod(v - PINS, 1024)
    if TAGINFO <= v < TAGINFO + TAGS * 8192:
        i, info = divmod(v - TAGINFO, 8192)
        return "tag", (i + 1, *divmod(info, 256))
    if SEEN <= v < SEEN + (TAGS + 1) * 32:
        return "seen", divmod(v - SEEN, 32)
    if PIN_OK < v <= PIN_OK + USERS:
        return "ack", (PIN_ITEM + v - PIN_OK, 0)
    if FIRMWARE <= v < FIRMWARE + 2000000:
        major, rest = divmod(v - FIRMWARE, 10000)
        return "firmware", "%d.%d.%d" % (major, *divmod(rest, 100))
    if ALIVE <= v < ALIVE + 2:
        return "alive", v - ALIVE
    if v in (DISPLAY + LARGE, DISPLAY + SMALL):
        return "display", v - DISPLAY
    if ACK <= v < ACK + (256 << 12):
        return "ack", ((v - ACK) >> 12, (v - ACK) & 0xFFF)
    if EXT_UP <= v < EXT_UP + 800000:
        v -= EXT_UP
        if v < 64 << 12:
            return "ack", (EXT_TEXT + (v >> 12), v & 0xFFF)
        if v < (64 << 12) + 64:
            return "nack", EXT_TEXT + v - (64 << 12)
        return None
    if HASH <= v < HASH + (1 << 20):
        return "hash", v - HASH
    return None


def pin_frames(slot, pin):
    """Zwei Rahmen mit je drei Ziffern."""
    base = PIN_BASE + ((slot - 1) << 11)
    if len(pin) == 4:
        high, low = divmod(int(pin), 500)
        return [base + 1000 + high, base + (1 << 10) + low]
    return [base + int(pin[:3]), base + (1 << 10) + int(pin[3:])]


def encode(text):
    out = []
    for ch in unicodedata.normalize("NFC", text)[:MAX_TEXT]:
        code = CHARSET.get(ch)
        if code is None:
            plain = unicodedata.normalize("NFKD", ch)[:1]
            code = CHARSET.get(plain, CHARSET["?"])
        out.append(code)
    return out


def fnv(h, data):
    for b in data:
        h = ((h ^ b) * 16777619) & 0xFFFFFFFF
    return h


def _text_bytes(item, codes):
    return [item, len(codes), *codes]


def _num_bytes(item, value):
    return [item, value & 255, value >> 8]


def _frame(kind, payload):
    return FRAME + (kind << 20) + payload


def _ext(kind, payload):
    return EXT + (kind << 18) + payload


def text_item(i):
    return i if i < BASE_TEXTS else EXT_TEXT + i - BASE_TEXTS


def setting_item(i):
    return 128 + i if i < BASE_SETTINGS else EXT_SETTING + i - BASE_SETTINGS


def clock_frame(now):
    return _ext(4, (now.hour * 60 + now.minute) * 60 + now.second)


def weather_frame(condition=None, temperature=None):
    code = WEATHER.get(condition, 0)
    if not code or not isinstance(temperature, (int, float)) or not math.isfinite(temperature):
        return _ext(5, 0)
    return _ext(5, code << 9 | (max(-99, min(199, round(temperature))) + 100))


def message_frame(seconds, style="info", sound=False):
    return _ext(6, max(3, min(3600, seconds)) | MSG_STYLES[style] << 12 | int(sound) << 14)


def missing(version):
    """Einträge, die erst eine neuere Firmware kennt."""
    have = parse_version(version) or (0,)
    return ([text_item(t["id"]) for t in CATALOG["texts"] if "since" in t and have < parse_version(t["since"])]
            + [setting_item(s["id"]) for s in CATALOG["settings"] if "since" in s and have < parse_version(s["since"])])


def missing_keys(version):
    have = parse_version(version)
    return [e["key"] for e in CATALOG["texts"] + CATALOG["settings"] if have and "since" in e and have < parse_version(e["since"])]


def default_items(ext=True, skip=()):
    """Leerer Ausgangszustand des Terminals: {item: text|int}."""
    items = {text_item(i): "" for i in range(TEXT_COUNT if ext else BASE_TEXTS)}
    items.update({setting_item(s["id"]): s["default"] for s in CATALOG["settings"][:None if ext else BASE_SETTINGS]})
    for item in skip:
        items.pop(item, None)
    return items


def config_hash(items):
    h = FNV0
    for i in range(TEXT_COUNT):
        if (item := text_item(i)) in items:
            h = fnv(h, _text_bytes(item & 255, encode(items[item])))
    for s in CATALOG["settings"]:
        if (item := setting_item(s["id"])) in items:
            h = fnv(h, _num_bytes(item & 255, items[item]))
    return h & 0xFFFFF


def reset_frames():
    return [_frame(0, RESET_ITEM << 12)], 0


def is_setting(item):
    return 128 <= item < RESET_ITEM or item >= EXT_SETTING


def item_name(item):
    if item >= EXT_SETTING:
        return CATALOG["settings"][BASE_SETTINGS + item - EXT_SETTING]["label"]
    if item >= EXT_TEXT:
        item = BASE_TEXTS + item - EXT_TEXT
    elif item >= 128:
        return CATALOG["settings"][item - 128]["label"]
    for t in CATALOG["texts"]:
        if t["id"] == item:
            return t["label"]
    key = next((k for k, v in INTERNAL.items() if v == item), "")
    names = {"user": "Name von Benutzer", "greet": "Begrüßung von Benutzer", "chan": "Name von Kanal"}
    return f"{names.get(key[:-1], 'Eintrag')} {key[-1:]}"


def echo_for(frame):
    """Erwartete Empfangsbestätigung für einen einzeln bestätigten Rahmen."""
    v = frame - (EXT if frame >= EXT else FRAME)
    if v >> (18 if frame >= EXT else 20) == 0:
        return 100 + ((v >> 1) & 31)
    return (v & 0xFFFFF) >> 15


def item_frames(item, value, seq=0, acked=False):
    """Rahmen und erwartete Prüfsumme für einen Eintrag."""
    if item >= EXT_SETTING:
        crc = fnv(FNV0, _num_bytes(item & 255, value)) & 0xFFF
        return [_ext(2, ((item - EXT_SETTING) << 12) | value)], crc
    if item >= EXT_TEXT:
        codes, k = encode(value), item - EXT_TEXT
        crc = fnv(FNV0, _text_bytes(item & 255, codes)) & 0xFFF
        frames = [_ext(0, (k << 12) | (len(codes) << 6) | ((seq & 31) << 1) | int(acked))]
        padded = codes + [0]
        for i in range(0, len(codes), 2):
            frames.append(_frame(1, ((i // 2) << 15) | (padded[i] << 8) | (padded[i + 1] << 1) | int(acked)))
        frames.append(_ext(3, (k << 12) | crc))
        return frames, crc
    if item >= 128:
        sid = item - 128
        setting = CATALOG["settings"][sid]
        crc = fnv(FNV0, _num_bytes(item, value)) & 0xFFF
        if setting["type"] == "color":
            return [COLOR_BASE + ((sid - SETTINGS["col_bg"]["id"]) << 16) + value], crc
        return [_frame(2, (sid << 14) | value)], crc
    codes = encode(value)
    crc = fnv(FNV0, _text_bytes(item, codes)) & 0xFFF
    frames = [_frame(0, (item << 12) | (len(codes) << 6) | ((seq & 31) << 1) | int(acked))]
    padded = codes + [0]
    for i in range(0, len(codes), 2):
        frames.append(_frame(1, ((i // 2) << 15) | (padded[i] << 8) | (padded[i + 1] << 1) | int(acked)))
    frames.append(_frame(3, (item << 12) | crc))
    return frames, crc


# ---- Firmware-Updates über WLAN ----
FW_MARKER = re.compile(rb"TUERPANEL-FW:([a-z0-9]+):(\d+\.\d+\.\d+);")
FW_MAX = 2 * 1024 * 1024  # Base64-kodiert unter der Grenze von 4 MiB für WebSocket-Nachrichten


def firmware_info(data):
    """(Modell, Version) eines Update-Abbilds oder None."""
    if not 1024 <= len(data) <= FW_MAX or data[0] != 0xE9:
        return None
    found = FW_MARKER.search(data)
    return (found[1].decode(), found[2].decode()) if found else None


def newer(candidate, installed):
    a, b = parse_version(candidate), parse_version(installed)
    return bool(a and b and a > b)


BOARDS = {"esp32": "ESP32", "esp32s3": "ESP32-S3", "esp32c6": "ESP32-C6"}


def board_of(model):
    """Name des Boards zu einer Modellkennung. Ohne Kennung ist es das Zigbee-Modell."""
    if not model:
        return "ESP32-H2"
    return BOARDS.get(model.removesuffix("d28"), "")


def parse_release(data):
    """Prüft die Datei updates.json eines Releases."""
    if not isinstance(data, dict):
        raise ValueError("release")
    version, protocol, images = data.get("version"), data.get("protocol"), data.get("images")
    if (not isinstance(version, str) or not re.fullmatch(r"\d+\.\d+\.\d+", version)
            or not isinstance(protocol, int) or not isinstance(images, dict)):
        raise ValueError("release")
    found = {}
    for model, info in images.items():
        if not isinstance(info, dict):
            raise ValueError("image")
        name, size, digest = info.get("file"), info.get("size"), info.get("sha256")
        if (not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9._-]+\.bin", name)
                or not isinstance(size, int) or not 1024 <= size <= FW_MAX
                or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)):
            raise ValueError("image")
        found[model] = {"version": version, "file": name, "size": size, "sha256": digest, "remote": True}
    return {"version": version, "protocol": protocol, "images": found}


def best_offer(bundled, release, model):
    """(angebotenes Update, Version, die eine neuere Integration braucht)."""
    remote = (release or {}).get("images", {}).get(model)
    if not remote or (bundled and not newer(remote["version"], bundled["version"])):
        return bundled, ""
    if release["protocol"] != VERSION:
        return bundled, remote["version"]
    return remote, ""
