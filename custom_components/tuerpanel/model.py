"""Konfigurationsmodell, Validierung und Zugriffsregeln."""

import copy
import math
import re
from datetime import date, datetime, time

from . import protocol as P

SLOTS = P.USERS
CHANNELS = P.CHANNELS
ALARM = "alarm_control_panel"
ARM = {"away": "alarm_arm_away", "home": "alarm_arm_home", "night": "alarm_arm_night"}

# domain -> (ein, aus, zustand_ein)
TOGGLE = {
    "light": ("turn_on", "turn_off", "on"),
    "switch": ("turn_on", "turn_off", "on"),
    "input_boolean": ("turn_on", "turn_off", "on"),
    "fan": ("turn_on", "turn_off", "on"),
    "humidifier": ("turn_on", "turn_off", "on"),
    "siren": ("turn_on", "turn_off", "on"),
    "automation": ("turn_on", "turn_off", "on"),
    "media_player": ("turn_on", "turn_off", "on"),
    "cover": ("open_cover", "close_cover", "open"),
    "valve": ("open_valve", "close_valve", "open"),
    "lock": ("unlock", "lock", "unlocked"),
    ALARM: ("alarm_arm_away", "alarm_disarm", "armed_away"),
}
TRIGGER = {
    "scene": "turn_on", "script": "turn_on", "button": "press", "input_button": "press",
    "automation": "trigger", "light": "toggle", "switch": "toggle", "input_boolean": "toggle",
    "fan": "toggle", "cover": "toggle", "lock": "unlock", "media_player": "media_play_pause",
}
ACTIONS = {
    "auto": None, "on": None, "off": None, "toggle": None, "pulse": None,
}
ALARM_ACTIONS = {"disarm": "alarm_disarm", **{f"arm_{k}": v for k, v in ARM.items()}}
CONDITION_DOMAINS = ["schedule", "input_boolean", "binary_sensor", "switch", "calendar", "light", "lock", "person", ALARM]
NOTIFY_DOMAINS = ["notify"]
DEFAULT_LABELS = [f"Kanal {k}" for k in range(1, CHANNELS + 1)]
MAX_RULES = 8
# Eigenes Raster der Startseite
GRID_ENTITIES = 8  # Kacheln mit Kanal oder Sensor
SENSOR_DOMAINS = ["sensor", "binary_sensor", "input_number", "input_select", "input_text", "input_boolean", "input_datetime",
                  "counter", "person", "device_tracker", "lock", "cover", "light", "switch", "climate", "weather", "sun",
                  "media_player", "vacuum", "valve", "fan", "timer", ALARM]


class Invalid(ValueError):
    pass


def empty_rules():
    """invert: Die Bedingung muss aus sein. title: Filter für Kalendertermine. rules: weitere Bedingungen."""
    return {"invert": False, "title": "", "rules": [], "any": False, "windows": [], "since": ""}


def empty_user():
    return {
        "kind": "", "ref": "", "name": "", "greeting": "", "enabled": False,
        "rfid": True, "pin": True, "access": True, "track": -1, "twofa": False,
        "days": [0, 1, 2, 3, 4, 5, 6], "start": "", "end": "", "until": "",
        "condition": "", "channels": list(range(1, CHANNELS + 1)), "actions": [], "notify": [],
        "direct": True, "prefixes": [], **empty_rules(),
        "twofa_menu": False, "choose": False, "approve": False, "message": "", "message_once": True,
    }


# Ziel eines Zutritts: gewöhnlicher Zutritt, eine Vorwahl 0..9 oder nur die eigenen Aktionen eines Codes.
DIRECT, OWN = -1, P.PREFIXES


def empty_prefix():
    return {"on": False, "name": "", "actions": [], "track": -1, "condition": "", "enabled": True, "invert": False, "title": ""}


def empty_code():
    return {"owner": 0, "name": "", "enabled": True, "target": DIRECT, "prefixes": [], "actions": [],
            "notify": [], "start": "", "end": "", "until": "", "menu": False,
            "since": "", "uses": 0, "choose": False, "approve": False, "duress": False}


def empty_key():
    """Eigener Zugang eines Schlüssels. Ohne own gilt, was für den Benutzer eingestellt ist."""
    return {"own": False, "target": DIRECT, "prefixes": [], "actions": [], "notify": [], "choose": False}


def empty_channel(i):
    return {"target": "", "label": "", "visible": i < 3, "icon": 0, "mode": "toggle", "feedback": True, "arm": "away", "code": ""}


def tile(kind, x, y, w=1, h=1, **more):
    more.setdefault("parts", P.INFO_ALL if kind == "info" else 0)
    more.setdefault("round", False)
    more.setdefault("mini", False)
    return {"kind": kind, "x": x, "y": y, "w": w, "h": h, "accent": False, "channel": 0, "guard": False, "entity": "", "label": "", **more}


def default_grid():
    """Gleiche Aufteilung wie in der Firmware, solange keine eigenen Kacheln gespeichert sind."""
    return [tile("title", 0, 0, 2), tile("pin", 0, 1, 1, 2, accent=True), tile("menu", 1, 1, 1, 2), tile("bell", 0, 3, 2)]


