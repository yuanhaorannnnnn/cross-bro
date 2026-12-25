"""Synthesized per-pet sound effects for CrossBro (stdlib PCM/WAV + paplay/pw-play/aplay)."""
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

_HARM = {
    "corgi": ((1.0, 1.0), (2.0, 0.42), (3.0, 0.16)),
    "owl": ((1.0, 1.0), (2.0, 0.16), (3.0, 0.04)),
    "pikachu": ((1.0, 1.0), (2.0, 0.30), (3.0, 0.14)),
}
# Each note: (dur, f0, f1, amp, vib_hz, vib_depth) or (gap_dur,) for silence
_RECIPES: dict[str, dict[str, list[tuple[float, ...]]]] = {
    "corgi": {
        "done": [(0.08, 350, 590, 0.24, 0, 0), (0.05,), (0.10, 440, 720, 0.25, 0, 0)],
        "waiting": [(0.09, 340, 620, 0.25, 0, 0), (0.03,), (0.08, 520, 740, 0.22, 0, 0)],
        "milestone": [(0.08, 360, 580, 0.24, 0, 0), (0.04,), (0.08, 420, 680, 0.25, 0, 0), (0.04,), (0.11, 520, 820, 0.24, 0, 0), (0.03,), (0.18, 1318, 1318, 0.14, 0, 0)],
        "pat": [(0.09, 480, 760, 0.20, 0, 0)],
    },
    "owl": {
        "done": [(0.11, 440, 470, 0.24, 0, 0), (0.07,), (0.26, 420, 355, 0.27, 5.5, 0.018)],
        "waiting": [(0.11, 390, 460, 0.26, 6.0, 0.012), (0.06,), (0.15, 450, 560, 0.28, 7.0, 0.015)],
        "milestone": [(0.12, 420, 480, 0.25, 0, 0), (0.05,), (0.24, 480, 390, 0.28, 5.5, 0.018), (0.04,), (0.18, 784, 880, 0.16, 0, 0)],
        "pat": [(0.16, 460, 410, 0.20, 12.0, 0.025)],
    },
    "pikachu": {
        "done": [(0.075, 840, 1180, 0.22, 0, 0), (0.045,), (0.11, 1040, 1480, 0.23, 15.0, 0.018)],
        "waiting": [(0.075, 760, 1080, 0.22, 0, 0), (0.04,), (0.11, 920, 1460, 0.24, 18.0, 0.02)],
        "milestone": [(0.07, 820, 1140, 0.22, 0, 0), (0.035,), (0.07, 980, 1320, 0.23, 0, 0), (0.035,), (0.12, 1180, 1580, 0.23, 16.0, 0.02), (0.03,), (0.16, 1760, 1975, 0.12, 0, 0)],
        "pat": [(0.10, 940, 1380, 0.19, 20.0, 0.025)],
    },
}


def _synth_wav(path: Path, pet: str, kind: str) -> None:
    harm = _HARM[pet]
    buf = bytearray()
    for step in _RECIPES[pet][kind]:
        if len(step) == 1:
            buf.extend(b"\x00\x00" * int(SAMPLE_RATE * step[0]))
            continue
        dur, f0, f1, amp, vib_hz, vib_d = step
        n = int(SAMPLE_RATE * dur)
        phase = 0.0
        for i in range(n):
            u = i / max(1, n - 1)
            env = min(1.0, u / 0.14) * math.sin(math.pi * min(1.0, max(0.0, (1.0 - u) / 0.86)) * 0.5)
            freq = f0 + (f1 - f0) * (u ** 0.85)
            if vib_hz:
                freq *= 1.0 + vib_d * math.sin(2.0 * math.pi * vib_hz * (i / SAMPLE_RATE))
            phase += 2.0 * math.pi * freq / SAMPLE_RATE
            val = amp * env * sum(w * math.sin(m * phase) for m, w in harm)
            buf.extend(struct.pack("<h", int(max(-0.95, min(0.95, val)) * 32767)))

    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with wave.open(str(tmp), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(bytes(buf))
    tmp.replace(path)


class SoundPlayer:
    """Plays cached per-pet WAV cues asynchronously with gentle debounce."""

    def __init__(self, enabled: bool = True, debounce_seconds: float = 1.2) -> None:
        self.enabled = enabled
        self._debounce = debounce_seconds
        self._last_played = 0.0
        self._player = next((shutil.which(c) for c in ("paplay", "pw-play", "aplay") if shutil.which(c)), None)

    def ensure_wav(self, pet_key: str, kind: str) -> Path:
        pet = pet_key if pet_key in _RECIPES else "corgi"
        k = kind if kind in _RECIPES[pet] else "done"
        path = CACHE_DIR / f"{pet}_{k}.wav"
        if not path.exists():
            _synth_wav(path, pet, k)
        return path

    def play(self, pet_key: str, kind: str, force: bool = False) -> bool:
        if (not self.enabled and not force) or not self._player:
            return False
        now = time.monotonic()
        if not force and (now - self._last_played) < self._debounce:
            return False
        self._last_played = now
        try:
            subprocess.Popen([self._player, str(self.ensure_wav(pet_key, kind))], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            return True
        except Exception:
            return False
