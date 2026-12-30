"""Erzeugt die mitgelieferte Tonbibliothek für den DFPlayer Mini.

Aufruf: python3 tools/sounds.py   (benötigt numpy und ffmpeg)
Ausgabe: firmware/sd-karte/mp3/NNNN.mp3 und eine Kopie für die Vorschau in der Integration.
Die Namen stehen in tools/catalog.py (SOUNDS). Die Aufnahmen ab 0101 bereitet tools/import_sounds.py auf.
"""

import shutil
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "firmware/sd-karte/mp3"
PREVIEW = ROOT / "custom_components/tuerpanel/frontend/sounds"
SR = 44100

BELL = [(1, 1, 1), (2, .5, .7), (2.76, .35, .5), (5.4, .15, .25)]
SOFT = [(1, 1, 1), (2, .25, .6), (3, .1, .4)]
MARIMBA = [(1, 1, 1), (4, .3, .3), (10, .08, .1)]
GONG = [(1, 1, 1), (1.006, .6, 1), (1.5, .4, .8), (2.1, .3, .6), (2.9, .15, .4)]


def hz(note):
    names = {"C": -9, "D": -7, "E": -5, "F": -4, "G": -2, "A": 0, "B": 2}
    semi = names[note[0]] + (1 if "#" in note else 0) + 12 * (int(note[-1]) - 4)
    return 440 * 2 ** (semi / 12)


class Mix:
    def __init__(self, seconds):
        self.buf = np.zeros(int(SR * seconds))

    def add(self, at, sig):
        i = int(at * SR)
        n = min(len(sig), len(self.buf) - i)
        self.buf[i:i + n] += sig[:n]

    def tone(self, at, note, dur=1.0, amp=1.0, parts=BELL):
        f = hz(note) if isinstance(note, str) else note
        t = np.arange(int(dur * SR)) / SR
        sig = sum(a * np.sin(2 * np.pi * f * r * t) * np.exp(-5 * t / (dur * d)) for r, a, d in parts)
        self.add(at, amp * sig * np.minimum(1, t / 0.004))

    def square(self, at, note, dur, amp=1.0, duty=0.5):
        f = hz(note) if isinstance(note, str) else note
        t = np.arange(int(dur * SR)) / SR
        sig = np.where((t * f) % 1 < duty, 1.0, -1.0)
        sig = np.convolve(sig, np.ones(6) / 6, "same")
        env = np.minimum(1, t / 0.005) * np.minimum(1, (dur - t) / 0.02)
        self.add(at, amp * 0.5 * sig * env)

    def seq(self, notes, step, dur, parts=BELL, start=0.0):
        for i, n in enumerate(notes):
            if n:
                self.tone(start + i * step, n, dur, parts=parts)

    def done(self):
        x = self.buf / np.max(np.abs(self.buf)) * 0.85
        fade = int(0.05 * SR)
        x[-fade:] *= np.linspace(1, 0, fade)
        return (x * 32767).astype("<i2")


def make():
    s = {}
    m = Mix(2.6); m.seq(["G5", "C6", "E6", "C6", "G6"], .16, 1.2, SOFT); m.seq(["E6", "G6"], .16, 1.4, SOFT, 1.0); s[1] = m
    m = Mix(1.0); m.seq(["E6", "A6"], .12, .8, SOFT); s[2] = m
    m = Mix(0.8); m.square(0, "E4", .18); m.square(.24, "C4", .35); s[3] = m
    m = Mix(3.2); m.tone(0, "E5", 2.0); m.tone(.7, "C5", 2.5); s[4] = m
    m = Mix(5.4); m.seq(["E5", "C5", "D5", "G4", None, "G4", "D5", "E5", "C5"], .45, 1.6); s[5] = m
    m = Mix(2.4); m.seq(["C5", "E5", "G5", "C6", "G5", "E5", "C5", "E5", "G5", "C6"], .14, .6, MARIMBA); s[6] = m
    m = Mix(2.2)
    for start in (0, 1.1):
        for k in range(18):
            m.tone(start + k * .04, 1250 if k % 2 else 1180, .3, .6)
    s[7] = m
    m = Mix(4.0); m.tone(0, "G3", 4.0, parts=GONG); m.tone(0, "D4", 3.0, .4, GONG); s[8] = m
    m = Mix(1.6)
    for i, n in enumerate(["C6", "E6", "G6", "C7", "G6", "C7"]):
        m.square(i * .11, n, .1 if i < 5 else .4, duty=.25)
    s[9] = m
    m = Mix(3.6)
    m.seq(["E5", "E5", "E5", None, "E5", "E5", "E5", None, "E5", "G5", "C5", "D5", "E5"], .2, .9); s[10] = m
    m = Mix(1.3); m.seq(["C6", "E6", "G6", "C7"], .08, 1.0, SOFT); s[11] = m
    m = Mix(0.9); m.square(0, 196, .25, duty=.3); m.square(.32, 147, .4, duty=.3); s[12] = m
    m = Mix(0.25); m.tone(0, 1800, .05, parts=MARIMBA); s[13] = m
    return s


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    PREVIEW.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for n, mix in make().items():
            wav = Path(tmp) / "a.wav"
            with wave.open(str(wav), "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(mix.done().tobytes())
            mp3 = OUT / f"{n:04d}.mp3"
            if n <= 3 and mp3.exists():  # vorhandene Grundtöne behalten
                shutil.copy(mp3, PREVIEW / mp3.name)
                continue
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(wav), "-b:a", "128k",
                            "-map_metadata", "-1", "-id3v2_version", "0", str(mp3)], check=True)
            shutil.copy(mp3, PREVIEW / mp3.name)
    print(f"Töne in {OUT}")


if __name__ == "__main__":
    main()
