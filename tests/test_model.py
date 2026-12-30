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
old = P.missing("0.10.0")
assert len(old) == 2 and not P.missing("0.10.1") and not P.missing("1.0.0") and len(P.missing_keys("0.9.1")) == 2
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
