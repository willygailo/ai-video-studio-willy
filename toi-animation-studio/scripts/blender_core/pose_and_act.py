"""Reusable procedural animation primitives, expressions, eye-line & lip-sync.

Cross-version compatible with Blender 4.x (action.fcurves) and Blender 5.x
(action.layers -> strips -> channelbags -> fcurves).
"""

from __future__ import annotations

import math
from typing import Any, Iterator

import bpy
from mathutils import Vector

from character_builder import _bind_to_bone, _create_box, _create_capsule_between, _create_torus, _create_uv_sphere
from style_engine import make_material

# Expression table aligned with references/camera_and_blocking.md
EXPRESSIONS: dict[str, dict[str, Any]] = {
    "neutral": {
        "brow_z": 0.0,
        "brow_roll": 0.0,
        "lid_scale": 0.06,
        "pupil_scale": 1.0,
        "mouth": {"jaw_open": 0.0, "smile": 0.0, "frown": 0.0, "o_shape": 0.0, "wide": 0.0, "smirk": 0.0},
    },
    "curious": {
        "brow_z": 0.008,
        "brow_L_extra_z": 0.012,
        "brow_roll": -6.0,
        "lid_scale": 0.04,
        "pupil_scale": 1.05,
        "mouth": {"jaw_open": 0.0, "smile": 0.15, "frown": 0.0, "o_shape": 0.12, "wide": 0.0, "smirk": 0.0},
    },
    "happy": {
        "brow_z": 0.010,
        "brow_roll": -5.0,
        "lid_scale": 0.18,
        "pupil_scale": 1.06,
        "mouth": {"jaw_open": 0.18, "smile": 0.92, "frown": 0.0, "o_shape": 0.0, "wide": 0.0, "smirk": 0.0},
    },
    "shock": {
        "brow_z": 0.024,
        "brow_roll": -9.0,
        "lid_scale": 0.02,
        "pupil_scale": 0.72,
        "mouth": {"jaw_open": 0.35, "smile": 0.0, "frown": 0.0, "o_shape": 0.85, "wide": 0.0, "smirk": 0.0},
    },
    "worried": {
        "brow_z": 0.006,
        "brow_roll": -18.0,
        "lid_scale": 0.24,
        "pupil_scale": 0.94,
        "mouth": {"jaw_open": 0.0, "smile": 0.0, "frown": 0.52, "o_shape": 0.0, "wide": 0.1, "smirk": 0.0},
    },
    "sad": {
        "brow_z": -0.008,
        "brow_roll": -22.0,
        "lid_scale": 0.42,
        "pupil_scale": 0.92,
        "mouth": {"jaw_open": 0.0, "smile": 0.0, "frown": 0.88, "o_shape": 0.0, "wide": 0.0, "smirk": 0.0},
    },
    "angry": {
        "brow_z": -0.016,
        "brow_roll": 24.0,
        "lid_scale": 0.34,
        "pupil_scale": 0.86,
        "mouth": {"jaw_open": 0.12, "smile": 0.0, "frown": 0.62, "o_shape": 0.0, "wide": 0.45, "smirk": 0.0},
    },
    "smirk": {
        "brow_z": 0.005,
        "brow_L_extra_z": 0.012,
        "brow_roll": 5.0,
        "lid_scale": 0.18,
        "pupil_scale": 0.98,
        "mouth": {"jaw_open": 0.0, "smile": 0.15, "frown": 0.0, "o_shape": 0.0, "wide": 0.0, "smirk": 0.95},
    },
}


def iter_action_fcurves(action: bpy.types.Action | None) -> Iterator[Any]:
    """Iterate F-curves across Blender 4.x legacy actions and 5.x layered actions."""
    if action is None:
        return
    if hasattr(action, "fcurves"):
        yield from action.fcurves
        return
    if hasattr(action, "layers"):
        for layer in action.layers:
            for strip in getattr(layer, "strips", []):
                for bag in getattr(strip, "channelbags", []):
                    yield from getattr(bag, "fcurves", [])


