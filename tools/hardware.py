"""Pin-Tabellen der Boards. tools/catalog.py erzeugt daraus die Daten für Firmware und Integration.

Die festen Pins von Display und Touch und die Vorgaben müssen zu firmware/esphome/tuerpanel*.yaml passen.
"""

PARTS = 6  # Plätze für eigene Bauteile
STRIPS, LEDS = 2, 255  # LED-Streifen je Gerät und LEDs je Streifen
# Fähigkeiten eines Pins
IN, OUT, PULL, ADC = 1, 2, 4, 8
IO = IN | OUT | PULL

# Art: (Nummer, benötigte Fähigkeiten). Die Nummern stehen im Speicher des Geräts.
KINDS = {"button": (1, IN | PULL), "contact": (2, IN | PULL), "relay": (3, OUT), "dimmer": (4, OUT), "analog": (5, ADC),
         "ds18b20": (6, IO), "bme280": (7, 0), "sht3x": (8, 0), "bh1750": (9, 0), "ws2812": (10, OUT)}
# I²C-Bauteile teilen sich SDA und SCL. Jedes gibt es mit zwei Adressen.
I2C = {"bme280": ["0x76", "0x77"], "sht3x": ["0x44", "0x45"], "bh1750": ["0x23", "0x5C"]}
# Anschlüsse der Grundausstattung in der Reihenfolge der Übertragung.
BUILTIN = {"rfid_cs": OUT, "rfid_rst": OUT, "pir": IN, "audio": OUT}
FIXED = ["sck", "mosi", "miso", "display_cs", "display_dc", "display_rst", "touch_cs", "boot"]


def row(text):
    return [int(x) if x.isdigit() else x for x in text.split()]


def board(key, name, usb, left, right, fixed, builtin, free, locked, labels=None, notes=None, adc=(), inputs=()):
    pins = {p: IO | (ADC if p in adc else 0) for p in free}
    pins.update({p: IN | (ADC if p in adc else 0) for p in inputs})
    fixed = dict(zip(FIXED, fixed))
    builtin = dict(zip(BUILTIN, builtin))
    shown = [p for p in left + right if isinstance(p, int)]
    assert len(shown) == len(set(shown)), key
    assert not set(pins) & (set(fixed.values()) | set(locked)), key
    assert all(p in pins or p in fixed.values() or p in locked for p in shown), (key, set(shown) - set(pins) - set(fixed.values()) - set(locked))
    assert set(pins) <= set(shown) and all(pins[builtin[k]] & need == need for k, need in BUILTIN.items()), key
    return {"key": key, "name": name, "usb": usb, "left": left, "right": right, "fixed": fixed, "builtin": builtin,
            "pins": [[p, c] for p, c in pins.items()], "locked": {str(p): r for p, r in locked.items()},
            "labels": {str(p): v for p, v in (labels or {}).items()}, "notes": {str(p): v for p, v in (notes or {}).items()}}


