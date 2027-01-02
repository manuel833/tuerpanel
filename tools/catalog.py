"""Gemeinsame Quelle für Texte und Einstellungen von Firmware und Integration.

Aufruf: python3 tools/catalog.py
Erzeugt firmware/esphome/panel_config.h und custom_components/tuerpanel/catalog.json.
Bestehende Reihenfolge beibehalten und neue Einträge nur anhängen.
"""

import json
import sys
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import catalog_en as EN  # noqa: E402
import hardware as HW  # noqa: E402
MAX_TEXT = 48
CHARSET = "".join(chr(c) for c in range(32, 127)) + "äöüÄÖÜßéèêàáçñóíúÉÈÀÇôûîâëï…€°’–"
assert len(CHARSET) == 127, len(CHARSET)

# (key, group, label, default)
TEXTS = []


def t(group, key, label, default):
    TEXTS.append((key, group, label, default))


def n(group, key, label, title, desc):
    t(group, key, f"{label} · Titel", title)
    t(group, key + "_d", f"{label} · Beschreibung", desc)


g = "Startseite"
t(g, "brand", "Titel", "Willkommen")
t(g, "brand_sub", "Untertitel", "Schön, dass du da bist")
t(g, "first_sub", "Untertitel vor der Einrichtung", "Einrichtung in Home Assistant")
t(g, "btn_pin", "Beschriftung der PIN-Taste", "PIN")
t(g, "btn_light", "Beschriftung der Licht-Taste", "Licht")
t(g, "btn_bell", "Beschriftung der Klingeltaste", "Klingeln")
t(g, "next", "Hinweis zum Schließen einer Meldung", "Weiter")

g = "Begrüßung und Zutritt"
t(g, "welcome", "Begrüßung nach erfolgreichem Zutritt", "Willkommen!")
t(g, "welcome_sub", "Untertitel der Begrüßung", "Zutritt freigegeben")
n(g, "checking", "Berechtigung wird geprüft", "Wird geprüft", "Deine Berechtigung wird geprüft.")
n(g, "denied", "Unbekannter Schlüssel", "Unbekannter Schlüssel", "Dieser Schlüssel ist nicht hinterlegt.")
n(g, "noaccess", "Zutritt verweigert", "Kein Zutritt", "Du hast derzeit keine Berechtigung.")
n(g, "noha", "Home Assistant antwortet nicht", "Keine Verbindung", "Home Assistant antwortet nicht.")
n(g, "badpin", "Falsche PIN", "Falsche PIN", "Bitte versuche es erneut.")
n(g, "locked", "PIN-Eingabe gesperrt", "PIN gesperrt", "Bitte warte kurz oder nutze deinen Schlüssel.")
n(g, "wait", "PIN wird verarbeitet", "Einen Moment", "Deine PIN wird verarbeitet.")

g = "Klingel"
n(g, "ring", "Es klingelt", "Es klingelt …", "Bitte warte auf eine Antwort.")
n(g, "coming", "Zusage", "Bin gleich da!", "Bitte warte einen Moment.")
n(g, "decline", "Absage", "Leider nein", "Bitte versuche es später noch einmal.")
n(g, "missed", "Keine Antwort", "Keine Antwort", "Bitte versuche es später noch einmal.")

g = "Steuerung"
t(g, "lights", "Titel des Steuerungsmenüs", "Licht")
t(g, "alloff", "Beschriftung der Taste „Alles aus“", "Alles aus")
t(g, "nolights", "Hinweis bei leerem Menü", "Keine Geräte verfügbar")
t(g, "triggered", "Rückmeldung nach dem Auslösen", "Ausgelöst")
t(g, "login_hint", "Titel der Anmeldung für das Menü", "PIN oder NFC")

g = "PIN und Schlüssel"
t(g, "h_enter", "Titel der PIN-Eingabe", "PIN eingeben")
t(g, "h_pinset", "Titel beim Festlegen einer PIN", "Neue PIN")
t(g, "h_pinrepeat", "Titel beim Wiederholen der PIN", "PIN wiederholen")
n(g, "mismatch", "PINs stimmen nicht überein", "PINs ungleich", "Bitte lege die PIN erneut fest.")
n(g, "pinsaved", "PIN gespeichert", "PIN gespeichert", "Du kannst dich jetzt mit dieser PIN anmelden.")
n(g, "pintaken", "PIN bereits vergeben", "PIN vergeben", "Bitte wähle eine andere PIN.")
t(g, "h_enroll", "Titel beim Anlernen eines Schlüssels", "Schlüssel")
n(g, "scan", "Schlüssel anlernen", "Schlüssel anlernen", "Halte den Schlüssel an das Lesegerät.")
n(g, "stored", "Schlüssel gespeichert", "Schlüssel {n}", "Der Schlüssel wurde gespeichert.")
n(g, "same", "Schlüssel bereits bekannt", "Bereits bekannt", "Dieser Schlüssel ist schon hinterlegt.")
n(g, "offline", "Lesegerät gestört", "Lesegerät gestört", "Bitte prüfe die Verkabelung des Lesegeräts.")
t(g, "slot", "Ersatzname für Benutzer ohne Namen", "Platz {n}")

