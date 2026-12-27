#!/usr/bin/env python3
"""Procedural starter WAV SFX and ambient music bed generator (stdlib + NumPy)."""

from __future__ import annotations

import argparse
import wave
from pathlib import Path

import numpy as np

SAMPLE_RATE = 48000


def write_wav_mono(path: Path, samples: np.ndarray, sr: int = SAMPLE_RATE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    peak = float(np.max(np.abs(samples))) if samples.size else 0.0
    if peak > 0.96:
        samples = samples * (0.94 / peak)
    pcm = np.clip(samples * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def moving_average(x: np.ndarray, window: int) -> np.ndarray:
    if window <= 1:
        return x
    kernel = np.ones(window, dtype=np.float32) / float(window)
    return np.convolve(x, kernel, mode="same")


def env_ad(n: int, attack_s: float, sr: int = SAMPLE_RATE) -> np.ndarray:
    t = np.arange(n, dtype=np.float32) / sr
    attack = np.clip(t / max(attack_s, 1e-4), 0.0, 1.0)
    return attack


def synth_bell_chime(sr: int = SAMPLE_RATE, base_hz: float = 1318.5, dur: float = 2.4, detune: float = 1.0) -> np.ndarray:
    t = np.linspace(0.0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
    partials = [
        (1.0, 0.55, 2.0),
        (2.0 * detune, 0.28, 3.0),
        (2.756, 0.22, 4.2),
        (4.07 * detune, 0.14, 5.8),
        (5.40, 0.08, 7.5),
    ]
    sig = np.zeros_like(t)
    for ratio, amp, decay in partials:
        sig += amp * np.sin(2.0 * np.pi * base_hz * ratio * t) * np.exp(-decay * t)
    # Soft striker click
    rng = np.random.default_rng(7)
    click = rng.normal(0.0, 0.18, size=t.shape).astype(np.float32) * np.exp(-120.0 * t)
    sig = (sig + click) * env_ad(t.size, 0.0025, sr)
    return sig * 0.85


def synth_bell_double(sr: int = SAMPLE_RATE) -> np.ndarray:
    one = synth_bell_chime(sr, base_hz=1396.9, dur=1.2)
    total = int(sr * 1.55)
    out = np.zeros(total, dtype=np.float32)
    out[: one.size] += one * 0.85
    offset = int(sr * 0.24)
    end = min(total, offset + one.size)
    out[offset:end] += one[: end - offset] * 0.95
    return out * 0.82


def synth_bell_cracked(sr: int = SAMPLE_RATE) -> np.ndarray:
    dur = 3.2
    t = np.linspace(0.0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
    a = synth_bell_chime(sr, base_hz=659.25, dur=dur, detune=0.982)
    b = synth_bell_chime(sr, base_hz=622.25, dur=dur, detune=1.018)
    wobble = 1.0 + 0.06 * np.sin(2.0 * np.pi * 3.8 * t)
    sig = (0.62 * a + 0.45 * b) * wobble
    # Slight warm low-pass fade
    sig = 0.7 * sig + 0.3 * moving_average(sig, 11)
    return sig * 0.85


def synth_whoosh(sr: int = SAMPLE_RATE, dur: float = 0.72) -> np.ndarray:
    n = int(sr * dur)
    t = np.linspace(0.0, 1.0, n, endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(19)
    noise = rng.normal(0.0, 1.0, size=n).astype(np.float32)
    # Sweeping bandpass approximated by mixing fast & slow moving averages + sine whistle
    fast = noise - moving_average(noise, 18)
    mid = moving_average(noise, 8) - moving_average(noise, 64)
    env = np.sin(np.pi * t) ** 1.8
    sweep = np.sin(2.0 * np.pi * np.cumsum(np.linspace(140.0, 520.0, n) / sr)).astype(np.float32)
    sig = (0.35 * fast * t + 0.65 * mid + 0.06 * sweep) * env
    return sig * 0.75


def synth_footsteps(sr: int = SAMPLE_RATE, steps: int = 5, interval: float = 0.44) -> np.ndarray:
    dur = steps * interval + 0.35
    out = np.zeros(int(sr * dur), dtype=np.float32)
    rng = np.random.default_rng(42)
    for idx in range(steps):
        pos = int(sr * (idx * interval + (0.015 if idx % 2 else 0.0)))
        step_n = int(sr * 0.14)
        t = np.linspace(0.0, 0.14, step_n, endpoint=False, dtype=np.float32)
        pitch = 105.0 if idx % 2 == 0 else 118.0
        thump = np.sin(2.0 * np.pi * pitch * np.exp(-10.0 * t) * t) * np.exp(-26.0 * t)
        scuff = rng.normal(0.0, 0.18, size=step_n).astype(np.float32) * np.exp(-38.0 * t)
        scuff = moving_average(scuff, 10)
        end = min(out.size, pos + step_n)
        out[pos:end] += (0.75 * thump + 0.45 * scuff)[: end - pos]
    return out * 0.75


def synth_room_tone(sr: int = SAMPLE_RATE, dur: float = 8.0) -> np.ndarray:
    n = int(sr * dur)
    rng = np.random.default_rng(101)
    brown = np.cumsum(rng.normal(0.0, 0.02, size=n).astype(np.float32))
    brown = brown - moving_average(brown, int(sr * 0.5))
    hiss = moving_average(rng.normal(0.0, 0.015, size=n).astype(np.float32), 24)
    sig = brown * 0.45 + hiss * 0.28
    # Gentle edge fade so loops never click
    fade = int(sr * 0.15)
    sig[:fade] *= np.linspace(0.0, 1.0, fade, dtype=np.float32)
    sig[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
    return sig * 0.45


def synth_heartbreak_chord(sr: int = SAMPLE_RATE, dur: float = 4.6) -> np.ndarray:
    t = np.linspace(0.0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
    # Warm D minor(add9) voicings with slow emotional bloom
    freqs = [146.83, 220.00, 261.63, 329.63, 349.23, 523.25]
    sig = np.zeros_like(t)
    for i, f in enumerate(freqs):
        det = 1.0 + (i - 2.5) * 0.0018
        voice = (
            0.70 * np.sin(2.0 * np.pi * f * t)
            + 0.22 * np.sin(2.0 * np.pi * f * det * 2.0 * t)
            + 0.08 * np.sin(2.0 * np.pi * f * 3.0 * t) * np.exp(-1.4 * t)
        )
        sig += voice * (0.28 if i < 2 else 0.19)
    attack = np.clip(t / 0.38, 0.0, 1.0) ** 1.6
    decay = np.exp(-0.55 * np.maximum(t - 0.35, 0.0))
    return sig * attack * decay * 0.72


def synth_pop(sr: int = SAMPLE_RATE, dur: float = 0.16) -> np.ndarray:
    t = np.linspace(0.0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
    freq = 280.0 + 460.0 * np.exp(-26.0 * t)
    phase = 2.0 * np.pi * np.cumsum(freq / sr)
    sig = np.sin(phase) * np.exp(-28.0 * t) * env_ad(t.size, 0.003, sr)
    return sig.astype(np.float32) * 0.75


def synth_soft_thud(sr: int = SAMPLE_RATE, dur: float = 0.45) -> np.ndarray:
    t = np.linspace(0.0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
    freq = 48.0 + 92.0 * np.exp(-18.0 * t)
    phase = 2.0 * np.pi * np.cumsum(freq / sr)
    sig = np.sin(phase) * np.exp(-10.5 * t) * env_ad(t.size, 0.004, sr)
    return sig.astype(np.float32) * 0.85


def synth_notification_ding(sr: int = SAMPLE_RATE, dur: float = 0.9) -> np.ndarray:
    t = np.linspace(0.0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
    sig = (
        0.65 * np.sin(2.0 * np.pi * 1046.5 * t) * np.exp(-5.0 * t)
        + 0.45 * np.sin(2.0 * np.pi * 1568.0 * np.maximum(t - 0.08, 0.0))
        * (t >= 0.08).astype(np.float32)
        * np.exp(-4.5 * np.maximum(t - 0.08, 0.0))
    )
    return sig * env_ad(t.size, 0.004, sr) * 0.72


def synth_crowd_murmur(sr: int = SAMPLE_RATE, dur: float = 6.0) -> np.ndarray:
    n = int(sr * dur)
    rng = np.random.default_rng(77)
    raw = rng.normal(0.0, 1.0, size=n).astype(np.float32)
    band = moving_average(raw, 14) - moving_average(raw, 110)
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    mod = 0.65 + 0.25 * np.sin(2.0 * np.pi * 0.6 * t) + 0.15 * np.sin(2.0 * np.pi * 1.9 * t)
    sig = band * mod
    fade = int(sr * 0.25)
    sig[:fade] *= np.linspace(0.0, 1.0, fade, dtype=np.float32)
    sig[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
    return sig * 0.65


def synth_ambient_bed(sr: int = SAMPLE_RATE, dur: float = 66.0) -> np.ndarray:
    """Gentle emotional cinematic pad progression (F - C - Dm - Bb)."""
    n = int(sr * dur)
    t = np.linspace(0.0, dur, n, endpoint=False, dtype=np.float32)
    chords = [
        [174.61, 220.00, 261.63, 329.63],  # Fmaj7
        [130.81, 196.00, 246.94, 329.63],  # Cmaj7
        [146.83, 220.00, 261.63, 349.23],  # Dm7
        [116.54, 174.61, 220.00, 293.66],  # Bbmaj7
    ]
    bar_sec = 4.2
    out = np.zeros(n, dtype=np.float32)
    num_bars = int(np.ceil(dur / bar_sec))
    for bar in range(num_bars):
        start_s = bar * bar_sec
        seg_start = int(start_s * sr)
        seg_len = int(min(dur, start_s + bar_sec + 1.2) * sr) - seg_start
        if seg_len <= 0:
            continue
        lt = np.linspace(0.0, seg_len / sr, seg_len, endpoint=False, dtype=np.float32)
        fade_in = np.clip(lt / 0.85, 0.0, 1.0)
        fade_out = np.clip((seg_len / sr - lt) / 1.1, 0.0, 1.0)
        env = fade_in * fade_out
        pad = np.zeros(seg_len, dtype=np.float32)
        chord = chords[bar % len(chords)]
        for idx, f in enumerate(chord):
            trem = 1.0 + 0.08 * np.sin(2.0 * np.pi * (0.18 + 0.05 * idx) * lt)
            pad += (
                0.24 * np.sin(2.0 * np.pi * f * lt)
                + 0.08 * np.sin(2.0 * np.pi * f * 1.003 * lt)
                + 0.04 * np.sin(2.0 * np.pi * f * 2.0 * lt)
            ) * trem
        out[seg_start : seg_start + seg_len] += pad * env

    # Subtle top-end soften + global fade in/out
    out = 0.72 * moving_average(out, 15) + 0.28 * out
    fi = min(n // 4, int(sr * 1.5))
    fo = min(n // 4, int(sr * 2.5))
    if fi > 0:
        out[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
    if fo > 0:
        out[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)
    peak = float(np.max(np.abs(out))) or 1.0
    return (out / peak) * 0.55


SFX_LIBRARY = {
    "bell_chime": synth_bell_chime,
    "bell_double": synth_bell_double,
    "bell_cracked": synth_bell_cracked,
    "whoosh": synth_whoosh,
    "footsteps": synth_footsteps,
    "room_tone": synth_room_tone,
    "heartbreak_chord": synth_heartbreak_chord,
    "pop": synth_pop,
    "soft_thud": synth_soft_thud,
    "notification_ding": synth_notification_ding,
    "crowd_murmur": synth_crowd_murmur,
}


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate starter procedural WAV SFX library.")
    parser.add_argument("--out", default="audio/sfx", help="Output folder for WAV SFX files.")
    parser.add_argument("--only", default=None, help="Comma-separated subset of SFX IDs.")
    parser.add_argument("--ambient", default=None, help="Optional output WAV path for ambient music bed.")
    parser.add_argument("--duration", type=float, default=66.0, help="Duration (s) of ambient music bed.")
    parser.add_argument("--list", action="store_true", help="List available SFX IDs and exit.")
    args = parser.parse_args()

    if args.list:
        for name in sorted(SFX_LIBRARY):
            print(name)
        return 0

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    selected = (
        [k.strip() for k in args.only.split(",") if k.strip()]
        if args.only
        else list(SFX_LIBRARY.keys())
    )

    for name in selected:
        fn = SFX_LIBRARY.get(name)
        if fn is None:
            print(f"WARN: Unknown SFX id '{name}', skipping.")
            continue
        wav_path = out_dir / f"{name}.wav"
        write_wav_mono(wav_path, fn())
        print(f"Generated {wav_path}")

    if args.ambient:
        amb_path = Path(args.ambient)
        write_wav_mono(amb_path, synth_ambient_bed(dur=args.duration))
        print(f"Generated ambient bed {amb_path} ({args.duration:.1f}s)")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