def defaults():
    return {
        "schema": 4,
        "ring": 20, "dim": 30,
        "users": [empty_user() for _ in range(SLOTS)],
        "channels": [empty_channel(i) for i in range(CHANNELS)],
        "prefixes": [empty_prefix() for _ in range(P.PREFIXES)],
        "codes": [empty_code() for _ in range(P.CODES)],
        "keys": [empty_key() for _ in range(P.TAGS)],
        "settings": {}, "texts": {},
        "bell": {"notify": [], "title": "Türklingel", "message": "Es klingelt an der Tür.", "actions": [],
                 "players": [], "media": "", "replies": [{"on": False, "negative": False} for _ in range(P.REPLIES)],
                 "buttons": True, "camera": ""},
        "weather": "",
        "grid": {"rows": 4, "tiles": []},
        "sounds": {},
        "motion": {"actions": []},
        "access": {"actions": [], "denied_actions": [], "denied_notify": [], "as_user": True,
                   "check": True, "twofa_all": False, "approvers": [], "approve_s": 60},
    }


def migrate(options):
    cfg = defaults()
    if options.get("schema") in (3, 4):
        for key, value in copy.deepcopy(dict(options)).items():
            if key not in cfg or key == "schema":
                continue
            if isinstance(cfg[key], dict):
                cfg[key].update(value)
            else:
                cfg[key] = value
        cfg["users"] = [{**empty_user(), **{k: v for k, v in u.items() if k != "offline"}} for u in cfg["users"]]
        if len(cfg["users"]) == 6:  # Stand bis 0.4.2
            cfg["users"] += [empty_user() for _ in range(SLOTS - 6)]
        cfg["channels"] = [{**empty_channel(i), **c} for i, c in enumerate(cfg["channels"])]
        if len(cfg["channels"]) == 3:  # Stand bis 0.14.0
            cfg["channels"] += [empty_channel(i) for i in range(3, CHANNELS)]
            for u in cfg["users"]:
                if u["channels"] == [1, 2, 3]:
                    u["channels"] = list(range(1, CHANNELS + 1))
        for key, empty in (("prefixes", empty_prefix), ("codes", empty_code), ("keys", empty_key)):
            if isinstance(cfg[key], list):
                cfg[key] = [{**empty(), **e} for e in cfg[key]]
        cfg["settings"] = {k: v for k, v in cfg["settings"].items() if k in P.SETTINGS}
        cfg["texts"] = {k: v for k, v in cfg["texts"].items() if k in P.TEXTS}
    return cfg


def domain(entity):
    return entity.split(".", 1)[0]


def _text(v, limit=P.MAX_TEXT):
    if not isinstance(v, str):
        raise Invalid("Text erwartet.")
    return v.strip()[:limit]


def _bool(v):
    if not isinstance(v, bool):
        raise Invalid("Ja/Nein erwartet.")
    return v


def _int(v, lo, hi, label):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi:
        raise Invalid(f"{label}: Bitte gib einen Wert zwischen {lo} und {hi} ein.")
    return int(v)


def _entity(v, allowed, forbidden=()):
    if not v:
        return ""
    if not isinstance(v, str) or not re.fullmatch(r"[a-z0-9_]+\.[a-z0-9_]+", v) or domain(v) not in allowed:
        raise Invalid(f"Die Entität {v} kann hier nicht verwendet werden.")
    if v in forbidden:
        raise Invalid("Eine Entität des Türpanels selbst kann hier nicht ausgewählt werden.")
    return v


def _entities(v, allowed):
    if not isinstance(v, list):
        raise Invalid("Liste erwartet.")
    return list(dict.fromkeys(e for e in (_entity(x, allowed) for x in v[:20]) if e))


def _actions(v, forbidden):
    if not isinstance(v, list):
        raise Invalid("Liste erwartet.")
    out = []
    for a in v[:20]:
        entity = _entity(a.get("entity"), set(TOGGLE) | set(TRIGGER), forbidden)
        op = a.get("op", "auto")
        if entity and domain(entity) == ALARM:
            if op not in ALARM_ACTIONS:
                raise Invalid("Bitte wähle aus, ob die Alarmanlage scharf oder unscharf geschaltet werden soll.")
        elif op not in ACTIONS:
            raise Invalid("Unbekannte Aktion.")
        if not entity:
            continue
        action = {"entity": entity, "op": op}
        if op == "pulse":
            if domain(entity) not in TOGGLE:
                raise Invalid("Ein Impuls ist nur bei Geräten möglich, die sich ein- und ausschalten lassen.")
            action["seconds"] = _int(a.get("seconds", 3), 1, 3600, "Impulsdauer")
        if delay := _int(a.get("delay") or 0, 0, 3600, "Verzögerung"):
            action["delay"] = delay
        if domain(entity) == ALARM and (code := _text(a.get("code") or "", 32)):
            action["code"] = code
        out.append(action)
    return out


def _condition(c):
    entity = _entity(c.get("entity", c.get("condition")), CONDITION_DOMAINS)
    title = _text(c.get("title") or "", 80) if domain(entity) == "calendar" else ""
    return {"entity": entity, "invert": bool(entity) and _bool(c.get("invert", False)), "title": title}


def _window(w, label):
    start, end = _clock(w.get("start")), _clock(w.get("end"))
    if bool(start) != bool(end):
        raise Invalid(f"{label}: Bitte gib Beginn und Ende des Zeitfensters an.")
    return start, end


def _period(u, label):
    since, until = _date(u["since"]), _date(u["until"])
    if since and until and since > until:
        raise Invalid(f"{label}: Das Startdatum liegt nach dem Enddatum.")
    return since, until


def _list(v):
    if not isinstance(v, list):
        raise Invalid("Liste erwartet.")
    return v[:MAX_RULES]