g = "System"
n(g, "notset", "Noch nicht eingerichtet", "Nicht eingerichtet", "Bitte richte den Zugang in Home Assistant ein.")
n(g, "fault", "Schwerwiegender Fehler", "Gerätefehler", "Bitte starte das Gerät neu.")
n(g, "calibrate", "Touchscreen kalibrieren", "Touch kalibrieren", "Tippe mit dem Stift auf jeden Punkt.")
n(g, "calerror", "Kalibrierung fehlgeschlagen", "Noch einmal", "Bitte triff die Punkte möglichst genau.")
n(g, "timeout", "Zeitüberschreitung", "Zeitüberschreitung", "Das hat zu lange gedauert. Versuche es erneut.")

ICONS = ["Lampe", "Steckdose", "Tür", "Garage", "Szene", "Musik", "Ventilator", "Schloss", "Haus", "Play"]

# (key, group, label, type, default, min, max, extra)
SETTINGS = []


def b(group, key, label, default=True, hint=""):
    SETTINGS.append(dict(key=key, group=group, label=label, type="bool", default=int(default), min=0, max=1, hint=hint))


def i(group, key, label, default, lo, hi, unit="", hint=""):
    SETTINGS.append(dict(key=key, group=group, label=label, type="int", default=default, min=lo, max=hi, unit=unit, hint=hint))


def s(group, key, label, default, options):
    SETTINGS.append(dict(key=key, group=group, label=label, type="select", default=default, min=0,
                         max=len(options) - 1, options=options))


def c(group, key, label, default):
    r, g_, bl = (int(default[k:k + 2], 16) for k in (1, 3, 5))
    SETTINGS.append(dict(key=key, group=group, label=label, type="color",
                         default=((r >> 3) << 11) | ((g_ >> 2) << 5) | (bl >> 3), min=0, max=65535))


g = "Startseite"
b(g, "show_pin", "PIN-Taste anzeigen")
b(g, "show_light", "Licht-Taste anzeigen", True, "Ohne Licht-Taste nutzt die PIN-Taste die volle Breite.")
b(g, "show_bell", "Klingeltaste anzeigen")
b(g, "show_sky", "Hintergrundbild anzeigen")
b(g, "show_alloff", "Taste „Alles aus“ anzeigen")
b(g, "light_login", "Anmeldung für das Steuerungsmenü verlangen", False,
  "Das Menü öffnet sich erst nach Eingabe einer PIN oder mit einem Schlüssel.")

g = "Farben"
c(g, "col_bg", "Hintergrund", "#101928")
c(g, "col_card", "Tasten und Flächen", "#1D2D40")
c(g, "col_accent", "Akzentfarbe", "#FFCD87")
c(g, "col_on_accent", "Schrift auf der Akzentfarbe", "#17202D")
c(g, "col_text", "Schrift", "#FFF5E7")
c(g, "col_muted", "Schrift für Zusatzinformationen", "#B4C4D7")
c(g, "col_ok", "Erfolgsmeldungen", "#7BE7C4")
c(g, "col_err", "Fehlermeldungen", "#FF987E")

g = "Zeiten"
i(g, "notice_s", "Anzeigedauer von Meldungen", 3, 1, 15, "s")
i(g, "welcome_s", "Anzeigedauer der Begrüßung", 4, 2, 20, "s")
i(g, "menu_s", "Rückkehr zur Startseite nach", 20, 10, 120, "s", "Gilt für PIN-Eingabe, Steuerungsmenü und Anlernen.")
i(g, "request_s", "Maximale Wartezeit auf Home Assistant", 10, 5, 30, "s")
i(g, "pulse_s", "Dauer des Freigabesignals", 2, 1, 30, "s")
g = "Display"
s(g, "dim_level", "Stärke der Abdunkelung", 1, ["Leicht (50 % Helligkeit)", "Mittel (25 % Helligkeit)", "Stark (12 % Helligkeit)", "Display schwarz"])
b("Bewegungsmelder", "motion_wake", "Display bei Bewegung aufwecken")
g = "Animationen"
b(g, "animate", "Animationen verwenden")
s(g, "unlock_anim", "Animation beim Entsperren", 0, ["Öffnendes Schloss", "Häkchen", "Welle"])

