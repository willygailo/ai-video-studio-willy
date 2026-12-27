#!/usr/bin/env python3
"""Generate voiceover WAV tracks (ElevenLabs -> edge-tts -> pyttsx3 -> espeak -> silent) + timings.json."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import wave
from pathlib import Path

import numpy as np


def run_ffmpeg_to_wav(src: Path, dst: Path, sample_rate: int = 48000) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg",
        "-y",
        "-loglevel",
        "error",
        "-i",
        str(src),
        "-ac",
        "1",
        "-ar",
        str(sample_rate),
        "-c:a",
        "pcm_s16le",
        str(dst),
    ]
    subprocess.run(cmd, check=True)


def write_silent_wav(dst: Path, duration_sec: float, sample_rate: int = 48000) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    n = max(1, int(round(duration_sec * sample_rate)))
    # Ultra-low synthetic cadence hum so lip-sync envelope testing stays informative
    t = np.linspace(0.0, duration_sec, n, endpoint=False, dtype=np.float32)
    syllable_mod = np.maximum(0.0, np.sin(2.0 * np.pi * 3.4 * t))
    sig = (0.0025 * np.sin(2.0 * np.pi * 190.0 * t) * syllable_mod).astype(np.float32)
    pcm = np.clip(sig * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(str(dst), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())


def wav_duration_and_envelope(path: Path, fps: int = 24) -> tuple[float, list[float]]:
    with wave.open(str(path), "rb") as wf:
        sr = wf.getframerate()
        nframes = wf.getnframes()
        raw = wf.readframes(nframes)
    duration = nframes / float(sr) if sr else 0.0
    samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if samples.size == 0 or duration <= 0.0:
        return duration, [0.0]

    hop = max(1, int(round(sr / float(fps))))
    num_chunks = max(1, int(np.ceil(samples.size / hop)))
    rms_vals = []
    for i in range(num_chunks):
        chunk = samples[i * hop : (i + 1) * hop]
        rms = float(np.sqrt(np.mean(chunk * chunk))) if chunk.size else 0.0
        rms_vals.append(rms)

    peak = max(rms_vals) if rms_vals else 0.0
    if peak < 1e-4:
        norm = [0.0 for _ in rms_vals]
    else:
        # Soft-compress so both quiet and loud syllables animate mouths cleanly
        raw_norm = [min(1.0, (v / peak) ** 0.72) for v in rms_vals]
        # Fast attack / gentle release smoothing
        norm = []
        prev = 0.0
        for v in raw_norm:
            alpha = 0.65 if v > prev else 0.35
            prev = prev + alpha * (v - prev)
            norm.append(round(prev, 3))
    return duration, norm


def synth_elevenlabs(text: str, out_wav: Path, voice_cfg: dict, sample_rate: int) -> None:
    api_key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("ELEVENLABS_API_KEY not set")
    voice_id = voice_cfg.get("elevenlabs_voice_id") or "21m00Tcm4TlvDq8ikWAM"
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    payload = json.dumps(
        {
            "text": text,
            "model_id": voice_cfg.get("elevenlabs_model", "eleven_multilingual_v2"),
            "voice_settings": {
                "stability": float(voice_cfg.get("stability", 0.45)),
                "similarity_boost": float(voice_cfg.get("similarity_boost", 0.78)),
            },
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "xi-api-key": api_key,
            "Content-Type": "application/json",
            "Accept": "audio/mpeg",
        },
        method="POST",
    )
    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tf:
        tmp_mp3 = Path(tf.name)
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            tmp_mp3.write_bytes(resp.read())
        run_ffmpeg_to_wav(tmp_mp3, out_wav, sample_rate=sample_rate)
    except urllib.error.URLError as exc:
        raise RuntimeError(f"ElevenLabs request failed: {exc}") from exc
    finally:
        tmp_mp3.unlink(missing_ok=True)


def synth_edge_tts(text: str, out_wav: Path, voice_cfg: dict, lang: str, sample_rate: int) -> None:
    import edge_tts  # type: ignore

    default_voices = {
        "en": "en-US-AndrewNeural",
        "es": "es-ES-AlvaroNeural",
        "fr": "fr-FR-HenriNeural",
        "pt": "pt-BR-AntonioNeural",
        "ja": "ja-JP-KeitaNeural",
    }
    voice = voice_cfg.get("edge_voice") or default_voices.get(lang, "en-US-AndrewNeural")
    rate = voice_cfg.get("rate", "+0%")
    pitch = voice_cfg.get("pitch", "+0Hz")

    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tf:
        tmp_mp3 = Path(tf.name)
    try:
        async def _run() -> None:
            comm = edge_tts.Communicate(text=text, voice=voice, rate=rate, pitch=pitch)
            await comm.save(str(tmp_mp3))

        asyncio.run(_run())
        if not tmp_mp3.exists() or tmp_mp3.stat().st_size == 0:
            raise RuntimeError("edge-tts produced empty audio")
        run_ffmpeg_to_wav(tmp_mp3, out_wav, sample_rate=sample_rate)
    finally:
        tmp_mp3.unlink(missing_ok=True)


def synth_pyttsx3(text: str, out_wav: Path, voice_cfg: dict, sample_rate: int) -> None:
    import pyttsx3  # type: ignore

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        tmp_wav = Path(tf.name)
    try:
        engine = pyttsx3.init()
        engine.setProperty("rate", int(voice_cfg.get("pyttsx3_rate", 165)))
        engine.save_to_file(text, str(tmp_wav))
        engine.runAndWait()
        if not tmp_wav.exists() or tmp_wav.stat().st_size == 0:
            raise RuntimeError("pyttsx3 produced empty audio")
        run_ffmpeg_to_wav(tmp_wav, out_wav, sample_rate=sample_rate)
    finally:
        tmp_wav.unlink(missing_ok=True)


def synth_espeak(text: str, out_wav: Path, voice_cfg: dict, lang: str, sample_rate: int) -> None:
    binary = shutil.which("espeak-ng") or shutil.which("espeak")
    if not binary:
        raise RuntimeError("Neither espeak-ng nor espeak is installed")
    voice = voice_cfg.get("espeak_voice") or lang
    speed = str(voice_cfg.get("espeak_speed", 152))
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        tmp_wav = Path(tf.name)
    try:
        subprocess.run([binary, "-v", voice, "-s", speed, "-w", str(tmp_wav), text], check=True)
        run_ffmpeg_to_wav(tmp_wav, out_wav, sample_rate=sample_rate)
    finally:
        tmp_wav.unlink(missing_ok=True)


def synthesize_line(
    text: str,
    out_wav: Path,
    voice_cfg: dict,
    lang: str,
    provider: str,
    sample_rate: int,
) -> str:
    order = (
        ["elevenlabs", "edge-tts", "pyttsx3", "espeak", "silent"]
        if provider == "auto"
        else [provider]
    )
    errors: list[str] = []
    for p in order:
        try:
            if p == "elevenlabs":
                synth_elevenlabs(text, out_wav, voice_cfg, sample_rate)
            elif p == "edge-tts":
                synth_edge_tts(text, out_wav, voice_cfg, lang, sample_rate)
            elif p == "pyttsx3":
                synth_pyttsx3(text, out_wav, voice_cfg, sample_rate)
            elif p == "espeak":
                synth_espeak(text, out_wav, voice_cfg, lang, sample_rate)
            elif p == "silent":
                words = max(1, len(text.split()))
                est_dur = max(1.6, words / 2.45)
                write_silent_wav(out_wav, est_dur, sample_rate=sample_rate)
            else:
                raise RuntimeError(f"Unknown provider '{p}'")
            return p
        except Exception as exc:
            errors.append(f"{p}: {exc}")
            if provider != "auto":
                raise RuntimeError("; ".join(errors)) from exc
    raise RuntimeError("All TTS providers failed: " + " | ".join(errors))


def resolve_voice_cfg(characters_data: dict, speaker: str, lang: str) -> dict:
    if speaker == "narrator":
        cfg = dict(characters_data.get("narrator_voice", {}))
    else:
        chars = characters_data.get("characters", {})
        entry = chars.get(speaker, {}) if isinstance(chars, dict) else {}
        cfg = dict(entry.get("voice", {}))
    # Allow per-language override block under voice.i18n.<lang>
    i18n = cfg.get("i18n", {})
    if lang in i18n and isinstance(i18n[lang], dict):
        cfg.update(i18n[lang])
    if lang != "en" and "edge_voice" in cfg and cfg["edge_voice"].startswith("en-") and lang not in i18n:
        cfg.pop("edge_voice", None)
    if lang != "en" and "espeak_voice" in cfg and cfg["espeak_voice"].startswith("en") and lang not in i18n:
        cfg["espeak_voice"] = lang
    return cfg


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate voice tracks and exact timings.json.")
    parser.add_argument("project_dir", help="Path to episode folder containing project.json & script.json.")
    parser.add_argument(
        "--provider",
        default="auto",
        choices=["auto", "elevenlabs", "edge-tts", "pyttsx3", "espeak", "silent"],
        help="TTS backend (default: auto fallback chain).",
    )
    parser.add_argument("--lang", default=None, help="Language code (defaults to project.default_language).")
    parser.add_argument("--fps", type=int, default=None, help="Amplitude envelope fps (defaults to project.fps).")
    parser.add_argument("--force", action="store_true", help="Re-generate WAV files even if they already exist.")
    args = parser.parse_args()

    project_dir = Path(args.project_dir).resolve()
    project = json.loads((project_dir / "project.json").read_text(encoding="utf-8"))
    script = json.loads((project_dir / project["paths"]["script"]).read_text(encoding="utf-8"))
    char_path = project_dir / project["paths"]["characters"]
    characters_data = json.loads(char_path.read_text(encoding="utf-8")) if char_path.exists() else {}

    lang = (args.lang or project.get("default_language") or "en").lower()
    fps = int(args.fps or project.get("fps") or 24)
    sample_rate = int(project.get("audio", {}).get("sample_rate", 48000))

    voice_dir = project_dir / project["paths"].get("voice_dir", "audio/voice") / lang
    voice_dir.mkdir(parents=True, exist_ok=True)
    sfx_dir = project_dir / project["paths"].get("sfx_dir", "audio/sfx")

    cursor = 0.0
    beat_timings = []
    providers_used: set[str] = set()

    for beat in script.get("beats", []):
        bid = beat["id"]
        speaker = beat.get("speaker", "narrator")
        i18n = beat.get("line_i18n", {}) or {}
        text = i18n.get(lang) or beat.get("line", "")
        pause_after = float(beat.get("pause_after_sec", 0.25))
        wav_path = voice_dir / f"{bid}.wav"

        if text.strip():
            if not wav_path.exists() or args.force:
                voice_cfg = resolve_voice_cfg(characters_data, speaker, lang)
                used = synthesize_line(text, wav_path, voice_cfg, lang, args.provider, sample_rate)
                providers_used.add(used)
            else:
                providers_used.add("cached")
            dur, env = wav_duration_and_envelope(wav_path, fps=fps)
        else:
            # Pure silent / SFX beat
            dur = float(beat.get("duration_sec", 1.5))
            write_silent_wav(wav_path, dur, sample_rate=sample_rate)
            env = [0.0] * max(1, int(round(dur * fps)))
            providers_used.add("beat_silence")

        rel_audio = str(wav_path.relative_to(project_dir)).replace("\\", "/")
        sfx_entries = []
        for cue in beat.get("sfx", []) or []:
            sfx_id = cue["id"]
            sfx_file = sfx_dir / f"{sfx_id}.wav"
            sfx_entries.append(
                {
                    "id": sfx_id,
                    "file": str(sfx_file.relative_to(project_dir)).replace("\\", "/"),
                    "offset_sec": round(float(cue.get("offset_sec", 0.0)), 3),
                    "time_sec": round(cursor + float(cue.get("offset_sec", 0.0)), 3),
                    "gain_db": float(cue.get("gain_db", -6.0)),
                }
            )

        end_sec = cursor + dur + pause_after
        beat_timings.append(
            {
                "id": bid,
                "shot_id": beat.get("shot_id", bid),
                "speaker": speaker,
                "character_on_camera": beat.get("character_on_camera", ""),
                "text": text,
                "emotion": beat.get("emotion", "neutral"),
                "audio_file": rel_audio,
                "start_sec": round(cursor, 3),
                "duration_sec": round(dur, 3),
                "pause_after_sec": round(pause_after, 3),
                "end_sec": round(end_sec, 3),
                "envelope_fps": fps,
                "amplitude_envelope": env,
                "sfx": sfx_entries,
            }
        )
        print(f"  {bid} [{speaker}] {dur:5.2f}s (+{pause_after:.2f}s) | {text[:56]}")
        cursor = end_sec

    timings = {
        "schema_version": "1.0",
        "language": lang,
        "provider_used": ",".join(sorted(providers_used)),
        "sample_rate": sample_rate,
        "fps": fps,
        "total_duration_sec": round(cursor, 3),
        "beats": beat_timings,
    }

    audio_root = project_dir / "audio"
    audio_root.mkdir(parents=True, exist_ok=True)
    lang_out = audio_root / f"timings_{lang}.json"
    lang_out.write_text(json.dumps(timings, indent=2) + "\n", encoding="utf-8")

    if lang == project.get("default_language", "en"):
        default_out = project_dir / project["paths"].get("timings", "audio/timings.json")
        default_out.write_text(json.dumps(timings, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote {default_out} (total {cursor:.2f}s, provider: {timings['provider_used']})")
    else:
        print(f"Wrote {lang_out} (total {cursor:.2f}s, provider: {timings['provider_used']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