def _target(c, active):
    """(Ziel, entfallen). Entfällt die Vorwahl, darf nicht ersatzweise der gewöhnliche Zutritt öffnen."""
    target = _int(c["target"], DIRECT, OWN, "Vorwahl")
    return (OWN, True) if DIRECT < target < OWN and target not in active else (target, False)


def _clock(v):
    if not v:
        return ""
    try:
        return time.fromisoformat(v).strftime("%H:%M")
    except (TypeError, ValueError):
        raise Invalid("Bitte gib eine gültige Uhrzeit ein.") from None


def _date(v):
    if not v:
        return ""
    try:
        return date.fromisoformat(v).isoformat()
    except (TypeError, ValueError):
        raise Invalid("Bitte gib ein gültiges Datum ein.") from None


def _digits(v, active):
    if not isinstance(v, list):
        raise Invalid("Liste erwartet.")
    return sorted({_int(d, 0, P.PREFIXES - 1, "Vorwahl") for d in v} & active)


def _grid(g):
    rows = _int(g.get("rows", 4), 4, 5, "Zeilen im Raster")
    tiles = g.get("tiles", [])
    if not isinstance(tiles, list):
        raise Invalid("Liste erwartet.")
    if len(tiles) > P.TILES:
        raise Invalid(f"Das Raster fasst höchstens {P.TILES} Kacheln.")
    out, taken, seen, used = [], set(), set(), 0
    for raw in tiles:
        t = {**tile("", 0, 0), **raw}
        kind = t["kind"]
        if kind not in (*P.TILE_KINDS, "channel", "sensor", "info"):
            raise Invalid("Unbekannte Art von Kachel.")
        x, y = _int(t["x"], 0, P.GRID_COLS - 1, "Spalte"), _int(t["y"], 0, rows - 1, "Zeile")
        w, h = _int(t["w"], 1, 2, "Breite"), _int(t["h"], 1, 2, "Höhe")
        mini = _bool(t.get("mini")) and kind in ("clock", "weather", "info")
        if mini:
            h = 1
        cells = {(x + i, y + j) for i in range(w) for j in range(h)}
        if x + w > P.GRID_COLS or y + h > rows:
            raise Invalid("Eine Kachel ragt über das Raster hinaus.")
        if cells & taken:
            raise Invalid("Zwei Kacheln liegen übereinander.")
        taken |= cells
        new = tile(kind, x, y, w, h, accent=_bool(t["accent"]) and kind != "title", round=_bool(t["round"]), mini=mini)
        key = kind
        if kind == "info":
            new["parts"] = _int(raw.get("parts", P.INFO_ALL), 1, P.INFO_ALL, "Inhalt der Info")
            key = None  # Mehrere Info-Kacheln dürfen nebeneinander liegen.
        elif kind == "channel":
            new.update(channel=_int(t["channel"], 1, CHANNELS, "Kanal"), guard=_bool(t["guard"]))
            key, used = new["channel"], used + 1
        elif kind == "sensor":
            new.update(entity=_entity(t["entity"], SENSOR_DOMAINS), label=_text(t["label"]))
            if not new["entity"]:
                raise Invalid("Bitte wähle für jede Wert-Kachel eine Entität aus.")
            key, used = None, used + 1
        if key is not None:
            if key in seen:
                raise Invalid("Diese Kachel gibt es im Raster schon.")
            seen.add(key)
        out.append(new)
    if used > GRID_ENTITIES:
        raise Invalid(f"Das Raster fasst höchstens {GRID_ENTITIES} Kacheln mit Geräten oder Werten.")
    return {"rows": rows, "tiles": out}


def grid_on(cfg):
    return cfg["settings"].get("layout") == P.GRID


def grid_rows(cfg, display=P.LARGE):
    return min(cfg["grid"]["rows"], P.grid_rows(display))


def grid_tiles(cfg, display=P.LARGE):
    """Kacheln, die das Gerät zeigt. Passt eine nicht mehr auf ein kleineres Display, entfällt sie."""
    if not grid_on(cfg):
        return []
    rows = grid_rows(cfg, display)
    return [t for t in cfg["grid"]["tiles"] if t["y"] + t["h"] <= rows]


def grid_sensors(cfg, display=P.LARGE):
    return [t for t in grid_tiles(cfg, display) if t["kind"] == "sensor"]


def guarded(cfg, display=P.LARGE):
    """Nummern (ab 0) der Kanäle, die nur nach einer Anmeldung bedient werden dürfen."""
    return {t["channel"] - 1 for t in grid_tiles(cfg, display) if t["kind"] == "channel" and t["guard"]}


def tile_code(t, sensor=0):
    what = P.TILE_CHAN + t["channel"] - 1 if t["kind"] == "channel" else P.TILE_SENSOR + sensor if t["kind"] == "sensor" \
        else P.INFO_WHAT[t["parts"] - 1] if t["kind"] == "info" else P.TILE_KINDS.index(t["kind"]) + 1
    return P.tile_code(what, t["x"], t["y"], t["w"], t["h"], t["accent"])