g = "Sicherheit"
i(g, "attempts", "Fehlversuche bis zur PIN-Sperre", 3, 1, 10)
i(g, "lock_s", "Dauer der PIN-Sperre", 60, 10, 3600, "s")
b(g, "rfid_on", "Zutritt per RFID-Schlüssel erlauben")

g = "Ton"
i(g, "volume", "Allgemeine Lautstärke", 50, 0, 100, "%", "Gilt für alle Töne ohne eigene Lautstärke. Bei 0 % bleiben diese stumm.")
s(g, "eq", "Klangprofil", 0, ["Normal", "Pop", "Rock", "Jazz", "Klassik", "Bass"])
s(g, "ring_loop", "Wiedergabe", 1, ["Einmal beim Drücken", "Dauerhaft, solange es klingelt"])
for key, label, d in [("track_ring", "Klingelton", 1), ("track_ok", "Zutritt gewährt", 2),
                      ("track_err", "Zutritt verweigert", 3), ("track_coming", "Zusage nach dem Klingeln", 2),
                      ("track_decline", "Absage oder keine Antwort", 3), ("track_key", "Tastenton bei der PIN-Eingabe", 0)]:
    SETTINGS.append(dict(key=key, group=g, label=label, type="track", default=d, min=0, max=999))

for k in range(1, 4):
    s("intern", f"icon{k}", f"Symbol {k}", 0, ICONS)
    b("intern", f"trigger{k}", f"Auslöser {k}", False)
    b("intern", f"show{k}", f"Sichtbar {k}")

# Ab hier neue Einstellungen anhängen. 101 bedeutet: allgemeine Lautstärke.
for st in [st for st in SETTINGS if st["type"] == "track"]:
    SETTINGS.append(dict(key=st["key"].replace("track_", "vol_"), group="Ton", label=f"Lautstärke: {st['label']}",
                         type="volume", default=101, min=0, max=101))
g = "Bewegungsmelder"
b(g, "motion_on", "Bewegungsmelder verwenden", True, "Ausgeschaltet reagiert weder das Display noch Home Assistant auf Bewegung.")
i(g, "motion_hold", "Nachlaufzeit", 5, 1, 600, "s", "So lange gilt Bewegung nach der letzten Erkennung weiter als aktiv.")
i(g, "motion_delay", "Verzögerung", 0, 0, 5, "s", "Bewegung zählt erst, wenn der Melder so lange durchgehend auslöst. Höhere Werte verlangen anhaltende Bewegung.")
g = "Animationen"
i(g, "boot_s", "Startanimation höchstens anzeigen", 30, 0, 120, "s", "Die Animation endet, sobald die Verbindung steht. 0 schaltet sie aus. Die Ersteinrichtung wird immer angezeigt.")

BASE_SETTINGS = len(SETTINGS)  # Stand bis 0.8.2. Alles danach kennt erst die Firmware ab 0.9.0.

g = "Startseite"
s(g, "layout", "Ansicht der Startseite", 0, ["Klassisch", "Große runde Klingel", "Eigenes Raster"])
b(g, "show_clock", "Uhrzeit anzeigen", False)
g = "Sicherheit"
b(g, "scramble", "Tastenfeld mischen", False, "Die Ziffern werden bei jeder Eingabe neu angeordnet.")
b(g, "escalate", "Längere Sperre bei Wiederholung", False, "Jede weitere Sperre dauert doppelt so lange, höchstens 24 Stunden.")
s("Display", "lang", "Sprache des Geräts", 0, ["Deutsch", "English"])
for k in range(1, 4):
    b("intern", f"reply{k}_neg", f"Eigene Antwort {k} ist eine Absage", False)


def mask(key, parts):
    for k in range(parts):
        i("intern", f"{key}{k}", f"{key} {k}", 0, 0, 1023)


