"""Lightweight WAV generator and non-blocking Windows sound playback."""

from __future__ import annotations

import math
import struct
import sys
import wave
from pathlib import Path

from app.core.config import get_project_root
from app.core.logger import get_logger

logger = get_logger("sound")


def _write_tone_wav(
    path: Path,
    frequencies: list[tuple[float, float, float]],
    sample_rate: int = 22050,
) -> None:
    """Generate a simple PCM WAV file from (freq_hz, duration_sec, amplitude) segments."""
    path.parent.mkdir(parents=True, exist_ok=True)
    frames = bytearray()
    for freq, dur, amp in frequencies:
        total_samples = int(sample_rate * dur)
        for i in range(total_samples):
            t = i / sample_rate
            # Smooth attack/decay envelope to avoid clicks
            env = 1.0
            fade = min(0.015, dur * 0.25)
            if t < fade:
                env = t / fade
            elif t > dur - fade:
                env = max(0.0, (dur - t) / fade)
            sample_val = math.sin(2.0 * math.pi * freq * t) * amp * env if freq > 0 else 0.0
            frames.extend(struct.pack("<h", int(max(-1.0, min(1.0, sample_val)) * 32767)))

    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(frames))


def _write_shutter_wav(path: Path, sample_rate: int = 22050) -> None:
    """Synthesize a crisp double-click camera shutter sound."""
    path.parent.mkdir(parents=True, exist_ok=True)
    dur = 0.14
    total = int(sample_rate * dur)
    frames = bytearray()
    # Deterministic pseudo-noise burst + crisp metallic click
    seed = 1337
    for i in range(total):
        t = i / sample_rate
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        noise = ((seed / 0x7FFFFFFF) * 2.0 - 1.0)
        burst1 = math.exp(-((t - 0.015) / 0.009) ** 2)
        burst2 = 0.75 * math.exp(-((t - 0.075) / 0.011) ** 2)
        tone = math.sin(2.0 * math.pi * 1900 * t) * 0.35
        val = (noise * 0.65 + tone) * (burst1 + burst2) * 0.65
        frames.extend(struct.pack("<h", int(max(-1.0, min(1.0, val)) * 32767)))

    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(frames))


class SoundManager:
    """Plays countdown and shutter cues asynchronously without blocking the UI."""

    def __init__(self, assets_dir: Path | None = None) -> None:
        self.sounds_dir = (assets_dir or (get_project_root() / "assets")) / "sounds"
        self.enabled = True
        self._ensure_assets()

    def _ensure_assets(self) -> None:
        try:
            beep_path = self.sounds_dir / "beep.wav"
            shutter_path = self.sounds_dir / "shutter.wav"
            complete_path = self.sounds_dir / "complete.wav"
            if not beep_path.exists():
                _write_tone_wav(beep_path, [(880.0, 0.11, 0.35)])
            if not shutter_path.exists():
                _write_shutter_wav(shutter_path)
            if not complete_path.exists():
                _write_tone_wav(
                    complete_path,
                    [(523.25, 0.09, 0.3), (659.25, 0.09, 0.3), (783.99, 0.18, 0.35)],
                )
        except Exception as exc:
            logger.warning("Failed to prepare sound assets: %s", exc)

    def play(self, cue: str) -> None:
        """Play 'beep', 'shutter', or 'complete' asynchronously."""
        if not self.enabled:
            return
        wav_path = self.sounds_dir / f"{cue}.wav"
        if not wav_path.exists():
            return
        if sys.platform.startswith("win"):
            try:
                import winsound

                winsound.PlaySound(
                    str(wav_path),
                    winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT,
                )
            except Exception as exc:
                logger.debug("Sound playback skipped (%s): %s", cue, exc)