# ---- Werte für Sensor-Kacheln ----
WORDS = {
    "on": ("An", "On"), "off": ("Aus", "Off"), "home": ("Zuhause", "Home"), "not_home": ("Abwesend", "Away"),
    "open": ("Offen", "Open"), "opening": ("Öffnet", "Opening"), "closed": ("Zu", "Closed"), "closing": ("Schließt", "Closing"),
    "locked": ("Verriegelt", "Locked"), "unlocked": ("Entriegelt", "Unlocked"), "locking": ("Verriegelt …", "Locking"),
    "unlocking": ("Entriegelt …", "Unlocking"), "jammed": ("Blockiert", "Jammed"),
    "disarmed": ("Unscharf", "Disarmed"), "armed_away": ("Scharf", "Armed"), "armed_home": ("Scharf (zuhause)", "Armed home"),
    "armed_night": ("Scharf (Nacht)", "Armed night"), "armed_vacation": ("Scharf (Urlaub)", "Armed vacation"),
    "armed_custom_bypass": ("Scharf", "Armed"), "arming": ("Wird scharf", "Arming"), "pending": ("Wartet", "Pending"),
    "triggered": ("Alarm", "Alarm"), "playing": ("Spielt", "Playing"), "paused": ("Pause", "Paused"),
    "idle": ("Bereit", "Idle"), "standby": ("Standby", "Standby"), "active": ("Läuft", "Active"),
    "cleaning": ("Reinigt", "Cleaning"), "docked": ("Angedockt", "Docked"), "returning": ("Kehrt zurück", "Returning"),
    "above_horizon": ("Tag", "Day"), "below_horizon": ("Nacht", "Night"),
    "sunny": ("Sonnig", "Sunny"), "clear-night": ("Klar", "Clear"), "partlycloudy": ("Teils bewölkt", "Partly cloudy"),
    "cloudy": ("Bewölkt", "Cloudy"), "rainy": ("Regen", "Rain"), "pouring": ("Starkregen", "Pouring"),
    "snowy": ("Schnee", "Snow"), "snowy-rainy": ("Schneeregen", "Sleet"), "hail": ("Hagel", "Hail"),
    "lightning": ("Gewitter", "Thunder"), "lightning-rainy": ("Gewitter", "Thunder"), "fog": ("Nebel", "Fog"),
    "windy": ("Windig", "Windy"), "windy-variant": ("Windig", "Windy"), "exceptional": ("Unwetter", "Severe"),
}
BINARY = {
    **{k: (("Offen", "Open"), ("Zu", "Closed")) for k in ("door", "garage_door", "opening", "window")},
    "lock": (("Entriegelt", "Unlocked"), ("Verriegelt", "Locked")),
    **{k: (("Erkannt", "Detected"), ("Frei", "Clear")) for k in ("motion", "occupancy", "presence", "moving", "sound", "vibration", "gas", "smoke", "carbon_monoxide", "moisture")},
    "moisture": (("Nass", "Wet"), ("Trocken", "Dry")),
    "presence": (("Anwesend", "Home"), ("Abwesend", "Away")),
    "connectivity": (("Verbunden", "Connected"), ("Getrennt", "Disconnected")),
    "battery": (("Schwach", "Low"), ("Normal", "Normal")),
    "plug": (("Eingesteckt", "Plugged in"), ("Getrennt", "Unplugged")),
    "problem": (("Problem", "Problem"), ("OK", "OK")),
    "running": (("Läuft", "Running"), ("Steht", "Stopped")),
}
UNITS = {"m³": "m3", "m²": "m2", "µg/m³": "ug/m3", "μg/m³": "ug/m3", "m³/h": "m3/h", "℃": "°C", "℉": "°F", "W/m²": "W/m2"}


def _number(v, english):
    v = float(v)
    if abs(v) >= 100 or v == int(v):
        out = str(round(v))
    else:
        out = f"{v:.1f}".rstrip("0").rstrip(".") if abs(v) >= 1 else f"{v:.2f}".rstrip("0").rstrip(".")
    out = "0" if out == "-0" else out
    return out if english else out.replace(".", ",")


def sensor_value(entity, state, attrs, english=False, now=None, local=None):
    """Kurzer Text für das Display. Leer, wenn kein Wert vorliegt. local wandelt in Ortszeit um."""
    if state in (None, "", "unavailable", "unknown"):
        return ""
    d, lang, cls = domain(entity), int(bool(english)), attrs.get("device_class")
    if d == "binary_sensor":
        pair = BINARY.get(cls, (WORDS["on"], WORDS["off"]))
        return pair[0 if state == "on" else 1][lang]
    if d in ("climate", "weather"):
        t = attrs.get("current_temperature" if d == "climate" else "temperature")
        if isinstance(t, (int, float)) and math.isfinite(t):
            return _number(t, english) + " " + UNITS.get(attrs.get("temperature_unit"), attrs.get("temperature_unit") or "°")
    if d in ("sensor", "input_number", "counter"):
        try:
            v = float(state)
        except ValueError:
            v = None
        if v is not None and math.isfinite(v):
            unit = str(attrs.get("unit_of_measurement") or "")
            return (_number(v, english) + " " + UNITS.get(unit, unit)).strip()[:24]
        if cls == "timestamp" or (cls == "date"):
            try:
                at = datetime.fromisoformat(state)
            except ValueError:
                return state[:24]
            if cls == "date":
                return at.strftime("%b %d" if english else "%d.%m.")
            at = local(at) if local else at
            if now and at.date() == now.date():
                return at.strftime("%H:%M")
            return at.strftime("%b %d" if english else "%d.%m.")
    if d not in ("input_text", "input_select", "input_datetime", "sensor") and state in WORDS:
        return WORDS[state][lang]
    return " ".join(str(state).split())[:24]