mask("twofa", 2)    # Benutzer, die Schlüssel und PIN brauchen
mask("blocked", 5)  # Gesperrte Schlüssel: werden ohne PIN-Abfrage abgelehnt
SETTINGS.append(dict(key="track_once", group="Ton", label="Ton beim Drücken", type="track", default=4, min=0, max=999))
# Ab 0.10.1
s("Startseite", "nfc_anim", "NFC-Pfeile", 0, ["Animiert", "Ohne Animation", "Ausgeblendet"])
# Ab 0.14.0
CODES, PREFIXES = 20, 10
mask("prefix", 1)  # Eingerichtete Vorwahlen, Bit n steht für die Ziffer n
b("Sicherheit", "prefix_hint", "Vorwahlen bei der PIN-Eingabe anzeigen", False,
  "Vor der ersten Ziffer stehen die Vorwahlen mit Namen über dem Tastenfeld. Das sieht jeder, der die PIN-Eingabe öffnet.")
# Ab 0.15.0 in einem vierten Speicherbereich.
NEW_SETTINGS, NEW_SETTING_SLOTS, NEW_TEXT_SLOTS, CHANNELS = len(SETTINGS), 32, 32, 9
b("Sicherheit", "strong_pin", "Einfache PINs ablehnen", True,
  "Neue PINs wie 1111, 1234, 1212 oder 123123 werden nicht angenommen. Bereits hinterlegte PINs bleiben gültig.")
mask("twofa_menu", 2)  # Benutzer, die auch für das Steuerungsmenü Schlüssel und PIN brauchen
mask("keep", 1)        # Kanäle, die „Alles aus“ nicht berührt, etwa eine Alarmanlage
for k in range(4, CHANNELS + 1):
    s("intern", f"icon{k}", f"Symbol {k}", 0, ICONS)
    b("intern", f"trigger{k}", f"Auslöser {k}", False)
    b("intern", f"show{k}", f"Sichtbar {k}", False)
assert len(SETTINGS) - NEW_SETTINGS <= NEW_SETTING_SLOTS
# Ab 0.16.0 in einem fünften Speicherbereich: Raster der Startseite.
GRID_SETTINGS, GRID_SETTING_SLOTS, GRID_TEXT_SLOTS = len(SETTINGS), 16, 12
TILES, SENSORS = 10, 8
mask("guard", 1)  # Kanäle, die auf der Startseite eine Anmeldung verlangen
b("intern", "grid5", "Fünf Zeilen im Raster", False)
for k in range(TILES):
    i("intern", f"tile{k}", f"Kachel {k + 1}", 0, 0, 4095)
i("intern", "round0", "Runde Kacheln", 0, 0, 1023)  # Bit n: Kachel n ist rund, ab 0.18.0
b("Display", "rotate_180", "Display um 180° drehen", False,
  "Dreht Bild und Touchscreen. Praktisch, wenn das Display andersherum eingebaut ist.")
i("intern", "mini0", "Winzige Kacheln", 0, 0, 1023)  # Bit n: Kachel n ist winzig, ab 0.19.0
assert len(SETTINGS) - GRID_SETTINGS <= GRID_SETTING_SLOTS

# Interne Texte: Namen und persönliche Begrüßungen
INTERNAL = [f"user{k}" for k in range(1, 7)] + [f"greet{k}" for k in range(1, 7)] + [f"chan{k}" for k in range(1, 4)]

# Später ergänzte Texte liegen hinter den internen, damit gespeicherte Einstellungen gültig bleiben.
LATER = []


def later(group, key, label, title, desc):
    LATER.append((key, group, f"{label} · Titel", title))
    LATER.append((key + "_d", group, f"{label} · Beschreibung", desc))


g = "Zutrittsbeschränkungen"
later(g, "outtime", "Außerhalb der Zugangszeiten", "Keine Zugangszeit", "Außerhalb der Zutrittszeit!")
later(g, "expired", "Zugang abgelaufen", "Zugang abgelaufen", "Dein Zugang ist nicht mehr gültig.")
later(g, "disabled", "Benutzer gesperrt", "Zugang gesperrt", "Dein Zugang ist derzeit gesperrt.")
later(g, "condition", "Bedingung nicht erfüllt", "Derzeit kein Zutritt", "Der Zutritt ist im Moment nicht möglich.")

# Mitgelieferte Töne für die SD-Karte (tools/sounds.py)
SOUNDS = {1: "Verspielt", 2: "Bestätigung", 3: "Ablehnung", 4: "Ding-Dong", 5: "Westminster", 6: "Marimba",
          7: "Klassische Klingel", 8: "Sanfter Gong", 9: "Retro", 10: "Weihnachtsglöckchen", 11: "Erfolg hell",
          12: "Fehler tief", 13: "Klick"}
