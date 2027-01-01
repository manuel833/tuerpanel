"""Zahlenprotokoll zwischen Integration und Terminal. Karten-IDs und PIN-Prüfwerte liegen auf dem Terminal."""

import datetime as dt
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
            "disabled": 8500000, "tag_blocked": 8500000, "code_blocked": 8500000, "inactive": 8500000, "condition": 9400000}
HELLO, STATUS, EVENT, NACK, ECHO, ACK, HASH = 8000000, 8100000, 8200000, 8300000, 8400000, 13000000, 15000000
STOCK, PINS, TAGINFO, SEEN, PIN_OK, FIRMWARE = 8500000, 8800000, 9000000, 9800000, 9900000, 10000000
ALIVE = 12500000
DISPLAY = 12600000  # + Diagonale des Displays in Zehntelzoll
CMD_DISPLAY = 85
DISPLAY_SINCE = "0.13.0"
LARGE, SMALL = 40, 28
# Ab 0.14.1 meldet das Gerät, ob es bereit ist. Der Befehl fragt den Stand ab und schaltet die Meldungen ein.
# STATE meldet den Stand, REFUSED und TAKEN beantworten einen Befehl.
STATE, REFUSED, TAKEN, CMD_STATE = 12610000, 12610100, 12610200, 90
STATE_SINCE = "0.14.1"
STATES = ("ready", "learn", "pinset", "enter", "menu", "ring", "check", "notice", "ident", "calibrate", "other")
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
# Ab 0.14.0: weitere Codes und Vorwahlen. Alles steht in einer einzigen Anfrage.
CODES, PREFIXES = CATALOG["codes"], CATALOG["prefixes"]
PIN_SLOTS = USERS + CODES  # Plätze ab USERS + 1 sind weitere Codes
CODES_SINCE = "0.14.0"
CMD_DEL_CODE, CMD_GET_CODE = 800, 900
CODE_LOCAL, CODE_OWNER = 10000, 11000  # + (Code - 1) * 32 + Besitzer
CODEINFO = 12700000
XREQ, XNONCE = 300000, 60  # PIN mit Vorwahl oder weiterer Code
XSPAN = 2 * PIN_SLOTS * (PREFIXES + 1) * XNONCE
XBOTH, XBOTH_NONCE = 400000, 15  # Schlüssel und PIN mit Vorwahl
XBOTH_SPAN = USERS * TAGS * PREFIXES * XBOTH_NONCE
XREPLY, XTOKEN = 600000, 10000  # + Art * XTOKEN + Anfrage % XTOKEN
XDENY = {None: 0, "time": 1, "day": 1, "expired": 2, "disabled": 3, "tag_blocked": 3, "code_blocked": 3,
         "inactive": 3, "condition": 4, "no_prefix": 5, "unknown_prefix": 5}
