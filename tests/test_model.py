"""Prüft Übernahme, Validierung und Zugriffsregeln: python3 tests/test_model.py"""

import importlib
import sys
import types
from datetime import datetime
from pathlib import Path

pkg = types.ModuleType("tp")
pkg.__path__ = [str(Path(__file__).resolve().parent.parent / "custom_components/tuerpanel")]
sys.modules["tp"] = pkg
M = importlib.import_module("tp.model")

cfg = M.migrate({"schema": 3, "managed": True, "ring": 45, "settings": {"ringtone": 2, "lock_s": 90},
                 "users": [{"kind": "person", "ref": "person.mia", "enabled": True}] + [{}] * 5,
                 "channels": [{"target": "light.hof"}, {}, {"visible": False}]})
assert cfg["users"][1]["kind"] == "" and cfg["users"][0]["enabled"] and cfg["ring"] == 45
assert cfg["settings"] == {"lock_s": 90} and "managed" not in cfg
assert cfg["channels"][0]["target"] == "light.hof" and not cfg["channels"][2]["visible"]
assert len(cfg["users"]) == M.SLOTS
assert M.validate(cfg) == cfg
cfg["sounds"] = {"20": "Eigener Ton"}
cfg["users"][0]["track"] = 20
cfg["bell"].update(players=["media_player.flur"], media="/local/klingel.mp3")
assert M.validate(cfg) == cfg
items = M.device_items(cfg, ["Mia"] + [""] * (M.SLOTS - 1), ["Hof", "", ""])
assert items[128 + M.P.SETTINGS["show3"]["id"]] == 0

u = {**M.empty_user(), "kind": "guest", "name": "A", "enabled": True, "days": [0], "start": "22:00", "end": "02:00"}
mon, tue = datetime(2026, 12, 28, 23), datetime(2026, 12, 29, 1)
assert M.check_rules(u, "rfid", "access", mon) is None
assert M.check_rules(u, "rfid", "access", tue) is None
assert M.check_rules(u, "rfid", "access", datetime(2026, 12, 29, 23)) == "day"
assert M.check_rules(u, "rfid", "access", datetime(2026, 12, 28, 12)) == "time"
assert M.check_rules({**u, "pin": False}, "pin", "access", mon) == "method"
assert M.check_rules({**u, "until": "2026-01-01"}, "pin", "access", mon) == "expired"
assert M.service_for("script.x", "auto") == ("script", "turn_on")
assert M.service_for("cover.x", "off") == ("cover", "close_cover")
try:
    M.validate(cfg, ["light.hof"])
    raise AssertionError
except M.Invalid:
    pass
cfg["settings"]["vol_ring"] = 90
cfg["motion"]["actions"] = [{"entity": "light.flur", "op": "on"}]
assert M.validate(cfg) == cfg
assert M.P.parse_version("0.10.0") > M.P.parse_version("0.9.1") and M.P.parse_version("x") is None
assert M.scheme_of(cfg) == "night"
for k, s in M.SCHEMES.items():
    for c, v in zip(M.COLORS, s["colors"]):
        M.put_setting(cfg, c, v)
    assert M.scheme_of(cfg) == k and M.validate(cfg) == cfg
