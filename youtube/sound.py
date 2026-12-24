"""
youtube/sound.py
Free, original music beds and sound effects, made from scratch in numpy.

Nothing is sampled or licensed, so there is nothing to claim or clear. The seed
picks the key, chords and pattern, so two videos don't share the same bed.
"""

from __future__ import annotations

import random
import subprocess
import wave
from pathlib import Path

import numpy as np

SR = 44100

# Chords as semitones from the root, one per bar.
PROGRESSIONS = {
    "finance": [[(0, 3, 7, 10), (8, 12, 15, 19), (3, 7, 10, 14), (10, 14, 17, 20)],
                [(0, 3, 7, 10), (5, 8, 12, 15), (8, 12, 15, 19), (7, 10, 14, 17)]],
    "tech": [[(0, 3, 7, 12), (0, 3, 8, 12), (-2, 3, 7, 10), (-2, 2, 5, 10)],
             [(0, 7, 12, 15), (-4, 3, 8, 12), (-2, 5, 10, 14), (0, 7, 12, 14)]],
    "luxury": [[(0, 3, 7, 14), (-4, 3, 8, 12), (-9, 3, 7, 10), (-2, 5, 10, 14)],
               [(0, 7, 10, 15), (5, 8, 12, 19), (-4, 3, 7, 12), (-2, 2, 5, 12)]],
}
TEMPO = {"finance": 76, "tech": 96, "luxury": 64}
ROOTS = {"finance": (45, 47, 48), "tech": (45, 43, 47), "luxury": (45, 44, 48)}


def _hz(note: float) -> float:
    return 440.0 * 2 ** ((note - 69) / 12)


def _env(n: int, a: float, d: float) -> np.ndarray:
    t = np.arange(n) / SR
    return np.minimum(1, t / max(a, 1e-4)) * np.exp(-t / d)


def _keys(f: float, n: int, bright: float = 1.0) -> np.ndarray:
    """Soft electric piano / felt piano."""
    t = np.arange(n) / SR
    y = np.sin(2 * np.pi * f * t + 0.9 * bright * np.exp(-t * 5) * np.sin(2 * np.pi * f * 2 * t))
    y += 0.25 * bright * np.sin(2 * np.pi * f * 3 * t) * np.exp(-t * 7)
    return y * _env(n, 0.006, 1.5)


def _pad(f: float, n: int) -> np.ndarray:
    t = np.arange(n) / SR
    y = sum(np.sin(2 * np.pi * f * k * (1 + d) * t + p) / k ** 1.8
            for k in (1, 2, 3, 4) for d, p in ((-0.0016, 0.3), (0.0018, 1.9)))
    fade = int(0.55 * SR)
    e = np.ones(n)
    e[:fade] = np.linspace(0, 1, fade) ** 2
    e[-fade:] = np.minimum(e[-fade:], np.linspace(1, 0, fade) ** 1.2)
    return y * e * 0.4


def _lowpass(x: np.ndarray, cut: float) -> np.ndarray:
    f = np.fft.rfft(x)
    hz = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(f / (1 + (hz / cut) ** 4), len(x))


def _reverb(x: np.ndarray, seconds: float, mix: float, seed: int) -> np.ndarray:
    """Circular, so the bed still loops without a seam."""
    n, rng = len(x), np.random.default_rng(seed)
    m = min(int(seconds * SR), n)
    ir = np.zeros(n)
    ir[:m] = rng.standard_normal(m) * np.exp(-np.arange(m) / (seconds * SR / 5))
    ir = _lowpass(ir, 3800)
    ir /= np.sqrt((ir ** 2).sum())
    return x * (1 - mix) + mix * np.fft.irfft(np.fft.rfft(x) * np.fft.rfft(ir), n)


