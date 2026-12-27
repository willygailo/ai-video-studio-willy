#!/usr/bin/env python3
"""Scaffold a new TOI Animation Studio episode folder with state tracking."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

STUDIO_ROOT = Path(__file__).resolve().parent.parent
STYLES_PATH = STUDIO_ROOT / "config" / "styles.json"
PROFILES_PATH = STUDIO_ROOT / "config" / "render_profiles.json"

STATE_KEYS = [
    "1_brief",
    "2_style_and_format",
    "3_script",
    "4_cast_and_places",
    "5_voice_and_sfx",
    "6_storyboard_and_previews",
    "7_contact_sheet_review",
    "8_final_render_and_assemble",
]


def utc_now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", text.strip().lower()).strip("_")
    return slug or "episode"


def load_valid_keys(path: Path, top_key: str) -> list[str]:
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return list(data.get(top_key, {}).keys())


def build_project_json(
    project_id: str,
    title: str,
    logline: str,
    style: str,
    aspect_ratio: str,
    render_profile: str,
    fps: int,
    languages: list[str],
) -> dict:
    now = utc_now_iso()
    steps = {
        key: {
            "status": "in_progress" if idx == 0 else "pending",
            "notes": "",
            "updated_at": now if idx == 0 else None,
        }
        for idx, key in enumerate(STATE_KEYS)
    }
    return {
        "schema_version": "1.0",
        "project_id": project_id,
        "title": title,
        "logline": logline,
        "style": style,
        "aspect_ratio": aspect_ratio,
        "fps": fps,
        "render_profile": render_profile,
        "languages": languages,
        "default_language": languages[0],
        "state": {
            "current_step": 1,
            "steps": steps,
            "revisions": [],
        },
        "paths": {
            "characters": "characters.json",
            "script": "script.json",
            "storyboard": "storyboard.json",
            "timings": "audio/timings.json",
            "sfx_dir": "audio/sfx",
            "voice_dir": "audio/voice",
            "renders_dir": "renders",
            "contact_sheet": "renders/contact_sheet.png",
            "output_dir": "output",
        },
        "audio": {
            "sample_rate": 48000,
            "ambient_track": "audio/music/ambient_bed.wav",
            "ambient_volume_db": -22.0,
            "sfx_volume_db": -6.0,
            "voice_volume_db": 0.0,
        },
        "created_at": now,
        "updated_at": now,
    }


def build_starter_characters() -> dict:
    return {
        "schema_version": "1.0",
        "characters": {
            "you": {
                "display_name": "You (Protagonist)",
                "role": "protagonist",
                "originality_note": "Original stylized geometric character; no copied IP.",
                "voice": {
                    "provider_hint": "auto",
                    "elevenlabs_voice_id": "",
                    "edge_voice": "en-US-AndrewNeural",
                    "espeak_voice": "en-us",
                    "rate": "+0%",
                    "pitch": "+0Hz",
                },
                "proportions": {
                    "height": 1.65,
                    "head_scale": 1.38,
                    "torso_height": 0.48,
                    "torso_width": 0.30,
                    "torso_depth": 0.20,
                    "arm_length": 0.52,
                    "leg_length": 0.66,
                    "limb_radius": 0.056,
                    "shoulder_width": 0.36,
                    "hand_scale": 1.05,
                    "foot_scale": 1.1,
                },
                "palette": {
                    "skin": "#ECC0A2",
                    "hair": "#2E2421",
                    "eyes": "#253042",
                    "sclera": "#F8F6F2",
                    "brows": "#241B18",
                    "mouth_inside": "#6F2530",
                    "lips": "#C2756E",
                    "top": "#357A9E",
                    "bottom": "#2B3242",
                    "shoes": "#E5E0D6",
                    "accent": "#F0B44A",
                },
                "hair": {"style": "messy_tuft", "volume": 1.05},
                "outfit": {"top": "hoodie", "bottom": "pants", "accessory": "none"},
                "default_expression": "curious",
            }
        },
        "narrator_voice": {
            "provider_hint": "auto",
            "elevenlabs_voice_id": "",
            "edge_voice": "en-US-ChristopherNeural",
            "espeak_voice": "en-us",
            "rate": "-4%",
            "pitch": "-2Hz",
        },
    }


def build_starter_script(title: str, logline: str) -> dict:
    return {
        "schema_version": "1.0",
        "title": title,
        "target_duration_sec": 60.0,
        "hook_type": "second_person_what_if",
        "beats": [
            {
                "id": "b01",
                "shot_id": "s01",
                "act": "hook",
                "speaker": "narrator",
                "character_on_camera": "you",
                "line": logline,
                "line_i18n": {},
                "emotion": "curious",
                "camera_note": "Medium close-up push-in establishing the premise.",
                "pause_after_sec": 0.35,
                "sfx": [{"id": "pop", "offset_sec": 0.0, "gain_db": -8.0}],
            }
        ],
    }


def build_starter_storyboard() -> dict:
    return {
        "schema_version": "1.0",
        "shots": [
            {
                "id": "s01",
                "beat_ids": ["b01"],
                "place": "bedroom",
                "time_of_day": "morning",
                "duration_sec": 4.0,
                "camera": {
                    "type": "mcu",
                    "location": [0.35, -2.05, 1.48],
                    "target": [0.0, 0.0, 1.38],
                    "lens_mm": 48.0,
                    "move": {
                        "kind": "push_in",
                        "end_location": [0.22, -1.72, 1.46],
                        "end_target": [0.0, 0.0, 1.40],
                    },
                    "dof_enabled": True,
                    "fstop": 3.2,
                },
                "characters": [
                    {
                        "id": "you",
                        "position": [0.0, 0.0, 0.0],
                        "rotation_z_deg": 0.0,
                        "look_at": "camera",
                        "expression": "curious",
                        "actions": [
                            {"type": "idle_breathe", "start": 0.0, "end": 1.0, "intensity": 1.0},
                            {"type": "blink", "times": [1.2, 3.1]},
                            {"type": "head_turn", "start": 0.2, "end": 0.7, "yaw_deg": 6.0, "pitch_deg": -3.0},
                        ],
                    }
                ],
                "props": [],
                "notes": "Starter hook shot.",
            }
        ],
    }


def update_step(project_dir: Path, step_num: int, status: str, note: str) -> int:
    proj_path = project_dir / "project.json"
    if not proj_path.exists():
        print(f"ERROR: {proj_path} not found.", file=sys.stderr)
        return 1
    if not (1 <= step_num <= len(STATE_KEYS)):
        print(f"ERROR: step must be between 1 and {len(STATE_KEYS)}.", file=sys.stderr)
        return 1

    data = json.loads(proj_path.read_text(encoding="utf-8"))
    key = STATE_KEYS[step_num - 1]
    now = utc_now_iso()
    data.setdefault("state", {}).setdefault("steps", {})
    data["state"]["steps"][key] = {
        "status": status,
        "notes": note,
        "updated_at": now,
    }
    data["state"]["current_step"] = step_num
    if note:
        data["state"].setdefault("revisions", []).append(
            {"at": now, "step": key, "status": status, "note": note}
        )
    data["updated_at"] = now
    proj_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(f"Updated {proj_path}: {key} -> {status}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Scaffold a TOI Animation Studio episode folder or update workflow state."
    )
    parser.add_argument("target", help="Episode folder name or path (created under --root if relative).")
    parser.add_argument("--root", default="projects", help="Parent directory for relative targets (default: projects).")
    parser.add_argument("--title", default=None, help="Episode title.")
    parser.add_argument(
        "--logline",
        default="What if you woke up tomorrow and one tiny rule changed everything?",
        help="Second-person hook premise.",
    )
    parser.add_argument("--style", default="3d_stylized", help="Locked style key from config/styles.json.")
    parser.add_argument("--aspect", default="16:9", choices=["16:9", "9:16", "1:1"], help="Aspect ratio.")
    parser.add_argument("--profile", default="preview", help="Initial render profile from config/render_profiles.json.")
    parser.add_argument("--fps", type=int, default=24, help="Final output frame rate (default: 24).")
    parser.add_argument("--languages", default="en", help="Comma-separated language codes (e.g. en,es).")
    parser.add_argument("--force", action="store_true", help="Overwrite existing JSON files.")
    parser.add_argument("--set-step", type=int, default=None, help="Update state machine step (1-8) instead of scaffolding.")
    parser.add_argument(
        "--status",
        default="done",
        choices=["pending", "in_progress", "approved", "done", "needs_fix"],
        help="Status to apply with --set-step.",
    )
    parser.add_argument("--note", default="", help="Optional note recorded with --set-step.")

    args = parser.parse_args()

    target_path = Path(args.target)
    if not target_path.is_absolute() and len(target_path.parts) == 1:
        project_dir = Path(args.root) / target_path
    else:
        project_dir = target_path

    if args.set_step is not None:
        return update_step(project_dir, args.set_step, args.status, args.note)

    valid_styles = load_valid_keys(STYLES_PATH, "styles")
    if valid_styles and args.style not in valid_styles:
        print(f"ERROR: Unknown style '{args.style}'. Valid: {valid_styles}", file=sys.stderr)
        return 1

    valid_profiles = load_valid_keys(PROFILES_PATH, "profiles")
    if valid_profiles and args.profile not in valid_profiles:
        print(f"ERROR: Unknown profile '{args.profile}'. Valid: {valid_profiles}", file=sys.stderr)
        return 1

    project_id = slugify(project_dir.name)
    title = args.title or project_id.replace("_", " ").title()
    languages = [code.strip().lower() for code in args.languages.split(",") if code.strip()] or ["en"]

    subdirs = [
        project_dir / "audio" / "sfx",
        project_dir / "audio" / "music",
        project_dir / "renders" / "stills",
        project_dir / "renders" / "shots",
        project_dir / "output",
    ]
    for lang in languages:
        subdirs.append(project_dir / "audio" / "voice" / lang)
    for d in subdirs:
        d.mkdir(parents=True, exist_ok=True)

    files = {
        "project.json": build_project_json(
            project_id=project_id,
            title=title,
            logline=args.logline,
            style=args.style,
            aspect_ratio=args.aspect,
            render_profile=args.profile,
            fps=args.fps,
            languages=languages,
        ),
        "characters.json": build_starter_characters(),
        "script.json": build_starter_script(title, args.logline),
        "storyboard.json": build_starter_storyboard(),
    }

    written = []
    skipped = []
    for filename, payload in files.items():
        fpath = project_dir / filename
        if fpath.exists() and not args.force:
            skipped.append(filename)
            continue
        fpath.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        written.append(filename)

    print(f"Scaffolded episode '{title}' at {project_dir.resolve()}")
    if written:
        print("  Created:", ", ".join(written))
    if skipped:
        print("  Kept existing:", ", ".join(skipped))
    print("  Next step: run sfx_synth.py, edit script.json / characters.json, then run voice_gen.py.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