# Die Reihenfolge der freien Pins bestimmt, welcher Pin vorgeschlagen wird.
BOARDS = [
    board("esp32h2", "ESP32-H2 SuperMini", "top",
          row("24 23 0 1 2 3 4 5 8"), row("5V GND 3V3 14 13 12 11 10 9"),
          [4, 5, 0, 1, 2, 3, 10, 9], [11, 12, 13, 14],
          free=[23, 13, 14, 11, 12, 24], locked={8: "strap"}, labels={24: "TX", 23: "RX"}, notes={24: "tx"}),
    board("esp32", "ESP32 DevKit (30 Pins)", "bottom",
          row("EN 36 39 34 35 32 33 25 26 27 14 12 13 GND 5V"), row("23 22 1 3 21 19 18 5 17 16 4 2 15 GND 3V3"),
          [18, 23, 19, 4, 21, 22, 27, 0], [26, 25, 33, 32],
          free=[13, 14, 32, 33, 25, 26, 16, 17], inputs=[34, 35, 36, 39], adc=[32, 33, 34, 35, 36, 39],
          locked={1: "serial", 3: "serial", 2: "strap", 5: "strap", 12: "strap", 15: "strap"},
          labels={36: "VP", 39: "VN", 1: "TX", 3: "RX", 17: "TX2", 16: "RX2"}, notes={16: "psram", 17: "psram", 14: "glitch"}),
    board("esp32s3", "ESP32-S3 DevKitC-1", "bottom",
          row("3V3 3V3 RST 4 5 6 7 15 16 17 18 8 3 46 9 10 11 12 13 14 5V GND"),
          row("GND 43 44 1 2 42 41 40 39 38 37 36 35 0 45 48 47 21 20 19 GND GND"),
          [12, 11, 13, 10, 9, 8, 14, 0], [15, 16, 17, 18],
          free=[21, 47, 42, 41, 40, 39, 15, 16, 17, 18, 1, 2, 4, 5, 6, 7, 38, 48], adc=[1, 2, 4, 5, 6, 7],
          locked={3: "strap", 45: "strap", 46: "strap", 19: "usb", 20: "usb", 43: "serial", 44: "serial",
                  35: "psram", 36: "psram", 37: "psram"},
          labels={43: "TX", 44: "RX"}, notes={38: "led", 48: "led"}),
    board("esp32c6", "ESP32-C6 DevKitC-1", "bottom",
          row("3V3 RST 4 5 6 7 0 1 8 10 11 2 3 5V GND NC"), row("GND 16 17 15 23 22 21 20 19 18 9 12 13 GND NC NC"),
          [6, 7, 2, 18, 19, 20, 21, 9], [22, 23, 10, 11],
          free=[10, 11, 22, 23, 0, 1, 3, 4, 5], adc=[0, 1, 3, 4, 5],
          locked={8: "strap", 15: "strap", 12: "usb", 13: "usb", 16: "serial", 17: "serial"},
          labels={16: "TX", 17: "RX"}, notes={4: "sdio", 5: "sdio"}),
]

# Vorgaben für Texte, wenn kein Lesegerät eingebaut ist.
NO_READER = {"login_hint": ("Anmelden", "Log in"), "login_sub": ("Bitte PIN eingeben", "Please enter your PIN"),
             "locked_d": ("Bitte warte einen Moment.", "Please wait a moment.")}


def catalog():
    return {"parts": PARTS, "caps": {"in": IN, "out": OUT, "pull": PULL, "adc": ADC},
            "kinds": {k: {"id": i, "need": n} for k, (i, n) in KINDS.items()}, "builtin": BUILTIN, "i2c": I2C, "strips": STRIPS, "leds": LEDS, "boards": BOARDS}


def header():
    out = ["namespace hwdef {", f"constexpr int PARTS={PARTS}, BOARDS={len(BOARDS)};",
           f"enum : uint8_t {{ CAP_IN={IN}, CAP_OUT={OUT}, CAP_PULL={PULL}, CAP_ADC={ADC} }};",
           "enum : uint8_t { NONE=0, " + ", ".join(f"{k.upper()}={i}" for k, (i, _) in KINDS.items()) + " };",
           "inline constexpr uint8_t KIND_NEED[]={0," + ",".join(str(n) for _, n in KINDS.values()) + "};",
           f"constexpr int KINDS={len(KINDS)}, STRIPS={STRIPS}, LEDS={LEDS};",
           "inline constexpr uint8_t BUILTIN_NEED[4]={" + ",".join(map(str, BUILTIN.values())) + "};",
           "inline constexpr uint8_t BUILTIN[BOARDS][4]={" + ",".join("{" + ",".join(map(str, b["builtin"].values())) + "}" for b in BOARDS) + "};",
           "inline constexpr uint8_t CAPS[BOARDS][64]={"]
    for b in BOARDS:
        caps = dict(b["pins"])
        out.append("  {" + ",".join(str(caps.get(p, 0)) for p in range(64)) + "},")
    out.append("};")
    return out + ["}"]