# Aufnahmen unter CC0 ab 101 (tools/import_sounds.py). 14 bis 100 bleiben für eigene Dateien frei.
SOURCES = json.loads((ROOT / "tools/sound_sources.json").read_text(encoding="utf-8"))
assert len(EN.SOUNDS) == len(SOUNDS)
SOUNDS_EN = dict(zip(SOUNDS, EN.SOUNDS))
SOUND_GROUPS = [dict(key="base", label="Grundausstattung", en="Basics", tracks=list(SOUNDS))]
for grp in SOURCES["groups"]:
    SOUND_GROUPS.append(dict(key=grp["key"], label=grp["de"], en=grp["en"],
                             tracks=[e["track"] for e in SOURCES["sounds"] if e["group"] == grp["key"]]))
for e in SOURCES["sounds"]:
    assert e["license"] == "CC0-1.0" and 100 < e["track"] <= 999 and e["track"] not in SOUNDS, e
    assert len(e["de"]) <= 40 and len(e["en"]) <= 40, e
    SOUNDS[e["track"]], SOUNDS_EN[e["track"]] = e["de"], e["en"]
assert sum(len(grp["tracks"]) for grp in SOUND_GROUPS) == len(SOUNDS)

for key, _, _, default in TEXTS + LATER:
    assert len(default) <= MAX_TEXT, default
    assert all(ch in CHARSET for ch in default), default
USERS, TAGS = 20, 50
LATER2 = [f"user{k}" for k in range(7, USERS + 1)] + [f"greet{k}" for k in range(7, USERS + 1)]
# Neue Texte ab hier anhängen.
LATER3 = []


def later3(group, key, label, title, desc):
    LATER3.append((key, group, f"{label} · Titel", title))
    LATER3.append((key + "_d", group, f"{label} · Beschreibung", desc))


g = "PIN und Schlüssel"
later3(g, "ident", "Schlüssel identifizieren", "Schlüssel prüfen", "Halte den Schlüssel an das Lesegerät.")
later3(g, "identok", "Schlüssel identifiziert", "Schlüssel erkannt", "Dieser Schlüssel gehört zu:")
later3(g, "tagfull", "Schlüsselspeicher voll", "Speicher voll", "Bitte lösche zuerst einen anderen Schlüssel.")
LATER3.append(("login_sub", "Steuerung", "Hinweis bei der Anmeldung für das Menü", "PIN eingeben oder NFC vorhalten"))
g = "System"
later3(g, "boot", "Startanimation", "Wird gestartet", "Verbindung mit Zigbee wird aufgebaut …")
LATER3.append(("boot_ok", g, "Startanimation · Verbunden", "Verbunden"))
LATER3.append(("boot_skip", g, "Startanimation · Hinweis zum Überspringen", "Zum Überspringen tippen"))
LATER3.append(("pinshort", "PIN und Schlüssel", "Warnung bei 4-stelliger PIN", "4 Ziffern sind weniger sicher"))
for key, _, _, default in LATER3:
    assert len(default) <= MAX_TEXT and all(ch in CHARSET for ch in default), default
assert len(TEXTS) + len(INTERNAL) + len(LATER) + len(LATER2) + len(LATER3) == 128
BASE_TEXTS, EXT_TEXTS, EXT_SETTINGS = 128, 16, 32

# Texte ab 0.9.0, gespeichert in einem eigenen Bereich.
EXT = [("twofa", "PIN und Schlüssel", "Titel der PIN-Abfrage nach dem Schlüssel", "Mit PIN bestätigen"),
       ("twofa_sub", "PIN und Schlüssel", "Hinweis bei der PIN-Abfrage nach dem Schlüssel", "Schlüssel erkannt, jetzt PIN eingeben")]
for k, (title, desc) in enumerate([("Einen Moment", "Ich bin in ein paar Minuten bei dir."),
                                   ("Paket abstellen", "Bitte stell das Paket vor der Tür ab."),
                                   ("Bitte nach hinten", "Bitte komm hinten in den Garten.")], 1):
    EXT += [(f"reply{k}", "Klingel", f"Eigene Antwort {k} · Titel", title),
            (f"reply{k}_d", "Klingel", f"Eigene Antwort {k} · Beschreibung", desc)]