assert M.volume(cfg, "vol_ring") == 90 and M.volume(cfg, "vol_ok") == 50
assert M.silence(dict(items), ["vol_ring"])[128 + M.P.SETTINGS["vol_ring"]["id"]] == 0
base = M.defaults()
mine, theirs = M.copy.deepcopy(base), M.copy.deepcopy(base)
mine["users"][0]["name"] = "A"; mine["settings"]["lock_s"] = 90
theirs["users"][0]["enabled"] = True; theirs["settings"]["volume"] = 20
out = M.merge(base, mine, theirs)
assert out["users"][0]["name"] == "A" and out["users"][0]["enabled"] and out["settings"] == {"lock_s": 90, "volume": 20}
P = M.P
cfg["settings"].update(layout=1, lang=1)
cfg["texts"]["reply1"] = "Hallo"
cfg["texts"]["brand"] = "Welcome"
cfg["weather"] = "weather.home"
cfg["bell"]["replies"][1] = {"on": True, "negative": True}
cfg["users"][0].update(twofa=True, pin=False)
cfg = M.validate(cfg)
assert cfg["users"][0]["pin"] and "brand" not in cfg["texts"] and M.text(cfg, "brand") == "Welcome"
names = ["A"] + [""] * (M.SLOTS - 1)
items = M.device_items(cfg, names, ["Hof", "", ""], blocked=[50])
val = lambda k: items[P.setting_item(P.SETTINGS[k]["id"])]
assert (val("layout"), val("reply2_neg"), val("twofa0"), val("blocked4")) == (1, 1, 1, 512)
assert items[P.text_item(P.TEXTS["reply1"]["id"])] == "Hallo" and set(items) == set(P.default_items())
assert set(M.device_items(cfg, names, ["Hof", "", ""], ext=False)) == set(P.default_items(False))
grid = P.missing("0.15.0")
plus = [i for i in P.missing("0.14.0") if i not in grid]
new = [i for i in P.missing("0.13.0") if i not in plus + grid]
old = [i for i in P.missing("0.10.0") if i not in new + plus + grid]
assert len(plus) == 43 and len(new) == 14 and len(old) == 2 and not P.missing("1.0.0") and len(P.missing_keys("0.9.1")) == 6 + len(P.missing_keys("0.14.0")) == 43 + len(P.missing_keys("0.15.0"))
assert all(P.NEW_TEXT <= i < P.NEW_TEXT + 64 for i in plus) and P.item_name(P.text_item(P.INTERNAL["chan9"])) == "Name von Kanal 9"
assert P.CHOOSE >= P.XREPLY + (P.XGRANT + P.PREFIXES + 1) * P.XTOKEN and P.choose(15, range(-1, 11)) < 1000000
assert P.PICK > P.PREVIEW_BASE + 100999 and P.PICK + P.CHOOSE_BITS * P.PICK_TOKEN <= P.XREQ and P.NEW_UP + (65 << 12) <= P.ALIVE
assert not {P.MSG_TITLE, P.MSG_BODY} & set(P.default_items()) and P.item_name(P.text_item(P.INTERNAL["prefix9"])) == "Name von Vorwahl 9"
assert P.XREQ + P.XSPAN <= P.XBOTH and P.XBOTH + P.XBOTH_SPAN <= P.XREPLY and P.XREPLY + (P.XGRANT + P.PREFIXES + 1) * P.XTOKEN <= 1000000
assert P.CODEINFO + P.CODES * 8192 <= P.ACK and P.pin_frames(P.PIN_SLOTS, "999999")[1] < P.FRAME
assert P.stock({}, 1, {}) == P.stock({}, 1) != P.stock({}, 1, {1: (2, 3)})
cfg2 = M.validate({**cfg, "texts": {"nfc_hint": "Karte"}, "settings": {"nfc_anim": 1}})
assert not set(old) & set(M.device_items(cfg2, names, ["Hof", "", ""], skip=old))
assert [M.device_items(cfg2, names, ["Hof", "", ""])[i] for i in old] == ["Karte", 1]
assert P.has_ext("0.9.1") and not P.has_ext("0.8.2") and not P.has_ext("")
# Die Bereiche der Befehle dürfen sich nicht überschneiden.
assert P.EXT >= P.MENU_GRANT + 8 * 400000 and P.EXT + (1 << 21) <= 16000000
assert P.TWOFA >= 1000000 + P.SPAN and P.TWOFA + P.SPAN <= P.COLOR_BASE
assert P.EXT_UP >= P.ACK + (256 << 12) and P.EXT_UP + 800000 <= P.HASH
I = importlib.import_module("tp.i18n")
assert I.translate("Es klingelt gerade niemand.", "en") == "Nobody is ringing right now."
assert I.translate("Ton: Bitte gib einen Wert zwischen 1 und 5 ein.", "en") == "Sound: Please enter a value between 1 and 5."
assert I.translate("Platz 3", "de") == "Platz 3" and I.translate("Platz 3", "en-GB") == "Slot 3"
img = b"\xe9" + bytes(2000) + b"TUERPANEL-FW:esp32s3:0.11.0;" + bytes(100)
assert P.firmware_info(img) == ("esp32s3", "0.11.0")
assert P.firmware_info(img.replace(b"esp32s3:", b"esp32s3d28:")) == ("esp32s3d28", "0.11.0")
assert P.parse_uplink(P.DISPLAY + 28) == ("display", 28) and P.parse_uplink(P.DISPLAY + 1) is None
assert P.display_of("0.9.1") == 28 and P.display_of("0.12.0", 28) == 40 and P.display_of("0.13.0", 28) == 28
assert P.display_of("") == 40 and P.display_of("0.13.0", 0, "esp32d28") == 28 and P.display_of("0.13.0", 0, "esp32") == 40
assert P.has_state("0.14.1") and not P.has_state("0.13.0") and not P.has_state("")
assert P.parse_uplink(P.STATE) == ("state", "ready") and P.parse_uplink(P.REFUSED + 1) == ("refused", "learn")
assert P.parse_uplink(P.TAKEN + 2) == ("taken", "pinset") and P.parse_uplink(P.STATE + len(P.STATES)) is None
assert P.firmware_info(b"\xff" + img[1:]) is None and P.firmware_info(b"\xe9" + bytes(3000)) is None
assert P.newer("0.10.0", "0.9.1") and not P.newer("0.10.0", "0.10.0") and not P.newer("0.10.0", "")
cfg = M.defaults()
assert "WLAN" in M.default_text(cfg, "boot_d", True) and "Zigbee" in M.default_text(cfg, "boot_d")
cfg["texts"]["boot_d"] = M.default_text(cfg, "boot_d", True)
assert "boot_d" not in M.validate(cfg, (), True)["texts"] and "boot_d" in M.validate(cfg)["texts"]
# Jeder mitgelieferte Ton liegt auf der SD-Karte und in der Vorschau, jede Aufnahme steht unter CC0.
import json
root = Path(__file__).resolve().parent.parent
want = {f"{int(n):04d}.mp3" for n in P.CATALOG["sounds"]}
assert set(P.CATALOG["sounds"]) == set(P.CATALOG["en"]["sounds"])
assert sorted(str(n) for g in P.CATALOG["sound_groups"] for n in g["tracks"]) == sorted(P.CATALOG["sounds"])
for folder in ("firmware/sd-karte/mp3", "custom_components/tuerpanel/frontend/sounds"):
    assert {f.name for f in (root / folder).glob("[0-9]*.mp3")} == want, folder