def validate(raw, forbidden=(), wifi=False):
    if not isinstance(raw, dict):
        raise Invalid("Ungültige Konfiguration.")
    forbidden = set(forbidden)
    src = migrate({**raw, "schema": 4}) if isinstance(raw.get("users"), list) and isinstance(raw.get("channels"), list) else None
    if src is None or len(src["users"]) != SLOTS or len(src["channels"]) != CHANNELS \
            or not isinstance(src["prefixes"], list) or len(src["prefixes"]) != P.PREFIXES \
            or not isinstance(src["codes"], list) or len(src["codes"]) != P.CODES \
            or not isinstance(src["keys"], list) or len(src["keys"]) != P.TAGS:
        raise Invalid("Ungültige Konfiguration.")
    cfg = defaults()
    cfg["ring"] = _int(src["ring"], 5, 90, "Klingeldauer")
    cfg["dim"] = _int(src["dim"], 0, 300, "Abdunkelzeit")
    for d, p in enumerate(src["prefixes"]):
        if not _bool(p["on"]):
            continue
        name = _text(p["name"])
        if not name:
            raise Invalid(f"Vorwahl {d}: Bitte gib einen Namen ein.")
        c = _condition({"entity": p["condition"], "invert": p["invert"], "title": p["title"]})
        cfg["prefixes"][d] = {"on": True, "name": name, "actions": _actions(p["actions"], forbidden),
                              "track": _int(p["track"], -1, 999, "Ton"),
                              "condition": c["entity"], "enabled": _bool(p["enabled"]), "invert": c["invert"], "title": c["title"]}
    active = {d for d, p in enumerate(cfg["prefixes"]) if p["on"]}
    for i, u in enumerate(src["users"]):
        kind = u["kind"]
        if kind not in ("", "user", "person", "guest"):
            raise Invalid("Unbekannte Benutzerart.")
        if not kind:
            continue
        ref = ""
        if kind == "person":
            ref = _entity(u["ref"], {"person"})
        elif kind == "user":
            ref = _text(u["ref"], 64)
        name = _text(u["name"])
        if (kind == "guest" and not name) or (kind != "guest" and not ref):
            raise Invalid(f"Platz {i + 1}: Bitte wähle einen Benutzer aus oder gib einen Namen ein.")
        label = f"Platz {i + 1}"
        since, until = _period(u, label)
        start, end = _window(u, label)
        windows = []
        for w in _list(u["windows"]):
            a, b = _window(w, label)
            windows.append({"days": sorted({_int(d, 0, 6, "Wochentag") for d in w.get("days", [])}), "start": a, "end": b})
        c = _condition({"entity": u["condition"], "invert": u["invert"], "title": u["title"]})
        cfg["users"][i] = {
            "kind": kind, "ref": ref, "name": name, "greeting": _text(u["greeting"]),
            **{k: _bool(u[k]) for k in ("enabled", "rfid", "pin", "access", "twofa")},
            "track": _int(u["track"], -1, 999, "Ton"),
            "days": sorted({_int(d, 0, 6, "Wochentag") for d in u["days"]}),
            "start": start, "end": end, "until": until,
            "condition": c["entity"],
            "channels": sorted({_int(c, 1, CHANNELS, "Kanal") for c in u["channels"]}),
            "actions": _actions(u["actions"], forbidden),
            "notify": _entities(u["notify"], NOTIFY_DOMAINS),
            "direct": _bool(u["direct"]), "prefixes": _digits(u["prefixes"], active),
            "invert": c["invert"], "title": c["title"], "rules": [r for r in map(_condition, _list(u["rules"])) if r["entity"]],
            "any": _bool(u["any"]), "windows": windows, "since": since,
            **{k: _bool(u[k]) for k in ("twofa_menu", "choose", "approve")},
            "message": _text(u["message"]), "message_once": _bool(u["message_once"]),
        }
        if cfg["users"][i]["twofa"]:
            cfg["users"][i]["rfid"] = cfg["users"][i]["pin"] = True
        else:
            cfg["users"][i]["twofa_menu"] = False
    for k, c in enumerate(src["codes"]):
        owner = _int(c["owner"], 0, SLOTS, "Benutzer")
        if not owner or not cfg["users"][owner - 1]["kind"]:
            continue
        start, end = _window(c, f"Code {k + 1}")
        since, until = _period(c, f"Code {k + 1}")
        duress = _bool(c["duress"])
        target, gone = (DIRECT, False) if duress else _target(c, active)
        enabled = _bool(c["enabled"]) and not gone
        cfg["codes"][k] = {
            "owner": owner, "name": _text(c["name"], 40), "enabled": enabled, "target": target,
            "prefixes": _digits(c["prefixes"], active), "actions": _actions(c["actions"], forbidden),
            "notify": _entities(c["notify"], NOTIFY_DOMAINS), "start": start, "end": end,
            "until": until, "menu": _bool(c["menu"]) and not duress,
            "since": since, "uses": 0 if duress else _int(c["uses"], 0, 1000, "Anzahl der Zutritte"),
            "choose": _bool(c["choose"]) and not duress, "approve": _bool(c["approve"]) and not duress, "duress": duress,
        }
        if duress:
            cfg["codes"][k]["prefixes"] = []
    for k, key in enumerate(src["keys"]):
        if _bool(key["own"]):
            cfg["keys"][k] = {"own": True, "target": _target(key, active)[0], "prefixes": _digits(key["prefixes"], active),
                              "actions": _actions(key["actions"], forbidden), "notify": _entities(key["notify"], NOTIFY_DOMAINS),
                              "choose": _bool(key["choose"])}
    for i, c in enumerate(src["channels"]):
        mode = c["mode"]
        if mode not in ("toggle", "trigger"):
            raise Invalid("Unbekannter Modus.")
        target = _entity(c["target"], TOGGLE if mode == "toggle" else TRIGGER, forbidden)
        if target and mode == "toggle" and any(o["target"] == target for o in cfg["channels"][:i]):
            raise Invalid("Jedes Gerät kann nur einem Schaltkanal zugeordnet werden.")
        cfg["channels"][i] = {
            "target": target, "label": _text(c["label"]), "visible": _bool(c["visible"]),
            "icon": _int(c["icon"], 0, len(P.CATALOG["icons"]) - 1, "Symbol"),
            "mode": mode, "feedback": _bool(c["feedback"]), "arm": "away", "code": "",
        }
        if domain(target) == ALARM:
            if c["arm"] not in ARM:
                raise Invalid("Unbekannter Modus.")
            cfg["channels"][i].update(arm=c["arm"], code=_text(c["code"], 32))
    for key, value in src["settings"].items():
        s = P.SETTINGS.get(key)
        if not s or s["group"] == "intern":
            continue
        value = _int(int(value) if isinstance(value, bool) else value, s["min"], s["max"], s["label"])
        if value != s["default"]:
            cfg["settings"][key] = value
    for key, value in src["texts"].items():
        if key in P.TEXTS and isinstance(value, str):
            # Ein einzelnes Leerzeichen blendet den Text aus.
            value = " " if value and not value.strip() else value.strip()[:P.MAX_TEXT]
            if value and value != default_text(cfg, key, wifi):
                cfg["texts"][key] = value
    b, a = src["bell"], src["access"]
    cfg["bell"] = {"notify": _entities(b["notify"], NOTIFY_DOMAINS), "title": _text(b["title"], 80),
                   "message": _text(b["message"], 200), "actions": _actions(b["actions"], forbidden),
                   "players": _entities(b["players"], ["media_player"]), "media": _text(b["media"], 500),
                   "replies": [{"on": _bool(r.get("on", False)), "negative": _bool(r.get("negative", False))}
                               for r in (list(b["replies"]) + [{}] * P.REPLIES)[:P.REPLIES]],
                   "buttons": _bool(b["buttons"]), "camera": _entity(b["camera"], ["camera"])}
    cfg["weather"] = _entity(src["weather"], ["weather"])
    cfg["grid"] = _grid(src["grid"])
    if cfg["bell"]["media"] and not re.match(r"(https?://|media-source://|/local/)", cfg["bell"]["media"]):
        raise Invalid("Die Adresse der Audiodatei muss mit https://, http://, media-source:// oder /local/ beginnen.")
    for key, value in list(src["sounds"].items())[:200]:
        if not str(key).isdigit() or not 1 <= int(key) <= 999:
            raise Invalid("Bitte gib eine Nummer zwischen 1 und 999 ein.")
        name = _text(value, 40)
        if name and name not in (P.CATALOG["sounds"].get(str(int(key))), P.CATALOG["en"]["sounds"].get(str(int(key)))):
            cfg["sounds"][str(int(key))] = name
    cfg["access"] = {"actions": _actions(a["actions"], forbidden),
                     "denied_actions": _actions(a["denied_actions"], forbidden),
                     "denied_notify": _entities(a["denied_notify"], NOTIFY_DOMAINS),
                     "as_user": _bool(a["as_user"]), "check": _bool(a["check"]), "twofa_all": _bool(a["twofa_all"]),
                     "approvers": _entities(a["approvers"], NOTIFY_DOMAINS),
                     "approve_s": _int(a["approve_s"], 15, 120, "Wartezeit auf Freigabe")}
    cfg["motion"] = {"actions": _actions(src["motion"]["actions"], forbidden)}
    return cfg


