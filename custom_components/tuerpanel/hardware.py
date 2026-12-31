"""Einstellbare Hardware: Belegung der Pins, Prüfregeln und Messwerte. Gegenstück in firmware/esphome/panel_hw.h.

Belegung: {"pins": {"rfid_cs": 11 oder None, ..., "sda": ..., "scl": ...}, "parts": [None oder Bauteil, ...]}
"""

from . import protocol as P

HW = P.HW
PARTS = HW["parts"]
KINDS = HW["kinds"]
BY_ID = {k["id"]: name for name, k in KINDS.items()}
BOARDS = HW["boards"]
PINS = [*HW["builtin"], "sda", "scl"]
I2C = HW["i2c"]
CAPS = HW["caps"]
IO = CAPS["in"] | CAPS["out"] | CAPS["pull"]
OFF = 63
OUTPUTS = ("relay", "dimmer", "ws2812")
# Messwerte je Bauteil in der Reihenfolge der Übertragung
VALUES = {"button": ["button"], "contact": ["contact"], "relay": ["relay"], "dimmer": ["dimmer"], "analog": ["analog"],
          "ds18b20": ["temp"], "bme280": ["temp", "hum", "press"], "sht3x": ["temp", "hum"], "bh1750": ["lux"],
          "ws2812": ["light", "color"]}
PLATFORM = {"button": "binary_sensor", "contact": "binary_sensor", "relay": "switch", "dimmer": "light", "light": "light"}
LABELS = {"button": "Taster", "contact": "Kontakt", "relay": "Relais", "dimmer": "Dimmer", "analog": "Analogsensor",
          "ds18b20": "Temperatursensor", "bme280": "BME280", "sht3x": "SHT3x", "bh1750": "Helligkeitssensor", "ws2812": "LED-Streifen"}
SUFFIX = {"temp": "Temperatur", "hum": "Luftfeuchte", "press": "Luftdruck"}


class Invalid(ValueError):
    pass


def defaults(board):
    return {"pins": {**BOARDS[board]["builtin"], "sda": None, "scl": None}, "parts": [None] * PARTS}


def part(kind, pin=0, inv=False, role=0, param=0):
    return {"kind": kind, "pin": pin, "inv": bool(inv), "role": role, "param": param}


def encode(layout):
    words = [OFF if layout["pins"][k] is None else layout["pins"][k] for k in PINS]
    for p in layout["parts"]:
        words += [KINDS[p["kind"]]["id"] << 7 | p["pin"] << 1 | int(p["inv"]), p["role"] << 8 | p["param"]] if p else [0, 0]
    return words


def decode(words):
    layout = {"pins": {k: None if w == OFF else w for k, w in zip(PINS, words)}, "parts": []}
    for i in range(PARTS):
        a, b = words[6 + 2 * i], words[7 + 2 * i]
        kind = BY_ID.get(a >> 7)
        layout["parts"].append(part(kind, a >> 1 & 63, a & 1, b >> 8, b & 255) if kind else None)
    return layout


def crc(words):
    h = P.fnv(P.FNV0, [b for w in words for b in (w & 255, w >> 8)])
    return (h ^ h >> 14) & 0x3FFF


def frames(old, new):
    """Nur geänderte Wörter. Die Prüfsumme am Ende sichert die ganze Belegung."""
    return [P.hw_word(i, w) for i, w in enumerate(new) if w != old[i]] + [P.hw_commit(crc(new))]


def _int(v, lo, hi):
    if isinstance(v, bool) or not isinstance(v, int) or not lo <= v <= hi:
        raise Invalid("Die Hardware-Belegung enthält ungültige Angaben.")
    return v


