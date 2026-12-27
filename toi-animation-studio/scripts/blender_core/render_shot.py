#!/usr/bin/env python3
"""Headless Blender shot runner for TOI Animation Studio.

Usage:
  blender -b --factory-startup --python scripts/blender_core/render_shot.py -- \
    --project examples/the_lie_bell --profile preview --mode stills
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

import bpy
from mathutils import Vector

SCRIPT_DIR = Path(__file__).resolve().parent
STUDIO_ROOT = SCRIPT_DIR.parent.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from character_builder import build_character  # noqa: E402
from place_library import build_place, build_standalone_props  # noqa: E402
from pose_and_act import apply_character_blocking  # noqa: E402
from style_engine import apply_style_to_scene  # noqa: E402


def reset_scene() -> bpy.types.Scene:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.world = bpy.data.worlds.new("World")
    return scene


def _aim_cam(cam_obj: bpy.types.Object, target: Vector) -> None:
    direction = target - cam_obj.location
    if direction.length > 1e-6:
        cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def build_camera(
    scene: bpy.types.Scene,
    cam_cfg: dict,
    style_cfg: dict,
    profile_cfg: dict,
    duration_sec: float,
    fps: int,
    aspect_ratio: str,
) -> bpy.types.Object:
    cam_data = bpy.data.cameras.new("TOI_Camera")
    cam_obj = bpy.data.objects.new("TOI_Camera", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    loc0 = Vector(cam_cfg.get("location", [0.0, -2.5, 1.48]))
    tgt0 = Vector(cam_cfg.get("target", [0.0, 0.0, 1.35]))
    lens0 = float(cam_cfg.get("lens_mm", 45.0))
    # Auto pull-back slight widening on vertical 9:16 so characters never crop horizontally
    if aspect_ratio == "9:16" and not cam_cfg.get("vertical_adjusted", False):
        lens0 = max(24.0, lens0 * 0.78)

    cam_data.lens = lens0
    cam_data.clip_start = 0.05
    cam_data.clip_end = 100.0
    cam_obj.location = loc0
    _aim_cam(cam_obj, tgt0)

    # Depth of field
    style_dof = bool(style_cfg.get("camera_defaults", {}).get("dof_enabled", False))
    use_dof = bool(cam_cfg.get("dof_enabled", style_dof)) and bool(profile_cfg.get("use_dof", False))
    cam_data.dof.use_dof = use_dof
    if use_dof:
        cam_data.dof.focus_distance = max(0.3, (tgt0 - loc0).length)
        cam_data.dof.aperture_fstop = float(cam_cfg.get("fstop", style_cfg.get("camera_defaults", {}).get("fstop", 3.2)))

    move = cam_cfg.get("move") or {"kind": "static"}
    kind = move.get("kind", "static")
    total_frames = max(2, int(round(duration_sec * fps)))

    if kind == "static":
        return cam_obj

    cam_obj.keyframe_insert(data_path="location", frame=1)
    cam_obj.keyframe_insert(data_path="rotation_euler", frame=1)
    cam_data.keyframe_insert(data_path="lens", frame=1)

    if kind in ("push_in", "pull_out", "pan"):
        loc1 = Vector(move.get("end_location", list(loc0)))
        tgt1 = Vector(move.get("end_target", list(tgt0)))
        lens1 = float(move.get("end_lens_mm", lens0))
        cam_obj.location = loc1
        _aim_cam(cam_obj, tgt1)
        cam_data.lens = lens1
        cam_obj.keyframe_insert(data_path="location", frame=total_frames)
        cam_obj.keyframe_insert(data_path="rotation_euler", frame=total_frames)
        cam_data.keyframe_insert(data_path="lens", frame=total_frames)
    elif kind == "orbit_slow":
        deg = float(move.get("angle_deg", 12.0))
        offset = loc0 - tgt0
        for fr in range(1, total_frames + 1, max(4, total_frames // 8)):
            u = (fr - 1) / float(total_frames - 1)
            ang = math.radians(deg * u)
            nx = offset.x * math.cos(ang) - offset.y * math.sin(ang)
            ny = offset.x * math.sin(ang) + offset.y * math.cos(ang)
            cam_obj.location = tgt0 + Vector((nx, ny, offset.z))
            _aim_cam(cam_obj, tgt0)
            cam_obj.keyframe_insert(data_path="location", frame=fr)
            cam_obj.keyframe_insert(data_path="rotation_euler", frame=fr)
    elif kind == "handheld_subtle":
        amp = float(move.get("amplitude", 0.018))
        for fr in range(1, total_frames + 1, max(3, fps // 6)):
            t = (fr - 1) / float(fps)
            drift = Vector((amp * math.sin(t * 3.1), 0.0, amp * 0.7 * math.sin(t * 4.7 + 0.8)))
            cam_obj.location = loc0 + drift
            _aim_cam(cam_obj, tgt0)
            cam_obj.keyframe_insert(data_path="location", frame=fr)
            cam_obj.keyframe_insert(data_path="rotation_euler", frame=fr)

    return cam_obj


def parse_cli_args() -> argparse.Namespace:
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    parser = argparse.ArgumentParser(description="Headless Blender shot renderer for TOI Animation Studio.")
    parser.add_argument("--project", required=True, help="Episode directory containing project.json.")
    parser.add_argument("--profile", default=None, help="Render profile (preview|draft|final).")
    parser.add_argument("--mode", default=None, choices=["stills", "sequence"], help="Render preview stills or full sequence.")
    parser.add_argument("--shots", default=None, help="Comma-separated subset of shot IDs (e.g. s01,s04).")
    parser.add_argument("--style", default=None, help="Override style lock (3d_stylized|2d_drawn).")
    parser.add_argument("--only-mid", action="store_true", help="In stills mode, render only the midpoint frame per shot.")
    return parser.parse_args(argv)


def main() -> int:
    args = parse_cli_args()
    project_dir = Path(args.project).resolve()
    project = json.loads((project_dir / "project.json").read_text(encoding="utf-8"))
    characters_doc = json.loads((project_dir / project["paths"]["characters"]).read_text(encoding="utf-8"))
    storyboard = json.loads((project_dir / project["paths"]["storyboard"]).read_text(encoding="utf-8"))
    styles_doc = json.loads((STUDIO_ROOT / "config" / "styles.json").read_text(encoding="utf-8"))
    profiles_doc = json.loads((STUDIO_ROOT / "config" / "render_profiles.json").read_text(encoding="utf-8"))

    timings_path = project_dir / project["paths"].get("timings", "audio/timings.json")
    timings = json.loads(timings_path.read_text(encoding="utf-8")) if timings_path.exists() else None
    timings_by_beat: dict[str, dict] = {}
    dur_by_shot: dict[str, float] = {}
    if timings:
        for b in timings.get("beats", []):
            timings_by_beat[b["id"]] = b
            sid = b.get("shot_id", "")
            dur_by_shot[sid] = dur_by_shot.get(sid, 0.0) + float(b.get("duration_sec", 0.0)) + float(
                b.get("pause_after_sec", 0.0)
            )

    profile_name = args.profile or project.get("render_profile", "preview")
    profile_cfg = profiles_doc["profiles"][profile_name]
    mode = args.mode or profile_cfg.get("default_mode", "stills")
    style_name = args.style or project.get("style", "3d_stylized")
    aspect = project.get("aspect_ratio", "16:9")
    base_res = profiles_doc["aspect_ratios"].get(aspect, {"width": 1920, "height": 1080})
    scale = float(profile_cfg.get("resolution_scale", 1.0))
    width = max(64, int(round(base_res["width"] * scale / 2.0)) * 2)
    height = max(64, int(round(base_res["height"] * scale / 2.0)) * 2)
    fps = int(profile_cfg.get("fps", project.get("fps", 24)))

    chars_map = characters_doc.get("characters", {})
    subset = {s.strip() for s in args.shots.split(",") if s.strip()} if args.shots else None

    stills_dir = project_dir / "renders" / "stills"
    shots_dir = project_dir / "renders" / "shots"
    stills_dir.mkdir(parents=True, exist_ok=True)
    shots_dir.mkdir(parents=True, exist_ok=True)

    fraction_labels = {0.15: "start", 0.5: "mid", 0.85: "end"}
    still_fracs = [0.5] if args.only_mid else profile_cfg.get("still_fractions", [0.15, 0.5, 0.85])

    for shot in storyboard.get("shots", []):
        sid = shot["id"]
        if subset is not None and sid not in subset:
            continue
        t0 = time.time()
        dur = max(0.5, dur_by_shot.get(sid, float(shot.get("duration_sec", 3.5))))
        total_frames = max(2, int(round(dur * fps)))

        scene = reset_scene()
        scene.frame_start = 1
        scene.frame_end = total_frames

        style_cfg = apply_style_to_scene(
            scene=scene,
            style_name=style_name,
            styles_doc=styles_doc,
            time_of_day=shot.get("time_of_day", "day"),
            profile_cfg=profile_cfg,
            width=width,
            height=height,
            fps=fps,
        )
        build_place(scene, shot.get("place", "dark_void"), style_cfg, shot.get("time_of_day", "day"))
        build_standalone_props(scene, shot.get("props", []) or [], style_cfg, dur, fps)

        cam_cfg = shot.get("camera", {})
        cam_loc = cam_cfg.get("location", [0.0, -2.5, 1.48])
        build_camera(scene, cam_cfg, style_cfg, profile_cfg, dur, fps, aspect)

        # Build characters first so eye-line look_at can reference sibling positions
        char_positions = {
            c["id"]: Vector(c.get("position", [0.0, 0.0, 0.0]))
            for c in (shot.get("characters", []) or [])
        }
        for placement in shot.get("characters", []) or []:
            cid = placement["id"]
            if cid not in chars_map:
                print(f"WARN: Character '{cid}' missing in characters.json (shot {sid})")
                continue
            rig = build_character(scene, cid, chars_map[cid], style_cfg)
            p_copy = dict(placement)
            p_copy["_camera_location"] = cam_loc
            apply_character_blocking(rig, p_copy, dur, fps, timings_by_beat, char_positions)

        if mode == "stills":
            for frac in still_fracs:
                fr = max(1, min(total_frames, int(round(1 + frac * (total_frames - 1)))))
                tag = fraction_labels.get(round(float(frac), 2), f"p{int(round(frac * 100)):03d}")
                scene.frame_set(fr)
                out_file = stills_dir / f"{sid}_{tag}.png"
                scene.render.filepath = str(out_file)
                bpy.ops.render.render(write_still=True)
            print(f"[TOI] Shot {sid}: rendered {len(still_fracs)} still(s) @ {width}x{height} ({style_name}) in {time.time() - t0:.1f}s")
        else:
            shot_out = shots_dir / sid
            shot_out.mkdir(parents=True, exist_ok=True)
            scene.render.filepath = str(shot_out / "frame_")
            scene.render.use_file_extension = True
            bpy.ops.render.render(animation=True)
            print(f"[TOI] Shot {sid}: rendered {total_frames} frames @ {width}x{height} ({fps}fps) in {time.time() - t0:.1f}s")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