EXT.append(("msg", "System", "Standardtitel für Nachrichten", "Nachricht"))
EXT.append(("nfc_hint", "Startseite", "NFC-Hinweis", "Schlüssel vorhalten"))  # ab 0.10.1
# Einträge, die erst eine neuere Firmware kennt.
SINCE = {"nfc_hint": "0.10.1", "nfc_anim": "0.10.1"}
assert len(EXT) == 10 and NEW_SETTINGS - BASE_SETTINGS < EXT_SETTINGS
# Ab 0.14.0 in einem dritten Speicherbereich. Die Kennungen 14 und 15 bleiben für Nachrichten frei.
EXT3_FIRST, EXT3_SLOTS = len(EXT), 16
EXT += [("noprefix", "Zutrittsbeschränkungen", "Vorwahl nicht erlaubt · Titel", "Nicht erlaubt"),
        ("noprefix_d", "Zutrittsbeschränkungen", "Vorwahl nicht erlaubt · Beschreibung", "Diese Auswahl ist für dich nicht freigegeben.")]
EXT_INTERNAL = [f"prefix{k}" for k in range(PREFIXES)]
assert len(EXT) - EXT3_FIRST + len(EXT_INTERNAL) <= EXT3_SLOTS and len(EXT) + len(EXT_INTERNAL) + 2 <= 32
for key in ("noprefix", "noprefix_d", "prefix0", "prefix_hint"):
    SINCE[key] = "0.14.0"
assert all(st["max"] < 4096 for st in SETTINGS[BASE_SETTINGS:])
# Texte ab 0.15.0
NEW = []


def new(group, key, label, title, desc=None):
    if desc is None:
        NEW.append((key, group, label, title))
    else:
        NEW.extend([(key, group, f"{label} · Titel", title), (key + "_d", group, f"{label} · Beschreibung", desc)])


g = "Begrüßung und Zutritt"
new(g, "failed", "Aktion fehlgeschlagen", "Fehlgeschlagen", "Die Aktion konnte nicht ausgeführt werden.")
new(g, "approve", "Warten auf Freigabe", "Freigabe angefragt", "Bitte warte, bis jemand die Anfrage bestätigt.")
new(g, "refused", "Freigabe abgelehnt", "Abgelehnt", "Deine Anfrage wurde abgelehnt.")
new(g, "noanswer", "Freigabe nicht beantwortet", "Keine Antwort", "Niemand hat deine Anfrage rechtzeitig bestätigt.")
new(g, "choose", "Titel der Auswahl nach der Anmeldung", "Bitte auswählen")
new(g, "choose_main", "Gewöhnlicher Zutritt in der Auswahl", "Zutritt")
new(g, "choose_own", "Eigene Aktionen in der Auswahl", "Meine Aktionen")
new("Zutrittsbeschränkungen", "early", "Zugang gilt noch nicht", "Noch nicht gültig", "Dein Zugang gilt erst ab einem späteren Tag.")
new("PIN und Schlüssel", "weakpin", "PIN zu einfach", "PIN zu einfach", "Bitte wähle eine schwerer zu erratende PIN.")
NEW_INTERNAL = [f"chan{k}" for k in range(4, CHANNELS + 1)]
assert len(NEW) + len(NEW_INTERNAL) <= NEW_TEXT_SLOTS
for key in [x[0] for x in NEW] + [st["key"] for st in SETTINGS[NEW_SETTINGS:GRID_SETTINGS]]:
    SINCE[key] = "0.15.0"
GRID_INTERNAL = [f"sensor{k}" for k in range(1, SENSORS + 1)]
assert len(GRID_INTERNAL) <= GRID_TEXT_SLOTS
for st in SETTINGS[GRID_SETTINGS:]:
    SINCE[st["key"]] = "0.16.0"
SINCE["round0"] = "0.18.0"
SINCE["rotate_180"] = "0.19.0"
SINCE["mini0"] = "0.19.0"
for key, _, _, default in EXT + NEW:
    assert len(default) <= MAX_TEXT and all(ch in CHARSET for ch in default), default


# Abweichende Vorgabe für das WLAN-Modell.
WIFI_TEXTS = {"boot_d": ("Verbindung mit WLAN wird aufgebaut …", "Connecting to Wi-Fi …")}


def cstr(v):
    return '"' + v.replace("\\", "\\\\").replace('"', '\\"') + '"'