sources = json.loads((root / "tools/sound_sources.json").read_text(encoding="utf-8"))["sounds"]
assert all(e["license"] == "CC0-1.0" and e["url"].startswith("https://") for e in sources)
assert {str(e["track"]) for e in sources} == {n for n in P.CATALOG["sounds"] if int(n) > 100}
# Vorwahlen und weitere Codes
cfg = M.defaults()
cfg["users"][0].update(kind="guest", name="A", enabled=True, prefixes=[1, 5])
cfg["prefixes"][1].update(on=True, name="Tor", actions=[{"entity": "cover.tor", "op": "on"}])
cfg["codes"][0].update(owner=1, name="Garten", target=1, prefixes=[1], start="08:00", end="12:00")
cfg["codes"][1].update(owner=1, target=5)
cfg["codes"][2].update(owner=2)
cfg = M.validate(cfg)
assert M.validate(cfg) == cfg and cfg["users"][0]["prefixes"] == [1]
assert not cfg["codes"][1]["enabled"] and cfg["codes"][1]["target"] == M.OWN and cfg["codes"][2] == M.empty_code()
items = M.device_items(cfg, names, ["Hof", "", ""])
assert val("prefix0") == 2 and items[P.text_item(P.INTERNAL["prefix1"])] == "Tor"
u, c, at = cfg["users"][0], cfg["codes"][0], datetime(2026, 12, 28, 9)
assert M.resolve(cfg, u, None, -1, "access", at) == (M.DIRECT, None)
assert M.resolve(cfg, u, None, 1, "access", at) == (1, None)
assert M.resolve(cfg, {**u, "prefixes": []}, None, 1, "access", at)[1] == "no_prefix"
assert M.resolve(cfg, u, None, 4, "access", at)[1] == "unknown_prefix"
assert M.resolve(cfg, {**u, "direct": False}, None, -1, "access", at)[1] == "no_prefix"
assert M.resolve(cfg, u, c, -1, "access", at) == (1, None)
assert M.resolve(cfg, u, c, -1, "access", mon)[1] == "time"
assert M.resolve(cfg, u, c, -1, "menu", at)[1] == "no_channels"
assert M.resolve(cfg, u, {**c, "enabled": False}, -1, "access", at)[1] == "code_blocked"
# Erweiterungen ab 0.15.0
assert M.check_rules({**u, "since": "2026-12-29"}, "pin", "access", at) == "early"
w = {**u, "days": [0], "start": "08:00", "end": "10:00", "windows": [{"days": [0], "start": "14:00", "end": "16:00"}, {"days": [5], "start": "", "end": ""}]}
assert M.check_rules(w, "pin", "access", datetime(2026, 12, 28, 15)) is None
assert M.check_rules(w, "pin", "access", datetime(2026, 12, 28, 12)) == "time"
assert M.check_rules(w, "pin", "access", datetime(2027, 1, 2, 3)) is None
assert M.check_rules(w, "pin", "access", datetime(2026, 12, 29, 9)) == "time"
cfg["users"][0].update(choose=True, condition="calendar.a", title="Gast", rules=[{"entity": "lock.a", "invert": True, "title": "x"}, {"entity": ""}],
                       actions=[{"entity": "switch.a", "op": "pulse", "seconds": 5, "delay": 2}, {"entity": "alarm_control_panel.a", "op": "disarm", "code": "4711"}])