XMENU, XGRANT = 6, 14  # XGRANT + Vorwahl, XGRANT + PREFIXES ohne Namen
# Ab 0.15.0: weitere Einträge, Auswahl, Freigabe am Handy und zusätzliche Kanäle.
PLUS_SINCE = "0.15.0"
NEW_FIRST, NEW_SETTINGS, CHANNELS = CATALOG["new_first"], CATALOG["new_settings"], CATALOG["channels"]
NEW_TEXT, NEW_SETTING = 512, 544  # Kennungen der Einträge ab 0.15.0
NEW_UP = 12000000
CMD_FAILED, MOVE_TAG, CHAN_SET, CHAN_UP = 86, 12000, 3000, 12900000
# Neue Antworten auf jede Anfrage: ext-Art 7 = Art * 256 + Anfrage % 256.
NWHY = {"failed": 0, "refused": 1, "noanswer": 2, "early": 3, "no_prefix": 4, "unknown_prefix": 4, "prefix_blocked": 4}
NGRANT, NHOLD, NWAIT, NMENU = 8, 32, 64, 128  # NHOLD + Wartezeit in 5-Sekunden-Schritten
# Auswahl: Basis + Maske * 16 + Anfrage % 16. Bit 0 gewöhnlicher Zutritt, Bit d + 1 Vorwahl d, Bit 11 eigene Aktionen.
CHOOSE, CHOOSE_BITS = 850000, 12
PICK, PICK_TOKEN = 210000, 5000  # + (Ziel + 1) * PICK_TOKEN + Anfrage % PICK_TOKEN
# Ab 0.15.1: einstellbare Hardware. Die Belegung selbst steht in hardware.py.
HW = CATALOG["hardware"]
HW_SINCE = "0.15.1"
HW_WORDS = 6 + 2 * HW["parts"]
# Meldungen liegen unter den übrigen, wo das Gerät sonst nichts sendet.
HW_HEAD, HW_WORD, HW_RESULT, HW_ECHO, HW_VALUE = 3000000, 3140000, 3180000, 3181000, 3200000
# Befehle in der oberen Hälfte von Rahmen 5, Farben in Rahmen 6 der Erweiterung.
HW_DOWN, HW_COMMIT, HW_SET, HW_CMD, HW_COLOR = 1 << 17, 65536, 81920, 86016, 65536
HW_NA = 8191
HW_RESULTS = ("ok", "crc", "invalid", "busy", "store", "same")
HW_COMMANDS = ("head", "dump", "begin", "release", "states")
# Ab 0.16.0: eigenes Raster auf der Startseite.
GRID_SINCE, GRID = "0.16.0", 2
GRID_FIRST, GRID_SETTINGS, TILES, SENSORS = (CATALOG[k] for k in ("grid_first", "grid_settings", "tiles", "sensors"))
GRID_TEXT, GRID_SETTING, GRID_VALUE = 600, 616, 640  # Namen der Sensoren, Einstellungen, flüchtige Sensorwerte
GRID_DOWN, GRID_UP = 15400000, 12300000  # + 18 Bit bzw. + (Kennung << 12) + Prüfsumme
GRID_END = 160  # Abschluss eines Textes im Rahmen der Art 3
CMD_FRESH = 91  # Die Sensorwerte gelten weiter.
TILE_ASK, ASK_TOKEN = 12620000, 64  # + Kanal * ASK_TOKEN + Anfrage % ASK_TOKEN, geht der Anmeldung voraus
TILE_ACT = 12630000  # + Kanal * 2 + Zustand, nach einer Anmeldung
TILE_KINDS = ("pin", "menu", "bell", "title", "clock", "weather")  # auf dem Gerät ab 1
# Ab 0.17.0: Info-Kachel mit frei wählbarem Inhalt. Die freien Kennungen stehen für die
# sieben Kombinationen aus Uhrzeit, Datum und Wetter.
INFO_SINCE = "0.17.0"
INFO_WHAT = (7, 17, 18, 19, 28, 29, 30)  # Stelle = Uhrzeit + 2 * Datum + 4 * Wetter, ab 1
INFO_ALL = 7
TILE_CHAN, TILE_SENSOR = 8, 20
GRID_COLS = 2
RESET_ITEM = 255
PIN_ITEM = 1000
FNV0 = 2166136261
EVENTS = {1: "unknown_card", 2: "wrong_pin", 3: "lockout", 4: "ident_on", 5: "ident_off", 6: "motion_off", 7: "motion_on", 8: "cancelled"}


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


def has_codes(version):
    return (parse_version(version) or (0,)) >= parse_version(CODES_SINCE)


def has_state(version):
    return (parse_version(version) or (0,)) >= parse_version(STATE_SINCE)


def has_plus(version):
    return (parse_version(version) or (0,)) >= parse_version(PLUS_SINCE)


def has_hw(version):
    return (parse_version(version) or (0,)) >= parse_version(HW_SINCE)


def has_grid(version):
    return (parse_version(version) or (0,)) >= parse_version(GRID_SINCE)


def has_info(version):
    return (parse_version(version) or (0,)) >= parse_version(INFO_SINCE)


def grid_rows(display):
    return 4 if display == SMALL else 5


def tile_code(what, x, y, w, h, accent=False):
    """Eine Kachel in 12 Bit: Inhalt, Feld, doppelte Breite, doppelte Höhe, Hervorhebung."""
    return what | (y * GRID_COLS + x) << 5 | (w - 1) << 9 | (h - 1) << 10 | int(accent) << 11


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
    return request if 1000000 <= request < 1000000 + SPAN or two_factor(request) or extended(request) or picked(request) else None


def picked(request):
    return PICK <= request < PICK + CHOOSE_BITS * PICK_TOKEN


def decode_pick(request):
    """(Gewähltes Ziel, Kennung der ursprünglichen Anfrage)."""
    choice, token = divmod(request - PICK, PICK_TOKEN)
    return choice - 1, token


def _nreply(request, op):
    return _ext(7, op * 256 + request % 256)


def choose(request, targets):
    return CHOOSE + sum(1 << (t + 1) for t in set(targets)) * 16 + request % 16


def hold(request, seconds):
    """Lässt das Gerät auf eine Bestätigung warten."""
    return _nreply(request, NHOLD + max(1, min(31, math.ceil(seconds / 5))))


def wait_more(request):
    """Verlängert die Prüfung, während die Aktionen laufen."""
    return _nreply(request, NWAIT)


