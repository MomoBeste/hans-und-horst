"""Erzeugt einfache, lizenzfreie Comedy-Soundeffekte selbst (keine Downloads nötig)."""
import wave

import numpy as np

SR = 44100
EFFEKTE = ("badumtss", "grillen", "boing", "whoosh", "pop")


def _env(n: int, attack: float = 0.005, decay: float = 0.2) -> np.ndarray:
    t = np.arange(n) / SR
    a = np.clip(t / attack, 0, 1)
    return a * np.exp(-t / decay)


def _tom(freq: float, length: float = 0.35) -> np.ndarray:
    n = int(SR * length)
    t = np.arange(n) / SR
    f = freq * (1 + 0.6 * np.exp(-t / 0.03))
    tone = np.sin(2 * np.pi * np.cumsum(f) / SR)
    noise = np.random.default_rng(1).normal(0, 0.3, n) * np.exp(-t / 0.01)
    return (tone + noise) * _env(n, decay=0.12)


def _cymbal(length: float = 1.4) -> np.ndarray:
    n = int(SR * length)
    noise = np.random.default_rng(2).normal(0, 1, n)
    hp = np.diff(noise, prepend=0)          # hochpass-artig, zischend
    hp = np.diff(hp, prepend=0)
    return 0.35 * hp / np.abs(hp).max() * _env(n, decay=0.45)


def _place(out: np.ndarray, snd: np.ndarray, at: float) -> None:
    i = int(at * SR)
    j = min(len(out), i + len(snd))
    out[i:j] += snd[: j - i]


def make(name: str) -> np.ndarray:
    if name == "badumtss":
        out = np.zeros(int(SR * 1.9))
        _place(out, 0.9 * _tom(190), 0.0)
        _place(out, 0.9 * _tom(140), 0.17)
        _place(out, 0.7 * _tom(60, 0.5), 0.42)
        _place(out, _cymbal(), 0.42)
        return out
    if name == "grillen":
        out = np.zeros(int(SR * 2.2))
        t = np.arange(int(SR * 0.05)) / SR
        chirp = np.sin(2 * np.pi * 4300 * t) * np.sin(np.pi * t / 0.05) * (0.6 + 0.4 * np.sin(2 * np.pi * 60 * t))
        for k in range(4):
            for m in range(3):
                _place(out, 0.35 * chirp, 0.15 + k * 0.5 + m * 0.065)
        return out
    if name == "boing":
        n = int(SR * 0.7)
        t = np.arange(n) / SR
        f = 120 + 520 * (1 - np.exp(-t / 0.08)) + 40 * np.sin(2 * np.pi * 14 * t) * np.exp(-t / 0.3)
        return 0.6 * np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(n, decay=0.25)
    if name == "whoosh":
        n = int(SR * 0.45)
        t = np.arange(n) / SR
        noise = np.random.default_rng(3).normal(0, 1, n)
        k = np.ones(40) / 40
        soft = np.convolve(noise, k, mode="same")
        shape = np.sin(np.pi * t / t[-1]) ** 2
        return 0.9 * soft / np.abs(soft).max() * shape
    if name == "pop":
        n = int(SR * 0.12)
        t = np.arange(n) / SR
        f = 900 - 600 * t / t[-1]
        return 0.5 * np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(n, decay=0.04)
    raise ValueError(name)


def write(name: str, path: str) -> str:
    data = make(name)
    data = np.clip(data / max(np.abs(data).max(), 1e-6) * 0.8, -1, 1)
    pcm = (data * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    return path
