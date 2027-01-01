"""Voice synthesis with word-level caption timing and procedural sci-fi ambient audio."""

from __future__ import annotations

import asyncio
import json
import os
import re
import subprocess
import wave
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import edge_tts
import numpy as np

DEFAULT_VOICE = "en-US-ChristopherNeural"
SAMPLE_RATE = 44100


@dataclass
class WordTiming:
    text: str
    start: float
    end: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def probe_duration(audio_path: Path) -> float:
    """Read exact audio duration in seconds via ffprobe."""
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "json",
        str(audio_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    data = json.loads(result.stdout)
    return max(0.5, float(data["format"]["duration"]))


def _estimate_word_timings(text: str, duration: float) -> list[WordTiming]:
    words = text.split()
    if not words:
        return []
    weights = [max(2, len(re.sub(r"[^A-Za-z0-9]", "", w))) + 1.5 for w in words]
    total_w = sum(weights) or 1.0
    usable = max(0.3, duration - 0.12)
    cursor = 0.04
    timings: list[WordTiming] = []
    for word, w in zip(words, weights):
        seg = usable * (w / total_w)
        timings.append(WordTiming(text=word, start=cursor, end=min(duration, cursor + seg)))
        cursor += seg
    return timings


async def _synthesize_one_scene(
    text: str,
    output_path: Path,
    voice: str,
    rate: str,
    pitch: str,
) -> list[WordTiming]:
    clean_text = re.sub(r"[<>#*`]", "", text).strip()
    communicate = edge_tts.Communicate(
        text=clean_text,
        voice=voice,
        rate=rate,
        pitch=pitch,
        boundary="WordBoundary",
    )
    word_timings: list[WordTiming] = []
    with open(output_path, "wb") as audio_file:
        async for chunk in communicate.stream():
            ctype = chunk.get("type")
            if ctype == "audio":
                audio_file.write(chunk["data"])
            elif ctype == "WordBoundary":
                start_s = float(chunk["offset"]) / 10_000_000.0
                dur_s = float(chunk["duration"]) / 10_000_000.0
                word_txt = str(chunk.get("text") or "").strip()
                if word_txt:
                    word_timings.append(WordTiming(text=word_txt, start=start_s, end=start_s + max(0.06, dur_s)))
    return word_timings


def synthesize_scene_audio(
    scenes: list[dict[str, Any]],
    work_dir: Path,
) -> list[dict[str, Any]]:
    """Synthesize MP3 voiceover and word-level timing metadata for each scene."""
    print("--- STEP 3: Synthesizing Voice Tracks + Word Timestamps ---")
    voice = os.getenv("TTS_VOICE", DEFAULT_VOICE).strip()
    rate = os.getenv("TTS_RATE", "-4%").strip()
    pitch = os.getenv("TTS_PITCH", "-4Hz").strip()

    async def _run_all() -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        for idx, scene in enumerate(scenes, 1):
            out_path = work_dir / f"scene_{idx}.mp3"
            text = scene["narration"]
            timings = await _synthesize_one_scene(text, out_path, voice, rate, pitch)
            duration = probe_duration(out_path)
            if not timings:
                timings = _estimate_word_timings(text, duration)
            print(f"  [Audio] Scene {idx}/{len(scenes)}: {duration:.2f}s ({len(timings)} timed words)")
            results.append(
                {
                    "audio_path": out_path,
                    "duration": duration,
                    "words": timings,
                }
            )
        return results

    return asyncio.run(_run_all())


def generate_ambient_bed(
    total_duration: float,
    scene_cuts: list[float],
    output_path: Path,
    domain: str = "quantum",
) -> Path:
    """Procedurally generate a copyright-free dark sci-fi ambient pad + subtle scene pulses."""
    n_samples = int(max(1.0, total_duration) * SAMPLE_RATE)
    t = np.linspace(0.0, total_duration, n_samples, endpoint=False, dtype=np.float32)

    # Choose subtle moody harmonic chord root per domain (in Hz).
    root_map = {
        "quantum": 55.0,       # A1
        "aerodynamics": 61.74, # B1
        "mechanical": 49.0,    # G1
        "chemistry": 65.41,    # C2
        "ai": 58.27,           # A#1
    }
    root = root_map.get(domain, 55.0)
    freqs = [root, root * 1.5, root * 2.0, root * 2.996]  # root, fifth, octave, airy detuned 5th

    left = np.zeros(n_samples, dtype=np.float32)
    right = np.zeros(n_samples, dtype=np.float32)

    for i, f in enumerate(freqs):
        amp = [0.42, 0.24, 0.16, 0.08][i]
        detune = 0.18 * (i + 1)
        lfo = 0.72 + 0.28 * np.sin(2.0 * np.pi * (0.06 + 0.025 * i) * t + i)
        left += amp * lfo * np.sin(2.0 * np.pi * (f - detune * 0.2) * t + i * 0.7)
        right += amp * lfo * np.sin(2.0 * np.pi * (f + detune * 0.2) * t + i * 1.3)

    # Subtle rhythmic telemetry sub-pulse (~0.5 Hz)
    pulse_env = (0.5 + 0.5 * np.sin(2.0 * np.pi * 0.5 * t)) ** 6
    sub_pulse = 0.12 * pulse_env * np.sin(2.0 * np.pi * (root * 1.0) * t)
    left += sub_pulse
    right += sub_pulse

    # Gentle high-frequency cosmic shimmer (very low level)
    shimmer = 0.025 * np.sin(2.0 * np.pi * (root * 8.0) * t) * (0.5 + 0.5 * np.sin(2.0 * np.pi * 0.13 * t))
    left += shimmer
    right += shimmer * 0.85

    # Subtle whoosh/chime pulse on each scene transition cut
    for cut_t in scene_cuts:
        dt = t - cut_t
        mask = (dt >= -0.25) & (dt <= 0.65)
        if np.any(mask):
            env = np.exp(-((dt[mask] - 0.04) ** 2) / 0.045)
            tone = 0.16 * env * np.sin(2.0 * np.pi * (root * 6.0 * (1.0 + 0.15 * dt[mask])) * dt[mask])
            left[mask] += tone
            right[mask] += tone

    # Soft fade-in and fade-out
    fade_in = min(int(1.6 * SAMPLE_RATE), n_samples // 4)
    fade_out = min(int(2.2 * SAMPLE_RATE), n_samples // 3)
    env_master = np.ones(n_samples, dtype=np.float32)
    env_master[:fade_in] = np.linspace(0.0, 1.0, fade_in, dtype=np.float32)
    env_master[-fade_out:] = np.linspace(1.0, 0.0, fade_out, dtype=np.float32)

    # Normalize softly so bed sits comfortably at ~-19 dB below crisp narration after mixing
    peak = max(1e-6, float(max(np.max(np.abs(left)), np.max(np.abs(right)))))
    scale = 0.24 / peak
    stereo = np.stack([left * env_master * scale, right * env_master * scale], axis=1)
    pcm = np.clip(stereo * 32767.0, -32768, 32767).astype(np.int16)

    with wave.open(str(output_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())

    return output_path