def main():
    texts = [dict(id=k, key=key, group=grp, label=lab, default=d) for k, (key, grp, lab, d) in enumerate(TEXTS)]
    internal = {key: len(texts) + k for k, key in enumerate(INTERNAL)}
    first_later = len(texts) + len(internal)
    texts += [dict(id=first_later + k, key=key, group=grp, label=lab, default=d) for k, (key, grp, lab, d) in enumerate(LATER)]
    first2 = first_later + len(LATER)
    internal.update({key: first2 + k for k, key in enumerate(LATER2)})
    first3 = first2 + len(LATER2)
    texts += [dict(id=first3 + k, key=key, group=grp, label=lab, default=d) for k, (key, grp, lab, d) in enumerate(LATER3)]
    texts += [dict(id=first3 + len(LATER3) + k, key=key, group=grp, label=lab, default=d) for k, (key, grp, lab, d) in enumerate(EXT)]
    internal.update({key: BASE_TEXTS + len(EXT) + k for k, key in enumerate(EXT_INTERNAL)})
    new_first = BASE_TEXTS + len(EXT) + len(EXT_INTERNAL)
    texts += [dict(id=new_first + k, key=key, group=grp, label=lab, default=d) for k, (key, grp, lab, d) in enumerate(NEW)]
    internal.update({key: new_first + len(NEW) + k for k, key in enumerate(NEW_INTERNAL)})
    grid_first = new_first + len(NEW) + len(NEW_INTERNAL)
    internal.update({key: grid_first + k for k, key in enumerate(GRID_INTERNAL)})
    total = grid_first + len(GRID_INTERNAL)
    assert total <= 200  # Ab 200 liegen die flüchtigen Nachrichten.
    for tx in texts:
        lab, d = EN.text(tx["key"])
        assert len(d) <= MAX_TEXT and all(ch in CHARSET for ch in d), d
        tx["en"] = {"label": lab, "default": d, "group": EN.GROUPS[tx["group"]]}
        if tx["key"] in HW.NO_READER:
            tx["noreader"], tx["en"]["noreader"] = HW.NO_READER[tx["key"]]
        if tx["key"] in WIFI_TEXTS:
            tx["wifi"], tx["en"]["wifi"] = WIFI_TEXTS[tx["key"]]
    settings = [dict(id=k, **st, en={**EN.setting(st), "group": EN.GROUPS[st["group"]]}) for k, st in enumerate(SETTINGS)]
    for e in texts + settings:
        if e["key"] in SINCE:
            e["since"] = SINCE[e["key"]]
    (ROOT / "custom_components/tuerpanel/catalog.json").write_text(json.dumps(
        dict(users=USERS, tags=TAGS, codes=CODES, prefixes=PREFIXES, internal_since={**{key: "0.14.0" for key in EXT_INTERNAL}, **{key: "0.15.0" for key in NEW_INTERNAL}, **{key: "0.16.0" for key in GRID_INTERNAL}},
             grid_first=grid_first, grid_settings=GRID_SETTINGS, tiles=TILES, sensors=SENSORS,
             new_first=new_first, new_settings=NEW_SETTINGS, channels=CHANNELS, charset=CHARSET, max_text=MAX_TEXT, text_slots=128, setting_slots=64, icons=ICONS, sounds=SOUNDS, sound_groups=SOUND_GROUPS,
             base_texts=BASE_TEXTS, base_settings=BASE_SETTINGS,
             en={"icons": EN.ICONS, "sounds": SOUNDS_EN},
             texts=texts, internal=internal, settings=settings, hardware=HW.catalog()), ensure_ascii=False, indent=1) + "\n")
    major, minor, patch = map(int, re.search(r'version: "([\d.]+)"', (ROOT / "firmware/esphome/tuerpanel.yaml").read_text())[1].split("."))
    assert minor < 100 and patch < 100 and major < 200
    out = ["// Erzeugt von tools/catalog.py", "#pragma once", "#include <stdint.h>", "namespace panel {",
           f"constexpr int MAX_TEXT={MAX_TEXT}, TEXT_SLOTS=128, SETTING_SLOTS=64, USERS={USERS}, TAGS={TAGS};",
           f"constexpr int BASE_TEXTS={BASE_TEXTS}, BASE_SETTINGS={BASE_SETTINGS}, EXT_TEXTS={EXT_TEXTS}, EXT_SETTINGS={EXT_SETTINGS};",
           f"constexpr int CODES={CODES}, PREFIXES={PREFIXES}, PIN_SLOTS={USERS + CODES}, EXT3_FIRST={EXT3_FIRST}, EXT3_SLOTS={EXT3_SLOTS};",
           f"constexpr int NEW_FIRST={new_first}, NEW_SETTINGS={NEW_SETTINGS}, NEW_TEXT_SLOTS={NEW_TEXT_SLOTS}, NEW_SETTING_SLOTS={NEW_SETTING_SLOTS}, CHANNELS={CHANNELS};",
           f"constexpr int GRID_FIRST={grid_first}, GRID_SETTINGS={GRID_SETTINGS}, GRID_TEXT_SLOTS={GRID_TEXT_SLOTS}, GRID_SETTING_SLOTS={GRID_SETTING_SLOTS}, TILES={TILES}, SENSORS={SENSORS};",
           f"constexpr int FW_VERSION={major * 10000 + minor * 100 + patch};",
           "enum TextId : uint8_t {"]
    out += [f"  T_{key.upper()}={k}," for k, (key, *_) in enumerate(TEXTS)]
    out += [f"  T_{key.upper()}={v}," for key, v in internal.items()]
    out += [f"  T_{key.upper()}={first_later + k}," for k, (key, *_) in enumerate(LATER)]
    out += [f"  T_{key.upper()}={first3 + k}," for k, (key, *_) in enumerate(LATER3)]
    out += [f"  T_{key.upper()}={BASE_TEXTS + k}," for k, (key, *_) in enumerate(EXT)]
    out += [f"  T_{key.upper()}={new_first + k}," for k, (key, *_) in enumerate(NEW)]
    out += ["};", "enum SettingId : uint8_t {"]
    out += [f"  S_{st['key'].upper()}={k}," for k, st in enumerate(SETTINGS)]
    out += ["};", f"constexpr int TEXT_COUNT={total}, SETTING_COUNT={len(SETTINGS)};",
            "inline constexpr const char *TEXT_DEFAULTS[TEXT_COUNT]={"]
    out += [f"  {cstr(d)}," for *_, d in TEXTS] + ['  "",'] * len(INTERNAL) + [f"  {cstr(d)}," for *_, d in LATER] + ['  "",'] * len(LATER2) + [f"  {cstr(d)}," for *_, d in LATER3 + EXT] + ['  "",'] * len(EXT_INTERNAL) + [f"  {cstr(d)}," for *_, d in NEW] + ['  "",'] * len(NEW_INTERNAL + GRID_INTERNAL)
    out += ["};", "inline constexpr const char *TEXT_DEFAULTS_EN[TEXT_COUNT]={"]
    english = {tx["id"]: tx["en"]["default"] for tx in texts}
    out += [f"  {cstr(english.get(k, ''))}," for k in range(total)] + ["};"]
    out += ["inline constexpr const char *WIFI_BOOT[2]={" + ",".join(map(cstr, WIFI_TEXTS["boot_d"])) + "};"]
    for name in ("user", "greet"):
        out += [f"inline constexpr uint8_t {name.upper()}_TEXT[USERS]={{" + ",".join(str(internal[f"{name}{k}"]) for k in range(1, USERS + 1)) + "};"]
    out += ["inline constexpr uint8_t CHAN_TEXT[CHANNELS]={" + ",".join(str(internal[f"chan{k}"]) for k in range(1, CHANNELS + 1)) + "};"]
    ids = {st["key"]: k for k, st in enumerate(SETTINGS)}
    # Symbol, Auslöser und Sichtbarkeit liegen je Kanal hintereinander.
    out += ["inline constexpr uint8_t CHAN_SET[CHANNELS]={" + ",".join(str(ids[f"icon{k}"]) for k in range(1, CHANNELS + 1)) + "};"]
    out += ["struct SettingDef { uint16_t def, lo, hi; };",
            "inline constexpr SettingDef SETTING_DEFS[SETTING_COUNT]={"]
    out += [f"  {{{st['default']},{st['min']},{st['max']}}}," for st in SETTINGS]
    out += ["};", *HW.header(), f"constexpr int NOREADER_COUNT={len(HW.NO_READER)};",
            "struct AltText { int id; const char *text[2]; };", "inline constexpr AltText NOREADER_TEXTS[NOREADER_COUNT]={"]
    out += [f"  {{T_{k.upper()},{{{cstr(de)},{cstr(en)}}}}}," for k, (de, en) in HW.NO_READER.items()]
    out += ["};", "// Unicode-Codepunkte der Zeichen 96..127", "inline constexpr uint16_t EXTRA_CHARS[32]={"]
    out += ["  " + ",".join(str(ord(ch)) for ch in CHARSET[95:]), "};", "}", ""]
    (ROOT / "firmware/esphome/panel_config.h").write_text("\n".join(out))
    print(total, "Texte,", len(SETTINGS), "Einstellungen")


if __name__ == "__main__":
    main()
