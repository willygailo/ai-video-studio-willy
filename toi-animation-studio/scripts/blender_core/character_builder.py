"""Procedural stylized character & armature generator from JSON spec.

Coordinate convention:
  - +Z up, feet flush at Z = 0.0
  - Front of face / chest / toes faces -Y at rotation_z_deg = 0
  - Character anatomical left (_L) is +X; right (_R) is -X

Rigid-weighted single-bone vertex groups let every body part, hair cluster,
facial feature, and mouth shape key stay in exact character-local coordinates
while pivoting cleanly around its anatomical joint.
"""

from __future__ import annotations

import math
from typing import Any

import bmesh
import bpy
from mathutils import Matrix, Vector

from style_engine import apply_smooth, make_material


def _make_collection(scene: bpy.types.Scene, name: str) -> bpy.types.Collection:
    col = bpy.data.collections.new(name)
    scene.collection.children.link(col)
    return col


def _create_uv_sphere(
    name: str,
    center: tuple[float, float, float],
    scale: tuple[float, float, float],
    segments: int = 24,
    rings: int = 16,
    mat: bpy.types.Material | None = None,
    collection: bpy.types.Collection | None = None,
    subsurf: int = 0,
) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=rings, radius=1.0)
    bmesh.ops.scale(bm, vec=scale, verts=bm.verts)
    bmesh.ops.translate(bm, vec=center, verts=bm.verts)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    if mat is not None:
        obj.data.materials.append(mat)
    (collection or bpy.context.scene.collection).objects.link(obj)
    apply_smooth(obj, subsurf_levels=subsurf)
    return obj


def _create_capsule_between(
    name: str,
    p0: tuple[float, float, float],
    p1: tuple[float, float, float],
    r0: float,
    r1: float,
    segments: int = 16,
    mat: bpy.types.Material | None = None,
    collection: bpy.types.Collection | None = None,
) -> bpy.types.Object:
    """Create a smooth rounded capsule/tapered limb connecting p0 -> p1."""
    v0 = Vector(p0)
    v1 = Vector(p1)
    diff = v1 - v0
    length = max(0.005, diff.length)
    mid = (v0 + v1) * 0.5
    rot = diff.normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()

    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=r0,
        radius2=r1,
        depth=length,
    )
    # Round caps with small hemispheres at both ends for toy/clay look
    bm_top = bmesh.new()
    bmesh.ops.create_uvsphere(bm_top, u_segments=segments, v_segments=8, radius=r1)
    bmesh.ops.translate(bm_top, vec=(0.0, 0.0, length * 0.5), verts=bm_top.verts)
    bm_bot = bmesh.new()
    bmesh.ops.create_uvsphere(bm_bot, u_segments=segments, v_segments=8, radius=r0)
    bmesh.ops.translate(bm_bot, vec=(0.0, 0.0, -length * 0.5), verts=bm_bot.verts)

    for extra in (bm_top, bm_bot):
        tmp = bpy.data.meshes.new("_tmp_cap")
        extra.to_mesh(tmp)
        extra.free()
        bm.from_mesh(tmp)
        bpy.data.meshes.remove(tmp)

    xform = Matrix.Translation(mid) @ rot
    bmesh.ops.transform(bm, matrix=xform, verts=bm.verts)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    if mat is not None:
        obj.data.materials.append(mat)
    (collection or bpy.context.scene.collection).objects.link(obj)
    apply_smooth(obj, subsurf_levels=0)
    return obj


def _create_box(
    name: str,
    center: tuple[float, float, float],
    size: tuple[float, float, float],
    bevel: float = 0.015,
    mat: bpy.types.Material | None = None,
    collection: bpy.types.Collection | None = None,
) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    if bevel > 0.0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=2, affect="EDGES", clamp_overlap=True)
    bmesh.ops.translate(bm, vec=center, verts=bm.verts)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    if mat is not None:
        obj.data.materials.append(mat)
    (collection or bpy.context.scene.collection).objects.link(obj)
    apply_smooth(obj, subsurf_levels=0)
    return obj


