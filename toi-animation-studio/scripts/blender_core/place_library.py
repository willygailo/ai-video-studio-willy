"""Modular stylized 3D environments + story props for TOI Animation Studio.

All 7 places share one locked coordinate stage:
  - Ground at Z = 0.0
  - Action stage centered around (0, 0, 0)
  - Backdrop walls sit at Y = +2.3 .. +3.2 (behind characters)
  - Cameras live on the -Y side looking +Y
"""

from __future__ import annotations

import math
from typing import Any

import bmesh
import bpy

from character_builder import _create_box, _create_capsule_between, _create_torus, _create_uv_sphere
from style_engine import apply_smooth, make_material


def _make_place_col(scene: bpy.types.Scene, name: str) -> bpy.types.Collection:
    col = bpy.data.collections.new(f"Place_{name}")
    scene.collection.children.link(col)
    return col


def _create_cylinder(
    name: str,
    center: tuple[float, float, float],
    radius: float,
    height: float,
    mat: bpy.types.Material,
    col: bpy.types.Collection,
    segments: int = 24,
) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segments, radius1=radius, radius2=radius, depth=height)
    bmesh.ops.translate(bm, vec=center, verts=bm.verts)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    col.objects.link(obj)
    apply_smooth(obj, subsurf_levels=0)
    return obj


def _window_color(tod: str) -> str:
    return {
        "morning": "#CBE4FA",
        "day": "#A8D4FF",
        "golden_hour": "#F7B36E",
        "evening": "#4A598F",
        "night": "#1C294A",
        "void": "#141826",
    }.get(tod, "#A8D4FF")


def _build_bedroom(scene: bpy.types.Scene, style_cfg: dict, tod: str) -> None:
    col = _make_place_col(scene, "bedroom")
    m_floor = make_material("env_bed_floor", "#9E7656", style_cfg, role="env")
    m_wall = make_material("env_bed_wall", "#D9D2C5", style_cfg, role="env")
    m_trim = make_material("env_bed_trim", "#6C5342", style_cfg, role="env")
    m_rug = make_material("env_bed_rug", "#B45C4F", style_cfg, role="cloth")
    m_sheet = make_material("env_bed_sheet", "#EBF0F4", style_cfg, role="cloth")
    m_quilt = make_material("env_bed_quilt", "#4A6E8C", style_cfg, role="cloth")
    m_win = make_material("env_bed_win", _window_color(tod), style_cfg, role="emissive", emission_strength=1.5)
    m_lamp = make_material("env_bed_lamp", "#FFE0A3", style_cfg, role="emissive", emission_strength=2.6)

    _create_box("floor", (0.0, 0.0, -0.05), (9.0, 9.0, 0.10), bevel=0.0, mat=m_floor, collection=col)
    _create_box("wall_back", (0.0, 2.5, 2.0), (9.0, 0.2, 4.2), bevel=0.0, mat=m_wall, collection=col)
    _create_box("wall_left", (-4.1, 0.0, 2.0), (0.2, 9.0, 4.2), bevel=0.0, mat=m_wall, collection=col)
    _create_box("wall_right", (4.1, 0.0, 2.0), (0.2, 9.0, 4.2), bevel=0.0, mat=m_wall, collection=col)
    _create_box("baseboard", (0.0, 2.38, 0.08), (8.6, 0.06, 0.16), bevel=0.01, mat=m_trim, collection=col)
    # Round rug centered under action stage
    _create_cylinder("rug", (0.0, 0.2, 0.008), 1.45, 0.016, m_rug, col, segments=32)
    # Cozy bed left-back
    _create_box("bed_frame", (-1.85, 1.55, 0.24), (1.75, 1.35, 0.42), bevel=0.03, mat=m_trim, collection=col)
    _create_box("bed_headboard", (-2.68, 1.55, 0.65), (0.14, 1.42, 0.95), bevel=0.03, mat=m_trim, collection=col)
    _create_box("mattress", (-1.85, 1.55, 0.48), (1.62, 1.24, 0.24), bevel=0.05, mat=m_sheet, collection=col)
    _create_box("quilt", (-1.52, 1.55, 0.56), (1.05, 1.28, 0.18), bevel=0.06, mat=m_quilt, collection=col)
    _create_box("pillow", (-2.38, 1.55, 0.64), (0.36, 0.85, 0.18), bevel=0.07, mat=m_sheet, collection=col)
    # Window center-right
    _create_box("win_frame", (1.25, 2.38, 1.72), (1.55, 0.10, 1.35), bevel=0.02, mat=m_trim, collection=col)
    _create_box("win_pane", (1.25, 2.35, 1.72), (1.35, 0.05, 1.15), bevel=0.0, mat=m_win, collection=col)
    _create_box("win_mull_v", (1.25, 2.32, 1.72), (0.06, 0.06, 1.18), bevel=0.01, mat=m_trim, collection=col)
    _create_box("win_mull_h", (1.25, 2.32, 1.72), (1.38, 0.06, 0.06), bevel=0.01, mat=m_trim, collection=col)
    # Nightstand & warm lamp
    _create_box("nightstand", (2.15, 1.85, 0.30), (0.58, 0.48, 0.60), bevel=0.02, mat=m_trim, collection=col)
    _create_cylinder("lamp_base", (2.15, 1.85, 0.66), 0.10, 0.12, m_trim, col)
    _create_cylinder("lamp_shade", (2.15, 1.85, 0.88), 0.19, 0.28, m_lamp, col)
    # Framed picture
    _create_box("frame", (-1.15, 2.37, 1.85), (0.72, 0.06, 0.56), bevel=0.01, mat=m_trim, collection=col)
    _create_box("art", (-1.15, 2.34, 1.85), (0.60, 0.04, 0.44), bevel=0.0, mat=m_quilt, collection=col)