def validate(board, raw):
    """Prüft dieselben Regeln wie das Gerät und liefert eine bereinigte Belegung."""
    caps = dict(map(tuple, BOARDS[board]["pins"]))
    used = set()

    def take(pin, need):
        pin = _int(pin, 0, 62)
        if caps.get(pin, 0) & need != need:
            raise Invalid(f"GPIO {pin} ist für dieses Bauteil nicht geeignet.")
        if pin in used:
            raise Invalid(f"GPIO {pin} ist mehrfach belegt.")
        used.add(pin)
        return pin

    try:
        pins = {k: None if raw["pins"][k] is None else take(raw["pins"][k], need) for k, need in HW["builtin"].items()}
        if (pins["rfid_cs"] is None) != (pins["rfid_rst"] is None) or len(raw["parts"]) != PARTS:
            raise Invalid("Die Hardware-Belegung enthält ungültige Angaben.")
        parts, seen = [], set()
        for p in raw["parts"]:
            if p is None:
                parts.append(None)
                continue
            kind = p["kind"]
            if kind not in KINDS:
                raise Invalid("Dieses Bauteil ist unbekannt.")
            inv = bool(p.get("inv")) and kind != "ds18b20"
            role = _int(p.get("role", 0), 0, 3 if kind in OUTPUTS else 1 if kind in ("button", "analog") else 0)
            param = _int(p.get("param", 0), *((0, 60) if kind == "relay" else (1, HW["leds"]) if kind == "ws2812" else (0, 0)))
            if kind in I2C:
                if (kind, inv) in seen:
                    raise Invalid("Zwei I²C-Sensoren nutzen dieselbe Adresse.")
                seen.add((kind, inv))
                pin = 0
            else:
                pin = take(p["pin"], KINDS[kind]["need"])
            parts.append(part(kind, pin, inv, role, param))
        if sum(1 for p in parts if p and p["kind"] == "ws2812") > HW["strips"]:
            raise Invalid(f"Es sind höchstens {HW['strips']} LED-Streifen möglich.")
        for k in ("sda", "scl"):
            pins[k] = take(raw["pins"][k], IO) if seen else None
    except (KeyError, TypeError, AttributeError):
        raise Invalid("Die Hardware-Belegung enthält ungültige Angaben.") from None
    return {"pins": pins, "parts": parts}


def color_frame(layout, i, rgb):
    """Farben gehen an den n-ten LED-Streifen."""
    return P.hw_color(sum(1 for p in layout["parts"][:i] if p and p["kind"] == "ws2812"), rgb)


def rewired(new, old):
    for p, o in zip(new["parts"], old["parts"]):
        if not p:
            continue
        if not o or (p["kind"], p["pin"]) != (o["kind"], o["pin"]):
            return True
        if p["kind"] in ("relay", "dimmer") and p["inv"] != o["inv"]:
            return True
        if p["kind"] in I2C and any(new["pins"][k] != old["pins"][k] for k in ("sda", "scl")):
            return True
    return False


def has(layout, what):
    """Ob ein Teil der Grundausstattung eingebaut ist. Ohne bekannte Belegung gilt alles als vorhanden."""
    key = {"reader": "rfid_cs", "pir": "pir", "audio": "audio"}[what]
    return not layout or layout["pins"][key] is not None


def to_rgb(value):
    r, g, b = value >> 11, value >> 5 & 63, value & 31
    return r * 255 // 31, g * 255 // 63, b * 255 // 31


def to_565(rgb):
    r, g, b = rgb
    return (r >> 3) << 11 | (g >> 2) << 5 | b >> 3


def decode_value(p, k, v):
    if v is None or k >= len(VALUES[p["kind"]]):
        return None
    what = VALUES[p["kind"]][k]
    if what == "temp":
        return round(v / 10 - 60, 1)
    if what == "hum":
        return v / 10
    if what == "press":
        return v / 5
    if what == "lux":
        return v if v < 4000 else 4000 + (v - 4000) * 16
    if what == "analog":
        return round(v / 1000, 2) if p["role"] else round(min(100, v / 33))
    if what == "color":
        return list(to_rgb(v << 3 | 7))
    if what in ("button", "contact", "relay"):
        return bool(v)
    return v


def entities(layout):
    """{(Platz, Messwert): Plattform} aller Entitäten."""
    out = {}
    for i, p in enumerate(layout["parts"] if layout else []):
        for k, what in enumerate(VALUES[p["kind"]] if p else []):
            if what != "color":
                out[i, k] = PLATFORM.get(what, "sensor")
    return out


def key(i, p, k):
    """Kennung einer Entität. Ein anderer Bauteiltyp am selben Platz ergibt eine neue."""
    return f"hw{i + 1}_{p['kind']}_{VALUES[p['kind']][k]}"


def name(p, i, custom, k, tr=lambda s: s):
    base = custom or f"{tr(LABELS[p['kind']])} {i + 1}"
    values = VALUES[p["kind"]]
    return f"{base} {tr(SUFFIX[values[k]])}" if p["kind"] in ("bme280", "sht3x") else base
