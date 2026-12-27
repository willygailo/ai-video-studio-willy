#!/usr/bin/env python3
"""FFmpeg assembly pipeline: rendered PNG sequences (or preview stills) + voice + SFX + music + SRT/ASS subs."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

STUDIO_ROOT = Path(__file__).resolve().parent.parent
PROFILES_PATH = STUDIO_ROOT / "config" / "render_profiles.json"

ISO639_2 = {
    "en": "eng",
    "es": "spa",
    "fr": "fra",
    "de": "deu",
    "pt": "por",
    "it": "ita",
    "ja": "jpn",
    "ko": "kor",
    "zh": "zho",
}


def db_to_gain(db: float) -> float:
    return float(10.0 ** (db / 20.0))


def read_wav_mono_float(path: Path, target_sr: int) -> np.ndarray:
    with wave.open(str(path), "rb") as wf:
        ch = wf.getnchannels()
        sr = wf.getframerate()
        sw = wf.getsampwidth()
        raw = wf.readframes(wf.getnframes())

    if sw == 2:
        data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    elif sw == 4:
        data = np.frombuffer(raw, dtype=np.int32).astype(np.float32) / 2147483648.0
    elif sw == 1:
        data = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    else:
        raise ValueError(f"Unsupported WAV sample width {sw} in {path}")

    if ch > 1:
        data = data.reshape(-1, ch).mean(axis=1)

    if sr != target_sr and data.size > 0:
        new_len = max(1, int(round(data.size * target_sr / float(sr))))
        xp = np.linspace(0.0, 1.0, data.size, endpoint=False)
        x = np.linspace(0.0, 1.0, new_len, endpoint=False)
        data = np.interp(x, xp, data).astype(np.float32)
    return data


def write_wav_stereo(path: Path, stereo: np.ndarray, sr: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Soft tanh limiter to prevent harsh clipping
    limited = np.tanh(stereo * 1.05) / 1.05
    pcm = np.clip(limited * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def mix_episode_audio(
    project_dir: Path,
    project: dict,
    timings: dict,
    out_wav: Path,
    total_duration: float,
) -> None:
    audio_cfg = project.get("audio", {})
    sr = int(audio_cfg.get("sample_rate", timings.get("sample_rate", 48000)))
    n_samples = max(1, int(round((total_duration + 0.25) * sr)))
    voice_bus = np.zeros(n_samples, dtype=np.float32)
    sfx_bus = np.zeros(n_samples, dtype=np.float32)

    voice_gain = db_to_gain(float(audio_cfg.get("voice_volume_db", 0.0)))
    sfx_master = db_to_gain(float(audio_cfg.get("sfx_volume_db", -6.0)))
    amb_gain = db_to_gain(float(audio_cfg.get("ambient_volume_db", -22.0)))

    for beat in timings.get("beats", []):
        vpath = project_dir / beat.get("audio_file", "")
        if vpath.exists():
            seg = read_wav_mono_float(vpath, sr) * voice_gain
            start = max(0, int(round(float(beat["start_sec"]) * sr)))
            end = min(n_samples, start + seg.size)
            if end > start:
                voice_bus[start:end] += seg[: end - start]

        for cue in beat.get("sfx", []) or []:
            spath = project_dir / cue.get("file", "")
            if not spath.exists():
                continue
            seg = read_wav_mono_float(spath, sr) * db_to_gain(float(cue.get("gain_db", -6.0))) * sfx_master
            start = max(0, int(round(float(cue["time_sec"]) * sr)))
            end = min(n_samples, start + seg.size)
            if end > start:
                sfx_bus[start:end] += seg[: end - start]

    amb_rel = audio_cfg.get("ambient_track", "")
    amb_path = project_dir / amb_rel if amb_rel else None
    amb_bus = np.zeros(n_samples, dtype=np.float32)
    if amb_path and amb_path.exists():
        raw_amb = read_wav_mono_float(amb_path, sr)
        if raw_amb.size > 0:
            reps = int(np.ceil(n_samples / float(raw_amb.size)))
            looped = np.tile(raw_amb, reps)[:n_samples]
            # Gentle ducking under voice so narration always cuts through
            win = max(1, int(sr * 0.08))
            voice_env = np.convolve(np.abs(voice_bus), np.ones(win, dtype=np.float32) / win, mode="same")
            duck = 1.0 - np.clip(voice_env * 2.2, 0.0, 0.48)
            amb_bus = looped * amb_gain * duck
            fade_out = min(n_samples // 4, int(sr * 1.8))
            if fade_out > 0:
                amb_bus[-fade_out:] *= np.linspace(1.0, 0.0, fade_out, dtype=np.float32)

    mono = voice_bus + sfx_bus + amb_bus
    # Subtle stereo width on ambient bed only; keep voice centered
    left = mono + 0.04 * amb_bus
    right = mono - 0.04 * amb_bus
    stereo = np.stack([left, right], axis=1)
    write_wav_stereo(out_wav, stereo, sr)


def format_srt_ts(sec: float) -> str:
    ms = int(round(max(0.0, sec) * 1000.0))
    h, rem = divmod(ms, 3600_000)
    m, rem = divmod(rem, 60_000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def format_ass_ts(sec: float) -> str:
    cs = int(round(max(0.0, sec) * 100.0))
    h, rem = divmod(cs, 360_000)
    m, rem = divmod(rem, 6000)
    s, cs = divmod(rem, 100)
    return f"{h:d}:{m:02d}:{s:02d}.{cs:02d}"


def write_subtitles(timings: dict, out_dir: Path, lang: str, width: int, height: int) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    srt_path = out_dir / f"subtitles_{lang}.srt"
    ass_path = out_dir / f"subtitles_{lang}.ass"

    is_vertical = height > width
    margin_v = int(height * (0.19 if is_vertical else 0.06))
    font_size = max(18, int(height * (0.032 if is_vertical else 0.044)))

    srt_lines = []
    ass_events = []
    idx = 1
    for b in timings.get("beats", []):
        text = (b.get("text") or "").strip()
        if not text:
            continue
        start = float(b["start_sec"])
        end = float(b["start_sec"]) + float(b["duration_sec"])
        srt_lines.append(f"{idx}\n{format_srt_ts(start)} --> {format_srt_ts(end)}\n{text}\n")
        esc_text = text.replace("\\", "\\\\").replace("\n", "\\N")
        ass_events.append(f"Dialogue: 0,{format_ass_ts(start)},{format_ass_ts(end)},Default,,0,0,0,,{esc_text}")
        idx += 1

    srt_path.write_text("\n".join(srt_lines), encoding="utf-8")
    ass_header = f"""[Script Info]