def _create_torus(
    name: str,
    center: tuple[float, float, float],
    major_r: float,
    minor_r: float,
    rotation_xyz: tuple[float, float, float] = (0.0, 0.0, 0.0),
    scale: tuple[float, float, float] = (1.0, 1.0, 1.0),
    mat: bpy.types.Material | None = None,
    collection: bpy.types.Collection | None = None,
    major_seg: int = 24,
    minor_seg: int = 10,
) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    for i in range(major_seg):
        a = 2.0 * math.pi * i / major_seg
        ca, sa = math.cos(a), math.sin(a)
        for j in range(minor_seg):
            b = 2.0 * math.pi * j / minor_seg
            cb, sb = math.cos(b), math.sin(b)
            r = major_r + minor_r * cb
            bm.verts.new((r * ca, r * sa, minor_r * sb))
    bm.verts.ensure_lookup_table()
    for i in range(major_seg):
        ni = (i + 1) % major_seg
        for j in range(minor_seg):
            nj = (j + 1) % minor_seg
            v0 = bm.verts[i * minor_seg + j]
            v1 = bm.verts[ni * minor_seg + j]
            v2 = bm.verts[ni * minor_seg + nj]
            v3 = bm.verts[i * minor_seg + nj]
            bm.faces.new((v0, v1, v2, v3))

    bmesh.ops.scale(bm, vec=scale, verts=bm.verts)
    rot_m = (
        Matrix.Rotation(rotation_xyz[2], 4, "Z")
        @ Matrix.Rotation(rotation_xyz[1], 4, "Y")
        @ Matrix.Rotation(rotation_xyz[0], 4, "X")
    )
    bmesh.ops.transform(bm, matrix=Matrix.Translation(center) @ rot_m, verts=bm.verts)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    if mat is not None:
        obj.data.materials.append(mat)
    (collection or bpy.context.scene.collection).objects.link(obj)
    apply_smooth(obj, subsurf_levels=0)
    return obj


def _bind_to_bone(obj: bpy.types.Object, arm: bpy.types.Object, bone_name: str) -> None:
    """Rigidly weight all vertices to a single armature bone (zero matrix offset quirks)."""
    obj.parent = arm
    vg = obj.vertex_groups.get(bone_name) or obj.vertex_groups.new(name=bone_name)
    all_idx = list(range(len(obj.data.vertices)))
    if all_idx:
        vg.add(all_idx, 1.0, "REPLACE")
    mod = obj.modifiers.new(name="Armature", type="ARMATURE")
    mod.object = arm


def _build_mouth_mesh(
    name: str,
    head_center: tuple[float, float, float],
    head_rx: float,
    head_ry: float,
    head_rz: float,
    mat_mouth: bpy.types.Material,
    collection: bpy.types.Collection,
) -> bpy.types.Object:
    """Build stylized curved mouth ribbon with Blender Shape Keys for expressions & lip-sync."""
    cx, cy, cz = head_center
    mouth_z = cz - head_rz * 0.34
    mouth_half_w = head_rx * 0.32
    mouth_h = head_rz * 0.045
    n_u = 16

    def _head_front_y(x: float, z: float, extra_out: float = 0.011) -> float:
        nx = max(-0.92, min(0.92, (x - cx) / max(0.01, head_rx)))
        nz = max(-0.92, min(0.92, (z - cz) / max(0.01, head_rz)))
        rem = max(0.02, 1.0 - nx * nx - nz * nz)
        return cy - head_ry * math.sqrt(rem) - extra_out

    def _ring_coords(
        width_mult: float = 1.0,
        height_mult: float = 1.0,
        corner_dy_z: float = 0.0,
        smirk_bias: float = 0.0,
        oval: float = 0.0,
    ) -> list[tuple[float, float, float]]:
        pts: list[tuple[float, float, float]] = []
        hw = mouth_half_w * width_mult
        hh = mouth_h * height_mult
        for i in range(n_u):
            ang = 2.0 * math.pi * i / n_u
            ca = math.cos(ang)
            sa = math.sin(ang)
            if oval > 0.0:
                rx = (1.0 - oval) * ca + oval * ca * 0.56
                rz = (1.0 - oval) * sa + oval * sa * 1.45
            else:
                rx, rz = ca, sa
            x = cx + rx * hw
            # Curve corners up/down smoothly (parabolic in rx)
            curve = (rx * rx) * corner_dy_z
            asym = max(0.0, rx) * smirk_bias
            z = mouth_z + rz * hh + curve + asym
            y = _head_front_y(x, z, extra_out=0.012 if rz >= 0 else 0.013)
            pts.append((x, y, z))
        return pts

    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    base_pts = _ring_coords(width_mult=0.92, height_mult=0.68, corner_dy_z=0.004)
    verts = [bm.verts.new(p) for p in base_pts]
    # Add slightly recessed inner back face for solid rendering under Freestyle
    bm.faces.new(verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat_mouth)
    collection.objects.link(obj)
    apply_smooth(obj, subsurf_levels=0)

    obj.shape_key_add(name="Basis", from_mix=False)
    presets = {
        "jaw_open": _ring_coords(width_mult=0.82, height_mult=3.9, corner_dy_z=-0.004, oval=0.25),
        "smile": _ring_coords(width_mult=1.22, height_mult=0.92, corner_dy_z=0.028),
        "frown": _ring_coords(width_mult=0.96, height_mult=0.88, corner_dy_z=-0.026),
        "o_shape": _ring_coords(width_mult=0.62, height_mult=3.5, corner_dy_z=0.0, oval=0.92),
        "wide": _ring_coords(width_mult=1.28, height_mult=1.55, corner_dy_z=-0.006),
        "smirk": _ring_coords(width_mult=1.08, height_mult=0.82, corner_dy_z=0.004, smirk_bias=0.028),
    }
    for key_name, coords in presets.items():
        sk = obj.shape_key_add(name=key_name, from_mix=False)
        for idx, pt in enumerate(coords):
            sk.data[idx].co = pt
        sk.value = 0.0
    return obj