def _build_kitchen(scene: bpy.types.Scene, style_cfg: dict, tod: str) -> None:
    col = _make_place_col(scene, "kitchen")
    m_floor = make_material("env_kit_floor", "#C8C1B4", style_cfg, role="env")
    m_wall = make_material("env_kit_wall", "#EFE6D8", style_cfg, role="env")
    m_cab = make_material("env_kit_cab", "#4D6B68", style_cfg, role="env")
    m_top = make_material("env_kit_top", "#B58E68", style_cfg, role="env")
    m_win = make_material("env_kit_win", _window_color(tod), style_cfg, role="emissive", emission_strength=1.6)
    m_lamp = make_material("env_kit_lamp", "#FFE7BA", style_cfg, role="emissive", emission_strength=2.5)
    m_metal = make_material("env_kit_metal", "#B6BDC4", style_cfg, role="metal")

    _create_box("floor", (0.0, 0.0, -0.05), (9.0, 9.0, 0.10), bevel=0.0, mat=m_floor, collection=col)
    _create_box("wall_back", (0.0, 2.6, 2.0), (9.0, 0.2, 4.2), bevel=0.0, mat=m_wall, collection=col)
    _create_box("wall_left", (-4.1, 0.0, 2.0), (0.2, 9.0, 4.2), bevel=0.0, mat=m_wall, collection=col)
    _create_box("wall_right", (4.1, 0.0, 2.0), (0.2, 9.0, 4.2), bevel=0.0, mat=m_wall, collection=col)
    # Back counter & upper cabinets
    _create_box("counter_base", (0.0, 2.1, 0.44), (6.4, 0.72, 0.88), bevel=0.02, mat=m_cab, collection=col)
    _create_box("counter_top", (0.0, 2.08, 0.90), (6.52, 0.78, 0.07), bevel=0.015, mat=m_top, collection=col)
    _create_box("upper_l", (-1.95, 2.24, 2.05), (1.85, 0.46, 0.82), bevel=0.02, mat=m_cab, collection=col)
    _create_box("upper_r", (1.95, 2.24, 2.05), (1.85, 0.46, 0.82), bevel=0.02, mat=m_cab, collection=col)
    _create_box("win_pane", (0.0, 2.46, 1.80), (1.52, 0.05, 1.05), bevel=0.0, mat=m_win, collection=col)
    # Round cafe table slightly off-center + chairs (seat_height = 0.45)
    _create_cylinder("table_top", (0.0, 0.35, 0.74), 0.56, 0.06, m_top, col, segments=28)
    _create_cylinder("table_leg", (0.0, 0.35, 0.37), 0.06, 0.74, m_metal, col)
    _create_cylinder("table_base", (0.0, 0.35, 0.02), 0.28, 0.04, m_metal, col)
    for sx in (-1.0, 1.0):
        _create_box(f"chair_seat_{sx}", (sx * 0.78, 0.35, 0.43), (0.44, 0.42, 0.06), bevel=0.015, mat=m_cab, collection=col)
        _create_box(f"chair_leg_{sx}", (sx * 0.78, 0.35, 0.21), (0.08, 0.08, 0.42), bevel=0.01, mat=m_metal, collection=col)
    # Hanging pendant globes
    for px in (-0.85, 0.85):
        _create_capsule_between(f"pend_cord_{px}", (px, 0.35, 3.2), (px, 0.35, 2.38), 0.01, 0.01, mat=m_metal, collection=col)
        _create_uv_sphere(f"pend_globe_{px}", (px, 0.35, 2.28), (0.14, 0.14, 0.14), mat=m_lamp, collection=col)