Title: TOI Animation Studio Subtitles ({lang})
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,DejaVu Sans,{font_size},&H00FFFFFF,&H0000D5FF,&H0012141C,&H80000000,-1,0,0,0,100,100,0,0,1,3,1,2,48,48,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ass_path.write_text(ass_header + "\n".join(ass_events) + "\n", encoding="utf-8")
    return srt_path, ass_path


def compute_shot_durations(storyboard: dict, timings: dict | None) -> list[tuple[str, float]]:
    if timings:
        by_shot: dict[str, float] = {}
        for b in timings.get("beats", []):
            sid = b.get("shot_id", "")
            by_shot[sid] = by_shot.get(sid, 0.0) + float(b.get("duration_sec", 0.0)) + float(
                b.get("pause_after_sec", 0.0)
            )
        return [(s["id"], max(0.5, by_shot.get(s["id"], float(s.get("duration_sec", 2.0))))) for s in storyboard["shots"]]
    return [(s["id"], max(0.5, float(s.get("duration_sec", 2.0)))) for s in storyboard["shots"]]


def build_video_track(
    project_dir: Path,
    shot_durs: list[tuple[str, float]],
    mode: str,
    width: int,
    height: int,
    fps: int,
    crf: int,
    preset: str,
    out_mp4: Path,
) -> None:
    renders_dir = project_dir / "renders"
    shots_dir = renders_dir / "shots"
    stills_dir = renders_dir / "stills"

    with tempfile.TemporaryDirectory(prefix="toi_vid_") as td:
        tmp_dir = Path(td)
        seg_files: list[Path] = []
        for idx, (sid, dur) in enumerate(shot_durs):
            seg_out = tmp_dir / f"{idx:03d}_{sid}.mp4"
            seq_frames = sorted((shots_dir / sid).glob("frame_*.png")) if (shots_dir / sid).exists() else []
            if mode == "sequence" and seq_frames:
                pattern = str((shots_dir / sid / "frame_%04d.png").resolve())
                first_num = int(seq_frames[0].stem.split("_")[-1])
                cmd = [
                    "ffmpeg", "-y", "-loglevel", "error",
                    "-framerate", str(fps),
                    "-start_number", str(first_num),
                    "-i", pattern,
                    "-vf", f"scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,format=yuv420p",
                    "-r", str(fps),
                    "-t", f"{dur:.3f}",
                    "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
                    "-an", str(seg_out),
                ]
            else:
                # Fallback to representative preview still (animatic mode)
                still_candidates = sorted(stills_dir.glob(f"{sid}_*.png"))
                chosen = None
                for p in still_candidates:
                    if "mid" in p.name or "050" in p.name:
                        chosen = p
                        break
                if chosen is None and still_candidates:
                    chosen = still_candidates[len(still_candidates) // 2]
                if chosen is None and (stills_dir / f"{sid}.png").exists():
                    chosen = stills_dir / f"{sid}.png"
                if chosen is None and seq_frames:
                    chosen = seq_frames[len(seq_frames) // 2]
                if chosen is None:
                    raise FileNotFoundError(f"No rendered frames or stills found for shot '{sid}' in {renders_dir}")
                cmd = [
                    "ffmpeg", "-y", "-loglevel", "error",
                    "-loop", "1",
                    "-framerate", str(fps),
                    "-i", str(chosen),
                    "-vf", f"scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,format=yuv420p",
                    "-t", f"{dur:.3f}",
                    "-r", str(fps),
                    "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
                    "-an", str(seg_out),
                ]
            subprocess.run(cmd, check=True)
            seg_files.append(seg_out)

        concat_txt = tmp_dir / "concat.txt"
        concat_txt.write_text("\n".join(f"file '{p.as_posix()}'" for p in seg_files) + "\n", encoding="utf-8")
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-f", "concat", "-safe", "0", "-i", str(concat_txt),
                "-c", "copy", str(out_mp4),
            ],
            check=True,
        )