cfg["codes"][3].update(owner=1, duress=True, target=1, uses=3, approve=True)
cfg["keys"][0].update(own=True, target=1)
cfg["channels"][8].update(target="alarm_control_panel.a", visible=True, arm="night", code="4711")
cfg = M.validate(cfg)
assert M.validate(cfg) == cfg
u = cfg["users"][0]
assert u["rules"] == [{"entity": "lock.a", "invert": True, "title": ""}] and len(M.conditions(u)) == 2
assert cfg["codes"][3]["target"] == M.DIRECT and not cfg["codes"][3]["uses"] and not cfg["codes"][3]["approve"]
assert M.choices(cfg, u, None) == [M.DIRECT, 1] and M.resolve(cfg, u, None, -1, "access", at, 1) == (1, None)
assert M.resolve(cfg, u, None, -1, "access", at, M.OWN)[1] == "no_prefix"
k = M.key_code(cfg["keys"][0])
assert M.resolve(cfg, u, k, -1, "access", at) == (1, None) and M.resolve(cfg, u, k, -1, "menu", at) == (M.DIRECT, None)
cfg["prefixes"][1]["enabled"] = False
assert M.resolve(cfg, u, k, -1, "access", at)[1] == "prefix_blocked" and M.choices(cfg, u, None) == [M.DIRECT]
assert M.service_for("switch.a", "pulse") == ("switch", "turn_on") and M.service_for("alarm_control_panel.a", "disarm")[1] == "alarm_disarm"
assert M.channel_call(cfg["channels"][8], True) == ("alarm_arm_night", {"entity_id": "alarm_control_panel.a", "code": "4711"})
assert M.is_on("alarm_control_panel.a", "armed_home") and not M.is_on("alarm_control_panel.a", "disarmed")
cfg["access"]["twofa_all"] = True
items = M.device_items(cfg, names, ["Hof"] * 9)
assert val("keep0") == 256 and val("twofa0") == 1 and val("show9") == 1 and items[P.text_item(P.INTERNAL["chan9"])] == "Hof"
assert set(M.device_items(cfg, names, ["Hof"] * 9, skip=plus + grid)) == set(P.default_items(True, plus + grid))
# Eigenes Raster ab 0.16.0
assert P.GRID_DOWN >= P.EXT + (1 << 21) and P.GRID_DOWN + (48 << 12) <= 16000000
assert P.GRID_UP >= P.NEW_UP + (65 << 12) and P.GRID_UP + (48 << 12) + 48 <= P.ALIVE
assert P.TILE_ASK > P.TAKEN + len(P.STATES) and P.TILE_ASK + P.CHANNELS * P.ASK_TOKEN <= P.TILE_ACT < P.CODEINFO
assert P.NEW_SETTING + P.GRID_SETTINGS - P.NEW_SETTINGS <= P.GRID_TEXT and P.GRID_END >= 128 + P.GRID_FIRST - P.NEW_FIRST
assert P.GRID_SETTING + len(P.CATALOG["settings"]) - P.GRID_SETTINGS <= P.GRID_VALUE and P.GRID_VALUE + P.SENSORS <= P.GRID_TEXT + 48
assert P.has_grid("0.16.0") and not P.has_grid("0.15.0") and not P.has_grid("")
assert P.parse_uplink(P.TILE_ASK + 2 * 64 + 9) == ("tile_ask", (2, 9)) and P.parse_uplink(P.TILE_ACT + 17) == ("tile", (8, True))
assert P.is_setting(P.GRID_SETTING) and not P.is_setting(P.GRID_TEXT) and not P.is_setting(P.GRID_VALUE) and P.volatile(P.GRID_VALUE)
assert P.item_name(P.GRID_TEXT) == "Name von Sensor 1" and P.item_name(P.GRID_SETTING + 2) == "Kachel 1"
cfg = M.defaults()
cfg["channels"][5].update(target="lock.tuer")
cfg["grid"] = {"rows": 5, "tiles": [M.tile("title", 0, 0, 2), M.tile("channel", 0, 1, channel=6, guard=True),
                                    M.tile("sensor", 1, 1, entity="sensor.temp"), M.tile("bell", 0, 4, 2)]}