def weak_pin(pin):
    """Gleiche Ziffern, Folgen und wiederholte Muster. Gleiche Regel wie in der Firmware."""
    d = [int(c) for c in pin]
    steps = {b - a for a, b in zip(d, d[1:])}
    return steps in ({0}, {1}, {-1}) or any(len(d) % n == 0 and d == d[:n] * (len(d) // n) for n in (2, 3))


def _xboth(request):
    return XBOTH <= request < XBOTH + XBOTH_SPAN


def extended(request):
    return XREQ <= request < XREQ + XSPAN or _xboth(request)


def two_factor(request):
    return TWOFA <= request < TWOFA + SPAN or _xboth(request)


def _decode_x(request):
    """(Platz, Schlüssel, Zweck, Code oder 0, Vorwahl oder -1)."""
    if _xboth(request):
        v, prefix = divmod((request - XBOTH) // XBOTH_NONCE, PREFIXES)
        slot, tag = divmod(v, TAGS)
        return slot + 1, tag + 1, "access", 0, prefix
    v, choice = divmod((request - XREQ) // XNONCE, PREFIXES + 1)
    menu, cred = divmod(v, PIN_SLOTS)
    slot, code = (cred + 1, 0) if cred < USERS else (0, cred - USERS + 1)
    return slot, 0, "menu" if menu else "access", code, choice - 1


def request_extra(request):
    """(Nummer des weiteren Codes oder 0, Vorwahl oder -1)."""
    return _decode_x(request)[3:] if extended(request) else (0, -1)


def _xreply(request, op):
    return XREPLY + op * XTOKEN + request % XTOKEN


def grant(request, target=-1):
    """target: -1 gewöhnlicher Zutritt, 0..9 Vorwahl, PREFIXES eigene Aktionen. Nur der gewöhnliche gibt das Freigabesignal."""
    if target < 0:
        return request
    return _xreply(request, XGRANT + target) if extended(request) else _nreply(request, NGRANT + target)


def code_command(base, code, owner):
    return base + (code - 1) * 32 + owner


def _offset(request):
    return request - (TWOFA if two_factor(request) else 1000000)


def decode_request(request):
    """(Benutzerplatz, Schlüsselnummer oder 0, Methode, Zweck). Bei weiteren Codes ist der Platz 0."""
    if extended(request):
        slot, tag, purpose, *_ = _decode_x(request)
        return slot, tag, "pin", purpose
    v, tag = divmod(_offset(request) // 90, TAGS + 1)
    kind, slot = divmod(v, USERS)
    return slot + 1, tag, ("pin" if kind & 1 else "rfid"), ("menu" if kind >= 2 else "access")


def request_kind(request):
    """(Methode, Zweck) einer Anfrage."""
    return decode_request(request)[2:]


def stock(tags, pins, codes=None):
    """Prüfsumme des Bestands. tags, codes: {Nummer: (Besitzer, Kennung)}, pins: Bitmaske."""
    h = FNV0
    for i in range(TAGS):
        if i + 1 in tags:
            owner, fp = tags[i + 1]
            h = fnv(h, [i, owner, fp])
    h = fnv(h, pins.to_bytes(4, "little"))
    for i in range(CODES):
        if codes and i + 1 in codes:
            h = fnv(h, [i, *codes[i + 1]])
    return h & 0x3FFFF


def menu_grant(request, mask):
    if mask > 7:
        return _nreply(request, NMENU + (mask & 511))
    if extended(request):
        return _xreply(request, XMENU + (mask & 7))
    return MENU_GRANT + (mask & 7) * 400000 + _offset(request)


def deny(request, reason=None, plus=False):
    """plus: Die Firmware kennt die Ablehnungen ab 0.15.0."""
    if reason in NWHY and (plus or picked(request)) and not (extended(request) and reason in XDENY):
        return _nreply(request, NWHY[reason])
    if picked(request):
        return _xreply(request, XDENY.get(reason, 0))
    if extended(request):
        return _xreply(request, XDENY.get(reason, 0))
    base = DENY_WHY.get(reason)
    return base + _offset(request) if base else request + DENY


def parse_uplink(value):
    v = integer(value)
    if v is None:
        return None
    if HW_HEAD <= v < HW_HEAD + 8 * 16384:
        head, crc = divmod(v - HW_HEAD, 16384)
        return "hw_head", (head % 4, head >= 4, crc)
    if HW_WORD <= v < HW_WORD + HW_WORDS * 2048:
        return "hw_word", divmod(v - HW_WORD, 2048)
    if HW_RESULT <= v < HW_RESULT + len(HW_RESULTS):
        return "hw_result", HW_RESULTS[v - HW_RESULT]
    if v == HW_ECHO:
        return "hw_echo", 0
    if HW_VALUE <= v < HW_VALUE + HW["parts"] * 4 * 8192:
        i, value = divmod(v - HW_VALUE, 8192)
        return "hw_value", (*divmod(i, 4), None if value == HW_NA else value)
    if v < HELLO:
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
    if PIN_OK < v <= PIN_OK + PIN_SLOTS:
        return "ack", (PIN_ITEM + v - PIN_OK, 0)
    if FIRMWARE <= v < FIRMWARE + 2000000:
        major, rest = divmod(v - FIRMWARE, 10000)
        return "firmware", "%d.%d.%d" % (major, *divmod(rest, 100))
    if NEW_UP <= v < NEW_UP + (64 << 12) + 64:
        v -= NEW_UP
        return ("ack", (NEW_TEXT + (v >> 12), v & 0xFFF)) if v < 64 << 12 else ("nack", NEW_TEXT + v - (64 << 12))
    if CHAN_UP <= v < CHAN_UP + 2 * CHANNELS:
        i, on = divmod(v - CHAN_UP, 2)
        return "channel", (i, bool(on))
    if GRID_UP <= v < GRID_UP + (48 << 12) + 48:
        v -= GRID_UP
        return ("ack", (GRID_TEXT + (v >> 12), v & 0xFFF)) if v < 48 << 12 else ("nack", GRID_TEXT + v - (48 << 12))
    if TILE_ASK <= v < TILE_ASK + CHANNELS * ASK_TOKEN:
        return "tile_ask", divmod(v - TILE_ASK, ASK_TOKEN)
    if TILE_ACT <= v < TILE_ACT + 2 * CHANNELS:
        i, on = divmod(v - TILE_ACT, 2)
        return "tile", (i, bool(on))
    if ALIVE <= v < ALIVE + 2:
        return "alive", v - ALIVE
    if v in (DISPLAY + LARGE, DISPLAY + SMALL):
        return "display", v - DISPLAY
    if CODEINFO <= v < CODEINFO + CODES * 8192:
        i, info = divmod(v - CODEINFO, 8192)
        return "code", (i + 1, *divmod(info, 256))
    if STATE <= v < STATE + len(STATES):
        return "state", STATES[v - STATE]
    if REFUSED <= v < REFUSED + len(STATES):
        return "refused", STATES[v - REFUSED]
    if TAKEN <= v < TAKEN + len(STATES):
        return "taken", STATES[v - TAKEN]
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
    if i < BASE_TEXTS:
        return i
    if i >= GRID_FIRST:
        return GRID_TEXT + i - GRID_FIRST
    if i >= NEW_FIRST:
        return NEW_TEXT + i - NEW_FIRST
    k = EXT_TEXT + i - BASE_TEXTS
    return k if k < MSG_TITLE else k + 2


def setting_item(i):
    if i >= GRID_SETTINGS:
        return GRID_SETTING + i - GRID_SETTINGS
    if i >= NEW_SETTINGS:
        return NEW_SETTING + i - NEW_SETTINGS
    return 128 + i if i < BASE_SETTINGS else EXT_SETTING + i - BASE_SETTINGS


def clock_frame(now):
    return _ext(4, (now.hour * 60 + now.minute) * 60 + now.second)


DATE_BASE = 86400  # Sekunden eines Tages


def date_frame(now):
    """Datum ab 0.17.0 als Tage seit 2020. Ältere Geräte verwerfen den Wert."""
    return _ext(4, DATE_BASE + (now.date() - dt.date(2020, 1, 1)).days)


def weather_frame(condition=None, temperature=None):
    code = WEATHER.get(condition, 0)
    if not code or not isinstance(temperature, (int, float)) or not math.isfinite(temperature):
        return _ext(5, 0)
    return _ext(5, code << 9 | (max(-99, min(199, round(temperature))) + 100))


def message_frame(seconds, style="info", sound=False):
    return _ext(6, max(3, min(3600, seconds)) | MSG_STYLES[style] << 12 | int(sound) << 14)


def hw_command(name):
    return _ext(5, HW_DOWN + HW_CMD + HW_COMMANDS.index(name))


def hw_word(i, value):
    return _ext(5, HW_DOWN + (i << 11 | value))


def hw_commit(crc):
    return _ext(5, HW_DOWN + HW_COMMIT + crc)


def hw_set(slot, value):
    return _ext(5, HW_DOWN + HW_SET + (slot << 7 | value))


def hw_color(strip, rgb):
    """strip: Nummer des LED-Streifens in der Reihenfolge der Plätze."""
    return _ext(6, HW_COLOR + strip * 65536 + rgb)


def missing(version):
    """Einträge, die erst eine neuere Firmware kennt."""
    have = parse_version(version) or (0,)
    return ([text_item(t["id"]) for t in CATALOG["texts"] if "since" in t and have < parse_version(t["since"])]
            + [text_item(INTERNAL[k]) for k, since in CATALOG["internal_since"].items() if have < parse_version(since)]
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
    return 128 <= item < RESET_ITEM or EXT_SETTING <= item < NEW_TEXT or NEW_SETTING <= item < GRID_TEXT or GRID_SETTING <= item < GRID_VALUE or item >= PIN_ITEM


def volatile(item):
    return item in (MSG_TITLE, MSG_BODY) or item >= GRID_VALUE


def item_name(item):
    if item >= GRID_VALUE:
        return f"Wert von Sensor {item - GRID_VALUE + 1}"
    if item >= GRID_SETTING:
        return CATALOG["settings"][GRID_SETTINGS + item - GRID_SETTING]["label"]
    if item >= GRID_TEXT:
        return f"Name von Sensor {item - GRID_TEXT + 1}"
    if item >= NEW_SETTING:
        return CATALOG["settings"][NEW_SETTINGS + item - NEW_SETTING]["label"]
    if item >= NEW_TEXT:
        item = NEW_FIRST + item - NEW_TEXT
    elif item >= EXT_SETTING:
        return CATALOG["settings"][BASE_SETTINGS + item - EXT_SETTING]["label"]
    elif item >= EXT_TEXT:
        item = BASE_TEXTS + item - EXT_TEXT - (2 if item > MSG_BODY else 0)
    elif item >= 128:
        return CATALOG["settings"][item - 128]["label"]
    for t in CATALOG["texts"]:
        if t["id"] == item:
            return t["label"]
    key = next((k for k, v in INTERNAL.items() if v == item), "")
    names = {"user": "Name von Benutzer", "greet": "Begrüßung von Benutzer", "chan": "Name von Kanal", "prefix": "Name von Vorwahl"}
    stem = key.rstrip("0123456789")
    return f"{names.get(stem, 'Eintrag')} {key[len(stem):]}"


def echo_for(frame):
    """Erwartete Empfangsbestätigung für einen einzeln bestätigten Rahmen."""
    if frame >= GRID_DOWN:
        return 100 + ((frame - GRID_DOWN) >> 1 & 31)
    v = frame - (EXT if frame >= EXT else FRAME)
    if v >> (18 if frame >= EXT else 20) in ((0, 1) if frame >= EXT else (0,)):
        return 100 + ((v >> 1) & 31)
    return (v & 0xFFFFF) >> 15


def item_frames(item, value, seq=0, acked=False):
    """Rahmen und erwartete Prüfsumme für einen Eintrag."""
    if GRID_SETTING <= item < GRID_VALUE:
        crc = fnv(FNV0, _num_bytes(item & 255, value)) & 0xFFF
        return [GRID_DOWN + ((item - GRID_TEXT) << 12 | value)], crc
    if item >= GRID_TEXT:
        codes, k = encode(value), item - GRID_TEXT
        crc = fnv(FNV0, _text_bytes(item & 255, codes)) & 0xFFF
        frames = [GRID_DOWN + ((k << 12) | (len(codes) << 6) | ((seq & 31) << 1) | int(acked))]
        padded = codes + [0]
        for i in range(0, len(codes), 2):
            frames.append(_frame(1, ((i // 2) << 15) | (padded[i] << 8) | (padded[i + 1] << 1) | int(acked)))
        frames.append(_frame(3, ((GRID_END + k) << 12) | crc))
        return frames, crc
    if item >= NEW_SETTING:
        crc = fnv(FNV0, _num_bytes(item & 255, value)) & 0xFFF
        return [_ext(1, (32 + item - NEW_SETTING) << 12 | value)], crc
    if item >= NEW_TEXT:
        codes, k = encode(value), item - NEW_TEXT
        crc = fnv(FNV0, _text_bytes(item & 255, codes)) & 0xFFF
        frames = [_ext(1, (k << 12) | (len(codes) << 6) | ((seq & 31) << 1) | int(acked))]
        padded = codes + [0]
        for i in range(0, len(codes), 2):
            frames.append(_frame(1, ((i // 2) << 15) | (padded[i] << 8) | (padded[i + 1] << 1) | int(acked)))
        frames.append(_frame(3, ((BASE_TEXTS + k) << 12) | crc))
        return frames, crc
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