def _set_rot_deg(pb: bpy.types.PoseBone, rx: float, ry: float, rz: float, frame: int) -> None:
    pb.rotation_mode = "XYZ"
    pb.rotation_euler = (math.radians(rx), math.radians(ry), math.radians(rz))
    pb.keyframe_insert(data_path="rotation_euler", frame=frame)


def _set_loc(pb: bpy.types.PoseBone, x: float, y: float, z: float, frame: int) -> None:
    pb.location = (x, y, z)
    pb.keyframe_insert(data_path="location", frame=frame)


def _set_scale(pb: bpy.types.PoseBone, sx: float, sy: float, sz: float, frame: int) -> None:
    pb.scale = (sx, sy, sz)
    pb.keyframe_insert(data_path="scale", frame=frame)


def apply_expression(rig: dict[str, Any], expr_name: str, frame: int) -> None:
    arm = rig["armature"]
    mouth = rig["mouth"]
    cfg = EXPRESSIONS.get(expr_name, EXPRESSIONS["neutral"])

    bz = float(cfg.get("brow_z", 0.0))
    b_extra_l = float(cfg.get("brow_L_extra_z", 0.0))
    roll = float(cfg.get("brow_roll", 0.0))
    lid_s = float(cfg.get("lid_scale", 0.06))
    pup_s = float(cfg.get("pupil_scale", 1.0))

    pb = arm.pose.bones
    # brow local Y = +Z world, local Z = -Y world (frontal tilt)
    _set_loc(pb["brow_L"], 0.0, bz + b_extra_l, 0.0, frame)
    _set_loc(pb["brow_R"], 0.0, bz, 0.0, frame)
    _set_rot_deg(pb["brow_L"], 0.0, 0.0, roll, frame)
    _set_rot_deg(pb["brow_R"], 0.0, 0.0, -roll, frame)
    # lid local Y points straight down (-Z world)
    _set_scale(pb["lid_L"], 1.0, lid_s, 1.0, frame)
    _set_scale(pb["lid_R"], 1.0, lid_s, 1.0, frame)
    _set_scale(pb["pupil_L"], pup_s, 1.0, pup_s, frame)
    _set_scale(pb["pupil_R"], pup_s, 1.0, pup_s, frame)

    if mouth and mouth.data.shape_keys:
        mvals = cfg["mouth"]
        for kb in mouth.data.shape_keys.key_blocks:
            if kb.name == "Basis":
                continue
            kb.value = float(mvals.get(kb.name, 0.0))
            kb.keyframe_insert(data_path="value", frame=frame)


def apply_look_at(rig: dict[str, Any], char_pos: Vector, char_rot_z_deg: float, target_pt: Vector, frame: int) -> None:
    """Turn head gently + shift pupils toward target_pt within safe anti-clipping clamps."""
    head_pos = char_pos + Vector((0.0, 0.0, rig["head_center_z"]))
    delta = target_pt - head_pos
    if delta.length < 1e-4:
        return
    # Character front is -Y at rot_z = 0
    desired_yaw = math.degrees(math.atan2(delta.x, -delta.y))
    rel_yaw = ((desired_yaw - char_rot_z_deg + 180.0) % 360.0) - 180.0
    rel_yaw = max(-30.0, min(30.0, rel_yaw))
    horiz = max(0.05, math.hypot(delta.x, delta.y))
    pitch = max(-16.0, min(20.0, math.degrees(math.atan2(delta.z, horiz))))

    pb = rig["armature"].pose.bones
    # head local X = +X world, so negative X rotation tilts gaze UP (+Z)
    _set_rot_deg(pb["head"], -pitch * 0.72, 0.0, rel_yaw * 0.65, frame)
    # pupil local X = -X world
    eye_shift_x = max(-0.012, min(0.012, -rel_yaw / 900.0))
    for side in ("L", "R"):
        _set_loc(pb[f"pupil_{side}"], eye_shift_x, 0.0, 0.0, frame)