def _build_hair(
    prefix: str,
    style: str,
    volume: float,
    hc: tuple[float, float, float],
    rx: float,
    ry: float,
    rz: float,
    mat_hair: bpy.types.Material,
    mat_accent: bpy.types.Material,
    col: bpy.types.Collection,
) -> list[bpy.types.Object]:
    cx, cy, cz = hc
    objs: list[bpy.types.Object] = []
    v = max(0.85, min(1.3, volume))

    # Main dome cap covering crown & back (raised slightly so forehead/eyebrows read cleanly)
    objs.append(
        _create_uv_sphere(
            f"{prefix}_hair_cap",
            (cx, cy + ry * 0.16, cz + rz * 0.30),
            (rx * 1.06 * v, ry * 1.02 * v, rz * 0.84 * v),
            mat=mat_hair,
            collection=col,
        )
    )
    # Soft back volume hugging rear of skull
    objs.append(
        _create_uv_sphere(
            f"{prefix}_hair_back",
            (cx, cy + ry * 0.36, cz - rz * 0.04),
            (rx * 1.01, ry * 0.78, rz * 0.82),
            mat=mat_hair,
            collection=col,
        )
    )

    if style == "messy_tuft":
        tufts = [
            ((-0.34, -0.58, 0.79), (0.38, 0.34, 0.25)),
            ((0.02, -0.64, 0.86), (0.42, 0.35, 0.26)),
            ((0.36, -0.54, 0.78), (0.34, 0.32, 0.24)),
            ((-0.14, -0.18, 1.10), (0.30, 0.30, 0.26)),
            ((0.18, -0.05, 1.14), (0.24, 0.26, 0.22)),
        ]
        for i, (off, sc) in enumerate(tufts):
            objs.append(
                _create_uv_sphere(
                    f"{prefix}_tuft_{i}",
                    (cx + off[0] * rx, cy + off[1] * ry, cz + off[2] * rz),
                    (sc[0] * rx * v, sc[1] * ry * v, sc[2] * rz * v),
                    mat=mat_hair,
                    collection=col,
                )
            )
    elif style == "bob":
        for side, sx in (("L", 1.0), ("R", -1.0)):
            objs.append(
                _create_uv_sphere(
                    f"{prefix}_bob_{side}",
                    (cx + sx * rx * 0.90, cy + ry * 0.14, cz - rz * 0.24),
                    (rx * 0.38 * v, ry * 0.72 * v, rz * 0.90 * v),
                    mat=mat_hair,
                    collection=col,
                )
            )
        objs.append(
            _create_uv_sphere(
                f"{prefix}_bob_bangs",
                (cx, cy - ry * 0.60, cz + rz * 0.62),
                (rx * 0.88, ry * 0.38, rz * 0.28),
                mat=mat_hair,
                collection=col,
            )
        )
    elif style == "bun":
        objs.append(
            _create_uv_sphere(
                f"{prefix}_hair_bun",
                (cx, cy + ry * 0.42, cz + rz * 1.16),
                (rx * 0.48 * v, ry * 0.48 * v, rz * 0.44 * v),
                mat=mat_hair,
                collection=col,
            )
        )
        objs.append(
            _create_torus(
                f"{prefix}_bun_tie",
                (cx, cy + ry * 0.36, cz + rz * 0.90),
                major_r=rx * 0.34,
                minor_r=rx * 0.06,
                rotation_xyz=(0.25, 0.0, 0.0),
                mat=mat_accent,
                collection=col,
            )
        )
        objs.append(
            _create_uv_sphere(
                f"{prefix}_bun_bangs",
                (cx + rx * 0.16, cy - ry * 0.62, cz + rz * 0.66),
                (rx * 0.66, ry * 0.32, rz * 0.24),
                mat=mat_hair,
                collection=col,
            )
        )
    elif style == "ponytail":
        objs.append(
            _create_capsule_between(
                f"{prefix}_ponytail",
                (cx, cy + ry * 0.92, cz + rz * 0.42),
                (cx, cy + ry * 1.38, cz - rz * 0.72),
                rx * 0.26,
                rx * 0.16,
                mat=mat_hair,
                collection=col,
            )
        )
        objs.append(
            _create_torus(
                f"{prefix}_pt_tie",
                (cx, cy + ry * 0.92, cz + rz * 0.40),
                major_r=rx * 0.24,
                minor_r=rx * 0.05,
                rotation_xyz=(math.radians(72), 0.0, 0.0),
                mat=mat_accent,
                collection=col,
            )
        )
    elif style == "wavy_side":
        for i, (off, sc) in enumerate(
            [
                ((-0.26, -0.58, 0.74), (0.56, 0.40, 0.30)),
                ((0.36, -0.45, 0.78), (0.48, 0.38, 0.28)),
                ((-0.62, -0.05, 0.42), (0.40, 0.60, 0.45)),
            ]
        ):
            objs.append(
                _create_uv_sphere(
                    f"{prefix}_wave_{i}",
                    (cx + off[0] * rx, cy + off[1] * ry, cz + off[2] * rz),
                    (sc[0] * rx * v, sc[1] * ry * v, sc[2] * rz * v),
                    mat=mat_hair,
                    collection=col,
                )
            )
    else:  # short_crop
        objs.append(
            _create_uv_sphere(
                f"{prefix}_crop_front",
                (cx, cy - ry * 0.42, cz + rz * 0.72),
                (rx * 0.84, ry * 0.42, rz * 0.26),
                mat=mat_hair,
                collection=col,
            )
        )

    return objs