def check_rules(user, method, purpose, now: datetime):
    """Gibt None zurück, wenn erlaubt, sonst einen Grund."""
    if not user["kind"]:
        return "unassigned"
    if not user["enabled"]:
        return "disabled"
    if method in ("rfid", "pin") and not user[method]:
        return "method"
    if purpose == "access" and not user["access"]:
        return "no_access"
    if purpose == "menu" and not user["channels"]:
        return "no_channels"
    if user["until"] and now.date() > date.fromisoformat(user["until"]):
        return "expired"
    if user.get("since") and now.date() < date.fromisoformat(user["since"]):
        return "early"
    reason = in_window(user, now)
    for w in user.get("windows", ()):
        if not reason:
            break
        other = in_window(w, now)
        # Passt der Tag in einem der Fenster, ist die Uhrzeit der treffendere Grund.
        reason = other if not other or reason == "day" else reason
    return reason


def in_window(user, now: datetime):
    day = now.weekday()
    if user["start"] and user["end"]:
        start, end, cur = time.fromisoformat(user["start"]), time.fromisoformat(user["end"]), now.time()
        if start <= end:
            if not start <= cur < end:
                return "time"
        else:
            if end <= cur < start:
                return "time"
            if cur < end:
                day = (day - 1) % 7  # Fenster über Mitternacht zählt zum Starttag
    if day not in user["days"]:
        return "day"
    return None


def _open(cfg, target):
    if DIRECT < target < OWN:
        p = cfg["prefixes"][target]
        return "unknown_prefix" if not p["on"] else None if p["enabled"] else "prefix_blocked"
    return None