def _build_classroom(scene: bpy.types.Scene, style_cfg: dict, tod: str) -> None:
    col = _make_place_col(scene, "classroom")
    m_floor = make_material("env_cls_floor", "#AA8762", style_cfg, role="env")
    m_wall = make_material("env_cls_wall", "#DCE0D4", style_cfg, role="env")
    m_board = make_material("env_cls_board", "#2D4C3E", style_cfg, role="env")
    m_wood = make_material("env_cls_wood", "#8F6745", style_cfg, role="env")
    m_metal = make_material("env_cls_metal", "#5C6370", style_cfg, role="metal")
    m_win = make_material("env_cls_win", _window_color(tod), style_cfg, role="emissive", emission_strength=1.5)
    m_clock = make_material("env_cls_clock", "#F5F2EA", style_cfg, role="env")

    _create_box("floor", (0.0, 0.0, -0.05), (9.0, 9.0, 0.10), bevel=0.0, mat=m_floor, collection=col)
    _create_box("wall_back", (0.0, 2.6, 2.1), (9.0, 0.2, 4.4), bevel=0.0, mat=m_wall, collection=col)
    _create_box("wall_left", (-4.1, 0.0, 2.1), (0.2, 9.0, 4.4), bevel=0.0, mat=m_wall, collection=col)
    _create_box("wall_right", (4.1, 0.0, 2.1), (0.2, 9.0, 4.4), bevel=0.0, mat=m_wall, collection=col)
    # Chalkboard
    _create_box("board_frame", (0.0, 2.45, 1.58), (3.8, 0.08, 1.48), bevel=0.015, mat=m_wood, collection=col)
    _create_box("board_slate", (0.0, 2.41, 1.58), (3.56, 0.04, 1.24), bevel=0.0, mat=m_board, collection=col)
    _create_box("chalk_tray", (0.0, 2.34, 0.86), (3.6, 0.14, 0.06), bevel=0.01, mat=m_wood, collection=col)
    # Clock above chalkboard
    _create_cylinder("clock_face", (0.0, 2.40, 2.68), 0.22, 0.06, m_clock, col, segments=24)
    # Side window glow
    _create_box("win_l", (-3.96, 0.6, 1.7), (0.08, 2.6, 1.5), bevel=0.0, mat=m_win, collection=col)
    # Stylized student desks in background rows
    for dx in (-1.45, 1.45):
        _create_box(f"desk_top_{dx}", (dx, 1.35, 0.70), (0.85, 0.56, 0.06), bevel=0.015, mat=m_wood, collection=col)
        _create_box(f"desk_l_{dx}", (dx - 0.36, 1.35, 0.34), (0.06, 0.42, 0.68), bevel=0.01, mat=m_metal, collection=col)
        _create_box(f"desk_r_{dx}", (dx + 0.36, 1.35, 0.34), (0.06, 0.42, 0.68), bevel=0.01, mat=m_metal, collection=col)
        _create_box(f"chair_{dx}", (dx, 0.88, 0.42), (0.44, 0.38, 0.06), bevel=0.015, mat=m_wood, collection=col)


