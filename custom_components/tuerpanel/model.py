"""Konfigurationsmodell, Validierung und Zugriffsregeln."""

import copy
import re
from datetime import date, datetime, time

from . import protocol as P

SLOTS = P.USERS
CHANNELS = 3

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
}
TRIGGER = {
    "scene": "turn_on", "script": "turn_on", "button": "press", "input_button": "press",
    "automation": "trigger", "light": "toggle", "switch": "toggle", "input_boolean": "toggle",
    "fan": "toggle", "cover": "toggle", "lock": "unlock", "media_player": "media_play_pause",
}
ACTIONS = {
    "auto": None, "on": None, "off": None, "toggle": None,
}
CONDITION_DOMAINS = ["schedule", "input_boolean", "binary_sensor", "switch", "calendar"]
NOTIFY_DOMAINS = ["notify"]
DEFAULT_LABELS = ["Kanal 1", "Kanal 2", "Kanal 3"]


class Invalid(ValueError):
    pass


def empty_user():
    return {
        "kind": "", "ref": "", "name": "", "greeting": "", "enabled": False,
        "rfid": True, "pin": True, "access": True, "track": -1, "twofa": False,
        "days": [0, 1, 2, 3, 4, 5, 6], "start": "", "end": "", "until": "",
        "condition": "", "channels": [1, 2, 3], "actions": [], "notify": [],
    }


def empty_channel(i):
    return {"target": "", "label": "", "visible": True, "icon": 0, "mode": "toggle", "feedback": True}


def defaults():
    return {
        "schema": 4,
        "ring": 20, "dim": 30,
        "users": [empty_user() for _ in range(SLOTS)],
        "channels": [empty_channel(i) for i in range(CHANNELS)],
        "settings": {}, "texts": {},
        "bell": {"notify": [], "title": "Türklingel", "message": "Es klingelt an der Tür.", "actions": [],
                 "players": [], "media": "", "replies": [{"on": False, "negative": False} for _ in range(P.REPLIES)]},
        "weather": "",
        "sounds": {},
        "motion": {"actions": []},
        "access": {"actions": [], "denied_actions": [], "denied_notify": [], "as_user": True},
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
        if op not in ACTIONS:
            raise Invalid("Unbekannte Aktion.")
        if entity:
            out.append({"entity": entity, "op": op})
    return out


def _clock(v):
    if not v:
        return ""
    try:
        return time.fromisoformat(v).strftime("%H:%M")
    except (TypeError, ValueError):
        raise Invalid("Bitte gib eine gültige Uhrzeit ein.") from None


def validate(raw, forbidden=(), wifi=False):
    if not isinstance(raw, dict):
        raise Invalid("Ungültige Konfiguration.")
    forbidden = set(forbidden)
    src = migrate({**raw, "schema": 4}) if isinstance(raw.get("users"), list) and isinstance(raw.get("channels"), list) else None
    if src is None or len(src["users"]) != SLOTS or len(src["channels"]) != CHANNELS:
        raise Invalid("Ungültige Konfiguration.")
    cfg = defaults()
    cfg["ring"] = _int(src["ring"], 5, 90, "Klingeldauer")
    cfg["dim"] = _int(src["dim"], 0, 300, "Abdunkelzeit")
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
        until = u["until"] or ""
        if until:
            try:
                until = date.fromisoformat(until).isoformat()
            except (TypeError, ValueError):
                raise Invalid("Bitte gib ein gültiges Datum ein.") from None
        start, end = _clock(u["start"]), _clock(u["end"])
        if bool(start) != bool(end):
            raise Invalid(f"Platz {i + 1}: Bitte gib Beginn und Ende des Zeitfensters an.")
        cfg["users"][i] = {
            "kind": kind, "ref": ref, "name": name, "greeting": _text(u["greeting"]),
            **{k: _bool(u[k]) for k in ("enabled", "rfid", "pin", "access", "twofa")},
            "track": _int(u["track"], -1, 999, "Ton"),
            "days": sorted({_int(d, 0, 6, "Wochentag") for d in u["days"]}),
            "start": start, "end": end, "until": until,
            "condition": _entity(u["condition"], CONDITION_DOMAINS),
            "channels": sorted({_int(c, 1, CHANNELS, "Kanal") for c in u["channels"]}),
            "actions": _actions(u["actions"], forbidden),
            "notify": _entities(u["notify"], NOTIFY_DOMAINS),
        }
        if cfg["users"][i]["twofa"]:
            cfg["users"][i]["rfid"] = cfg["users"][i]["pin"] = True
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
            "mode": mode, "feedback": _bool(c["feedback"]),
        }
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
                               for r in (list(b["replies"]) + [{}] * P.REPLIES)[:P.REPLIES]]}
    cfg["weather"] = _entity(src["weather"], ["weather"])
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
                     "as_user": _bool(a["as_user"])}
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


def service_for(entity, op):
    d = domain(entity)
    if op == "auto":
        if d in ("scene", "script", "button", "input_button", "automation"):
            return d, TRIGGER[d]
        op = "on"
    if op == "toggle":
        return (d, TRIGGER[d]) if d in TRIGGER else (d, TOGGLE[d][0])
    if d in TOGGLE:
        return d, TOGGLE[d][0 if op == "on" else 1]
    return (d, TRIGGER[d]) if op == "on" else None


def is_on(entity, state):
    d = domain(entity)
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


def device_items(cfg, names, channel_names, ext=True, blocked=(), skip=()):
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
    for k, reply in enumerate(cfg["bell"]["replies"], 1):
        put(f"reply{k}_neg", reply["negative"])
    mask("twofa", [i for i, u in enumerate(cfg["users"], 1) if u["kind"] and u["twofa"]])
    mask("blocked", blocked)

    for i, user in enumerate(cfg["users"]):
        items[P.INTERNAL[f"user{i + 1}"]] = names[i][:P.MAX_TEXT]
        items[P.INTERNAL[f"greet{i + 1}"]] = user["greeting"] if user["kind"] else ""
    for i, ch in enumerate(cfg["channels"]):
        items[P.INTERNAL[f"chan{i + 1}"]] = channel_names[i][:P.MAX_TEXT]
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