def choices(cfg, user, code):
    """Ziele, die nach der Anmeldung zur Auswahl stehen. Leer, wenn keine Auswahl gewünscht ist."""
    src = code or user
    if not src["choose"]:
        return []
    first = [code["target"]] if code is not None else [DIRECT] if user["direct"] else []
    return [t for t in dict.fromkeys(first + sorted(src["prefixes"], key=lambda d: d or 10)) if not _open(cfg, t)]


def resolve(cfg, user, code, prefix, purpose, now: datetime, pick=None):
    """Prüft einen weiteren Code oder Schlüssel und die Vorwahl. Liefert (Ziel, Fehlergrund)."""
    if code is not None:
        if not code["enabled"]:
            return DIRECT, "code_blocked"
        if purpose == "menu" and not code["menu"]:
            return DIRECT, "no_channels"
        reason = check_rules({**empty_user(), "kind": "guest", "enabled": True,
                              **{k: code[k] for k in ("start", "end", "until", "since")}}, "pin", purpose, now)
        if reason:
            return DIRECT, reason
    if purpose == "menu":
        return DIRECT, None
    if pick is not None:
        return pick, None if pick in choices(cfg, user, code) else _open(cfg, pick) or "no_prefix"
    allowed = (code or user)["prefixes"]
    if prefix >= 0:
        if not cfg["prefixes"][prefix]["on"]:
            return DIRECT, "unknown_prefix"
        return prefix, _open(cfg, prefix) if prefix in allowed else "no_prefix"
    if code is not None:
        return code["target"], _open(cfg, code["target"])
    return DIRECT, None if user["direct"] else "no_prefix"


def key_code(key):
    """Stellt den eigenen Zugang eines Schlüssels wie einen weiteren Code dar."""
    return {**empty_code(), **{k: v for k, v in key.items() if k != "own"}, "menu": True} if key["own"] else None


def conditions(src):
    first = [{"entity": src["condition"], "invert": src["invert"], "title": src["title"]}] if src["condition"] else []
    return first + list(src.get("rules", []))


def title_matches(wanted, title):
    return wanted.casefold() in str(title or "").casefold()


def needs_both(cfg, user, purpose):
    return bool(user["twofa"] and (purpose == "access" or user["twofa_menu"]) or purpose == "access" and cfg["access"]["twofa_all"])


def service_for(entity, op):
    d = domain(entity)
    if d == ALARM:
        return (d, ALARM_ACTIONS[op]) if op in ALARM_ACTIONS else None
    if op == "pulse":
        op = "on"
    if op == "auto":
        if d in ("scene", "script", "button", "input_button", "automation"):
            return d, TRIGGER[d]
        op = "on"
    if op == "toggle":
        return (d, TRIGGER[d]) if d in TRIGGER else (d, TOGGLE[d][0])
    if d in TOGGLE:
        return d, TOGGLE[d][0 if op == "on" else 1]
    return (d, TRIGGER[d]) if op == "on" else None


def channel_call(ch, on):
    """(Aktion, Daten) zum Schalten eines Kanals."""
    d, data = domain(ch["target"]), {"entity_id": ch["target"]}
    if ch["mode"] == "trigger":
        return TRIGGER.get(d), data
    if d == ALARM:
        if ch["code"]:
            data["code"] = ch["code"]
        return (ARM[ch["arm"]] if on else "alarm_disarm"), data
    return (TOGGLE[d][0 if on else 1] if d in TOGGLE else None), data


def is_on(entity, state):
    d = domain(entity)
    if d == ALARM:
        return state.startswith("armed") or state in ("arming", "pending", "triggered")
    if d == "person":
        return state == "home"
    if d == "media_player":
        return state not in ("off", "standby", "unavailable", "unknown")
    if d in ("cover", "valve"):
        return state in ("open", "opening")
    return state == TOGGLE[d][2]


def default_text(cfg, key, wifi=False):
    t = P.TEXTS[key]
    t = t["en"] if cfg["settings"].get("lang") else t
    return t.get("wifi", t["default"]) if wifi else t["default"]


def text(cfg, key):
    return cfg["texts"].get(key) or default_text(cfg, key)