def _build_city_street(scene: bpy.types.Scene, style_cfg: dict, tod: str) -> None:
    col = _make_place_col(scene, "city_street")
    m_road = make_material("env_st_road", "#383D47", style_cfg, role="env")
    m_walk = make_material("env_st_walk", "#8B8E94", style_cfg, role="env")
    m_stripe = make_material("env_st_stripe", "#E8E3D5", style_cfg, role="env")
    m_b1 = make_material("env_st_b1", "#C67B5C", style_cfg, role="env")
    m_b2 = make_material("env_st_b2", "#5D728A", style_cfg, role="env")
    m_b3 = make_material("env_st_b3", "#D9B97E", style_cfg, role="env")
    m_win = make_material("env_st_win", "#FFE09E" if tod in ("evening", "night", "golden_hour") else _window_color(tod), style_cfg, role="emissive", emission_strength=1.9)
    m_pole = make_material("env_st_pole", "#2A2E36", style_cfg, role="metal")
    m_leaf = make_material("env_st_leaf", "#4C8357", style_cfg, role="env")

    # Sidewalk stage at Z = 0.0 so characters stand flush
    _create_box("sidewalk", (0.0, -0.3, -0.05), (14.0, 5.2, 0.10), bevel=0.0, mat=m_walk, collection=col)
    _create_box("road", (0.0, 3.6, -0.10), (16.0, 3.4, 0.10), bevel=0.0, mat=m_road, collection=col)
    for sx in range(-4, 5, 2):
        _create_box(f"stripe_{sx}", (sx * 0.9, 3.4, -0.04), (0.85, 0.22, 0.02), bevel=0.0, mat=m_stripe, collection=col)
    # Shopfront buildings behind road
    buildings = [(-3.6, m_b1, 4.4), (-0.8, m_b3, 3.8), (2.2, m_b2, 5.2), (5.0, m_b1, 4.1)]
    for i, (bx, bmat, bh) in enumerate(buildings):
        _create_box(f"bldg_{i}", (bx, 5.9, bh * 0.5), (2.6, 2.2, bh), bevel=0.04, mat=bmat, collection=col)
        for wy in (1.2, 2.5):
            if wy < bh - 0.5:
                for wx in (-0.65, 0.65):
                    _create_box(f"bw_{i}_{wx}_{wy}", (bx + wx, 4.78, wy), (0.68, 0.06, 0.72), bevel=0.0, mat=m_win, collection=col)
    # Warm streetlamp & planter flanking stage
    for lx in (-2.4, 2.4):
        _create_cylinder(f"lamp_pole_{lx}", (lx, 1.85, 1.55), 0.055, 3.1, m_pole, col)
        _create_uv_sphere(f"lamp_bulb_{lx}", (lx, 1.85, 3.12), (0.20, 0.20, 0.20), mat=m_win, collection=col)
    _create_box("planter", (-2.6, 1.0, 0.28), (0.72, 0.72, 0.56), bevel=0.03, mat=m_b1, collection=col)
    _create_uv_sphere("bush", (-2.6, 1.0, 0.88), (0.48, 0.48, 0.42), mat=m_leaf, collection=col)