cfg = M.validate(cfg)
assert M.validate(cfg) == cfg and not M.guarded(cfg)
items = M.device_items(cfg, names, ["Hof"] * 9)
assert val("tile0") == 0 and val("guard0") == 0 and items[P.GRID_TEXT] == ""
cfg["settings"]["layout"] = P.GRID
items = M.device_items(cfg, names, ["Hof"] * 9, sensor_names=["Temperatur"])
assert val("layout") == 2 and val("grid5") == 1 and val("guard0") == 32 and val("tile1") == P.tile_code(P.TILE_CHAN + 5, 0, 1, 1, 1)
assert val("tile2") == P.tile_code(P.TILE_SENSOR, 1, 1, 1, 1) and items[P.GRID_TEXT] == "Temperatur" and items[P.text_item(P.INTERNAL["chan6"])] == "Hof"
items = M.device_items(cfg, names, ["Hof"] * 9, display=P.SMALL)
assert val("grid5") == 0 and val("tile2") and val("tile3") == 0
items = M.device_items(cfg, names, ["Hof"] * 9, skip=grid)
assert val("layout") == 0 and set(items) == set(P.default_items(True, grid))
for bad in ([M.tile("pin", 0, 0, 2), M.tile("bell", 1, 0)], [M.tile("pin", 1, 0, 2)], [M.tile("pin", 0, 4, 1, 2)],
            [M.tile("pin", 0, 0), M.tile("pin", 1, 0)], [M.tile("sensor", 0, 0)], [M.tile("x", 0, 0)],
            [M.tile("channel", k % 2, k // 2, channel=k + 1) for k in range(9)]):
    try:
        M.validate({**cfg, "grid": {"rows": 5, "tiles": bad}})
        raise AssertionError(bad)
    except M.Invalid:
        pass
assert M.validate({**cfg, "grid": {"rows": 4, "tiles": M.default_grid()}})["grid"]["tiles"] == M.default_grid()
cfg["grid"] = {"rows": 4, "tiles": [M.tile("pin", 0, 0, round=True), M.tile("bell", 1, 0)]}
cfg = M.validate(cfg)
assert cfg["grid"]["tiles"][0]["round"] and not cfg["grid"]["tiles"][1]["round"]
cfg["settings"]["layout"] = P.GRID
items = M.device_items(cfg, names, ["Hof"] * 9)
assert val("round0") == 1
items = M.device_items(cfg, names, ["Hof"] * 9, skip=P.missing("0.17.0"))
assert "round0" not in P.SETTINGS or P.setting_item(P.SETTINGS["round0"]["id"]) not in items
assert "rotate_180" in P.missing_keys("0.18.0") and "rotate_180" not in P.missing_keys("0.19.0")
cfg["grid"] = {"rows": 4, "tiles": [M.tile("clock", 0, 0, mini=True), M.tile("weather", 1, 0, mini=True), M.tile("pin", 0, 1, mini=True)]}
cfg = M.validate(cfg)
assert cfg["grid"]["tiles"][0]["mini"] and cfg["grid"]["tiles"][1]["mini"] and not cfg["grid"]["tiles"][2]["mini"]
items = M.device_items(cfg, names, ["Hof"] * 9)
assert val("mini0") == 3
items = M.device_items(cfg, names, ["Hof"] * 9, skip=P.missing("0.18.0"))
assert P.setting_item(P.SETTINGS["mini0"]["id"]) not in items
# Info-Kachel ab 0.17.0
assert P.has_info("0.17.0") and not P.has_info("0.16.0") and P.INFO_WHAT == (7, 17, 18, 19, 28, 29, 30)
assert P.date_frame(datetime(2026, 1, 1, 8, 5)) == P._ext(4, 86400 + (datetime(2026, 1, 1).date() - __import__("datetime").date(2020, 1, 1)).days)
cfg["grid"] = {"rows": 4, "tiles": [M.tile("info", 0, 0, 2), M.tile("info", 0, 1, parts=3), M.tile("pin", 0, 3, 2)]}
cfg = M.validate(cfg)
assert cfg["grid"]["tiles"][0]["parts"] == 7 and cfg["grid"]["tiles"][1]["parts"] == 3
items = M.device_items(cfg, names, ["Hof"] * 9)
assert val("tile0") == P.tile_code(P.INFO_WHAT[6], 0, 0, 2, 1) and val("tile1") == P.tile_code(P.INFO_WHAT[2], 0, 1, 1, 1)
items = M.device_items(cfg, names, ["Hof"] * 9, info=False)
assert val("tile0") == P.tile_code(1, 0, 3, 2, 1) and val("tile1") == 0
for bad in ([M.tile("info", 0, 0, parts=0)], [M.tile("info", 0, 0, parts=8)]):
    try:
        M.validate({**cfg, "grid": {"rows": 4, "tiles": bad}})
        raise AssertionError(bad)
    except M.Invalid:
        pass
sv = M.sensor_value
assert sv("sensor.t", "21.46", {"unit_of_measurement": "°C"}) == "21,5 °C" and sv("sensor.t", "21.46", {"unit_of_measurement": "°C"}, True) == "21.5 °C"
assert sv("sensor.t", "1234.5", {"unit_of_measurement": "W"}) == "1234 W" and sv("sensor.t", "unavailable", {}) == ""
assert sv("binary_sensor.d", "on", {"device_class": "door"}) == "Offen" and sv("person.a", "not_home", {}, True) == "Away"
assert sv("climate.c", "heat", {"current_temperature": 20}) == "20 °" and sv("sensor.x", "Post da", {}) == "Post da"
assert sv("sensor.t", "2026-12-28T09:30:00", {"device_class": "timestamp"}, now=at) == "09:30"

import re
H = importlib.import_module("tp.hardware")
assert P.has_hw("0.15.1") and not P.has_hw("0.15.0") and P.TWOFA + P.SPAN <= P.HW_HEAD < P.HELLO
root = Path(__file__).resolve().parent.parent
for b, board in enumerate(H.BOARDS):
    conf = (root / "firmware/esphome" / ("tuerpanel.yaml" if board["key"] == "esp32h2" else f"tuerpanel-{board['key']}.yaml")).read_text()
    pins = {k: int(v) for k, v in re.findall(r"pin_(\w+): GPIO(\d+)", conf)}
    assert pins == {**board["fixed"], **board["builtin"]}, board["key"]
    assert H.validate(b, H.defaults(b)) == H.defaults(b) == H.decode(H.encode(H.defaults(b)))
x = H.defaults(1); x["parts"][0] = H.part("analog", 36, role=1)
assert H.decode_value(H.validate(1, x)["parts"][0], 0, 1650) == 1.65
for bad in (H.part("relay", 36), H.part("button", 34), H.part("relay", 26), H.part("analog", 13), H.part("nope", 13)):
    x["parts"][0] = bad
    try: H.validate(1, x); raise AssertionError(bad)
    except H.Invalid as e: assert I.translate(str(e), "en") != str(e), e
x = H.defaults(2); x["pins"].update(sda=21, scl=47); x["parts"][0] = H.part("sht3x")
assert H.entities(H.validate(2, x)) == {(0, 0): "sensor", (0, 1): "sensor"}
assert H.name(x["parts"][0], 0, "Flur", 1, lambda s: I.translate(s, "en")) == "Flur Humidity"
assert H.decode_value(H.part("bh1750"), 0, 4100) == 5600 and H.to_rgb(H.to_565((255, 0, 255))) == (255, 0, 255)
assert [P.board_of(m) for m in ("", "esp32", "esp32s3d28", "esp32c6", "other")] == ["ESP32-H2", "ESP32", "ESP32-S3", "ESP32-C6", ""]
img = {"file": "Tuerpanel-ESP32-4.0-Zoll-9.0.0-Update.bin", "size": 5000, "sha256": "a" * 64}
rel = P.parse_release({"version": "9.0.0", "protocol": P.VERSION, "images": {"esp32": img}})
own = {"version": "8.0.0"}
assert P.best_offer(own, rel, "esp32")[0]["remote"] and P.best_offer(None, rel, "esp32")[0]["version"] == "9.0.0"
assert P.best_offer(own, rel, "esp32d28") == (own, "") and P.best_offer(own, None, "esp32") == (own, "")
assert P.best_offer({"version": "9.0.0"}, rel, "esp32") == ({"version": "9.0.0"}, "")
assert P.best_offer(own, {**rel, "protocol": P.VERSION + 1}, "esp32") == (own, "9.0.0")
for bad in ([], {"version": "x"}, {"version": "9.0.0", "protocol": 8, "images": {"esp32": {**img, "file": "../x.bin"}}},
            {"version": "9.0.0", "protocol": 8, "images": {"esp32": {**img, "size": P.FW_MAX + 1}}}):
    try:
        P.parse_release(bad)
    except ValueError:
        continue
    raise AssertionError(bad)
print("Modell-Tests bestanden")
