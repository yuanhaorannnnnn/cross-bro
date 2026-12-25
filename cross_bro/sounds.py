"""Synthesized per-pet sound effects for CrossBro (pure Python stdlib + paplay/pw-play/aplay)."""
from __future__ import annotations

import math
import os
from pathlib import Path
import shutil
import struct
import subprocess
import time
import wave

SAMPLE_RATE = 22050
CACHE_DIR = Path(os.environ.get("XDG_CACHE_HOME") or (Path.home() / ".cache")) / "cross-bro" / "sounds" / "v2"


def _write_wav(path: Path, samples: list[float]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with wave.open(str(tmp), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        frames = bytearray()
        for s in samples:
            clamped = max(-0.95, min(0.95, s))
            frames.extend(struct.pack("<h", int(clamped * 32767)))
        wf.writeframes(bytes(frames))
    tmp.replace(path)


def _render_chirp(
    dur: float,
    f_start: float,
    f_end: float,
    amp: float = 0.28,
    harmonics: tuple[tuple[float, float], ...] = ((1.0, 1.0), (2.0, 0.35), (3.0, 0.12)),
    vibrato_hz: float = 0.0,
    vibrato_depth: float = 0.0,
) -> list[float]:
    n = int(SAMPLE_RATE * dur)
    out: list[float] = []
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        u = i / max(1, n - 1)
        # Smooth bell-shaped envelope (quick soft attack, smooth release)
        attack = min(1.0, u / 0.14)
        release = math.sin(math.pi * min(1.0, max(0.0, (1.0 - u) / 0.86)) * 0.5)
        env = attack * release
        freq = f_start + (f_end - f_start) * (u ** 0.85)
        if vibrato_hz > 0:
            freq *= 1.0 + vibrato_depth * math.sin(2.0 * math.pi * vibrato_hz * t)
        phase += 2.0 * math.pi * freq / SAMPLE_RATE
        val = sum(weight * math.sin(mult * phase) for mult, weight in harmonics)
        out.append(amp * env * val)
    return out


def _silence(dur: float) -> list[float]:
    return [0.0] * int(SAMPLE_RATE * dur)


def _synth_sound(pet_key: str, kind: str) -> list[float]:
    """Synthesize distinctive gentle Corgi (yip), Owl (woody hoot), and Pikachu (electric chirp) sounds."""
    if pet_key == "pikachu":
        # Bright, bubbly, cheerful "pika-pi!" electric chirp
        pika_harm = ((1.0, 1.0), (2.0, 0.30), (3.0, 0.14))
        if kind == "waiting":
            # Curious upward "pi-ka?" electric chirp
            return (
                _render_chirp(0.075, 760, 1080, amp=0.22, harmonics=pika_harm)
                + _silence(0.04)
                + _render_chirp(0.11, 920, 1460, amp=0.24, harmonics=pika_harm, vibrato_hz=18.0, vibrato_depth=0.02)
            )
        if kind == "milestone":
            # Celebratory "pi-ka-pi!" triad + sparkling electric chime
            return (
                _render_chirp(0.07, 820, 1140, amp=0.22, harmonics=pika_harm)
                + _silence(0.035)
                + _render_chirp(0.07, 980, 1320, amp=0.23, harmonics=pika_harm)
                + _silence(0.035)
                + _render_chirp(0.12, 1180, 1580, amp=0.23, harmonics=pika_harm, vibrato_hz=16.0, vibrato_depth=0.02)
                + _silence(0.03)
                + _render_chirp(0.16, 1760, 1975, amp=0.12, harmonics=((1.0, 1.0), (2.0, 0.2)))
            )
        if kind == "pat":
            # Cute happy high chirp-squeak
            return _render_chirp(0.10, 940, 1380, amp=0.19, harmonics=pika_harm, vibrato_hz=20.0, vibrato_depth=0.025)
        # Default "done": cheerful two-beat "pika-pi!"
        return (
            _render_chirp(0.075, 840, 1180, amp=0.22, harmonics=pika_harm)
            + _silence(0.045)
            + _render_chirp(0.11, 1040, 1480, amp=0.23, harmonics=pika_harm, vibrato_hz=15.0, vibrato_depth=0.018)
        )

    if pet_key == "owl":
        # Mellow hollow woody owl hoot ("hoo - hoooo")
        owl_harm = ((1.0, 1.0), (2.0, 0.16), (3.0, 0.04))
        if kind == "waiting":
            # Alert rising double hoot ("hoo-hoo?")
            return (
                _render_chirp(0.11, 390, 460, amp=0.26, harmonics=owl_harm, vibrato_hz=6.0, vibrato_depth=0.012)
                + _silence(0.06)
                + _render_chirp(0.15, 450, 560, amp=0.28, harmonics=owl_harm, vibrato_hz=7.0, vibrato_depth=0.015)
            )
        if kind == "milestone":
            # Celebratory resonant owl hoot + airy aerospace sparkle chime
            return (
                _render_chirp(0.12, 420, 480, amp=0.25, harmonics=owl_harm)
                + _silence(0.05)
                + _render_chirp(0.24, 480, 390, amp=0.28, harmonics=owl_harm, vibrato_hz=5.5, vibrato_depth=0.018)
                + _silence(0.04)
                + _render_chirp(0.18, 784, 880, amp=0.16, harmonics=((1.0, 1.0), (2.0, 0.25)))
            )
        if kind == "pat":
            # Soft contented owl coo
            return _render_chirp(0.16, 460, 410, amp=0.20, harmonics=owl_harm, vibrato_hz=12.0, vibrato_depth=0.025)
        # Default "done": classic cozy two-syllable owl hoot ("hoo — hoooo")
        return (
            _render_chirp(0.11, 440, 470, amp=0.24, harmonics=owl_harm)
            + _silence(0.07)
            + _render_chirp(0.26, 420, 355, amp=0.27, harmonics=owl_harm, vibrato_hz=5.5, vibrato_depth=0.018)
        )

    # Default: Corgi (playful warm puppy yip / double-yip)
    corgi_harm = ((1.0, 1.0), (2.0, 0.42), (3.0, 0.16))
    if kind == "waiting":
        # Curious rising single puppy yip ("arf?!")
        return (
            _render_chirp(0.09, 340, 620, amp=0.25, harmonics=corgi_harm)
            + _silence(0.03)
            + _render_chirp(0.08, 520, 740, amp=0.22, harmonics=corgi_harm)
        )
    if kind == "milestone":
        # Joyful triple puppy yip + tiny collar bell chime!
        return (
            _render_chirp(0.08, 360, 580, amp=0.24, harmonics=corgi_harm)
            + _silence(0.04)
            + _render_chirp(0.08, 420, 680, amp=0.25, harmonics=corgi_harm)
            + _silence(0.04)
            + _render_chirp(0.11, 520, 820, amp=0.24, harmonics=corgi_harm)
            + _silence(0.03)
            + _render_chirp(0.18, 1318, 1318, amp=0.14, harmonics=((1.0, 1.0), (2.5, 0.25)))
        )
    if kind == "pat":
        # Tiny happy puppy chirp
        return _render_chirp(0.09, 480, 760, amp=0.20, harmonics=corgi_harm)
    # Default "done": playful double puppy yip ("yip-yip!")
    return (
        _render_chirp(0.08, 350, 590, amp=0.24, harmonics=corgi_harm)
        + _silence(0.05)
        + _render_chirp(0.10, 440, 720, amp=0.25, harmonics=corgi_harm)
    )


class SoundPlayer:
    """Plays cached per-pet WAV cues asynchronously with gentle debounce."""

    def __init__(self, enabled: bool = True, debounce_seconds: float = 1.2) -> None:
        self.enabled = enabled
        self._debounce = debounce_seconds
        self._last_played = 0.0
        self._player = self._detect_player()

    @staticmethod
    def _detect_player() -> str | None:
        for cmd in ("paplay", "pw-play", "aplay"):
            found = shutil.which(cmd)
            if found:
                return found
        return None

    def ensure_wav(self, pet_key: str, kind: str) -> Path:
        safe_pet = pet_key if pet_key in ("corgi", "owl", "pikachu") else "corgi"
        safe_kind = kind if kind in ("done", "waiting", "milestone", "pat") else "done"
        path = CACHE_DIR / f"{safe_pet}_{safe_kind}.wav"
        if not path.exists():
            _write_wav(path, _synth_sound(safe_pet, safe_kind))
        return path

    def play(self, pet_key: str, kind: str, force: bool = False) -> bool:
        if not self.enabled and not force:
            return False
        if not self._player:
            return False
        now = time.monotonic()
        if not force and (now - self._last_played) < self._debounce:
            return False
        self._last_played = now
        try:
            wav_path = self.ensure_wav(pet_key, kind)
            subprocess.Popen(
                [self._player, str(wav_path)],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            return True
        except Exception:
            return False