def _build_park_bench(scene: bpy.types.Scene, style_cfg: dict, tod: str) -> None:
    col = _make_place_col(scene, "park_bench")
    m_grass = make_material("env_pk_grass", "#5B8E55", style_cfg, role="env")
    m_path = make_material("env_pk_path", "#C7BFA9", style_cfg, role="env")
    m_wood = make_material("env_pk_wood", "#8C5D3B", style_cfg, role="env")
    m_iron = make_material("env_pk_iron", "#272B33", style_cfg, role="metal")
    m_trunk = make_material("env_pk_trunk", "#644530", style_cfg, role="env")
    m_leaf1 = make_material("env_pk_leaf1", "#4C874C", style_cfg, role="env")
    m_leaf2 = make_material("env_pk_leaf2", "#75A856", style_cfg, role="env")
    m_lamp = make_material("env_pk_lamp", "#FFE5A6" if tod in ("evening", "night", "golden_hour") else _window_color(tod), style_cfg, role="emissive", emission_strength=2.4)

    _create_box("grass", (0.0, 1.5, -0.05), (18.0, 18.0, 0.10), bevel=0.0, mat=m_grass, collection=col)
    _create_box("footpath", (0.0, -0.35, -0.025), (16.0, 2.2, 0.06), bevel=0.01, mat=m_path, collection=col)
    # Park bench centered behind action origin (seat_height = 0.45)
    _create_box("bench_seat", (0.0, 0.35, 0.43), (1.88, 0.50, 0.07), bevel=0.018, mat=m_wood, collection=col)
    _create_box("bench_back", (0.0, 0.58, 0.80), (1.88, 0.07, 0.42), bevel=0.018, mat=m_wood, collection=col)
    for lx in (-0.82, 0.82):
        _create_box(f"b_leg_{lx}", (lx, 0.38, 0.22), (0.08, 0.46, 0.44), bevel=0.01, mat=m_iron, collection=col)
        _create_box(f"b_post_{lx}", (lx, 0.59, 0.56), (0.07, 0.08, 0.72), bevel=0.01, mat=m_iron, collection=col)
        _create_box(f"b_arm_{lx}", (lx, 0.34, 0.62), (0.07, 0.48, 0.05), bevel=0.01, mat=m_iron, collection=col)
    # Warm park lamp
    _create_cylinder("lamp_post", (1.65, 1.35, 1.45), 0.055, 2.9, m_iron, col)
    _create_uv_sphere("lamp_globe", (1.65, 1.35, 2.95), (0.22, 0.22, 0.24), mat=m_lamp, collection=col)
    # Stylized puffy trees behind bench
    for idx, (tx, ty, h, mat_l) in enumerate([(-2.5, 2.8, 2.1, m_leaf1), (-0.4, 3.8, 2.5, m_leaf2), (2.7, 2.9, 2.0, m_leaf1)]):
        _create_cylinder(f"trunk_{idx}", (tx, ty, h * 0.42), 0.16, h * 0.84, m_trunk, col)
        _create_uv_sphere(f"canopy_a_{idx}", (tx, ty, h + 0.25), (0.95, 0.85, 0.82), mat=mat_l, collection=col)
        _create_uv_sphere(f"canopy_b_{idx}", (tx + 0.52, ty + 0.12, h - 0.02), (0.62, 0.62, 0.58), mat=mat_l, collection=col)
        _create_uv_sphere(f"canopy_c_{idx}", (tx - 0.48, ty - 0.08, h + 0.06), (0.58, 0.56, 0.52), mat=mat_l, collection=col)