def device_items(cfg, names, channel_names, ext=True, blocked=(), skip=(), display=P.LARGE, sensor_names=(), info=True):
    """blocked: Nummern gesperrter Schlüssel."""
    items = P.default_items(ext, skip)

    def put(key, value):
        item = P.setting_item(P.SETTINGS[key]["id"])
        if item in items:
            items[item] = int(value)

    def mask(key, numbers):
        bits = sum(1 << (n - 1) for n in set(numbers))
        k = 0
        while f"{key}{k}" in P.SETTINGS:
            put(f"{key}{k}", bits >> (10 * k) & 1023)
            k += 1

    for key, value in cfg["texts"].items():
        if key in P.TEXTS and P.text_item(P.TEXTS[key]["id"]) in items:
            items[P.text_item(P.TEXTS[key]["id"])] = value
    for key, value in cfg["settings"].items():
        if key in P.SETTINGS:
            put(key, value)
    tiles = grid_tiles(cfg, display)
    if not info:
        tiles = [t for t in tiles if t["kind"] != "info"]  # Ältere Geräte kennen die Info-Kachel nicht.
    if grid_on(cfg) and P.GRID_SETTING not in items:
        put("layout", 0)  # Ältere Geräte kennen das Raster nicht.
    put("grid5", grid_on(cfg) and grid_rows(cfg, display) == 5)
    put("round0", sum(1 << n for n, t in enumerate(tiles) if t.get("round")) if grid_on(cfg) else 0)
    put("mini0", sum(1 << n for n, t in enumerate(tiles) if t.get("mini")) if grid_on(cfg) else 0)
    mask("guard", [i + 1 for i in guarded(cfg, display)])
    k = 0
    for n, t in enumerate(tiles):
        put(f"tile{n}", tile_code(t, k))
        if t["kind"] == "sensor":
            if P.GRID_TEXT + k in items:
                items[P.GRID_TEXT + k] = (t["label"] or (sensor_names[k] if k < len(sensor_names) else ""))[:P.MAX_TEXT]
            k += 1
    on_grid = {t["channel"] - 1 for t in tiles if t["kind"] == "channel"}
    for k, reply in enumerate(cfg["bell"]["replies"], 1):
        put(f"reply{k}_neg", reply["negative"])
    mask("twofa", [i for i, u in enumerate(cfg["users"], 1) if u["kind"] and needs_both(cfg, u, "access")])
    mask("twofa_menu", [i for i, u in enumerate(cfg["users"], 1) if u["kind"] and needs_both(cfg, u, "menu")])
    # „Alles aus“ darf keine Alarmanlage unscharf schalten.
    mask("keep", [i for i, ch in enumerate(cfg["channels"], 1) if domain(ch["target"]) == ALARM])
    mask("blocked", blocked)
    put("prefix0", sum(1 << d for d, p in enumerate(cfg["prefixes"]) if p["on"]))
    for d, p in enumerate(cfg["prefixes"]):
        item = P.text_item(P.INTERNAL[f"prefix{d}"])
        if item in items:
            items[item] = p["name"] if p["on"] else ""

    for i, user in enumerate(cfg["users"]):
        items[P.INTERNAL[f"user{i + 1}"]] = names[i][:P.MAX_TEXT]
        items[P.INTERNAL[f"greet{i + 1}"]] = user["greeting"] if user["kind"] else ""
    for i, ch in enumerate(cfg["channels"]):
        item = P.text_item(P.INTERNAL[f"chan{i + 1}"])
        if item in items and (i < 3 or ch["visible"] or i in on_grid):
            items[item] = channel_names[i][:P.MAX_TEXT]
        put(f"icon{i + 1}", ch["icon"])
        put(f"trigger{i + 1}", ch["mode"] == "trigger")
        put(f"show{i + 1}", ch["visible"])
    return items


# ---- Steuerung über Entitäten ----
COLORS = [s["key"] for s in P.CATALOG["settings"] if s["type"] == "color"]
SOUNDS = [s["key"] for s in P.CATALOG["settings"] if s["type"] == "volume"]


def _rgb565(value):
    r, g, b = (int(value[i:i + 2], 16) for i in (1, 3, 5))
    return (r >> 3) << 11 | (g >> 2) << 5 | b >> 3


def _scheme(label, colors):
    return {"label": label, "colors": [_rgb565(c) for c in colors.split()]}


SCHEMES = {
    "night": {"label": "Nacht", "colors": [P.SETTINGS[k]["default"] for k in COLORS]},
    "ocean": _scheme("Ozean", "#0b1a24 #15303f #5cc8ff #06202e #f0f8ff #a5c3d4 #7be7a8 #ff8a8a"),
    "forest": _scheme("Wald", "#111a14 #1f2e24 #a8d98a #14210f #f2f7ee #b3c4b5 #8fe3b0 #ffa07a"),
    "light": _scheme("Hell", "#f3f1ec #e2ded5 #2f6f5e #ffffff #1d2329 #5b6670 #1f8a5b #c8452d"),
    "graphite": _scheme("Graphit", "#121212 #242424 #e8e8e8 #111111 #f5f5f5 #a8a8a8 #7bd88f #ff7b72"),
}
CUSTOM = "custom"


def setting(cfg, key):
    return cfg["settings"].get(key, P.SETTINGS[key]["default"])


def put_setting(cfg, key, value):
    if value == P.SETTINGS[key]["default"]:
        cfg["settings"].pop(key, None)
    else:
        cfg["settings"][key] = value


def volume(cfg, key):
    value = setting(cfg, key)
    return setting(cfg, "volume") if value > 100 else value


def colors(cfg):
    return [setting(cfg, k) for k in COLORS]


def scheme_of(cfg):
    now = colors(cfg)
    return next((k for k, s in SCHEMES.items() if s["colors"] == now), CUSTOM)


def silence(items, keys):
    """Schaltet Funktionen nur auf dem Gerät stumm. Die eingestellte Lautstärke bleibt erhalten."""
    for key in keys:
        items[P.setting_item(P.SETTINGS[key]["id"])] = 0
    return items


_NONE = object()


def merge(base, mine, theirs):
    """Übernimmt in `theirs` nur, was in `mine` gegenüber `base` geändert wurde."""
    if mine == base:
        return copy.deepcopy(theirs)
    if isinstance(base, dict) and isinstance(mine, dict) and isinstance(theirs, dict):
        out = copy.deepcopy(theirs)
        for key in [*base, *(k for k in mine if k not in base)]:
            old, new = base.get(key, _NONE), mine.get(key, _NONE)
            if old == new:
                continue
            if new is _NONE:
                out.pop(key, None)
            elif old is _NONE or key not in theirs:
                out[key] = copy.deepcopy(new)
            else:
                out[key] = merge(old, new, theirs[key])
        return out
    if all(isinstance(x, list) for x in (base, mine, theirs)) and len(base) == len(mine) == len(theirs) \
            and all(isinstance(x, dict) for x in base):
        return [merge(*t) for t in zip(base, mine, theirs)]
    return copy.deepcopy(mine)