def resolve_dimensions(aspect: str, profile_name: str) -> tuple[int, int, int, str]:
    data = json.loads(PROFILES_PATH.read_text(encoding="utf-8"))
    base = data["aspect_ratios"].get(aspect, {"width": 1920, "height": 1080})
    prof = data["profiles"].get(profile_name, data["profiles"]["final"])
    scale = float(prof.get("resolution_scale", 1.0))
    w = max(64, int(round(base["width"] * scale / 2.0)) * 2)
    h = max(64, int(round(base["height"] * scale / 2.0)) * 2)
    return w, h, int(prof.get("ffmpeg_crf", 18)), str(prof.get("ffmpeg_preset", "medium"))


def load_timings(project_dir: Path, project: dict, lang: str) -> dict:
    lang_path = project_dir / "audio" / f"timings_{lang}.json"
    default_path = project_dir / project["paths"].get("timings", "audio/timings.json")
    path = lang_path if lang_path.exists() else default_path
    if not path.exists():
        raise FileNotFoundError(f"timings JSON not found for lang '{lang}' (checked {lang_path} and {default_path})")
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description="Assemble rendered shots, audio mix, and subtitles via FFmpeg.")
    parser.add_argument("project_dir", help="Episode folder path.")
    parser.add_argument("--lang", default=None, help="Single language code to assemble.")
    parser.add_argument("--languages", default=None, help="Comma-separated languages for multi-dub outputs.")
    parser.add_argument("--multi-audio", action="store_true", help="Also mux all languages into one multi-track MKV.")
    parser.add_argument("--mode", default="sequence", choices=["sequence", "stills"], help="Use PNG sequences or preview stills.")
    parser.add_argument("--profile", default=None, help="Resolution/CRF profile override (preview|draft|final).")
    parser.add_argument("--subtitles", default="srt", choices=["none", "srt", "ass"], help="Subtitle export format.")
    parser.add_argument("--burn-subtitles", action="store_true", help="Hard-burn subtitles onto the video pixels.")
    parser.add_argument("--out", default=None, help="Optional explicit output MP4 path (single language only).")
    args = parser.parse_args()

    project_dir = Path(args.project_dir).resolve()
    project = json.loads((project_dir / "project.json").read_text(encoding="utf-8"))
    storyboard = json.loads((project_dir / project["paths"]["storyboard"]).read_text(encoding="utf-8"))

    profile_name = args.profile or project.get("render_profile", "final")
    aspect = project.get("aspect_ratio", "16:9")
    fps = int(project.get("fps", 24))
    width, height, crf, preset = resolve_dimensions(aspect, profile_name)
    out_dir = project_dir / project["paths"].get("output_dir", "output")
    out_dir.mkdir(parents=True, exist_ok=True)

    langs = (
        [x.strip().lower() for x in args.languages.split(",") if x.strip()]
        if args.languages
        else [args.lang.lower() if args.lang else project.get("default_language", "en")]
    )

    project_id = project.get("project_id", project_dir.name)
    produced_audio: list[tuple[str, Path, Path]] = []
    video_only_ref: Path | None = None

    with tempfile.TemporaryDirectory(prefix="toi_asm_") as td:
        tmp_dir = Path(td)
        for lang in langs:
            timings = load_timings(project_dir, project, lang)
            shot_durs = compute_shot_durations(storyboard, timings)
            total_dur = sum(d for _, d in shot_durs)

            vid_only = tmp_dir / f"video_{lang}.mp4"
            build_video_track(project_dir, shot_durs, args.mode, width, height, fps, crf, preset, vid_only)
            if video_only_ref is None:
                video_only_ref = vid_only

            mix_wav = tmp_dir / f"mix_{lang}.wav"
            mix_episode_audio(project_dir, project, timings, mix_wav, total_dur)

            srt_path, ass_path = write_subtitles(timings, out_dir, lang, width, height)
            produced_audio.append((lang, mix_wav, srt_path))

            out_mp4 = (
                Path(args.out).resolve()
                if args.out and len(langs) == 1
                else out_dir / f"{project_id}_{lang}_{args.mode}.mp4"
            )
            cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(vid_only), "-i", str(mix_wav)]
            if args.subtitles != "none" and not args.burn_subtitles:
                cmd += ["-i", str(srt_path)]
            if args.burn_subtitles and args.subtitles != "none":
                sub_file = ass_path if args.subtitles == "ass" else srt_path
                escaped = str(sub_file).replace("\\", "/").replace(":", "\\:")
                filter_arg = f"ass='{escaped}'" if args.subtitles == "ass" else f"subtitles='{escaped}'"
                cmd += ["-vf", filter_arg, "-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p"]
            else:
                cmd += ["-c:v", "copy"]

            cmd += [
                "-af", "alimiter=limit=0.95",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                "-map", "0:v:0", "-map", "1:a:0",
            ]
            if args.subtitles != "none" and not args.burn_subtitles:
                iso = ISO639_2.get(lang, lang)
                cmd += ["-map", "2:s:0", "-c:s", "mov_text", f"-metadata:s:s:0", f"language={iso}"]
            iso_a = ISO639_2.get(lang, lang)
            cmd += [
                f"-metadata:s:a:0", f"language={iso_a}",
                "-t", f"{total_dur:.3f}",
                "-movflags", "+faststart",
                str(out_mp4),
            ]
            subprocess.run(cmd, check=True)
            print(f"Assembled {out_mp4} ({width}x{height}, {fps}fps, {total_dur:.2f}s, lang={lang})")

        if args.multi_audio and video_only_ref is not None and len(produced_audio) > 1:
            mkv_out = out_dir / f"{project_id}_multilang.mkv"
            cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(video_only_ref)]
            for _, wav_p, _ in produced_audio:
                cmd += ["-i", str(wav_p)]
            for _, _, srt_p in produced_audio:
                cmd += ["-i", str(srt_p)]
            cmd += ["-map", "0:v:0"]
            for i in range(len(produced_audio)):
                cmd += ["-map", f"{1 + i}:a:0"]
            for i in range(len(produced_audio)):
                cmd += ["-map", f"{1 + len(produced_audio) + i}:s:0"]
            cmd += ["-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-c:s", "srt"]
            for i, (lang, _, _) in enumerate(produced_audio):
                iso = ISO639_2.get(lang, lang)
                cmd += [f"-metadata:s:a:{i}", f"language={iso}", f"-metadata:s:s:{i}", f"language={iso}"]
            cmd += [str(mkv_out)]
            subprocess.run(cmd, check=True)
            print(f"Assembled multi-language container {mkv_out}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