def attach_held_prop(rig: dict[str, Any], hand: str, prop_type: str, pose_kind: str, f_start: int, f_end: int) -> None:
    arm = rig["armature"]
    col = rig["collection"]
    style_cfg = rig["style_cfg"]
    sx = 1.0 if hand == "L" else -1.0
    wr_x = sx * (rig["shoulder_x"] + 0.06)
    wr_z = rig["shoulder_z"] - rig["arm_len"]
    hand_pt = (wr_x, -0.05, wr_z - 0.03)
    p = f"prop_{rig['id']}_{prop_type}_{hand}"

    objs = []
    if prop_type == "coffee_mug":
        m_mug = make_material(f"{p}_body", "#EDE6DA", style_cfg, role="env")
        m_liq = make_material(f"{p}_coffee", "#4A2C1D", style_cfg, role="eye")
        objs.append(_create_capsule_between(f"{p}_cyl", (hand_pt[0], hand_pt[1], hand_pt[2] - 0.04), (hand_pt[0], hand_pt[1], hand_pt[2] + 0.07), 0.042, 0.042, mat=m_mug, collection=col))
        objs.append(_create_torus(f"{p}_handle", (hand_pt[0] + sx * 0.046, hand_pt[1], hand_pt[2] + 0.015), 0.025, 0.008, rotation_xyz=(math.radians(90), 0.0, 0.0), mat=m_mug, collection=col))
        objs.append(_create_uv_sphere(f"{p}_liq", (hand_pt[0], hand_pt[1], hand_pt[2] + 0.065), (0.036, 0.036, 0.008), mat=m_liq, collection=col))
    elif prop_type == "phone":
        m_ph = make_material(f"{p}_ph", "#1E222B", style_cfg, role="metal")
        m_scr = make_material(f"{p}_scr", "#7CC4FA", style_cfg, role="emissive", emission_strength=1.8)
        objs.append(_create_box(f"{p}_body", hand_pt, (0.068, 0.012, 0.135), bevel=0.004, mat=m_ph, collection=col))
        objs.append(_create_box(f"{p}_screen", (hand_pt[0], hand_pt[1] - 0.006, hand_pt[2]), (0.058, 0.004, 0.116), bevel=0.002, mat=m_scr, collection=col))
    elif prop_type == "notebook":
        m_nb = make_material(f"{p}_nb", "#B84C4C", style_cfg, role="cloth")
        objs.append(_create_box(f"{p}_body", (hand_pt[0], hand_pt[1] - 0.03, hand_pt[2] + 0.02), (0.14, 0.022, 0.19), bevel=0.005, mat=m_nb, collection=col))
    elif prop_type == "flower":
        m_st = make_material(f"{p}_stem", "#4D8A4D", style_cfg, role="cloth")
        m_pt = make_material(f"{p}_pet", "#F2A1B3", style_cfg, role="cloth")
        m_ct = make_material(f"{p}_ctr", "#F2C94C", style_cfg, role="cloth")
        objs.append(_create_capsule_between(f"{p}_st", hand_pt, (hand_pt[0], hand_pt[1] - 0.02, hand_pt[2] + 0.22), 0.007, 0.006, mat=m_st, collection=col))
        objs.append(_create_uv_sphere(f"{p}_hd", (hand_pt[0], hand_pt[1] - 0.02, hand_pt[2] + 0.23), (0.055, 0.055, 0.022), mat=m_pt, collection=col))
        objs.append(_create_uv_sphere(f"{p}_c", (hand_pt[0], hand_pt[1] - 0.02, hand_pt[2] + 0.245), (0.024, 0.024, 0.015), mat=m_ct, collection=col))
    elif prop_type == "umbrella":
        m_umb = make_material(f"{p}_umb", "#3A5A8C", style_cfg, role="cloth")
        objs.append(_create_capsule_between(f"{p}_rod", hand_pt, (hand_pt[0], hand_pt[1], hand_pt[2] + 0.72), 0.010, 0.010, mat=m_umb, collection=col))
        objs.append(_create_uv_sphere(f"{p}_canopy", (hand_pt[0], hand_pt[1], hand_pt[2] + 0.68), (0.48, 0.48, 0.16), mat=m_umb, collection=col))
    else:  # bell_pendant / handbell
        m_brass = make_material(f"{p}_brass", "#F0B44A", style_cfg, role="metal")
        objs.append(_create_uv_sphere(f"{p}_dome", (hand_pt[0], hand_pt[1], hand_pt[2] + 0.05), (0.048, 0.048, 0.052), mat=m_brass, collection=col))
        objs.append(_create_torus(f"{p}_rim", (hand_pt[0], hand_pt[1], hand_pt[2] + 0.01), 0.050, 0.010, mat=m_brass, collection=col))

    for obj in objs:
        _bind_to_bone(obj, arm, f"hand_{hand}")

    # Arm pose offset slightly outward (local Z = +Y world abduction) so props never mask mouth/eyes
    pb = arm.pose.bones
    ua = pb[f"upper_arm_{hand}"]
    fa = pb[f"forearm_{hand}"]
    if pose_kind == "raised":
        _set_rot_deg(ua, -58.0, 0.0, sx * -20.0, f_start)
        _set_rot_deg(fa, -48.0, 0.0, 0.0, f_start)
        _set_rot_deg(ua, -58.0, 0.0, sx * -20.0, f_end)
    elif pose_kind == "offer":
        _set_rot_deg(ua, -44.0, 0.0, sx * -14.0, f_start)
        _set_rot_deg(fa, -22.0, 0.0, 0.0, f_start)
        _set_rot_deg(ua, -44.0, 0.0, sx * -14.0, f_end)
    else:  # chest
        _set_rot_deg(ua, -28.0, 0.0, sx * -18.0, f_start)
        _set_rot_deg(fa, -68.0, 0.0, 0.0, f_start)
        _set_rot_deg(ua, -28.0, 0.0, sx * -18.0, f_end)