def _build_office(scene: bpy.types.Scene, style_cfg: dict, tod: str) -> None:
    col = _make_place_col(scene, "office")
    m_floor = make_material("env_off_floor", "#494F59", style_cfg, role="env")
    m_wall = make_material("env_off_wall", "#D5D9DF", style_cfg, role="env")
    m_slat = make_material("env_off_slat", "#8F6A49", style_cfg, role="env")
    m_desk = make_material("env_off_desk", "#E6E4DF", style_cfg, role="env")
    m_dark = make_material("env_off_dark", "#252932", style_cfg, role="metal")
    m_scr = make_material("env_off_scr", "#70A8E8", style_cfg, role="emissive", emission_strength=1.4)
    m_win = make_material("env_off_win", _window_color(tod), style_cfg, role="emissive", emission_strength=1.5)

    _create_box("floor", (0.0, 0.0, -0.05), (9.0, 9.0, 0.10), bevel=0.0, mat=m_floor, collection=col)
    _create_box("wall_back", (0.0, 2.55, 2.1), (9.0, 0.2, 4.4), bevel=0.0, mat=m_wall, collection=col)
    _create_box("wall_left", (-4.1, 0.0, 2.1), (0.2, 9.0, 4.4), bevel=0.0, mat=m_wall, collection=col)
    _create_box("wall_right", (4.1, 0.0, 2.1), (0.2, 9.0, 4.4), bevel=0.0, mat=m_wall, collection=col)
    # Large panoramic window + wood slats
    _create_box("win", (0.85, 2.42, 1.72), (3.4, 0.05, 1.85), bevel=0.0, mat=m_win, collection=col)
    for sx in range(5):
        _create_box(f"slat_{sx}", (-2.8 + sx * 0.26, 2.42, 2.0), (0.10, 0.06, 4.0), bevel=0.01, mat=m_slat, collection=col)
    # Desk + monitor + chair (seat_height = 0.46)
    _create_box("desk_top", (0.0, 0.85, 0.74), (1.95, 0.82, 0.06), bevel=0.015, mat=m_desk, collection=col)
    _create_box("desk_l", (-0.88, 0.85, 0.36), (0.08, 0.74, 0.72), bevel=0.01, mat=m_dark, collection=col)
    _create_box("desk_r", (0.88, 0.85, 0.36), (0.08, 0.74, 0.72), bevel=0.01, mat=m_dark, collection=col)
    _create_box("mon_stand", (0.0, 1.05, 0.88), (0.10, 0.08, 0.26), bevel=0.01, mat=m_dark, collection=col)
    _create_box("mon_frame", (0.0, 1.02, 1.12), (0.72, 0.05, 0.44), bevel=0.01, mat=m_dark, collection=col)
    _create_box("mon_scr", (0.0, 0.99, 1.12), (0.64, 0.03, 0.38), bevel=0.0, mat=m_scr, collection=col)


def _build_dark_void(scene: bpy.types.Scene, style_cfg: dict, tod: str) -> None:
    del tod
    col = _make_place_col(scene, "dark_void")
    m_floor = make_material("env_vd_floor", "#161922", style_cfg, role="env")
    m_ring = make_material("env_vd_ring", "#D9A84C", style_cfg, role="emissive", emission_strength=1.4)
    m_spot = make_material("env_vd_back", "#1C2130", style_cfg, role="env")

    _create_cylinder("stage_disc", (0.0, 0.0, -0.04), 6.0, 0.08, m_floor, col, segments=48)
    for r in (0.95, 1.75, 2.75):
        _create_torus(f"void_ring_{r}", (0.0, 0.0, 0.008), major_r=r, minor_r=0.014, mat=m_ring, collection=col, major_seg=48)
    # Soft curved backdrop cylinder arc so edges never look harshly cut
    _create_box("backdrop_far", (0.0, 6.2, 2.8), (16.0, 0.2, 8.0), bevel=0.0, mat=m_spot, collection=col)


PLACE_BUILDERS = {
    "bedroom": _build_bedroom,
    "kitchen": _build_kitchen,
    "classroom": _build_classroom,
    "city_street": _build_city_street,
    "park_bench": _build_park_bench,
    "office": _build_office,
    "dark_void": _build_dark_void,
}


