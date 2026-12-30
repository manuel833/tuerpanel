"""Bereitet die CC0-Aufnahmen aus tools/sound_sources.json für den DFPlayer Mini auf.

Aufruf: python3 tools/import_sounds.py ORDNER   (benötigt numpy und ffmpeg)
ORDNER enthält die Originale. Dateien mit "download" werden bei Bedarf geladen, Pakete von Kenney
müssen dort als <paket>.zip liegen, zum Beispiel interface-sounds.zip. Jedes Original wird per
Prüfsumme kontrolliert. Ausgabe wie in tools/sounds.py und die Quellenliste firmware/sd-karte/QUELLEN.txt.
"""

import hashlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
import wave
import zipfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "firmware/sd-karte/mp3"
PREVIEW = ROOT / "custom_components/tuerpanel/frontend/sounds"
SR = 44100
TARGET = 10 ** (-14 / 20)  # Pegel der hörbaren Abschnitte, ähnlich den erzeugten Tönen
CEILING = 0.8


def fetch(url, path):
    if not path.exists():
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=60) as r:
            path.write_bytes(r.read())
    return path.read_bytes()


def original(e, folder):
    name = f"{e['track']:04d}"
    if "download" in e:
        ext = Path(urllib.parse.urlparse(e["download"]).path).suffix
        cached = folder / (hashlib.sha1(e["download"].encode()).hexdigest()[:12] + ext)
        data = fetch(e["download"], cached)
    else:
        pack = folder / (e["url"].rsplit("/", 1)[1] + ".zip")
        if not pack.exists():
            sys.exit(f"{pack} fehlt. Bitte von {e['url']} laden.")
        data = pack.read_bytes()
    if "file" in e:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            data = z.read(e["file"])
    if hashlib.sha256(data).hexdigest() != e["sha256"]:
        sys.exit(f"{name}: Das Original von {e['url']} hat sich geändert. Lizenz und Inhalt erneut prüfen.")
    return data


def decode(data):
    with tempfile.NamedTemporaryFile() as f:
        f.write(data); f.flush()
        # Hochpass entfernt Rumpeln, das ein kleiner Lautsprecher nicht wiedergibt.
        raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", f.name, "-af", "highpass=f=70",
                              "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype="<f4").astype(float)


def levels(x, win):
    n = max(1, len(x) // win)
    x = np.pad(x, (0, max(0, n * win - len(x))))
    return np.sqrt((x[:n * win].reshape(n, win) ** 2).mean(1))


def limit(x):
    """Senkt kurze Spitzen weich ab, damit Aufnahmen gleich laut wirken."""
    win = int(0.005 * SR)
    n = -(-len(x) // win)
    peak = np.abs(np.pad(x, (0, n * win - len(x)))).reshape(n, win).max(1)
    gain = np.minimum(1, CEILING / np.maximum(peak, 1e-9))
    held = np.array([gain[max(0, i - 2):i + 3].min() for i in range(n)])
    for i in range(1, n):
        held[i] = min(held[i], held[i - 1] + 0.04)
    smooth = np.convolve(np.pad(held, 1, mode="edge"), np.ones(3) / 3, "valid")
    return x * np.interp(np.arange(len(x)), np.arange(n) * win + win / 2, smooth)


def prepare(x, e):
    x = x[int(e.get("start", 0) * SR):int(e["end"] * SR) if "end" in e else None].copy()
    end_len, win = len(x), int(0.01 * SR)
    lv = levels(x, win)
    active = np.where(lv > lv.max() * 10 ** (-42 / 20))[0]
    a, b = max(0, active[0] - 1) * win, min(len(x), (active[-1] + 6) * win)
    x = x[a:b]
    lv = levels(x, int(0.05 * SR))
    loud = np.sqrt((lv[lv > lv.max() / 10] ** 2).mean())
    gain = min(TARGET / loud, 4 * CEILING / np.abs(x).max())
    x = limit(x * gain)
    x *= min(1, CEILING / np.abs(x).max())
    fi = min(len(x) // 4, int(0.004 * SR))
    cut = "end" in e and b == end_len
    fo = min(len(x) // 4, int((0.3 if cut else 0.03) * SR))
    x[:fi] *= np.linspace(0, 1, fi)
    x[len(x) - fo:] *= np.linspace(1, 0, fo)
    # Etwas Stille am Ende, damit sehr kurze Töne vollständig erklingen und Schleifen Luft haben.
    tail = max(0.3 - len(x) / SR, 0.25 if len(x) > SR else 0.1)
    return (np.concatenate([x, np.zeros(int(tail * SR))]) * 32767).astype("<i2")


def credits(doc):
    lines = ["Töne für das Türpanel / Sounds for the door panel", "",
             "0001-0013: Mit tools/sounds.py erzeugt. / Generated with tools/sounds.py.",
             f"Ab 0101: Aufnahmen unter CC0 1.0 ({doc['license_url']}), geprüft am {doc['checked']}.",
             f"From 0101: Recordings under CC0 1.0, checked on {doc['checked']}.",
             "Bearbeitet: Mono, gekürzt, Lautstärke angeglichen. / Edited: mono, trimmed, loudness matched.", ""]
    for g in doc["groups"]:
        lines += [f"{g['de']} / {g['en']}", ""]
        for e in doc["sounds"]:
            if e["group"] == g["key"]:
                src = e["title"] + (f" – {e['file']}" if "file" in e else "")
                lines += [f"{e['track']:04d}.mp3  {e['de']} / {e['en']}", f"          {src} ({e['author']}, {e['source']}) {e['url']}"]
        lines.append("")
    return "\n".join(lines)


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    folder = Path(sys.argv[1]); folder.mkdir(parents=True, exist_ok=True)
    doc = json.loads((ROOT / "tools/sound_sources.json").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as tmp:
        for e in doc["sounds"]:
            assert e["license"] == "CC0-1.0", e
            pcm = prepare(decode(original(e, folder)), e)
            wav = Path(tmp) / "a.wav"
            with wave.open(str(wav), "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
            mp3 = OUT / f"{e['track']:04d}.mp3"
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(wav), "-b:a", "128k",
                            "-map_metadata", "-1", "-id3v2_version", "0", str(mp3)], check=True)
            shutil.copy(mp3, PREVIEW / mp3.name)
    text = credits(doc)
    (ROOT / "firmware/sd-karte/QUELLEN.txt").write_text(text, encoding="utf-8")
    (PREVIEW / "QUELLEN.txt").write_text(text, encoding="utf-8")
    print(f"{len(doc['sounds'])} Töne in {OUT}")


if __name__ == "__main__":
    main()
