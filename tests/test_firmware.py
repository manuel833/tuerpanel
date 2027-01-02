"""Prüft Firmware-Logik und Protokoll im Host-Simulator für beide Displaygrößen.

python3 tests/test_firmware.py [Bildordner] [--small]
"""

import hashlib
from datetime import datetime
import importlib.util
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("protocol", ROOT / "custom_components/tuerpanel/protocol.py")
P = importlib.util.module_from_spec(spec)
spec.loader.exec_module(P)

SMALL = "--small" in sys.argv
if SMALL:
    sys.argv.remove("--small")
# Berührpunkte auf dem 2,8"-Display
SMALL_TAPS = {"tap 45 131": "tap 45 120", "tap 45 323": "tap 45 287", "tap 195 323": "tap 195 287",
              "tap 100 322": "tap 100 285", "tap 100 295": "tap 100 262", "tap 120 322": "tap 120 284",
              "tap 50 96": "tap 60 90"}
VIEWS = "HOME ENTER PINSET PINREPEAT LEARN LIGHT NOTICE WAIT CAL GOOD FATAL IDENT BOOT UPDATE PAIR CHOOSE".split()


class Sim:
    def __init__(self, binary):
        self.proc = subprocess.Popen([binary], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.up = []
        self.df = []

    def __call__(self, cmd):
        return self.raw(SMALL_TAPS.get(cmd, cmd) if SMALL else cmd)

    def raw(self, cmd):
        self.proc.stdin.write(cmd + "\n")
        self.proc.stdin.flush()
        out = []
        for line in self.proc.stdout:
            line = line.strip()
            if line == ".":
                break
            out.append(line)
            if line.startswith("up "):
                self.up.append(int(line[3:]))
            assert line != "badframe"
            if line.startswith("df "):
                self.df.append(tuple(map(int, line[3:].split())))
        return out

    def state(self):
        _, view, notice, req, session, h = self("state")[0].split()
        return VIEWS[int(view)], int(notice), int(req), int(session), int(h)

    def view(self):
        return self.state()[0]

    def sounds(self):
        self("wait 1200")
        out, self.df = self.df, []
        return out

    def set_pin(self, slot, pin):
        for f in P.pin_frames(slot, pin):
            self(f"ans {f}")
        self("wait 1500")
        return [P.parse_uplink(u) for u in self.up[-3:]]

    def last(self):
        self("wait 1500")
        return P.parse_uplink(self.up[-1])


def build(folder):
    binary = str(Path(folder) / "sim")
    subprocess.run(["c++", "-std=c++17", "-O1", *(["-DPANEL_SMALL"] if SMALL else []), "-o", binary, str(ROOT / "tests/sim.cpp")], check=True)
    return binary


def main():
    shots = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    with tempfile.TemporaryDirectory() as tmp:
        build_path = build(tmp)
        s = Sim(build_path)
        shot = (lambda n: s(f"shot {shots}/{n}.ppm")) if shots else (lambda n: None)
        items = P.default_items()

        def put(key, value):
            if isinstance(value, str):
                item = P.text_item(P.INTERNAL[key] if key in P.INTERNAL else P.TEXTS[key]["id"])
            else:
                item = P.setting_item(P.SETTINGS[key]["id"])
            frames, crc = P.item_frames(item, value)
            for f in frames:
                s(f"ans {f}")
            assert s.last() == ("ack", (item, crc)), (key, s.up[-3:])
            items[item] = value

        PLAY, STOP, REPEAT, VOL = 0x12, 0x16, 0x19, 0x06
        salt = bytes(i * 17 for i in range(16))
        for cost in (1, 2, 3000):
            want = hashlib.pbkdf2_hmac("sha256", b"482913", salt, cost).hex()
            assert s(f"kdf 482913 {cost}") == [f"kdf {want}"]

        assert s.view() == "CAL"
        shot("01cal")
        s("cal")
        assert s.view() == "HOME"
        assert s.last()[1]["calibrated"]
        s("tap 60 200")
        assert s.state()[1] == P.TEXTS["notset"]["id"]
        shot("02notset"); s("wait 4000")
        s("tap 60 30"); assert s.view() == "HOME"

        s(f"ans {P.CMD_HELLO}"); assert s.last() == ("hello", P.VERSION)
        s(f"ans {P.CMD_HASH}"); assert s.last() == ("hash", P.config_hash(items))
        s(f"ans {P.CMD_FIRMWARE}"); assert s.last() == ("firmware", P.APP_VERSION)
        s(f"ans {P.CMD_DISPLAY}"); assert s.last() == ("display", 28 if SMALL else 40)

        s(f"ans {P.CMD_ENROLL + 1}"); assert s.view() == "LEARN"
        assert s("frames 2000")[-1:] == ["frames 0"]
        shot("03learn")
        s("card A"); shot("04stored"); s("wait 5000")
        def stock():
            s("wait 1500")
            return [P.parse_uplink(u) for u in s.up[-4:]]

        def pins():
            s(f"ans {P.CMD_PINS}"); s("wait 1500")
            return sum(v << (10 * h) for k, (h, v) in (P.parse_uplink(u) for u in s.up[-2:]) if k == "pins")

        assert s.view() == "HOME"
        got = stock()
        assert got[1][0] == "tag" and got[1][1][:2] == (1, 1), got
        tags = {1: got[1][1][1:]}
        assert got[2] == ("stock", P.stock(tags, 0))
        shot("05home")

        put("brand", "Familie Müller")
        put("brand_sub", "Bitte Schlüssel vorhalten")
        put("user1", "Jürgen")
        put("greet1", "Hallo Jürgen!")
        put("user2", "Anna")
        put("chan1", "Terrassenlicht")
        put("chan2", "Garage")
        put("icon2", 3)
        put("trigger2", 1)
        put("lock_s", 300)
        put("track_ring", 4)
        put("volume", 80)
        s(f"ans {P.CMD_HASH}"); assert s.last() == ("hash", P.config_hash(items))

        # Verlorener Rahmen wird erkannt und kann einzeln bestätigt nachgeliefert werden
        item = P.TEXTS["brand"]["id"]
        frames, crc = P.item_frames(item, "Familie Müller", 5)
        for f in frames[:1] + frames[2:]:
            s(f"ans {f}")
        assert s.last() == ("nack", item)
        frames, crc = P.item_frames(item, "Familie Müller", 5, acked=True)
        for f in frames[:2]:
            s(f"ans {f}")
            assert s.last() == ("echo", P.echo_for(f))
        s(f"ans {frames[-1]}")
        assert s.last() == ("ack", (item, crc))

        s("boot"); s("wait 500")
        assert s.state()[4] == P.config_hash(items)
        shot("06custom")

        s.sounds()
        s("card A")
        req = s.state()[2]
        assert P.decode_request(req) == (1, 1, "rfid", "access")
        s("wait 400"); shot("07check")
        assert 0 < int(s("left")[0].split()[1]) <= 10
        assert "grant" in s(f"ans {req}")
        shot("08good_a"); s("wait 300"); shot("08good_b")
        out = s.sounds()
        assert (VOL, 24) in out and (PLAY, 2) in out, out
        shot("08good_c"); s("wait 5000")
        for k in (1, 2):
            put("unlock_anim", k)
            s("card A"); req = s.state()[2]
            s(f"ans {P.GRANT_TRACK + 11}")
            assert "grant" in s(f"ans {req}")
            shot(f"09anim{k}")
            assert (PLAY, 11) in s.sounds()
            assert s("redraw") == ["redraw 0 0"]
            s("wait 5000")
        put("unlock_anim", 0)
        # Beim Wechsel von der Prüfung zur Begrüßung wird nur ein Teil des Bildes übertragen
        s("card A"); req = s.state()[2]; s("wait 1500")
        cost = int(s(f"cost {req}")[0].split()[1])
        assert 0 < cost < (240 * 320 if SMALL else 320 * 480) // 2, cost
        assert "grant" in s("wait 1500")
        assert s("redraw") == ["redraw 0 0"]
        s("wait 5000"); assert s("redraw") == ["redraw 0 0"]

        put("outtime_d", "Nur werktags von 8 bis 18 Uhr.")
        for reason, key in [("time", "outtime"), ("day", "outtime"), ("expired", "expired"),
                            ("disabled", "disabled"), ("inactive", "disabled"), ("condition", "condition"),
                            ("no_access", "noaccess")]:
            s("card A"); req = s.state()[2]
            assert "grant" not in s(f"ans {P.deny(req, reason)}")
            assert s.state()[1] == P.TEXTS[key]["id"], reason
            shot(f"10{reason}")
            assert (PLAY, 3) in s.sounds()
            s("wait 4000")
        s(f"ans {P.CMD_HASH}"); assert s.last() == ("hash", P.config_hash(items))

        s("card X"); shot("10denied"); assert s.last() == ("event", "unknown_card"); s("wait 4000")

        # PIN aus Home Assistant und am Terminal
        assert ("ack", (P.PIN_ITEM + 3, 0)) in s.set_pin(3, "004711")
        assert pins() == 4
        assert ("nack", P.PIN_ITEM + 4) in s.set_pin(4, "004711")
        s("tap 60 200"); s("code 004711")
        req = s.state()[2]
        assert P.decode_request(req) == (3, 0, "pin", "access")
        s(f"ans {req + P.DENY}"); s("wait 4000")

        # Hängt die PIN-Prüfung, greift die Zeitüberschreitung
        s("stall 1"); s("tap 60 200"); s("code 004711")
        assert s.view() == "WAIT"
        s("wait 600"); shot("10wait")
        s("wait 20000"); assert s.state()[1] == P.TEXTS["timeout"]["id"]
        s("stall 0"); s("wait 4000")
        s("card A"); s("wait 10500"); assert s.state()[1] == P.TEXTS["noha"]["id"]
        s("wait 4000")

        s(f"ans {P.CMD_PIN + 2}"); assert s.view() == "PINSET"
        s("code 783450"); s("code 783450"); s("wait 4000")
        assert pins() == 6
        s("tap 60 200"); s("tap 45 131"); shot("11pin"); assert s("redraw") == ["redraw 0 0"]; s("tap 45 323")
        s("code 783450"); req = s.state()[2]
        assert P.request_kind(req) == ("pin", "access")
        assert "grant" not in s(f"ans {req + P.DENY}"); s("wait 4000")

        put("attempts", 1)
        s("tap 60 200"); s("code 999999")
        assert s.last() == ("event", "lockout"); s("wait 4000")
        s(f"ans {P.CMD_STATUS}"); assert s.last()[1]["locked"]
        s(f"ans {P.CMD_UNBLOCK}"); assert not s.last()[1]["locked"]

        s("lamps 1"); s("tap 170 200"); s("tap 100 150"); shot("12lights")
        assert "lamps 2" in s("tap 100 322")
        s("tap 20 20")

        put("light_login", 1)
        s("tap 170 200"); assert s.view() == "ENTER"
        assert s("cut") == ["cut 0"]; shot("12login")
        s("tap 45 131"); assert s("redraw") == ["redraw 0 0"]
        s("tap 45 323"); assert s("redraw") == ["redraw 0 0"]
        s("card A"); req = s.state()[2]
        assert P.request_kind(req) == ("rfid", "menu")
        assert "grant" not in s(f"ans {req}") and s.view() == "NOTICE"
        s(f"ans {P.menu_grant(req, 4)}")
        assert s.view() == "LIGHT" and s.state()[3] == 1
        assert "lamps 6" in s("tap 100 90")
        s("tap 20 20")

        s.sounds()
        s("tap 100 295"); shot("13ring")
        assert s.sounds()[-2:] == [(PLAY, 4), (REPEAT, 0)]
        assert s("redraw") == ["redraw 0 0"]
        s("ans 1"); shot("14coming")
        out = s.sounds()
        assert (REPEAT, 1) in out and out[-1] == (PLAY, 2), out
        s("wait 4000")

        put("ring_loop", 0); put("track_decline", 0); put("track_once", 8)
        s.sounds()
        s("tap 100 295"); out = s.sounds()
        assert out[-1] == (PLAY, 8) and (REPEAT, 0) not in out, out
        s("wait 20000"); assert s.sounds() == [(STOP, 0)]
        s("wait 4000")
        s(f"ans {P.PLAY_BASE + 999}"); assert s.sounds()[-1] == (PLAY, 999)
        s(f"ans {P.CMD_STOP}"); assert s.sounds() == [(STOP, 0)]

        # Eigene Lautstärke je Funktion
        put("vol_ring", 20); put("vol_err", 0)
        s("tap 100 295"); assert (VOL, 6) in s.sounds()
        s("ans 1"); assert (VOL, 24) in s.sounds(); s("wait 4000")
        s("card X"); assert s.sounds() == []; s("wait 4000")
        s(f"ans {P.PREVIEW_BASE + 100000 + 5}"); assert s.sounds()[-2:] == [(VOL, 30), (PLAY, 5)]
        put("vol_ring", 101); put("vol_err", 101); put("track_once", 4)

        # Bewegungsmelder
        s("wait 31000"); assert s("dim") == ["dim 1"]
        s("pir 1"); assert s.last() == ("event", "motion_on") and s("dim") == ["dim 0"]
        s(f"ans {P.CMD_STATUS}"); assert s.last()[1]["motion"]
        s("pir 0"); s("wait 2000"); s(f"ans {P.CMD_STATUS}"); assert s.last()[1]["motion"]
        s("wait 3000"); assert s.last() == ("event", "motion_off")
        put("motion_delay", 2)
        s("pir 1"); s("wait 1000"); s("pir 0"); assert s.last()[0] == "ack"
        s("pir 1"); s("wait 2500"); assert s.last() == ("event", "motion_on")
        s("pir 0"); s("wait 6000"); put("motion_on", 0)
        s("pir 1"); assert s.last()[0] == "ack"
        s("pir 0"); put("motion_on", 1); put("motion_delay", 0)

        # Startanimation
        s(f"ans {P.CMD_HASH}")
        s("start 0"); s("wait 1200"); assert s.view() == "BOOT"
        shot("18boot"); assert s("cut") == ["cut 0"]
        s("wait 10000"); assert s.view() == "BOOT"
        s("join"); s(f"ans {P.CMD_HELLO}"); s("wait 600"); assert s.view() == "BOOT"
        shot("18bootok"); s("wait 1500"); assert s.view() == "HOME"
        s("start 0"); s("wait 31000"); assert s.view() == "HOME"
        s("start 1"); s("wait 9000"); assert s.view() == "HOME"
        s("start 0"); s("wait 1000"); s("tap 100 100"); assert s.view() == "HOME"
        s("oldcfg"); assert s.state()[4] == P.config_hash(items)

        # Vierstellige PIN
        assert ("ack", (P.PIN_ITEM + 5, 0)) in s.set_pin(5, "0937")
        s("tap 60 200"); shot("20empty")
        for k in range(5):
            s("tap 45 131"); assert s("redraw") == ["redraw 0 0"]; shot(f"20in{k + 1}")
        s("tap 45 323"); assert s("redraw") == ["redraw 0 0"]
        s("tap 45 131"); s("tap 195 323"); s("wait 500")
        assert s.view() == "NOTICE" and s.state()[1] in (P.TEXTS["badpin"]["id"], P.TEXTS["locked"]["id"])
        s(f"ans {P.CMD_UNBLOCK}"); s("wait 4000"); s("tap 60 200")
        s("code 0937"); req = s.state()[2]
        assert P.decode_request(req) == (5, 0, "pin", "access")
        s(f"ans {req + P.DENY}"); s("wait 4000")
        s(f"ans {P.CMD_PIN + 6}"); s("code 2468"); assert s.view() == "PINREPEAT"
        shot("20short"); assert s("cut") == ["cut 0"]
        s("tap 45 131"); assert s("redraw") == ["redraw 0 0"]; s("tap 45 323")
        s("code 2468"); s("wait 4000")
        s("tap 60 200"); s("code 2468"); req = s.state()[2]
        assert P.decode_request(req) == (6, 0, "pin", "access")
        s(f"ans {req + P.DENY}"); s("wait 4000")
        s(f"ans {P.CMD_DEL_PIN + 5}"); s(f"ans {P.CMD_DEL_PIN + 6}")

        s(f"ans {P.CMD_DEL_PIN + 2}"); assert pins() == 4
        s(f"ans {P.CMD_DEL_RFID + 1}"); assert ("stock", P.stock({}, 4)) in stock()

        # Mehrere Schlüssel je Benutzer, hohe Plätze, Identifizieren
        for card in ("B", "C"):
            s(f"ans {P.CMD_ENROLL + 20}"); s(f"card {card}"); s("wait 5000")
        s(f"ans {P.CMD_GET_TAG + 2}"); assert s.last()[1][:2] == (2, 20)
        put("user20", "Zwanzig"); put("greet20", "Hallo Zwanzig")
        s("card C"); req = s.state()[2]
        assert P.decode_request(req) == (20, 2, "rfid", "access")
        assert "grant" in s(f"ans {req}"); s("wait 5000")
        assert ("ack", (P.PIN_ITEM + 20, 0)) in s.set_pin(20, "207020")
        assert pins() == 4 | 1 << 19
        s(f"ans {P.CMD_IDENT}"); assert s.view() == "IDENT" and s.last() == ("event", "ident_on")
        assert s("frames 2000")[-1:] == ["frames 0"]
        shot("17ident")
        s("card C"); assert s("frames 1500")[-1:] == ["frames 0"]; shot("17ident_ok")
        assert s.last() == ("seen", (2, 20)) and s.state()[2] == 0
        s("card Z"); assert s("frames 1500")[-1:] == ["frames 0"]; assert s.last() == ("seen", (0, 0))
        s("wait 61000"); assert s.view() == "HOME" and s.last() == ("event", "ident_off")
        s(f"ans {P.CMD_DEL_TAG + 1}"); assert ("tag", (1, 0, 0)) in stock()
        s(f"ans {P.CMD_DEL_RFID + 20}"); s(f"ans {P.CMD_DEL_PIN + 20}"); assert pins() == 4

        # Ohne Lichter wird die PIN-Taste breit
        assert s("box 0") == ["box 11 156 105 80" if SMALL else "box 11 162 105 100"]
        for k in (1, 2, 3):
            put(f"show{k}", 0)
        assert s("box 0") == ["box 11 156 218 80" if SMALL else "box 11 162 218 100"] and s("box 1") == ["box 0 0 0 0"]
        s("ans 77"); shot("15wide")
        s("tap 200 200"); assert s.view() == "ENTER"; s("tap 20 20")
        put("show_bell", 0); put("show_sky", 0); put("col_accent", 0x5D7F)
        assert s("box 0") == ["box 11 156 218 126" if SMALL else "box 11 162 218 158"]
        s("ans 77"); shot("16tall")

        s(f"ans {P.CMD_CALIBRATE}"); assert s.view() == "CAL"
        s("cal"); assert s.view() == "HOME"
        frames, crc = P.reset_frames()
        s(f"ans {frames[0]}")
        assert s.last() == ("ack", (P.RESET_ITEM, crc))
        assert s.state()[4] == P.config_hash(P.default_items())
        assert s("cut") == ["cut 0"]

        s("old"); s("wait 2000")
        assert pins() == 4
        s(f"ans {P.CMD_GET_TAG + 2}"); assert s.last()[1][:2] == (2, 2)
        s("boot"); s("wait 2000")
        s("card A"); assert P.decode_request(s.state()[2])[:2] == (2, 2)

        # Ersteinrichtung: kein Überspringen, kein Zeitlimit
        s("fresh"); s("wait 1000"); assert s.view() == "CAL"
        s("cal"); s("wait 1000"); assert s.view() == "BOOT"
        assert s("frames 1000")[-1:] == ["frames 0"]
        shot("19setup"); assert s("cut") == ["cut 0"]
        s("tap 100 100"); s("raw 2000 2000"); s("wait 130000"); assert s.view() == "BOOT"
        s("join"); s("wait 12000"); assert s.view() == "BOOT" and s.last() == ("hello", P.VERSION)
        shot("19setup2"); assert s("cut") == ["cut 0"]
        s("tap 100 100"); assert s.view() == "BOOT"
        s("start 1"); s("wait 40000"); assert s.view() == "BOOT"
        s(f"ans {P.CMD_HELLO}"); s("wait 3000"); assert s.view() == "BOOT"
        shot("19setup3"); assert s("cut") == ["cut 0"]
        s("wait 2500"); assert s.view() == "HOME"
        s("start 0"); s("wait 1000"); s("tap 100 100"); assert s.view() == "HOME"
        s("join"); s("alive 5000"); s("wait 11000")
        assert [P.parse_uplink(u)[0] for u in s.up[-2:]] == ["alive", "alive"] and s.up[-1] != s.up[-2]
        extended(build_path, shots)
        wifi(build_path, shots)
        codes(build_path, shots)
        plus(build_path, shots)
        grid(build_path, shots)
        readiness(build_path)
        hardware(build_path)
        print(f"Firmware-Tests bestanden ({2.8 if SMALL else 4.0} Zoll)")


def extended(binary, shots):
    """Funktionen ab 0.9.0."""
    s = Sim(binary)
    items = P.default_items()
    tid = lambda k: P.TEXTS[k]["id"]

    def send(item, value, seq=0, acked=False):
        frames, crc = P.item_frames(item, value, seq, acked)
        for f in frames:
            assert 0 < f <= 16000000
            s(f"ans {f}")
            if acked and f != frames[-1]:
                assert s.last() == ("echo", P.echo_for(f))
        assert s.last() == ("ack", (item, crc)), (item, s.up[-3:])

    def put(key, value):
        item = P.text_item(P.INTERNAL[key] if key in P.INTERNAL else tid(key)) if isinstance(value, str) \
            else P.setting_item(P.SETTINGS[key]["id"])
        send(item, value)
        items[item] = value

    def press(i):
        _, x, y, w, h = s(f"box {i}")[0].split()
        s(f"tap {int(x) + int(w) // 2} {int(y) + int(h) // 2}")

    def fits(name):
        s("ans 77"); s("wait 700")
        if shots: s(f"shot {shots}/{name}.ppm")
        assert s("cut") == ["cut 0"], name
        assert int(s("ops")[0].split()[1]) < 100, name

    def locked():
        s(f"ans {P.CMD_STATUS}")
        return s.last()[1]["locked"]

    put("rotate_180", 1)
    for x, y in ((3700, 3700), (300, 3700), (300, 300), (3700, 300)):
        s(f"raw {x} {y}"); s("wait 400")
    assert s.view() == "HOME"
    turned = tuple(map(int, s("rawmap 800 900")[0].split()[1:]))
    put("rotate_180", 0); s("wait 500")
    plain = tuple(map(int, s("rawmap 800 900")[0].split()[1:]))
    H = 320 if SMALL else 360
    assert turned == (239 - plain[0], H - 1 - plain[1]), (turned, plain)
    assert s("same") == ["same 1"]
    put("layout", 1); fits("30round_new")
    put("show_clock", 1); s(f"ans {P.clock_frame(datetime(2026, 1, 1, 8, 5, 0))}"); fits("30round_new_info")
    put("show_clock", 0)
    s(f"ans {P.CMD_ENROLL + 1}"); s("card A"); s("wait 5000")
    s(f"ans {P.CMD_ENROLL + 12}"); s("card B"); s("wait 5000")
    assert ("ack", (P.PIN_ITEM + 1, 0)) in s.set_pin(1, "135790")
    assert ("ack", (P.PIN_ITEM + 12, 0)) in s.set_pin(12, "246802")
    put("user1", "Benutzer")

    # Zweite Ansicht
    fits("31round")
    assert s("frames 2000")[-1:] == ["frames 0"]
    s("tap 50 96"); assert s.view() == "HOME"  # Ecke außerhalb des Kreises
    press(0); assert s.view() == "ENTER"; s("tap 20 20")
    press(1); assert s.view() == "LIGHT"; s("tap 20 20")
    press(2); assert s.state()[1] == tid("ring")

    # Eigene Antworten
    put("reply2", "Komme gleich"); put("reply2_neg", 1)
    s("ans 4"); assert s.state()[1] == tid("reply2"); fits("32reply"); s("wait 4000")
    send(P.text_item(tid("reply3_d")), "Bin im Garten.", 7, True); items[P.text_item(tid("reply3_d"))] = "Bin im Garten."
    frames, _ = P.item_frames(P.text_item(tid("reply1")), "Hallo", 3)
    s(f"ans {frames[0]}"); s(f"ans {frames[-1]}"); assert s.last() == ("nack", P.text_item(tid("reply1")))
    s(f"ans {P._ext(2, 5)}"); assert s.last() == ("nack", P.setting_item(P.SETTINGS["layout"]["id"]))

    # Uhrzeit und Wetter
    put("show_clock", 1)
    s(f"ans {P.clock_frame(datetime(2026, 1, 1, 18, 29, 50))}")
    for k, cond in enumerate(["sunny", "clear-night", "partlycloudy", "cloudy", "rainy", "snowy", "lightning", "fog", "windy"]):
        s(f"ans {P.weather_frame(cond, -12 if k % 2 else 21)}")
        fits(f"33weather{k}")
    s("wait 12000"); assert s("redraw") == ["redraw 0 0"]
    put("show_sky", 0); fits("34round_plain")
    s("wait 60000"); s("ans 77"); assert s("redraw") == ["redraw 0 0"]
    put("nfc_hint", "Bitte den Schlüssel unten vorhalten")
    fits("35round_long")
    put("nfc_hint", ""); put("show_light", 0); fits("36round_one"); put("show_light", 1)
    put("show_bell", 0); fits("37round_nobell"); put("show_bell", 1)
    put("layout", 0); fits("38classic_info")
    assert s("frames 2000")[-1:] == ["frames 0"]
    s("wait 60000"); s("ans 77"); assert s("redraw") == ["redraw 0 0"]
    put("show_sky", 1); fits("39classic_sky")
    # Eigener NFC-Hinweis und abschaltbare Animation
    for k in (0, 1):
        put("layout", k); put("nfc_hint", "Karte hier"); put("brand_sub", "Bei uns zu Hause"); fits(f"39nfc{k}")
        assert s("frames 2000")[-1:] == ["frames 0"] and s("moved 1000")[-1] != "moved 0"
        put("nfc_anim", 1); fits(f"39nfc_still{k}"); assert s("moved 1000")[-1] == "moved 0"
        put("nfc_anim", 2); fits(f"39nfc_off{k}"); assert s("moved 1000")[-1] == "moved 0"
        put("nfc_anim", 0); put("nfc_hint", " "); put("brand_sub", " "); fits(f"39nfc_blank{k}")
        put("nfc_hint", ""); put("brand_sub", "")
    put("brand", "Herzlich willkommen bei uns"); fits("39nfc_two"); put("brand", "")
    put("show_sky", 0); s("wait 60000"); s("ans 77"); assert s("redraw") == ["redraw 0 0"]; put("show_sky", 1)
    s(f"ans {P.weather_frame()}"); put("show_clock", 0); put("layout", 1)

    # Nachrichten
    send(P.MSG_TITLE, "Pakete"); send(P.MSG_BODY, "Bitte beim Nachbarn abgeben.")
    for k, style in enumerate(P.MSG_STYLES):
        s(f"ans {P.message_frame(30, style, True)}")
        assert s.view() == "NOTICE" and s.state()[1] == 200
        fits(f"40msg{k}")
    s("wait 20000"); assert s.view() == "NOTICE"
    s(f"ans {P.CMD_HIDE}"); assert s.view() == "HOME"
    send(P.MSG_TITLE, "")
    press(0); s(f"ans {P.message_frame(5)}"); assert s.view() == "ENTER"
    s("tap 20 20"); s("wait 200"); assert s.state()[1] == 200 and s.view() == "NOTICE"
    s("wait 6000"); assert s.view() == "HOME"
    s(f"ans {P.message_frame(60)}"); s(f"ans {P.CMD_IDENT}"); assert s.view() == "IDENT"
    s(f"ans {P.CMD_CANCEL}")

    # Gemischtes Tastenfeld
    put("scramble", 1)
    press(0); first = s("keys")[0]; fits("41scramble")
    assert sorted(first.split()[1]) == list("0123456789") and first != "keys 1234567890"
    s("code 135790"); req = s.state()[2]
    assert P.decode_request(req) == (1, 0, "pin", "access") and not P.two_factor(req)
    s(f"ans {req}"); s("wait 5000"); put("scramble", 0)

    # Steigende Sperrdauer
    put("escalate", 1); put("attempts", 1); put("lock_s", 10)
    press(0); s("code 000000"); s("wait 4000"); assert locked()
    s("wait 7000"); assert not locked()
    press(0); s("code 000000"); s("wait 12000"); assert locked()
    s(f"ans {P.CMD_HASH}"); s("boot"); s("wait 12000"); assert locked()
    s("wait 10000"); assert not locked()
    press(0); s("code 135790"); s(f"ans {s.state()[2]}"); s("wait 5000")
    press(0); s("code 000000"); s("wait 12000"); assert not locked()
    put("escalate", 0); put("attempts", 3)

    # Schlüssel und PIN
    put("twofa1", 2)
    s("card B"); assert s.view() == "ENTER" and s.state()[2] == 0
    fits("42twofa")
    s("card B"); assert s.view() == "ENTER"
    s("code 135790"); assert s.state()[1] == tid("badpin"); s("wait 4000")
    s("card B"); s("code 246802"); req = s.state()[2]
    assert P.two_factor(req) and P.request_number(req) == req and P.decode_request(req) == (12, 2, "pin", "access")
    s(f"ans {P.deny(req, 'time')}"); assert s.state()[1] == tid("outtime"); s("wait 4000")
    s("card B"); s("code 246802"); assert "grant" in s(f"ans {s.state()[2]}"); s("wait 5000")
    s("card B"); s("tap 20 20"); press(0); s("code 246802"); req = s.state()[2]
    assert not P.two_factor(req)
    s("wait 10500"); assert s.state()[1] == tid("noaccess"); s("wait 4000")

    # Ohne Antwort bleibt der Zutritt verwehrt.
    s("card A"); assert "grant" not in s("wait 10500") and s.state()[1] == tid("noha"); s("wait 4000")
    # Ein gesperrter Schlüssel wird ohne PIN-Abfrage an Home Assistant gemeldet.
    put("blocked0", 2)
    s("card B"); req = s.state()[2]
    assert req and not P.two_factor(req) and P.decode_request(req) == (12, 2, "rfid", "access")
    s(f"ans {P.deny(req, 'tag_blocked')}"); s("wait 4000")
    put("blocked0", 0)

    # Meldungen nach dem Klingeln schließen sich von selbst.
    for answer in (1, 2, 3):
        press(2); s(f"ans {answer}"); s("tap 120 322"); assert s.view() == "NOTICE"
        s("wait 4000"); assert s.view() == "HOME"
    press(2); s("wait 20500"); assert s.state()[1] == tid("missed")
    s("tap 120 322"); assert s.view() == "NOTICE"; s("wait 4000"); assert s.view() == "HOME"
    s(f"ans {P.CMD_HASH}")

    # Englisch
    put("lang", 1); fits("43en")
    s(f"ans {P.CMD_HASH}"); assert s.last() == ("hash", P.config_hash(items))
    s("boot"); s("wait 500"); assert s.state()[4] == P.config_hash(items)
    s("card Z"); fits("44en_denied"); s("wait 4000")
    put("light_login", 1); press(1); fits("45en_login"); s("tap 20 20")
    s("card B"); fits("46en_twofa"); s("tap 20 20")
    s(f"ans {P.CMD_ENROLL + 2}"); fits("47en_learn"); s(f"ans {P.CMD_CANCEL}")
    s("start 0"); s("wait 1000"); fits("48en_boot")


def wifi(binary, shots):
    """WLAN-Modell und Firmware-Update."""
    # Feste Texte der Einrichtung dürfen die Textlänge nicht überschreiten.
    src = (ROOT / "firmware/esphome/panel.h").read_text(encoding="utf-8")
    for text in re.findall(r'"([^"\n]*)"', src[src.index("void setup_screen"):src.index("void dots")]):
        assert len(text) <= P.MAX_TEXT, text
    s = Sim(binary)

    def fits(name):
        s("wait 700")
        if shots: s(f"shot {shots}/{name}.ppm")
        assert s("cut") == ["cut 0"], name

    def screens(lang):
        s("net 0 0"); fits(f"50{lang}_wifi")
        s("net 0 1"); fits(f"51{lang}_hotspot"); assert s("frames 1000") == ["frames 0"]
        s("net 1 0"); fits(f"52{lang}_joined")
        s("pair 408215"); assert s.view() == "PAIR"; fits(f"57{lang}_pair")
        s("tap 100 100"); s("card Z"); s("wait 60000"); assert s.view() == "PAIR"
        s("tap 120 322"); assert s.view() == "BOOT"
        s("pair 7"); s("pair -2"); assert s.view() == "BOOT"

    s("fresh"); pw = s("wifi")[0].split()[1]; assert len(pw) == 10
    s("cal"); assert s.view() == "BOOT"
    screens("de")
    s("join"); assert s.last() == ("hello", P.VERSION)
    s(f"ans {P.CMD_HELLO}"); s("wait 1100"); fits("52de_done"); s("wait 9000"); assert s.view() == "HOME"
    # Gleiche Werte hintereinander kommen sofort an.
    n = len(s.up); s(f"ans {P.CMD_HELLO}"); s(f"ans {P.CMD_HELLO}")
    assert [P.parse_uplink(u) for u in s.up[n:]] == [("hello", P.VERSION)] * 2

    s("start 0"); assert s("wifi") == [f"pass {pw}"]
    fits("53de_boot")
    s("wait 60000"); assert s.view() == "HOME"
    s("net 0 1"); s("help"); assert s.view() == "BOOT"; fits("54de_help")
    s("card Z"); assert s.view() == "NOTICE"; s("wait 5000")
    s("help"); s("wait 61000"); assert s.view() == "HOME"
    s("help"); s("net 1 0"); s("join"); s(f"ans {P.CMD_HELLO}"); s("wait 6000"); assert s.view() == "HOME"

    # Nach der Kopplung bleibt das Einrichtungs-WLAN aus, bis ein eigenes Passwort feststeht.
    assert s("ap") == [f"ap {pw} {pw}"]
    s("guard 1"); assert s("ap") == ["ap - -"]
    for bad in ("kurz123", "x" * 64, "passwört1"):
        assert s(f"own {bad}") == ["own 0"], bad
    assert s("own geheim-123") == ["own 1"]; assert s("ap") == ["ap geheim-123 -"]
    assert s("rescue") == ["rescue 0"]  # nur ohne WLAN
    s("start 0"); s("wifi"); s("guard 1"); assert s("ap") == ["ap geheim-123 -"]
    s("net 0 1"); fits("59de_guarded")
    s("wait 61000"); assert s.view() == "HOME"
    # Die Taste gibt nach der Kalibrierung ein einmaliges Passwort frei.
    s(f"ans {P.CMD_CALIBRATE}"); assert s.view() == "CAL"
    assert s("rescue") == ["rescue 1"]; assert s.view() == "BOOT"
    _, once, shown = s("ap")[0].split(); assert once == shown and len(once) == 10 and once not in (pw, "geheim-123")
    fits("60de_rescue")
    s("wait 120000"); assert s.view() == "BOOT"
    s("wait 490000"); assert s.view() == "HOME"; assert s("ap") == ["ap geheim-123 -"]
    s("rescue"); s("net 1 0"); assert s("ap") == ["ap geheim-123 -"]
    s("join"); s(f"ans {P.CMD_HELLO}"); s("wait 6000"); assert s.view() == "HOME"
    s("start 0"); s("wifi"); s("guard 1"); s("again"); s("net 0 1"); fits("61de_guarded_setup")
    s("net 1 0"); s("join"); s(f"ans {P.CMD_HELLO}"); s("wait 9000"); assert s.view() == "HOME"

    # Update
    s(f"ans {P.CMD_ENROLL + 1}"); s("upd 0"); assert s.view() == "LEARN"; s(f"ans {P.CMD_CANCEL}")
    s("upd 0"); assert s.view() == "UPDATE"; fits("55de_update")
    for p in (5, 9, 48, 77, 100):
        s(f"upd {p}"); assert s("same") == ["same 1"], p
    fits("56de_update")
    s("tap 100 100"); s("card Z"); s(f"ans {P.CMD_ENROLL + 1}"); s("wait 60000"); assert s.view() == "UPDATE"
    s("upd -1"); assert s.view() == "HOME"
    # Erneutes Koppeln beendet die Kalibrierung, die dieselbe Taste vorher gestartet hat.
    s(f"ans {P.CMD_CALIBRATE}"); assert s.view() == "CAL"
    s("pair -1"); assert s.view() == "PAIR"; fits("58de_repair")
    s("pair 123456"); s("pair -2"); assert s.view() == "HOME"

    for f in P.item_frames(P.setting_item(P.SETTINGS["lang"]["id"]), 1)[0]:
        s(f"ans {f}")
    s(f"ans {P.CMD_HASH}")
    s("upd 0"); s("upd 60"); fits("55en_update"); s("upd -1")
    s("pair -1"); fits("58en_repair"); s("pair -2")
    s("unpair"); assert s.view() == "BOOT"; s("tap 100 100"); s("wait 60000"); assert s.view() == "BOOT"
    s("start 0"); assert s.view() == "BOOT"; s("join"); s(f"ans {P.CMD_HELLO}"); s("wait 9000"); assert s.view() == "HOME"
    s("start 0"); s("wifi"); fits("53en_boot")
    s("net 0 1"); fits("54en_help")
    s("guard 1"); fits("59en_guarded"); s("rescue"); fits("60en_rescue")
    s("again"); fits("61en_guarded_setup")
    # Entkoppeln löscht das eigene Passwort und erneuert das angezeigte.
    s("guard 0"); _, fresh, shown = s("ap")[0].split(); assert fresh == shown and fresh != pw
    s("guard 1"); assert s("ap") == ["ap - -"]
    s("start 0"); s("wifi"); s("again"); assert s.view() == "BOOT"
    screens("en")


def codes(binary, shots):
    """Weitere Codes und Vorwahlen ab 0.14.0."""
    s = Sim(binary)
    items = P.default_items()
    tid = lambda k: P.TEXTS[k]["id"]

    def put(key, value):
        item = P.text_item(P.INTERNAL[key] if key in P.INTERNAL else tid(key)) if isinstance(value, str) \
            else P.setting_item(P.SETTINGS[key]["id"])
        frames, crc = P.item_frames(item, value)
        for f in frames:
            s(f"ans {f}")
        assert s.last() == ("ack", (item, crc)), (key, s.up[-3:])
        items[item] = value

    def press(i=0):
        _, x, y, w, h = s(f"box {i}")[0].split()
        s(f"tap {int(x) + int(w) // 2} {int(y) + int(h) // 2}")

    def fits(name):
        s("wait 700")
        if shots: s(f"shot {shots}/{name}.ppm")
        assert s("cut") == ["cut 0"], name

    def ups(n):
        s("wait 2000")
        return [u for u in map(P.parse_uplink, s.up[n:]) if u]

    def set_code(k, owner, pin):
        n = len(s.up)
        s(f"ans {P.code_command(P.CODE_OWNER, k, owner)}")
        s.set_pin(P.USERS + k, pin)
        return ups(n)

    def enter(pin):
        press(); s(f"code {pin}")
        return s.state()[2]

    def done():
        s("wait 6000"); assert s.view() == "HOME"

    s("cal"); s("wait 1500")
    put("attempts", 10); put("user2", "Benutzer")
    # Ohne Besitzer wird kein Code angenommen.
    assert ("nack", P.PIN_ITEM + P.USERS + 1) in s.set_pin(P.USERS + 1, "482913")
    # Der erste Code erzeugt das Salz, das spätere PINs übernehmen.
    out = set_code(1, 2, "482913")
    assert ("ack", (P.PIN_ITEM + P.USERS + 1, 0)) in out
    stock = {1: next(v[1:] for k, v in out if k == "code")}
    assert stock[1][0] == 2 and ("stock", P.stock({}, 0, stock)) in out
    assert ("ack", (P.PIN_ITEM + 2, 0)) in s.set_pin(2, "135790")
    assert ("nack", P.PIN_ITEM + P.USERS + 2) in set_code(2, 3, "135790")
    assert ("nack", P.PIN_ITEM + 3) in s.set_pin(3, "482913")
    n = len(s.up)
    s(f"ans {P.code_command(P.CODE_LOCAL, 20, 2)}"); assert s.view() == "PINSET"
    s("code 2468"); s("code 2468")
    stock[20] = next(v[1:] for k, v in ups(n) if k == "code"); done()
    s("boot"); s("wait 500")
    n = len(s.up); s(f"ans {P.CMD_STATUS}"); assert ("stock", P.stock({}, 2, stock)) in ups(n)

    req = enter("482913")
    assert P.request_number(req) == req and P.decode_request(req) == (0, 0, "pin", "access") and P.request_extra(req) == (1, -1)
    assert "grant" in s(f"ans {P.grant(req)}") and s.view() == "GOOD"; done()
    req = enter("2468")
    assert P.request_extra(req) == (20, -1)
    assert "grant" not in s(f"ans {P.grant(req, P.PREFIXES)}") and s.view() == "GOOD"; done()
    req = enter("2468"); s(f"ans {P.deny(req, 'code_blocked')}"); assert s.state()[1] == tid("disabled"); done()
    # Ohne eingerichtete Vorwahlen bleibt alles wie bisher.
    assert not enter("24680") and s.state()[1] == tid("badpin"); done()

    put("prefix0", 0b111)
    for d, name in ((0, "Alles"), (1, "Haustür"), (2, "Gartentor")):
        put(f"prefix{d}", name)
    put("noprefix", "Geht nicht")
    s(f"ans {P.CMD_HASH}"); assert s.last() == ("hash", P.config_hash(items))
    s("boot"); s("wait 500"); assert s.state()[4] == P.config_hash(items)
    req = enter("135790"); assert P.decode_request(req) == (2, 0, "pin", "access") and not P.extended(req)
    s(f"ans {req}"); done()
    req = enter("2135790")
    assert P.decode_request(req) == (2, 0, "pin", "access") and P.request_extra(req) == (0, 2) and not P.two_factor(req)
    s(f"ans {P.menu_grant(req, 7)}"); assert s.view() == "NOTICE"
    assert "grant" not in s(f"ans {P.grant(req, 2)}") and s.view() == "GOOD"; fits("60prefix"); done()
    req = enter("02468"); assert P.request_extra(req) == (20, 0)
    s(f"ans {P.deny(req, 'no_prefix')}"); assert s.state()[1] == tid("noprefix"); fits("61noprefix"); done()
    req = enter("9135790"); assert P.request_extra(req) == (0, 9)
    s(f"ans {P.deny(req)}"); assert s.state()[1] == tid("noaccess"); done()
    assert not enter("2999999") and s.state()[1] == tid("badpin"); done()
    press(); s("code 12345678"); assert not s.state()[2]; done()

    put("prefix_hint", 1)
    press(); fits("62hint"); s("tap 45 131"); assert s("redraw") == ["redraw 0 0"]; s("tap 20 20")
    put("prefix0", 1023); press(); fits("63hint_all"); s("tap 20 20"); put("prefix0", 7)

    # Anmeldung am Menü
    put("light_login", 1)
    press(1); s("code 482913"); req = s.state()[2]
    assert P.decode_request(req) == (0, 0, "pin", "menu")
    s(f"ans {req}"); assert s.view() == "NOTICE"
    s(f"ans {P.menu_grant(req, 2)}"); assert s.view() == "LIGHT"; s("tap 20 20")
    press(1); s("code 12468"); assert not s.state()[2]; done()
    put("light_login", 0)

    # Schlüssel und PIN mit Vorwahl
    s(f"ans {P.CMD_ENROLL + 2}"); s("card A"); done()
    put("twofa0", 2)
    s("card A"); s("code 1482913"); assert s.state()[1] == tid("badpin"); done()
    s("card A"); s("code 1135790"); req = s.state()[2]
    assert P.two_factor(req) and P.decode_request(req) == (2, 1, "pin", "access") and P.request_extra(req) == (0, 1)
    s("wait 10500"); assert s.state()[1] == tid("noha"); done()
    s("card A"); s("code 1135790"); s(f"ans {P.grant(s.state()[2], 1)}"); assert s.view() == "GOOD"; done()
    put("twofa0", 0)

    # Löschen
    n = len(s.up); s(f"ans {P.CMD_DEL_CODE + 1}")
    assert ("code", (1, 0, 0)) in ups(n)
    s(f"ans {P.CMD_GET_CODE + 20}"); assert s.last() == ("code", (20, *stock[20]))
    assert not enter("482913"); done()
    put("noprefix", ""); put("lang", 1)
    req = enter("12468"); s(f"ans {P.deny(req, 'unknown_prefix')}"); fits("64en_noprefix"); done()


def plus(binary, shots):
    """Funktionen ab 0.15.0."""
    s = Sim(binary)
    items = P.default_items()
    tid = lambda k: P.TEXTS[k]["id"]

    def send(item, value, acked=False):
        frames, crc = P.item_frames(item, value, 5, acked)
        for f in frames:
            assert 0 < f <= 16000000
            s(f"ans {f}")
            if acked and f != frames[-1]:
                assert s.last() == ("echo", P.echo_for(f))
        assert s.last() == ("ack", (item, crc)), (item, s.up[-3:])
        items[item] = value

    def put(key, value, acked=False):
        send(P.text_item(P.INTERNAL[key] if key in P.INTERNAL else tid(key)) if isinstance(value, str)
             else P.setting_item(P.SETTINGS[key]["id"]), value, acked)

    def press(i=0):
        _, x, y, w, h = s(f"box {i}")[0].split()
        s(f"tap {int(x) + int(w) // 2} {int(y) + int(h) // 2}")

    def row(i):
        s.raw(f"tap 120 {(66 + 64 * i + 28) if SMALL else (70 + 72 * i + 30)}")

    def bottom(x=120):
        s.raw(f"tap {x} {285 if SMALL else 320}")

    def fits(name):
        s("wait 700")
        if shots: s(f"shot {shots}/{name}.ppm")
        assert s("cut") == ["cut 0"], name
        assert int(s("ops")[0].split()[1]) < 100, name

    def ups(n):
        s("wait 2000")
        return [u for u in map(P.parse_uplink, s.up[n:]) if u]

    def card(c="A"):
        s(f"card {c}")
        return s.state()[2]

    def done():
        s("wait 6000"); assert s.view() == "HOME"

    s("cal"); s("wait 1500")
    # Neue Einträge
    put("choose", "Wohin?", True); put("chan9", "Neun"); put("icon9", 7)
    frames, _ = P.item_frames(P.text_item(tid("failed")), "Hallo", 3)
    s(f"ans {frames[0]}"); s(f"ans {frames[-1]}"); assert s.last() == ("nack", P.text_item(tid("failed")))
    s(f"ans {P._ext(1, 32 << 12 | 5)}"); assert s.last() == ("nack", P.setting_item(P.SETTINGS["strong_pin"]["id"]))
    s(f"ans {P.CMD_HASH}"); assert s.last() == ("hash", P.config_hash(items))
    s("boot"); s("wait 500"); assert s.state()[4] == P.config_hash(items)
    put("choose", "")

    # Einfache PINs
    for pin in ("0000", "1234", "9876", "1212", "000000", "123456", "121212", "123123", "654321"):
        assert P.weak_pin(pin) and ("nack", P.PIN_ITEM + 1) in s.set_pin(1, pin), pin
    assert not any(map(P.weak_pin, ("1357", "2468", "135790", "1122", "123124")))
    s(f"ans {P.CMD_PIN + 1}"); s("code 1234"); assert s.state()[1] == tid("weakpin"); fits("70weak")
    s("wait 4000"); assert s.view() == "PINSET"; s(f"ans {P.CMD_CANCEL}")
    put("strong_pin", 0); assert ("ack", (P.PIN_ITEM + 2, 0)) in s.set_pin(2, "1234")
    put("strong_pin", 1); assert ("ack", (P.PIN_ITEM + 1, 0)) in s.set_pin(1, "135790")
    press(); s("code 1234"); assert "grant" in s(f"ans {s.state()[2]}"); done()

    # Schlüssel umhängen und eigener Zugang
    s(f"ans {P.CMD_ENROLL + 2}"); s("card A"); done()
    n = len(s.up); s(f"ans {P.code_command(P.MOVE_TAG, 1, 1)}")
    assert [v[1] for k, v in ups(n) if k == "tag"] == [1]
    req = card(); assert P.decode_request(req) == (1, 1, "rfid", "access")
    assert "grant" not in s(f"ans {P.grant(req, 2)}") and s.view() == "GOOD"
    s(f"ans {P.CMD_FAILED}"); assert s.state()[1] == tid("failed"); fits("71failed"); done()
    for reason, key in (("early", "early"), ("refused", "refused"), ("noanswer", "noanswer"), ("no_prefix", "noprefix")):
        req = card(); s(f"ans {P.deny(req, reason, True)}"); assert s.state()[1] == tid(key); fits(f"72{key}"); done()

    # Auswahl
    put("prefix0", 0b1111110)
    for d, name in ((1, "Haustür"), (2, "Gartentor"), (3, "Garage"), (4, "Keller")):
        put(f"prefix{d}", name)
    req = card(); s(f"ans {P.choose(req, [-1, 1, 2, 3])}"); assert s.view() == "CHOOSE"; fits("73choose")
    s("card A"); assert s.view() == "CHOOSE"
    row(2); pick = s.state()[2]
    assert P.request_number(pick) == pick and P.decode_pick(pick) == (2, req % P.PICK_TOKEN)
    assert "grant" not in s(f"ans {P.grant(pick, 2)}") and s.view() == "GOOD"; fits("74chosen"); done()
    req = card(); s(f"ans {P.choose(req, [-1, 1, 2, 3, 4, 10])}"); fits("75choose_more")
    bottom(); row(2); pick = s.state()[2]; assert P.decode_pick(pick)[0] == 10
    s(f"ans {P.deny(pick, 'time', True)}"); assert s.state()[1] == tid("outtime"); done()
    req = card(); s(f"ans {P.choose(req, [-1, 1])}"); row(0)
    assert "grant" in s(f"ans {P.grant(s.state()[2])}"); done()
    req = card(); s(f"ans {P.choose(req, [-1, 1])}"); s("wait 21000"); assert s.view() == "HOME"

    # Freigabe am Handy
    req = card(); s(f"ans {P.hold(req, 60)}"); assert s.state()[1] == tid("approve")
    assert s("left") == ["left 60"]; fits("76approve"); assert s("frames 2000")[-1:] == ["frames 0"]
    s("wait 40000"); assert s.state()[2] == req
    s(f"ans {P.wait_more(req)}"); assert s.state()[1] == tid("checking")
    s("wait 12000"); assert "grant" in s(f"ans {req}"); done()
    req = card(); s(f"ans {P.hold(req, 30)}"); n = len(s.up); bottom()
    assert s.view() == "HOME" and ("event", "cancelled") in ups(n)
    req = card(); s(f"ans {P.hold(req, 15)}"); s("wait 24000"); assert s.state()[1] == tid("noanswer"); done()
    req = card(); s("wait 10500"); assert s.state()[1] == tid("noha"); done()

    # Weitere Kanäle
    for k in range(4, 10):
        put(f"show{k}", 1)
    put("chan4", "Flur"); put("chan5", "Alarm"); put("keep0", 16); put("trigger6", 1)
    press(1); fits("77pages"); bottom(190); fits("78page2")
    n = len(s.up); row(0); row(1); row(2)
    assert ups(n) == [("channel", (3, True)), ("channel", (4, True)), ("channel", (5, True))]
    n = len(s.up); bottom(60); assert ups(n) == [("channel", (3, False))]
    s(f"ans {P.CHAN_SET + 2 * 8 + 1}"); bottom(190); n = len(s.up); row(2)
    assert ups(n) == [("channel", (8, False))]; s("tap 20 20")

    # Schlüssel und PIN für das Menü
    put("light_login", 1); put("twofa_menu0", 1)
    req = card(); assert P.decode_request(req)[2] == "rfid"; s(f"ans {req}"); done()
    press(1); s("card A"); assert s.view() == "ENTER"; s("code 135790"); req = s.state()[2]
    assert P.two_factor(req) and P.decode_request(req) == (1, 1, "pin", "menu")
    s(f"ans {P.menu_grant(req, 1 | 256)}"); assert s.view() == "LIGHT"; fits("79menu")
    n = len(s.up); row(1); assert ups(n) == [("channel", (8, True))]; s("tap 20 20")
    press(1); s("code 135790"); s("wait 10500"); assert s.state()[1] == tid("noaccess"); done()
    put("light_login", 0)

    put("lang", 1)
    req = card(); s(f"ans {P.choose(req, [-1, 10])}"); fits("80en_choose"); row(0)
    s(f"ans {P.hold(s.state()[2], 120)}"); fits("81en_approve")
    s(f"ans {P.deny(s.state()[2], 'noanswer', True)}"); fits("82en_noanswer"); done()
    for reason in ("early", "refused", "failed"):
        req = card(); s(f"ans {P.deny(req, reason, True)}"); fits(f"83en_{reason}"); done()
    s(f"ans {P.CMD_PIN + 1}"); s("code 1111"); fits("84en_weak"); s("wait 4000"); s(f"ans {P.CMD_CANCEL}")
    press(1); fits("85en_pages")
    s("tap 20 20"); s(f"ans {P.CMD_STATE}"); req = card(); n = len(s.up); s(f"ans {P.choose(req, [-1, 1])}")
    assert ("state", "check") in ups(n)


def grid(binary, shots):
    """Eigenes Raster auf der Startseite (ab 0.16.0)."""
    s = Sim(binary)
    items = P.default_items()
    tid = lambda k: P.TEXTS[k]["id"]
    K = {k: n for n, k in enumerate(P.TILE_KINDS, 1)}
    rows = 4

    def send(item, value, acked=False):
        frames, crc = P.item_frames(item, value, 7, acked)
        for f in frames:
            assert 0 < f <= 16000000
            s(f"ans {f}")
            if acked and f != frames[-1]:
                assert s.last() == ("echo", P.echo_for(f))
        assert s.last() == ("ack", (item, crc)), (item, s.up[-3:])
        if not P.volatile(item):
            items[item] = value

    def put(key, value, acked=False):
        send(P.text_item(P.INTERNAL[key] if key in P.INTERNAL else tid(key)) if isinstance(value, str)
             else P.setting_item(P.SETTINGS[key]["id"]), value, acked)

    def layout(*tiles):
        for k in range(P.TILES):
            code = 0
            if k < len(tiles):
                what, *rest = tiles[k]
                code = P.tile_code(K.get(what, what), *rest)
            if items[P.setting_item(P.SETTINGS[f"tile{k}"]["id"])] != code:
                put(f"tile{k}", code)

    def tap(x, y):
        h = ((320 if SMALL else 360) - 38 - 8 - (rows - 1) * 6) // rows
        return s.raw(f"tap {10 + x * 113 + 50} {8 + y * (h + 6) + h // 2}")

    def fits(name):
        s("wait 700")
        assert s("same") == ["same 1"], name
        s(f"ans {P.CMD_WAKE}")
        if shots: s(f"shot {shots}/{name}.ppm")
        assert s("cut") == ["cut 0"], name
        assert int(s("ops")[0].split()[1]) < 100, name
        assert s("same") == ["same 1"], name

    def ups(n):
        s("wait 1500")
        return [u for u in map(P.parse_uplink, s.up[n:]) if u]

    def ask(i):
        n = len(s.up); s("card A"); req = s.state()[2]
        assert P.decode_request(req) == (1, 1, "rfid", "menu")
        assert ups(n) == [("tile_ask", (i, req % P.ASK_TOKEN))] and s.up[-1] == req
        return req

    C, S = P.TILE_CHAN, P.TILE_SENSOR
    s("cal"); s("wait 1500")
    s.set_pin(1, "135790"); s(f"ans {P.CMD_ENROLL + 1}"); s("card A"); s("wait 6000")
    put("layout", P.GRID); fits("90grid_default")
    tap(0, 1); assert s.view() == "ENTER"; s("tap 20 20")
    tap(1, 2); assert s.view() == "LIGHT"; s("tap 20 20")
    assert "bell 1" in tap(1, 3); s("ans 1"); s("wait 5000")

    # Übertragung und Speicher
    put("sensor1", "Außen", True); put("sensor2", "Briefkasten"); put("sensor8", "Acht")
    frames, _ = P.item_frames(P.GRID_TEXT, "Hallo", 3)
    s(f"ans {frames[0]}"); s(f"ans {frames[-1]}"); assert s.last() == ("nack", P.GRID_TEXT)
    s(f"ans {P.GRID_DOWN + (17 << 12 | 5)}"); assert s.last() == ("nack", P.GRID_SETTING + 1)
    for k, (name, icon) in enumerate((("Hoflicht", 0), ("Garage", 3), ("Gute Nacht", 4), ("Musik", 5), ("Tor", 2)), 1):
        put(f"chan{k}", name); put(f"icon{k}", icon)
    put("trigger3", 1); put("show4", 1); put("guard0", 0b10010)
    layout(("title", 0, 0, 2, 1), ("clock", 0, 1, 1, 1), ("weather", 1, 1, 1, 1), (C, 0, 2, 1, 1), (C + 1, 1, 2, 1, 1),
           ("pin", 0, 3, 1, 1, True), ("bell", 1, 3, 1, 1))
    s(f"ans {P.CMD_HASH}"); assert s.last() == ("hash", P.config_hash(items))
    s("boot"); s("wait 500"); assert s.state()[4] == P.config_hash(items)
    fits("91grid_empty")
    s(f"ans {P.clock_frame(datetime(2026, 1, 1, 8, 5, 58))}"); s(f"ans {P.weather_frame('partlycloudy', 12)}")
    assert "lamps 1" in tap(0, 2); fits("92grid")
    assert s("frames 2000")[-1:] == ["frames 0"]

    # Geschützte Kachel
    assert not any(o.startswith("lamps") for o in tap(1, 2)) and s.view() == "ENTER"; fits("93grid_login")
    req = ask(1); n = len(s.up)
    assert not any(o.startswith("lamps") for o in s(f"ans {P.menu_grant(req, 2)}"))
    assert s.view() == "HOME" and s.state()[3] == 0 and ups(n) == [("tile", (1, True))]
    tap(1, 2); req = ask(1); n = len(s.up); s(f"ans {P.menu_grant(req, 1)}")
    assert s.state()[1] == tid("noaccess") and ups(n) == []; s("wait 5000")
    tap(1, 2); n = len(s.up); s("code 135790"); req = s.state()[2]
    assert ups(n) == [("tile_ask", (1, req % P.ASK_TOKEN))] and s.up[-1] == req
    s(f"ans {P.deny(req)}"); s("wait 5000")
    # Nach einem Abbruch öffnet der Schlüssel wieder gewöhnlich.
    tap(1, 2); s("tap 20 20"); n = len(s.up); s("card A"); req = s.state()[2]
    assert P.decode_request(req)[3] == "access" and ups(n) == [] and "grant" in s(f"ans {req}"); s("wait 6000")

    # Im Menü gilt derselbe Schutz.
    layout(("menu", 0, 0, 2, 1), (C + 3, 0, 1, 2, 1), (C + 2, 0, 2, 2, 1), (S, 0, 3, 1, 1), (S + 1, 1, 3, 1, 1))
    put("show_sky", 0); s("lamps 3")
    tap(0, 0); assert s.view() == "LIGHT"
    assert "lamps 2" in s.raw(f"tap 120 {285 if SMALL else 320}") + s("wait 100")
    s.raw(f"tap 120 {158 if SMALL else 172}"); assert s.view() == "ENTER"; s("tap 20 20")
    n = len(s.up); tap(1, 1); assert ups(n) == [("channel", (3, True))]
    tap(0, 2); s("wait 2000"); assert s("same") == ["same 1"]
    send(P.GRID_VALUE, "12,5 °C", True); send(P.GRID_VALUE + 1, "Leer"); fits("94grid_wide")
    assert s.state()[4] == P.config_hash(items)
    send(P.GRID_VALUE, ""); send(P.GRID_VALUE, "-3 °C")
    s(f"ans {P.CMD_FRESH}")

    layout(("title", 0, 0, 1, 1), (C + 4, 1, 0, 1, 2), (C + 1, 0, 1, 1, 1), (C + 2, 0, 2, 1, 2), ("clock", 1, 2, 1, 1, True), ("weather", 1, 3, 1, 1, True))
    put("brand_sub", "Hallo"); fits("95grid_tall")
    layout(("title", 0, 0, 2, 2), (S, 0, 2, 2, 1), (C + 1, 0, 3, 2, 1)); fits("96grid_title")
    layout((S, 0, 0, 2, 2), ("weather", 0, 2, 2, 1), ("clock", 0, 3, 2, 1)); fits("97grid_sensor")
    s(f"ans {P.date_frame(datetime(2026, 1, 1, 8, 5))}")
    layout((P.INFO_WHAT[6], 0, 0, 2, 2), (P.INFO_WHAT[0], 0, 2, 1, 1), (P.INFO_WHAT[3], 1, 2, 1, 1), ("pin", 0, 3, 2, 1))
    fits("97grid_info")
    layout((P.INFO_WHAT[6], 0, 0, 2, 1), (P.INFO_WHAT[4], 0, 1, 1, 2), (P.INFO_WHAT[1], 1, 1, 1, 1), ("bell", 1, 2, 1, 2))
    fits("97grid_info_parts")
    layout(("bell", 0, 0, 2, 2, True), ("pin", 0, 2, 1, 2), ("menu", 1, 2, 1, 2)); fits("98grid_big")
    layout((C, 0, 0, 1, 1), (C + 1, 1, 0, 1, 1), ("pin", 0, 1, 1, 1, True), ("bell", 1, 1, 2, 1), (C + 2, 0, 3, 2, 1))
    put("round0", 0b11111); put("chan1", "Hoflicht"); fits("98grid_round"); put("round0", 0)
    layout(("clock", 0, 0, 1, 1), ("weather", 1, 0, 1, 1), ("pin", 0, 1, 1, 2), ("bell", 1, 1, 1, 2), (C, 0, 3, 2, 1))
    put("mini0", 0b11); fits("98grid_mini"); put("mini0", 0)
    layout((P.INFO_WHAT[6], 0, 0, 2, 1), ("pin", 0, 1, 1, 2), ("bell", 1, 1, 1, 2), (C, 0, 3, 2, 1))
    put("mini0", 1); fits("98grid_mini_info"); put("mini0", 0)
    layout((C + 2, 0, 0, 1, 1), (C + 4, 1, 0, 1, 1), (C + 3, 0, 1, 2, 1), ("pin", 0, 2, 2, 1, True), ("bell", 0, 3, 2, 1))
    put("guard0", 0b10110); fits("99grid_rows")
    if not SMALL:
        rows = 5; put("grid5", 1)
        layout(*[(C + (k % 5), k % 2, k // 2, 1, 1) for k in range(6)], (S, 0, 3, 1, 1), ("clock", 1, 3, 1, 1), ("weather", 0, 4, 1, 1), ("bell", 1, 4, 1, 1))
        fits("99grid_five"); assert "bell 1" in tap(1, 4); s("ans 1"); s("wait 5000")
        layout(*[(C + (k % 5), k % 2, k // 2, 1, 1) for k in range(10)]); fits("99grid_full")


def readiness(binary):
    """Rückmeldung, ob das Gerät bereit ist (ab 0.14.1)."""
    s = Sim(binary)

    def got(cmd, wait=1500):
        n = len(s.up); s(cmd); s(f"wait {wait}")
        return [u for u in map(P.parse_uplink, s.up[n:]) if u and u[0] in ("state", "taken", "refused")]

    def set_pin(slot, pin):
        n = len(s.up); s.set_pin(slot, pin); s("wait 1500")
        return [P.parse_uplink(u) for u in s.up[n:]]

    def press(i):
        _, x, y, w, h = s(f"box {i}")[0].split()
        return got(f"tap {int(x) + int(w) // 2} {int(y) + int(h) // 2}")

    s("cal"); s("wait 1500")
    # Ohne Nachfrage bleibt es beim bisherigen Verhalten.
    assert got(f"ans {P.CMD_ENROLL + 1}") == [] and got(f"ans {P.CMD_IDENT}") == []
    s(f"ans {P.CMD_CANCEL}")
    assert got(f"ans {P.CMD_STATE}") == [("state", "ready")]
    assert got(f"ans {P.CMD_STATE}") == [("state", "ready")]
    assert got(f"ans {P.CMD_ENROLL + 1}") == [("taken", "learn")]
    for cmd in (P.CMD_IDENT, P.CMD_ENROLL + 2, P.CMD_PIN + 1, P.code_command(P.CODE_LOCAL, 1, 1)):
        assert got(f"ans {cmd}") == [("refused", "learn")], cmd
    assert set_pin(1, "135790")[1:] == [("refused", "learn"), ("nack", P.PIN_ITEM + 1)]
    assert got(f"ans {P.CMD_CANCEL}") == [("state", "ready")]
    # Nach dem Anlernen folgt eine kurze Meldung, danach ist das Gerät wieder bereit.
    s(f"ans {P.CMD_ENROLL + 1}")
    assert got("card A") == [("state", "notice")]
    assert got(f"ans {P.CMD_IDENT}") == [("refused", "notice")]
    assert got("wait 3000") == [("state", "ready")]
    assert got(f"ans {P.CMD_IDENT}") == [("state", "ident")]
    assert got(f"ans {P.CMD_ENROLL + 1}") == [("refused", "ident")]
    assert got(f"ans {P.CMD_CANCEL}") == [("state", "ready")]
    assert got(f"ans {P.code_command(P.CODE_LOCAL, 1, 1)}") == [("taken", "pinset")]
    assert got(f"ans {P.CMD_CANCEL}") == [("state", "ready")]
    assert got(f"ans {P.CMD_PIN + 1}") == [("taken", "pinset")]
    s("code 135790"); assert got("code 135791") == []
    assert got(f"ans {P.CMD_CANCEL}") == [("state", "ready")] and s.view() == "HOME"
    out = set_pin(1, "135790")
    assert ("ack", (P.PIN_ITEM + 1, 0)) in out and [v for k, v in out if k == "state"] in ([], ["check", "ready"]), out
    assert got(f"ans {P.CMD_STATE}") == [("state", "ready")]
    assert press(0) == [("state", "enter")]; s("tap 20 20")
    assert press(1) == [("state", "menu")]; s("tap 20 20")
    assert press(2) == [("state", "ring")]
    assert got("ans 1") == [("state", "notice")]; s("wait 4000")
    s("card A"); req = s.state()[2]
    assert got(f"ans {req}") == [("state", "notice")]
    assert got("wait 4000") == [("state", "ready")]
    # Eine Nachricht aus Home Assistant hält keinen Befehl auf.
    for f in P.item_frames(P.MSG_BODY, "Hallo")[0]:
        s(f"ans {f}")
    assert got(f"ans {P.message_frame(30)}") == [] and s.view() == "NOTICE"
    assert ("ack", (P.PIN_ITEM + 2, 0)) in set_pin(2, "246802")
    assert got(f"ans {P.CMD_CALIBRATE}") == [("state", "calibrate")]
    assert got(f"ans {P.CMD_IDENT}") == [("refused", "calibrate")]
    assert got("cal") == [("state", "ready")]
    assert got("pair -1") == [("state", "other")]
    assert got("pair -2") == [("state", "ready")]
    s("start 1"); assert s.view() == "BOOT"
    assert got(f"ans {P.CMD_STATE}", 100) == [("state", "ready")]


def hardware(binary):
    """Einstellbare Hardware ab 0.15.1."""
    import importlib, types
    pkg = types.ModuleType("tp"); pkg.__path__ = [str(ROOT / "custom_components/tuerpanel")]; sys.modules["tp"] = pkg
    H = importlib.import_module("tp.hardware")
    s = Sim(binary)

    def got(cmd, wait=1500):
        n = len(s.up); out = s(cmd) + s(f"wait {wait}")
        return [u for u in map(P.parse_uplink, s.up[n:]) if u], out

    def ask(*frames, wait=1500):
        ups, out = [], []
        for f in frames:
            a, b = got(f"ans {f}", 0); ups += a; out += b
        a, b = got("wait 0", wait)
        return ups + a, out + b

    def one(kind, *frames, wait=1500):
        return [v for k, v in ask(*frames, wait=wait)[0] if k == kind][-1]

    def press(i):
        _, x, y, w, h = s(f"box {i}")[0].split()
        return s(f"tap {int(x) + int(w) // 2} {int(y) + int(h) // 2}")

    def commit(old, new, crc=None):
        fr = H.frames(H.encode(old), H.encode(new))
        if crc is not None: fr[-1] = P.hw_commit(crc)
        ups, out = ask(P.hw_command("begin"), *fr, wait=3000)
        return [v for k, v in ups if k == "hw_result"][0], out

    def head():
        return one("hw_head", P.hw_command("head"))

    def dump():
        ups, _ = ask(P.hw_command("dump"), wait=8000)
        words = [0] * P.HW_WORDS
        for k, v in ups:
            if k == "hw_word": words[v[0]] = v[1]
        assert H.crc(words) == [v for k, v in ups if k == "hw_head"][0][2]
        return H.decode(words)

    assert s("decode") == ["decode 1"]
    for b in range(len(H.BOARDS)):
        s(f"board {b}")
        assert head() == (b, False, H.crc(H.encode(H.defaults(b))))
    B = 2; s(f"board {B}"); s("cal"); s("wait 1500")
    base = H.defaults(B)
    assert commit(base, base)[0] == "same"
    new = H.defaults(B)
    new["pins"].update(sda=21, scl=47)
    new["parts"] = [H.part("button", 42, role=1), H.part("relay", 41, role=1), H.part("relay", 40, True, param=2),
                    H.part("ws2812", 39, role=2, param=30), H.part("bme280"), H.part("analog", 4)]
    assert H.validate(B, new) == new and H.rewired(new, base)
    assert commit(base, new, crc=1)[0] == "crc"
    # Das Gerät lehnt dieselben Fehler ab wie die Integration.
    for bad in (H.part("relay", 12), H.part("relay", 42), H.part("analog", 38), H.part("bme280"), H.part("ws2812", 38), H.part("relay", 38, param=61)):
        x = H.decode(H.encode(new)); x["parts"][5] = bad
        try: H.validate(B, x); raise AssertionError(bad)
        except H.Invalid: pass
        assert commit(base, x)[0] == "invalid", bad
    s(f"ans {P.CMD_PIN + 1}"); assert commit(base, new)[0] == "busy"; s(f"ans {P.CMD_CANCEL}")
    r, out = commit(base, new)
    assert r == "ok" and "reboot" in out
    crc = H.crc(H.encode(new))
    assert head() == (B, True, crc) and dump() == new
    # Bis zur Bestätigung bleibt alles aus.
    assert one("hw_value", P.hw_set(1, 1)) == (1, 0, 0)
    assert "bell 1" not in s("pin 42 0") + s("pin 42 1")
    ups, out = ask(P.hw_command("release"), wait=6000)
    assert ("hw_head", (B, False, crc)) in ups
    vals = {(v[0], v[1]): H.decode_value(new["parts"][v[0]], v[1], v[2]) for k, v in ups if k == "hw_value"}
    assert vals[4, 0] == 21.5 and vals[4, 1] == 48 and vals[4, 2] == 1013 and vals[5, 0] == 50 and vals[0, 0] is False, vals
    # Klingeltaste
    assert "bell 1" in s("pin 42 0"); s("pin 42 1"); s("ans 1"); s("wait 5000")
    # Kopplung in beide Richtungen
    assert "lamps 1" in ask(P.hw_set(1, 1))[1]
    assert ("hw_value", (1, 0, 0)) in got("lamps 0")[0]
    press(1); assert "out 1 1 65535" in s("tap 100 90") + s("wait 100"); s("tap 20 20")
    # Impuls
    ups, out = ask(P.hw_set(2, 1), wait=3500)
    assert [v[2] for k, v in ups if k == "hw_value"] == [1, 0]
    # LED-Streifen
    ups, out = ask(H.color_frame(new, 3, 0xF800), P.hw_set(3, 40))
    assert "out 3 40 63488" in out and "lamps 3" in out and ("hw_value", (3, 1, 0xF800 >> 3)) in ups
    # Kleine Änderungen der Messwerte warten.
    assert not got("val 4 0 816", 12000)[0] and got("val 4 0 830")[0] == [("hw_value", (4, 0, 830))]
    assert got("val 4 0 8191")[0] == [("hw_value", (4, 0, None))]
    # Eine geschützte Kachel löst den gekoppelten Ausgang erst nach der Anmeldung aus.
    def put(key, value):
        for f in P.item_frames(P.setting_item(P.SETTINGS[key]["id"]), value, 7, False)[0]: s(f"ans {f}")
    s.set_pin(1, "135790"); s("wait 1500")
    put("trigger1", 1); put("guard0", 1); put("tile0", P.tile_code(P.TILE_CHAN, 0, 0, 2, 2)); put("layout", P.GRID)
    assert not any(o.startswith("out") for o in s("tap 100 80") + s("wait 200")) and s.view() == "ENTER"
    s("code 135790"); req = s.state()[2]
    assert any(o.startswith("out 1 1") for o in s(f"ans {P.menu_grant(req, 1)}") + s("wait 200"))
    put("layout", 0); put("trigger1", 0); put("guard0", 0); put("tile0", 0); s("wait 8000")
    # Geänderte Einstellungen sperren nichts, ein anderer Pin schon.
    nxt = H.decode(H.encode(new)); nxt["parts"][2]["param"] = 5
    assert commit(new, nxt)[0] == "ok" and head()[1] is False
    # Ohne Grundausstattung
    bare = H.defaults(B); bare["pins"].update(rfid_cs=None, rfid_rst=None, pir=None, audio=None)
    assert commit(nxt, bare)[0] == "ok"
    s.sounds()
    s(f"ans {P.CMD_STATE}")
    assert one("refused", P.CMD_ENROLL + 1) == "ready" and one("refused", P.CMD_IDENT) == "ready"
    assert not one("status", P.CMD_STATUS)["reader"]
    s("pir 1"); assert not one("status", P.CMD_STATUS)["motion"]
    assert s("cut") == ["cut 0"]
    assert "bell 1" in press(2) and s.sounds() == []
    s("ans 1"); s("wait 5000")
    assert commit(bare, base)[0] == "ok" and head() == (B, False, H.crc(H.encode(base)))


if __name__ == "__main__":
    main()
    if not SMALL and len(sys.argv) == 1:
        subprocess.run([sys.executable, __file__, "--small"], check=True)