def build_character(
    scene: bpy.types.Scene,
    char_id: str,
    spec: dict,
    style_cfg: dict,
) -> dict[str, Any]:
    """Construct stylized procedural character and return rig handle dictionary."""
    col = _make_collection(scene, f"Char_{char_id}")
    props = spec.get("proportions", {})
    pal = spec.get("palette", {})
    hair_cfg = spec.get("hair", {"style": "short_crop", "volume": 1.0})
    outfit = spec.get("outfit", {"top": "hoodie", "bottom": "pants", "accessory": "none"})

    height = float(props.get("height", 1.65))
    head_scale = float(props.get("head_scale", 1.38))
    leg_len = float(props.get("leg_length", height * 0.40))
    torso_h = float(props.get("torso_height", height * 0.29))
    torso_w = float(props.get("torso_width", 0.30))
    torso_d = float(props.get("torso_depth", 0.20))
    arm_len = float(props.get("arm_length", 0.50))
    limb_r = float(props.get("limb_radius", 0.056))
    shoulder_w = float(props.get("shoulder_width", torso_w + 0.07))
    hand_scale = float(props.get("hand_scale", 1.05))
    foot_scale = float(props.get("foot_scale", 1.10))

    pelvis_z = leg_len
    spine_z = pelvis_z + torso_h * 0.35
    chest_z = pelvis_z + torso_h * 0.72
    neck_z = pelvis_z + torso_h + 0.02
    head_rz = 0.145 * head_scale
    head_rx = head_rz * 0.98
    head_ry = head_rz * 0.90
    head_cz = neck_z + head_rz * 0.92
    hip_x = torso_w * 0.27
    shoulder_x = shoulder_w * 0.5
    shoulder_z = pelvis_z + torso_h * 0.86

    # Materials (role-locked to active style)
    p = f"c_{char_id}"
    m_skin = make_material(f"{p}_skin", pal.get("skin", "#ECC0A2"), style_cfg, role="skin")
    m_hair = make_material(f"{p}_hair", pal.get("hair", "#2E2421"), style_cfg, role="hair")
    m_eyes = make_material(f"{p}_eyes", pal.get("eyes", "#232C3D"), style_cfg, role="eye")
    m_sclera = make_material(f"{p}_sclera", pal.get("sclera", "#F8F6F2"), style_cfg, role="eye")
    m_brows = make_material(f"{p}_brows", pal.get("brows", pal.get("hair", "#241B18")), style_cfg, role="hair")
    m_mouth = make_material(f"{p}_mouth", pal.get("mouth_inside", "#5E2028"), style_cfg, role="cloth")
    m_top = make_material(f"{p}_top", pal.get("top", "#357A9E"), style_cfg, role="cloth")
    m_bot = make_material(f"{p}_bottom", pal.get("bottom", "#2B3242"), style_cfg, role="cloth")
    m_shoe = make_material(f"{p}_shoes", pal.get("shoes", "#E5E0D6"), style_cfg, role="cloth")
    m_acc = make_material(f"{p}_accent", pal.get("accent", "#F0B44A"), style_cfg, role="metal")
    m_blush = make_material(f"{p}_blush", "#E48D86", style_cfg, role="skin")

    # Build armature with anatomical joints + facial control bones
    arm_data = bpy.data.armatures.new(f"{p}_arm")
    arm = bpy.data.objects.new(f"char_{char_id}_rig", arm_data)
    col.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    def _add_bone(bname: str, head: tuple[float, float, float], tail: tuple[float, float, float], parent: str | None = None) -> bpy.types.EditBone:
        b = eb.new(bname)
        b.head = head
        b.tail = tail
        if parent:
            b.parent = eb[parent]
        return b

    _add_bone("root", (0.0, 0.0, 0.0), (0.0, 0.0, 0.25))
    _add_bone("pelvis", (0.0, 0.0, pelvis_z), (0.0, 0.0, spine_z), "root")
    _add_bone("spine", (0.0, 0.0, spine_z), (0.0, 0.0, chest_z), "pelvis")
    _add_bone("chest", (0.0, 0.0, chest_z), (0.0, 0.0, neck_z), "spine")
    _add_bone("neck", (0.0, 0.0, neck_z), (0.0, 0.0, head_cz - head_rz * 0.5), "chest")
    _add_bone("head", (0.0, 0.0, neck_z + 0.04), (0.0, 0.0, head_cz + head_rz), "neck")

    eye_x = head_rx * 0.36
    eye_y = -head_ry * 0.88
    eye_z = head_cz + head_rz * 0.02
    for side, sx in (("L", 1.0), ("R", -1.0)):
        _add_bone(f"brow_{side}", (sx * eye_x, eye_y - 0.022, eye_z + head_rz * 0.22), (sx * eye_x, eye_y - 0.022, eye_z + head_rz * 0.29), "head")
        _add_bone(f"lid_{side}", (sx * eye_x, eye_y - 0.012, eye_z + head_rz * 0.16), (sx * eye_x, eye_y - 0.012, eye_z + head_rz * 0.02), "head")
        _add_bone(f"pupil_{side}", (sx * eye_x, eye_y - 0.032, eye_z), (sx * eye_x, eye_y - 0.055, eye_z), "head")

        # Arms (hang downward along -Z at rest, slightly angled outward for clean silhouette)
        sh_x = sx * shoulder_x
        el_x = sx * (shoulder_x + 0.035)
        wr_x = sx * (shoulder_x + 0.06)
        el_z = shoulder_z - arm_len * 0.52
        wr_z = shoulder_z - arm_len
        _add_bone(f"upper_arm_{side}", (sh_x, 0.0, shoulder_z), (el_x, 0.0, el_z), "chest")
        _add_bone(f"forearm_{side}", (el_x, 0.0, el_z), (wr_x, -0.02, wr_z), f"upper_arm_{side}")
        _add_bone(f"hand_{side}", (wr_x, -0.02, wr_z), (wr_x, -0.03, wr_z - 0.09), f"forearm_{side}")

        # Legs
        hx = sx * hip_x
        kn_z = leg_len * 0.48
        an_z = 0.065
        _add_bone(f"thigh_{side}", (hx, 0.0, pelvis_z), (hx, 0.0, kn_z), "pelvis")
        _add_bone(f"shin_{side}", (hx, 0.0, kn_z), (hx, 0.0, an_z), f"thigh_{side}")
        _add_bone(f"foot_{side}", (hx, 0.0, an_z), (hx, -0.14 * foot_scale, an_z * 0.4), f"shin_{side}")

    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in arm.pose.bones:
        pb.rotation_mode = "XYZ"

    # --- Torso & Outfit ---
    top_style = outfit.get("top", "hoodie")
    bottom_style = outfit.get("bottom", "pants")
    pelvis_mesh = _create_uv_sphere(
        f"{p}_pelvis",
        (0.0, 0.0, pelvis_z + 0.04),
        (torso_w * 0.50, torso_d * 0.52, torso_h * 0.24),
        mat=m_bot,
        collection=col,
    )
    _bind_to_bone(pelvis_mesh, arm, "pelvis")

    torso_mesh = _create_uv_sphere(
        f"{p}_torso",
        (0.0, 0.0, pelvis_z + torso_h * 0.52),
        (torso_w * 0.54, torso_d * 0.55, torso_h * 0.56),
        mat=m_top,
        collection=col,
    )
    _bind_to_bone(torso_mesh, arm, "chest")

    if top_style == "hoodie":
        hood = _create_torus(
            f"{p}_hood_roll",
            (0.0, 0.015, neck_z - 0.01),
            major_r=torso_w * 0.34,
            minor_r=0.046,
            rotation_xyz=(0.18, 0.0, 0.0),
            mat=m_top,
            collection=col,
        )
        _bind_to_bone(hood, arm, "chest")
        pocket = _create_box(
            f"{p}_pocket",
            (0.0, -torso_d * 0.52, pelvis_z + torso_h * 0.26),
            (torso_w * 0.62, 0.045, torso_h * 0.22),
            bevel=0.014,
            mat=m_top,
            collection=col,
        )
        _bind_to_bone(pocket, arm, "spine")
    elif top_style in ("sweater", "tunic"):
        collar = _create_torus(
            f"{p}_collar",
            (0.0, 0.0, neck_z - 0.015),
            major_r=torso_w * 0.27,
            minor_r=0.032,
            mat=m_top,
            collection=col,
        )
        _bind_to_bone(collar, arm, "chest")
        if top_style == "tunic":
            hem = _create_torus(
                f"{p}_sash",
                (0.0, 0.0, pelvis_z + torso_h * 0.14),
                major_r=torso_w * 0.46,
                minor_r=0.024,
                scale=(1.0, torso_d / max(0.1, torso_w), 1.0),
                mat=m_acc,
                collection=col,
            )
            _bind_to_bone(hem, arm, "pelvis")
    elif top_style in ("jacket", "blazer"):
        m_inner = make_material(f"{p}_inner_shirt", "#F2EFE9", style_cfg, role="cloth")
        front_panel = _create_box(
            f"{p}_inner_front",
            (0.0, -torso_d * 0.50, pelvis_z + torso_h * 0.52),
            (torso_w * 0.30, 0.04, torso_h * 0.68),
            bevel=0.012,
            mat=m_inner,
            collection=col,
        )
        _bind_to_bone(front_panel, arm, "chest")
        collar = _create_torus(
            f"{p}_jkt_collar",
            (0.0, 0.02, neck_z - 0.015),
            major_r=torso_w * 0.28,
            minor_r=0.030,
            mat=m_top,
            collection=col,
        )
        _bind_to_bone(collar, arm, "chest")
    else:  # shirt
        for bi in range(3):
            btn = _create_uv_sphere(
                f"{p}_btn_{bi}",
                (0.0, -torso_d * 0.54, pelvis_z + torso_h * (0.36 + bi * 0.18)),
                (0.013, 0.008, 0.013),
                mat=m_acc,
                collection=col,
            )
            _bind_to_bone(btn, arm, "chest")

    if bottom_style == "skirt":
        mesh = bpy.data.meshes.new(f"{p}_skirt")
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=24, radius1=torso_w * 0.72, radius2=torso_w * 0.48, depth=leg_len * 0.42)
        bmesh.ops.translate(bm, vec=(0.0, 0.0, pelvis_z - leg_len * 0.12), verts=bm.verts)
        bm.to_mesh(mesh)
        bm.free()
        sk_obj = bpy.data.objects.new(f"{p}_skirt", mesh)
        sk_obj.data.materials.append(m_bot)
        col.objects.link(sk_obj)
        apply_smooth(sk_obj, subsurf_levels=1)
        _bind_to_bone(sk_obj, arm, "pelvis")

    # Neck
    neck = _create_capsule_between(
        f"{p}_neck", (0.0, 0.0, neck_z - 0.03), (0.0, 0.0, head_cz - head_rz * 0.45), 0.052, 0.048, mat=m_skin, collection=col
    )
    _bind_to_bone(neck, arm, "neck")

    # --- Head & Face ---
    hc = (0.0, 0.0, head_cz)
    head = _create_uv_sphere(f"{p}_head", hc, (head_rx, head_ry, head_rz), segments=28, rings=20, mat=m_skin, collection=col)
    _bind_to_bone(head, arm, "head")

    for side, sx in (("L", 1.0), ("R", -1.0)):
        ear = _create_uv_sphere(
            f"{p}_ear_{side}", (sx * head_rx * 0.96, 0.0, head_cz - 0.01), (0.036, 0.028, 0.046), mat=m_skin, collection=col
        )
        _bind_to_bone(ear, arm, "head")

        # Soft rosy cheek blush
        blush = _create_uv_sphere(
            f"{p}_blush_{side}",
            (sx * head_rx * 0.56, -head_ry * 0.78, head_cz - head_rz * 0.18),
            (head_rx * 0.17, 0.010, head_rz * 0.09),
            mat=m_blush,
            collection=col,
        )
        _bind_to_bone(blush, arm, "head")

        # Eyes: white sclera + dark pupil + tiny specular catchlight dot
        ex = sx * eye_x
        sclera = _create_uv_sphere(
            f"{p}_sclera_{side}", (ex, eye_y, eye_z), (head_rx * 0.21, 0.024, head_rz * 0.23), mat=m_sclera, collection=col
        )
        _bind_to_bone(sclera, arm, "head")

        pupil = _create_uv_sphere(
            f"{p}_pupil_{side}",
            (ex, eye_y - 0.020, eye_z),
            (head_rx * 0.115, 0.016, head_rz * 0.14),
            mat=m_eyes,
            collection=col,
        )
        _bind_to_bone(pupil, arm, f"pupil_{side}")

        catch = _create_uv_sphere(
            f"{p}_catch_{side}",
            (ex - sx * 0.011, eye_y - 0.034, eye_z + 0.015),
            (0.008, 0.005, 0.008),
            mat=m_sclera,
            collection=col,
        )
        _bind_to_bone(catch, arm, f"pupil_{side}")

        # Eyelid (scales down from upper brow line during blinks / sad / angry)
        lid = _create_uv_sphere(
            f"{p}_lid_{side}",
            (ex, eye_y - 0.022, eye_z + head_rz * 0.16),
            (head_rx * 0.23, 0.026, head_rz * 0.25),
            mat=m_skin,
            collection=col,
        )
        _bind_to_bone(lid, arm, f"lid_{side}")
        # Keep lid open at rest by scaling vertically along bone Y axis (local Y points -Z world)
        arm.pose.bones[f"lid_{side}"].scale = (1.0, 0.06, 1.0)

        # Expressive eyebrow capsule seated cleanly on forehead skin
        brow = _create_capsule_between(
            f"{p}_brow_{side}",
            (ex - sx * 0.032, eye_y - 0.024, eye_z + head_rz * 0.22),
            (ex + sx * 0.032, eye_y - 0.024, eye_z + head_rz * 0.21),
            0.010,
            0.008,
            mat=m_brows,
            collection=col,
        )
        _bind_to_bone(brow, arm, f"brow_{side}")

    nose = _create_uv_sphere(
        f"{p}_nose",
        (0.0, -head_ry - 0.010, head_cz - head_rz * 0.12),
        (0.020, 0.024, 0.018),
        mat=m_skin,
        collection=col,
    )
    _bind_to_bone(nose, arm, "head")

    mouth_obj = _build_mouth_mesh(f"{p}_mouth", hc, head_rx, head_ry, head_rz, m_mouth, col)
    _bind_to_bone(mouth_obj, arm, "head")

    # Hair
    hair_objs = _build_hair(
        p,
        hair_cfg.get("style", "short_crop"),
        float(hair_cfg.get("volume", 1.0)),
        hc,
        head_rx,
        head_ry,
        head_rz,
        m_hair,
        m_acc,
        col,
    )
    for ho in hair_objs:
        _bind_to_bone(ho, arm, "head")

    # --- Arms & Hands ---
    for side, sx in (("L", 1.0), ("R", -1.0)):
        sh_pt = (sx * shoulder_x, 0.0, shoulder_z)
        el_pt = (sx * (shoulder_x + 0.035), 0.0, shoulder_z - arm_len * 0.52)
        wr_pt = (sx * (shoulder_x + 0.06), -0.02, shoulder_z - arm_len)
        ua = _create_capsule_between(f"{p}_uarm_{side}", sh_pt, el_pt, limb_r * 1.05, limb_r * 0.90, mat=m_top, collection=col)
        fa = _create_capsule_between(f"{p}_farm_{side}", el_pt, wr_pt, limb_r * 0.88, limb_r * 0.72, mat=m_top, collection=col)
        hd = _create_uv_sphere(
            f"{p}_hand_{side}",
            (wr_pt[0], wr_pt[1] - 0.01, wr_pt[2] - 0.035),
            (0.042 * hand_scale, 0.034 * hand_scale, 0.048 * hand_scale),
            mat=m_skin,
            collection=col,
        )
        _bind_to_bone(ua, arm, f"upper_arm_{side}")
        _bind_to_bone(fa, arm, f"forearm_{side}")
        _bind_to_bone(hd, arm, f"hand_{side}")

    # --- Legs & Shoes ---
    lower_leg_mat = m_skin if bottom_style in ("shorts", "skirt") else m_bot
    for side, sx in (("L", 1.0), ("R", -1.0)):
        hx = sx * hip_x
        th = _create_capsule_between(
            f"{p}_thigh_{side}", (hx, 0.0, pelvis_z), (hx, 0.0, leg_len * 0.48), limb_r * 1.24, limb_r * 1.02, mat=m_bot, collection=col
        )
        sh = _create_capsule_between(
            f"{p}_shin_{side}", (hx, 0.0, leg_len * 0.48), (hx, 0.0, 0.075), limb_r * 0.98, limb_r * 0.82, mat=lower_leg_mat, collection=col
        )
        shoe = _create_uv_sphere(
            f"{p}_shoe_{side}",
            (hx, -0.055 * foot_scale, 0.045),
            (0.058 * foot_scale, 0.115 * foot_scale, 0.046),
            mat=m_shoe,
            collection=col,
        )
        _bind_to_bone(th, arm, f"thigh_{side}")
        _bind_to_bone(sh, arm, f"shin_{side}")
        _bind_to_bone(shoe, arm, f"foot_{side}")

    # --- Optional Accessories ---
    accessory = outfit.get("accessory", "none")
    bell_obj = None
    if accessory == "bell_pendant":
        cord = _create_torus(
            f"{p}_bell_cord",
            (0.0, -0.01, neck_z - 0.045),
            major_r=torso_w * 0.30,
            minor_r=0.006,
            rotation_xyz=(math.radians(38), 0.0, 0.0),
            mat=make_material(f"{p}_cord", "#3B281E", style_cfg, role="cloth"),
            collection=col,
        )
        _bind_to_bone(cord, arm, "chest")
        bell_pos = (0.0, -torso_d * 0.59, pelvis_z + torso_h * 0.72)
        bell_dome = _create_uv_sphere(f"{p}_bell_dome", bell_pos, (0.048, 0.048, 0.052), mat=m_acc, collection=col)
        bell_rim = _create_torus(
            f"{p}_bell_rim",
            (bell_pos[0], bell_pos[1], bell_pos[2] - 0.038),
            major_r=0.050,
            minor_r=0.010,
            mat=m_acc,
            collection=col,
        )
        bell_clap = _create_uv_sphere(
            f"{p}_bell_clap",
            (bell_pos[0], bell_pos[1], bell_pos[2] - 0.050),
            (0.016, 0.016, 0.016),
            mat=make_material(f"{p}_clap", "#FFF0B5", style_cfg, role="emissive", emission_strength=2.2),
            collection=col,
        )
        for bo in (bell_dome, bell_rim, bell_clap):
            _bind_to_bone(bo, arm, "chest")
        bell_obj = bell_dome
    elif accessory == "glasses":
        m_frame = make_material(f"{p}_glasses", "#23252B", style_cfg, role="metal")
        for side, sx in (("L", 1.0), ("R", -1.0)):
            rim = _create_torus(
                f"{p}_glass_{side}",
                (sx * eye_x, eye_y - 0.032, eye_z),
                major_r=head_rx * 0.20,
                minor_r=0.007,
                rotation_xyz=(math.radians(90), 0.0, 0.0),
                mat=m_frame,
                collection=col,
            )
            _bind_to_bone(rim, arm, "head")
        bridge = _create_capsule_between(
            f"{p}_glass_bridge", (-eye_x * 0.42, eye_y - 0.032, eye_z), (eye_x * 0.42, eye_y - 0.032, eye_z), 0.006, 0.006, mat=m_frame, collection=col
        )
        _bind_to_bone(bridge, arm, "head")
    elif accessory == "scarf":
        loop = _create_torus(
            f"{p}_scarf_loop",
            (0.0, 0.0, neck_z - 0.015),
            major_r=torso_w * 0.36,
            minor_r=0.044,
            mat=m_acc,
            collection=col,
        )
        tail = _create_box(
            f"{p}_scarf_tail",
            (torso_w * 0.22, -torso_d * 0.56, pelvis_z + torso_h * 0.62),
            (0.075, 0.025, 0.24),
            bevel=0.010,
            mat=m_acc,
            collection=col,
        )
        for so in (loop, tail):
            _bind_to_bone(so, arm, "chest")
    elif accessory == "cap":
        cap = _create_uv_sphere(
            f"{p}_cap_dome",
            (0.0, 0.01, head_cz + head_rz * 0.55),
            (head_rx * 1.09, head_ry * 1.08, head_rz * 0.60),
            mat=m_acc,
            collection=col,
        )
        brim = _create_box(
            f"{p}_cap_brim",
            (0.0, -head_ry * 0.92, head_cz + head_rz * 0.42),
            (head_rx * 1.22, head_ry * 0.68, 0.024),
            bevel=0.008,
            mat=m_acc,
            collection=col,
        )
        for co in (cap, brim):
            _bind_to_bone(co, arm, "head")

    return {
        "id": char_id,
        "collection": col,
        "armature": arm,
        "mouth": mouth_obj,
        "bell": bell_obj,
        "height": height,
        "head_center_z": head_cz,
        "pelvis_z": pelvis_z,
        "shoulder_z": shoulder_z,
        "shoulder_x": shoulder_x,
        "arm_len": arm_len,
        "style_cfg": style_cfg,
    }