def build_place(scene: bpy.types.Scene, place_name: str, style_cfg: dict, time_of_day: str = "day") -> None:
    builder = PLACE_BUILDERS.get(place_name, _build_dark_void)
    builder(scene, style_cfg, time_of_day)


def build_standalone_props(
    scene: bpy.types.Scene,
    props_spec: list[dict],
    style_cfg: dict,
    duration_sec: float,
    fps: int,
) -> None:
    """Spawn & animate hero storytelling props (floating brass bell, lie ripple rings)."""
    if not props_spec:
        return
    col = _make_place_col(scene, "props")
    total_frames = max(2, int(round(duration_sec * fps)))

    for idx, ps in enumerate(props_spec):
        ptype = ps.get("type", "")
        pos = tuple(ps.get("position", [0.0, 0.0, 1.4]))
        scale = float(ps.get("scale", 1.0))
        color = ps.get("color", "#F2B84B")

        if ptype == "bell_hero":
            m_brass = make_material(f"p_bell_{idx}", color, style_cfg, role="metal")
            m_glow = make_material(f"p_bell_clap_{idx}", "#FFF2B2", style_cfg, role="emissive", emission_strength=3.0)
            dome = _create_uv_sphere(f"bell_hero_dome_{idx}", (0.0, 0.0, 0.02), (0.14 * scale, 0.14 * scale, 0.16 * scale), mat=m_brass, collection=col)
            rim = _create_torus(f"bell_hero_rim_{idx}", (0.0, 0.0, -0.10 * scale), 0.148 * scale, 0.026 * scale, mat=m_brass, collection=col)
            top = _create_torus(f"bell_hero_top_{idx}", (0.0, 0.0, 0.175 * scale), 0.042 * scale, 0.014 * scale, rotation_xyz=(math.radians(90), 0.0, 0.0), mat=m_brass, collection=col)
            clap = _create_uv_sphere(f"bell_hero_clap_{idx}", (0.0, 0.0, -0.14 * scale), (0.042 * scale, 0.042 * scale, 0.042 * scale), mat=m_glow, collection=col)
            pivot = bpy.data.objects.new(f"bell_hero_pivot_{idx}", None)
            pivot.location = pos
            col.objects.link(pivot)
            for child in (dome, rim, top, clap):
                child.parent = pivot
            # Gentle swing animation when ringing
            swing_deg = float(ps.get("swing_deg", 16.0))
            for fr in range(1, total_frames + 1, max(3, fps // 6)):
                t = (fr - 1) / float(fps)
                ang = swing_deg * math.sin(2.0 * math.pi * 2.2 * t) * math.exp(-0.45 * t)
                pivot.rotation_euler = (0.0, math.radians(ang), 0.0)
                pivot.keyframe_insert(data_path="rotation_euler", frame=fr)

        elif ptype == "lie_ripple":
            m_rip = make_material(f"p_rip_{idx}", color, style_cfg, role="emissive", emission_strength=3.2)
            ring = _create_torus(
                f"lie_ripple_{idx}",
                pos,
                major_r=0.22 * scale,
                minor_r=0.014 * scale,
                rotation_xyz=(math.radians(90), 0.0, 0.0),
                mat=m_rip,
                collection=col,
                major_seg=36,
            )
            trigger_f = max(1, int(round(float(ps.get("trigger_sec", 0.2)) * fps)))
            ring.scale = (0.01, 0.01, 0.01)
            ring.keyframe_insert(data_path="scale", frame=max(1, trigger_f - 1))
            ring.scale = (0.12, 0.12, 0.12)
            ring.keyframe_insert(data_path="scale", frame=trigger_f)
            ring.scale = (3.8, 3.8, 3.8)
            ring.keyframe_insert(data_path="scale", frame=min(total_frames, trigger_f + int(fps * 1.4)))
            ring.scale = (0.01, 0.01, 0.01)
            ring.keyframe_insert(data_path="scale", frame=min(total_frames, trigger_f + int(fps * 1.5)))