def apply_character_blocking(
    rig: dict[str, Any],
    placement: dict,
    duration_sec: float,
    fps: int,
    timings_by_beat: dict[str, dict],
    char_positions: dict[str, Vector],
) -> None:
    """Apply transform, expressions, eye-line, and reusable animation primitives."""
    arm = rig["armature"]
    pb = arm.pose.bones
    total_frames = max(2, int(round(duration_sec * fps)))

    base_pos = Vector(placement.get("position", [0.0, 0.0, 0.0]))
    rot_z_deg = float(placement.get("rotation_z_deg", 0.0))
    arm.location = base_pos
    arm.rotation_euler = (0.0, 0.0, math.radians(rot_z_deg))

    # Base expression at start + optional expression keyframes
    base_expr = placement.get("expression", "neutral")
    apply_expression(rig, base_expr, 1)
    shock_times: list[float] = []
    for ek in placement.get("expression_keyframes", []) or []:
        t_val = float(ek.get("t", 0.5))
        ef = max(1, min(total_frames, int(round(t_val * total_frames))))
        # Hold previous expression briefly before transitioning cleanly
        if ef > 4:
            apply_expression(rig, base_expr, ef - 4)
        apply_expression(rig, ek["expression"], ef)
        if ek["expression"] == "shock":
            shock_times.append(t_val * duration_sec)
        base_expr = ek["expression"]

    # Look-at eye-line target
    look_at = placement.get("look_at")
    target_pt = None
    if look_at == "camera":
        target_pt = Vector(placement.get("_camera_location", [0.0, -2.5, 1.48]))
    elif isinstance(look_at, str) and look_at in char_positions:
        target_pt = char_positions[look_at] + Vector((0.0, 0.0, rig["head_center_z"] * 0.96))
    elif isinstance(look_at, (list, tuple)) and len(look_at) == 3:
        target_pt = Vector(look_at)
    if target_pt is not None:
        apply_look_at(rig, base_pos, rot_z_deg, target_pt, 1)

    for act in placement.get("actions", []) or []:
        atype = act.get("type", "")
        f0 = max(1, int(round(float(act.get("start", 0.0)) * total_frames)))
        f1 = max(f0 + 1, min(total_frames, int(round(float(act.get("end", 1.0)) * total_frames))))

        if atype == "idle_breathe":
            amp = float(act.get("intensity", 1.0))
            cycle = max(12, int(round(fps * 2.8)))
            for fr in range(f0, f1 + 1, max(4, cycle // 4)):
                phase = (fr - f0) / float(cycle) * 2.0 * math.pi
                lift = 0.008 * amp * math.sin(phase)
                _set_loc(pb["chest"], 0.0, lift, 0.0, fr)
                _set_rot_deg(pb["chest"], 1.4 * amp * math.sin(phase), 0.0, 0.0, fr)

        elif atype == "blink":
            lid_rest = float(EXPRESSIONS.get(placement.get("expression", "neutral"), EXPRESSIONS["neutral"])["lid_scale"])
            for bt in act.get("times", [1.0, 3.2]):
                # Avoid blinking on peak shock frames
                if any(abs(float(bt) - st) < 0.35 for st in shock_times):
                    continue
                bf = int(round(float(bt) * fps))
                if 2 <= bf <= total_frames - 3:
                    _set_scale(pb["lid_L"], 1.0, lid_rest, 1.0, bf - 2)
                    _set_scale(pb["lid_R"], 1.0, lid_rest, 1.0, bf - 2)
                    _set_scale(pb["lid_L"], 1.0, 1.05, 1.0, bf)
                    _set_scale(pb["lid_R"], 1.0, 1.05, 1.0, bf)
                    _set_scale(pb["lid_L"], 1.0, lid_rest, 1.0, bf + 3)
                    _set_scale(pb["lid_R"], 1.0, lid_rest, 1.0, bf + 3)

        elif atype == "head_turn":
            yaw = float(act.get("yaw_deg", 12.0))
            pitch = float(act.get("pitch_deg", 0.0))
            _set_rot_deg(pb["head"], pb["head"].rotation_euler.x * 57.2958, 0.0, pb["head"].rotation_euler.z * 57.2958, f0)
            _set_rot_deg(pb["head"], max(-18.0, min(22.0, pitch)), 0.0, max(-34.0, min(34.0, yaw)), f1)

        elif atype == "lip_sync":
            beat_id = act.get("beat_id", "")
            bt = timings_by_beat.get(beat_id)
            mouth = rig["mouth"]
            if bt and mouth and mouth.data.shape_keys:
                env = bt.get("amplitude_envelope", [])
                env_fps = float(bt.get("envelope_fps", fps))
                kb = mouth.data.shape_keys.key_blocks.get("jaw_open")
                if kb and env:
                    for fr in range(1, total_frames + 1):
                        sec = (fr - 1) / float(fps)
                        idx = int(round(sec * env_fps))
                        amp_v = float(env[idx]) if 0 <= idx < len(env) else 0.0
                        kb.value = min(1.0, amp_v * 0.92)
                        kb.keyframe_insert(data_path="value", frame=fr)
                        if fr % 4 == 1 and amp_v > 0.25:
                            _set_rot_deg(pb["neck"], -2.2 * amp_v, 0.0, 0.0, fr)

        elif atype == "walk":
            p_from = Vector(act.get("from", list(base_pos)))
            p_to = Vector(act.get("to", list(base_pos)))
            arm.location = p_from
            arm.keyframe_insert(data_path="location", frame=f0)
            arm.location = p_to
            arm.keyframe_insert(data_path="location", frame=f1)
            steps = max(2, int(act.get("steps", 4)))
            span = max(2, f1 - f0)
            for s in range(steps + 1):
                fr = f0 + int(round(span * s / float(steps)))
                swing = 26.0 if s % 2 == 0 else -26.0
                _set_rot_deg(pb["thigh_L"], swing, 0.0, 0.0, fr)
                _set_rot_deg(pb["thigh_R"], -swing, 0.0, 0.0, fr)
                _set_rot_deg(pb["upper_arm_L"], -swing * 0.72, 0.0, 0.0, fr)
                _set_rot_deg(pb["upper_arm_R"], swing * 0.72, 0.0, 0.0, fr)
                _set_loc(pb["pelvis"], 0.0, 0.025 * (1.0 if s % 2 == 0 else -0.5), 0.0, fr)
            _set_rot_deg(pb["thigh_L"], 0.0, 0.0, 0.0, f1)
            _set_rot_deg(pb["thigh_R"], 0.0, 0.0, 0.0, f1)

        elif atype == "point":
            hand = act.get("hand", "R")
            sx = 1.0 if hand == "L" else -1.0
            _set_rot_deg(pb[f"upper_arm_{hand}"], -82.0, 0.0, sx * -12.0, f0)
            _set_rot_deg(pb[f"forearm_{hand}"], -12.0, 0.0, 0.0, f0)
            _set_rot_deg(pb[f"upper_arm_{hand}"], -80.0, 0.0, sx * -12.0, f1)

        elif atype == "shock":
            shock_times.append((f0 / float(fps)))
            _set_rot_deg(pb["chest"], 0.0, 0.0, 0.0, max(1, f0 - 3))
            _set_rot_deg(pb["chest"], -10.0, 0.0, 0.0, f0)
            _set_rot_deg(pb["upper_arm_L"], -32.0, 0.0, -24.0, f0)
            _set_rot_deg(pb["upper_arm_R"], -32.0, 0.0, 24.0, f0)
            _set_rot_deg(pb["forearm_L"], -62.0, 0.0, 0.0, f0)
            _set_rot_deg(pb["forearm_R"], -62.0, 0.0, 0.0, f0)
            _set_rot_deg(pb["chest"], -6.0, 0.0, 0.0, f1)

        elif atype == "sad_slump":
            inten = float(act.get("intensity", 0.9))
            _set_rot_deg(pb["spine"], 14.0 * inten, 0.0, 0.0, f0)
            _set_rot_deg(pb["chest"], 12.0 * inten, 0.0, 0.0, f0)
            _set_rot_deg(pb["head"], 16.0 * inten, 0.0, 0.0, f0)
            _set_rot_deg(pb["upper_arm_L"], 10.0 * inten, 0.0, -8.0, f0)
            _set_rot_deg(pb["upper_arm_R"], 10.0 * inten, 0.0, 8.0, f0)
            _set_rot_deg(pb["spine"], 16.0 * inten, 0.0, 0.0, f1)

        elif atype == "wave":
            hand = act.get("hand", "R")
            sx = 1.0 if hand == "L" else -1.0
            _set_rot_deg(pb[f"upper_arm_{hand}"], -112.0, 0.0, sx * 28.0, f0)
            step_f = max(4, fps // 4)
            for idx, fr in enumerate(range(f0, f1 + 1, step_f)):
                osc = 20.0 if idx % 2 == 0 else -16.0
                _set_rot_deg(pb[f"forearm_{hand}"], -22.0, 0.0, sx * osc, fr)

        elif atype == "sit":
            seat_h = float(act.get("seat_height", 0.45))
            drop = rig["pelvis_z"] - (seat_h + 0.06)
            _set_loc(pb["pelvis"], 0.0, -drop, 0.0, 1)
            _set_rot_deg(pb["thigh_L"], -86.0, 4.0, 0.0, 1)
            _set_rot_deg(pb["thigh_R"], -86.0, -4.0, 0.0, 1)
            _set_rot_deg(pb["shin_L"], 86.0, 0.0, 0.0, 1)
            _set_rot_deg(pb["shin_R"], 86.0, 0.0, 0.0, 1)
            _set_loc(pb["pelvis"], 0.0, -drop, 0.0, total_frames)

        elif atype == "hold_prop":
            attach_held_prop(
                rig,
                hand=act.get("hand", "R"),
                prop_type=act.get("prop", "coffee_mug"),
                pose_kind=act.get("pose", "chest"),
                f_start=f0,
                f_end=f1,
            )

    # Gently smooth keyframe interpolation across Blender 4.x & 5.x
    if arm.animation_data and arm.animation_data.action:
        for fc in iter_action_fcurves(arm.animation_data.action):
            for kp in fc.keyframe_points:
                kp.interpolation = "BEZIER"