def music_bed(channel: str, seed: int = 0) -> np.ndarray:
    """A loopable stereo bed (n, 2), peak 0.9."""
    ch = channel if channel in TEMPO else "finance"
    rng = random.Random(f"{ch}-{seed}")
    beat = 60 / (TEMPO[ch] + rng.choice((-3, 0, 3)))
    bar, root = int(beat * 4 * SR), rng.choice(ROOTS[ch])
    chords = rng.choice(PROGRESSIONS[ch]) * 2
    n = bar * len(chords)
    left, right = np.zeros(n), np.zeros(n)

    def put(x: np.ndarray, at: int, gain: float, pan: float = 0.0) -> None:
        idx = (at + np.arange(len(x))) % n
        np.add.at(left, idx, x * gain * (1 - max(pan, 0)))
        np.add.at(right, idx, x * gain * (1 + min(pan, 0)))

    noise = np.random.default_rng(seed + 11)
    b = int(beat * SR)
    pattern = rng.choice(([0, 2, 1, 3, 2, 1, 3, 2], [0, 1, 2, 3, 2, 3, 1, 2], [3, 2, 1, 2, 0, 2, 1, 2]))
    for k, chord in enumerate(chords):
        at = k * bar
        for i, st in enumerate(chord):
            put(_pad(_hz(root + 12 + st), bar + b), at, 0.16 if ch != "luxury" else 0.22, (-0.4, 0.4, -0.2, 0.2)[i % 4])
        t = np.arange(bar) / SR
        bass = np.sin(2 * np.pi * _hz(root - 12 + chord[0]) * t) * np.minimum(1, t / 0.03) * np.exp(-t / (beat * 3))
        put(bass, at, 0.42 if ch != "luxury" else 0.26)
        if ch == "finance":
            for when, vel in ((0, 0.9), (1.5, 0.55), (2.75, 0.5)):
                for i, st in enumerate(chord):
                    put(_keys(_hz(root + 12 + st), int(beat * 2.2 * SR)), at + int((when + 0.012 * i) * b), 0.12 * vel, 0.25 * (i % 2 * 2 - 1))
        elif ch == "tech":
            for s8 in range(8):
                note = root + 24 + chord[pattern[s8]]
                put(_keys(_hz(note), int(beat * 0.9 * SR), 1.5), at + s8 * b // 2, 0.105, 0.5 if s8 % 2 else -0.5)
        else:
            for when, i in ((0, 0), (1, 2), (2, 3), (3, 1 if k % 2 else 2)):
                put(_keys(_hz(root + 24 + chord[i]), int(beat * 3.5 * SR), 0.45), at + int(when * b), 0.17, 0.3 if i % 2 else -0.3)
        if ch != "luxury":
            for q in range(4):
                if q in (0, 2):                              # soft kick
                    m = int(0.24 * SR)
                    tt = np.arange(m) / SR
                    put(np.sin(2 * np.pi * (44 * tt + 5.5 * (1 - np.exp(-tt * 28)))) * np.exp(-tt * 15), at + q * b, 0.55)
                m = int(0.05 * SR)                           # hat
                h = np.diff(noise.standard_normal(m + 1)) * np.exp(-np.arange(m) / (0.010 * SR))
                put(h, at + q * b + b // 2, 0.035, 0.3)
                if q in (1, 3):                              # brushed snare
                    m = int(0.16 * SR)
                    s = _lowpass(noise.standard_normal(m), 5200) * np.exp(-np.arange(m) / (0.045 * SR))
                    put(s, at + q * b, 0.075, -0.1)
    cut = {"finance": 4200, "tech": 6500, "luxury": 5200}[ch]
    out = np.stack([_reverb(_lowpass(left, cut), 2.6, 0.30, seed + 1), _reverb(_lowpass(right, cut), 2.6, 0.30, seed + 2)], 1)
    return out / np.abs(out).max() * 0.9


# ---------------------------------------------------------------------------
# Effects
# ---------------------------------------------------------------------------

def whoosh(seconds: float = 0.42, seed: int = 0) -> np.ndarray:
    n = int(seconds * SR)
    x = np.random.default_rng(seed).standard_normal(n)
    t = np.linspace(0, 1, n)
    low, mid = _lowpass(x, 500), _lowpass(x, 2600)
    return (low * (1 - t) * 1.6 + mid * t) * np.sin(np.pi * t) ** 1.6 * 0.55


def impact() -> np.ndarray:
    n = int(0.9 * SR)
    t = np.arange(n) / SR
    boom = np.sin(2 * np.pi * (38 * t + 9 * (1 - np.exp(-t * 16)))) * np.exp(-t * 5.5)
    snap = _lowpass(np.random.default_rng(3).standard_normal(n), 3200) * np.exp(-t * 60)
    return boom * 0.95 + snap * 0.35


def tick() -> np.ndarray:
    n = int(0.05 * SR)
    t = np.arange(n) / SR
    return np.sin(2 * np.pi * 1900 * t) * np.exp(-t * 130) * 0.5


def chime() -> np.ndarray:
    n = int(0.9 * SR)
    t = np.arange(n) / SR
    return sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t * d) for f, a, d in ((1318.5, 0.5, 6), (1975.5, 0.35, 8), (2637, 0.18, 11)))


# ---------------------------------------------------------------------------
# Mix
# ---------------------------------------------------------------------------

def read_audio(path: str) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ar", str(SR), "-ac", "1", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64)


def mix(voice: np.ndarray, total: float, bed: np.ndarray | None, effects: list[tuple[float, np.ndarray, float]],
        out_wav: str, bed_db: float = -21.0) -> str:
    """Voice on top; the bed sits under it and dips while someone is speaking."""
    n = int(total * SR)
    v = np.zeros(n)
    v[:min(n, len(voice))] = voice[:n]
    peak = np.abs(v).max() or 1.0
    v = v / peak * 0.80
    stereo = np.stack([v, v], 1)
    if bed is not None:
        b = np.resize(bed, (n, 2)) if len(bed) < n else bed[:n]
        if len(bed) < n:
            b = np.concatenate([bed] * (n // len(bed) + 1))[:n]
        hop = SR // 50
        level = np.sqrt(np.convolve(v ** 2, np.ones(hop) / hop, "same"))
        k = int(0.18 * SR)
        duck = np.convolve((level > 0.02).astype(float), np.ones(k) / k, "same")
        speech = np.sqrt((v[level > 0.02] ** 2).mean()) if (level > 0.02).any() else 0.1
        gain = speech * 10 ** (bed_db / 20) / np.sqrt((b ** 2).mean())
        g = gain * (1.7 - 0.7 * duck)
        fade = np.minimum(1, (n - np.arange(n)) / (0.35 * SR))
        stereo += b * (g * fade)[:, None]
    for at, fx, vol in effects:
        i = int(at * SR)
        if i >= n or i < 0:
            continue
        m = min(len(fx), n - i)
        stereo[i:i + m] += (fx[:m] * vol)[:, None]
    stereo = np.tanh(stereo * 1.02)
    Path(out_wav).parent.mkdir(parents=True, exist_ok=True)
    with wave.open(out_wav, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(stereo, -1, 1) * 32767).astype("<i2").tobytes())
    return out_wav


def save_bed(channel: str, out_path: str, seed: int = 0) -> str:
    """Write a bed as an mp3 (long-form mixes one bed over the joined video)."""
    wav = str(Path(out_path).with_suffix(".bed.wav"))
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    x = music_bed(channel, seed)
    with wave.open(wav, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((x * 32767).astype("<i2").tobytes())
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", wav, "-c:a", "libmp3lame", "-b:a", "192k", out_path], check=True)
    Path(wav).unlink(missing_ok=True)
    return out_path
