"""Locked visual style engine for TOI Animation Studio (Blender 4.x & 5.x compatible).

Supports two locked looks defined in config/styles.json:
  - "3d_stylized": soft matte clay/vinyl Principled BSDF + warm cinematic 3-point lighting
  - "2d_drawn": flat stepped toon Shader-to-RGB + Freestyle ink outlines (optional Grease Pencil Line Art)
"""

from __future__ import annotations

import math
from typing import Any

import bpy
from mathutils import Vector


def _srgb_to_linear(c: float) -> float:
    c = max(0.0, min(1.0, c))
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def hex_to_rgba(hex_color: str, alpha: float = 1.0) -> tuple[float, float, float, float]:
    h = hex_color.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    if len(h) != 6:
        return (0.7, 0.7, 0.7, alpha)
    r = int(h[0:2], 16) / 255.0
    g = int(h[2:4], 16) / 255.0
    b = int(h[4:6], 16) / 255.0
    return (_srgb_to_linear(r), _srgb_to_linear(g), _srgb_to_linear(b), alpha)


def set_socket(node: bpy.types.Node, name: str, value: Any) -> bool:
    sock = node.inputs.get(name)
    if sock is None:
        return False
    sock.default_value = value
    return True


def select_render_engine(scene: bpy.types.Scene) -> str:
    """Pick EEVEE Next (Blender 4.2-4.5) or EEVEE (4.0-4.1 / 5.x) safely."""
    for candidate in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE", "CYCLES", "BLENDER_WORKBENCH"):
        try:
            scene.render.engine = candidate
            return candidate
        except TypeError:
            continue
    return scene.render.engine


def _aim_object_at(obj: bpy.types.Object, target: tuple[float, float, float]) -> None:
    direction = Vector(target) - obj.location
    if direction.length < 1e-6:
        return
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def make_material(
    name: str,
    hex_color: str,
    style_cfg: dict,
    role: str = "env",
    alpha: float = 1.0,
    emission_strength: float = 0.0,
) -> bpy.types.Material:
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing

    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (600, 0)
    rgba = hex_to_rgba(hex_color, alpha=alpha)
    mat_cfg = style_cfg.get("material", {})
    mode = mat_cfg.get("mode", "principled_clay")

    # Emissive props (lamps, bell glow, window glow, ripple rings) stay luminous in both styles
    if role == "emissive" or (emission_strength > 0.0 and mode == "flat_toon"):
        em = nt.nodes.new("ShaderNodeEmission")
        em.location = (300, 0)
        set_socket(em, "Color", rgba)
        set_socket(em, "Strength", max(1.0, emission_strength))
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
        if alpha < 1.0:
            _mix_alpha(nt, em.outputs["Emission"], out, alpha)
        return mat

    if mode == "flat_toon" and hasattr(bpy.types, "ShaderNodeShaderToRGB"):
        # Graphic 2-3 band cel shader driven by crisp light falloff
        diffuse = nt.nodes.new("ShaderNodeBsdfDiffuse")
        diffuse.location = (-360, 0)
        set_socket(diffuse, "Color", (1.0, 1.0, 1.0, 1.0))
        set_socket(diffuse, "Roughness", 0.0)

        s2rgb = nt.nodes.new("ShaderNodeShaderToRGB")
        s2rgb.location = (-160, 0)
        nt.links.new(diffuse.outputs["BSDF"], s2rgb.inputs["Shader"])

        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.location = (60, 0)
        cr = ramp.color_ramp
        cr.interpolation = "CONSTANT"
        shadow_tint = mat_cfg.get("shadow_tint", [0.62, 0.60, 0.74])
        hi_boost = float(mat_cfg.get("highlight_boost", 1.08))
        shadow_pos = float(mat_cfg.get("shadow_band_pos", 0.34))
        mid_pos = float(mat_cfg.get("mid_band_pos", 0.72))

        shadow_col = (
            min(1.0, rgba[0] * shadow_tint[0]),
            min(1.0, rgba[1] * shadow_tint[1]),
            min(1.0, rgba[2] * shadow_tint[2]),
            1.0,
        )
        hi_col = (
            min(1.0, rgba[0] * hi_boost),
            min(1.0, rgba[1] * hi_boost),
            min(1.0, rgba[2] * hi_boost),
            1.0,
        )
        cr.elements[0].position = 0.0
        cr.elements[0].color = shadow_col
        cr.elements[1].position = shadow_pos
        cr.elements[1].color = (rgba[0], rgba[1], rgba[2], 1.0)
        if role in ("eye", "metal", "skin", "hair"):
            el_hi = cr.elements.new(mid_pos)
            el_hi.color = hi_col

        nt.links.new(s2rgb.outputs["Color"], ramp.inputs["Fac"])
        em = nt.nodes.new("ShaderNodeEmission")
        em.location = (340, 0)
        set_socket(em, "Strength", 1.0)
        nt.links.new(ramp.outputs["Color"], em.inputs["Color"])
        if alpha < 1.0:
            _mix_alpha(nt, em.outputs["Emission"], out, alpha)
        else:
            nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
        return mat

    # Default: "3d_stylized" soft clay / matte vinyl Principled BSDF
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (220, 0)
    set_socket(bsdf, "Base Color", rgba)
    set_socket(bsdf, "Alpha", alpha)

    if role == "skin":
        set_socket(bsdf, "Roughness", float(mat_cfg.get("skin_roughness", 0.58)))
        set_socket(bsdf, "Subsurface Weight", float(mat_cfg.get("skin_subsurface_weight", 0.18)))
        set_socket(bsdf, "Subsurface Scale", float(mat_cfg.get("skin_subsurface_scale", 0.015)))
        set_socket(bsdf, "Specular IOR Level", float(mat_cfg.get("skin_specular_ior", 0.35)))
    elif role == "hair":
        set_socket(bsdf, "Roughness", float(mat_cfg.get("hair_roughness", 0.52)))
        set_socket(bsdf, "Specular IOR Level", float(mat_cfg.get("hair_specular_ior", 0.42)))
    elif role == "eye":
        set_socket(bsdf, "Roughness", float(mat_cfg.get("eye_roughness", 0.08)))
        set_socket(bsdf, "Coat Weight", float(mat_cfg.get("eye_coat_weight", 0.8)))
        set_socket(bsdf, "Coat Roughness", 0.04)
    elif role == "metal":
        set_socket(bsdf, "Metallic", 0.88)
        set_socket(bsdf, "Roughness", float(mat_cfg.get("metal_roughness", 0.24)))
    elif role == "cloth":
        set_socket(bsdf, "Roughness", float(mat_cfg.get("cloth_roughness", 0.82)))
        set_socket(bsdf, "Sheen Weight", float(mat_cfg.get("cloth_sheen_weight", 0.35)))
        set_socket(bsdf, "Specular IOR Level", 0.22)
    else:
        set_socket(bsdf, "Roughness", float(mat_cfg.get("env_roughness", 0.78)))
        set_socket(bsdf, "Specular IOR Level", 0.28)

    if emission_strength > 0.0:
        set_socket(bsdf, "Emission Color", rgba)
        set_socket(bsdf, "Emission Strength", emission_strength)

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _mix_alpha(nt: bpy.types.NodeTree, shader_out: bpy.types.NodeSocket, out_node: bpy.types.Node, alpha: float) -> None:
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    transp.location = (320, -180)
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.location = (460, 0)
    mix.inputs["Fac"].default_value = max(0.0, min(1.0, alpha))
    nt.links.new(transp.outputs["BSDF"], mix.inputs[1])
    nt.links.new(shader_out, mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out_node.inputs["Surface"])


def apply_smooth(obj: bpy.types.Object, subsurf_levels: int = 0) -> None:
    if obj.type != "MESH" or obj.data is None:
        return
    mesh = obj.data
    if hasattr(mesh, "polygons") and len(mesh.polygons) > 0:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
        mesh.update()
    if subsurf_levels > 0:
        mod = obj.modifiers.new(name="Subsurf", type="SUBSURF")
        mod.levels = subsurf_levels
        mod.render_levels = subsurf_levels


def build_lighting_rig(scene: bpy.types.Scene, style_cfg: dict, time_of_day: str) -> None:
    lig = style_cfg.get("lighting", {})
    tod_map = style_cfg.get("times_of_day", {})
    tod = tod_map.get(time_of_day, tod_map.get("day", {}))

    # World shader
    world = scene.world or bpy.data.worlds.new("TOI_World")
    scene.world = world
    world.use_nodes = True
    wnt = world.node_tree
    wnt.nodes.clear()
    bg = wnt.nodes.new("ShaderNodeBackground")
    wcol = tod.get("world_color", [0.22, 0.28, 0.42])
    bg.inputs["Color"].default_value = (wcol[0], wcol[1], wcol[2], 1.0)
    bg.inputs["Strength"].default_value = float(tod.get("world_strength", lig.get("world_strength", 0.4)))
    wout = wnt.nodes.new("ShaderNodeOutputWorld")
    wnt.links.new(bg.outputs["Background"], wout.inputs["Surface"])

    key_mult = float(tod.get("key_mult", 1.0))
    use_soft = bool(lig.get("use_soft_shadows", True))

    lights_spec = [
        (
            "TOI_Key_Light",
            "AREA",
            (2.2, -2.8, 3.1),
            (0.0, 0.0, 1.18),
            float(lig.get("key_energy", 145.0)) * key_mult,
            tod.get("key_color", lig.get("key_color", [1.0, 0.92, 0.80])),
            float(lig.get("key_size", 1.5)),
        ),
        (
            "TOI_Fill_Light",
            "AREA",
            (-2.6, -2.4, 2.2),
            (0.0, 0.0, 1.15),
            float(lig.get("fill_energy", 45.0)),
            tod.get("fill_color", lig.get("fill_color", [0.75, 0.85, 1.0])),
            float(lig.get("fill_size", 2.4)),
        ),
        (
            "TOI_Rim_Light",
            "AREA",
            (-1.5, 1.9, 2.75),
            (0.0, 0.0, 1.25),
            float(lig.get("rim_energy", 110.0)),
            tod.get("rim_color", lig.get("rim_color", [1.0, 0.82, 0.56])),
            float(lig.get("rim_size", 1.1)),
        ),
    ]

    for lname, ltype, loc, target, energy, color, size in lights_spec:
        ldata = bpy.data.lights.new(name=lname, type=ltype)
        ldata.energy = energy
        ldata.color = (color[0], color[1], color[2])
        if hasattr(ldata, "size"):
            ldata.size = size
        if hasattr(ldata, "use_shadow"):
            ldata.use_shadow = True if lname == "TOI_Key_Light" else use_soft
        lobj = bpy.data.objects.new(name=lname, object_data=ldata)
        lobj.location = loc
        _aim_object_at(lobj, target)
        scene.collection.objects.link(lobj)


def configure_outlines(scene: bpy.types.Scene, style_cfg: dict, profile_cfg: dict) -> None:
    out_cfg = style_cfg.get("outlines", {})
    enabled = bool(out_cfg.get("enabled", False))
    if not hasattr(scene.render, "use_freestyle"):
        return
    scene.render.use_freestyle = enabled
    if not enabled:
        return

    thickness = float(out_cfg.get("thickness", 2.2)) * float(profile_cfg.get("freestyle_thickness_scale", 1.0))
    scene.render.line_thickness_mode = "ABSOLUTE"
    scene.render.line_thickness = max(0.6, thickness)

    view_layer = scene.view_layers[0]
    view_layer.use_freestyle = True
    fs = view_layer.freestyle_settings
    fs.crease_angle = math.radians(float(out_cfg.get("crease_angle_deg", 134.0)))
    while len(fs.linesets) > 0:
        fs.linesets.remove(fs.linesets[0])
    ls = fs.linesets.new("TOI_Ink")
    ls.select_silhouette = bool(out_cfg.get("use_silhouette", True))
    ls.select_contour = bool(out_cfg.get("use_contour", True))
    ls.select_crease = bool(out_cfg.get("use_crease", True))
    ls.select_border = bool(out_cfg.get("use_border", False))
    ls.select_external_contour = True
    linestyle = ls.linestyle
    ink_col = out_cfg.get("color", [0.07, 0.06, 0.09])
    linestyle.color = (ink_col[0], ink_col[1], ink_col[2])
    linestyle.thickness = max(0.6, thickness)

    if bool(out_cfg.get("optional_grease_pencil_lineart", False)):
        maybe_add_grease_pencil_lineart(scene, thickness=thickness, ink_col=ink_col)


def maybe_add_grease_pencil_lineart(
    scene: bpy.types.Scene, thickness: float = 2.0, ink_col: list[float] | None = None
) -> None:
    """Best-effort optional Grease Pencil Line Art modifier (silently skipped if unavailable)."""
    try:
        gp_data = bpy.data.grease_pencils_v3.new("TOI_LineArt") if hasattr(bpy.data, "grease_pencils_v3") else None
        if gp_data is None:
            return
        gp_obj = bpy.data.objects.new("TOI_LineArt", gp_data)
        scene.collection.objects.link(gp_obj)
        mat = bpy.data.materials.new("TOI_Ink_GP")
        bpy.data.materials.create_gpencil_data(mat)
        col = ink_col or [0.07, 0.06, 0.09]
        mat.grease_pencil.color = (col[0], col[1], col[2], 1.0)
        gp_data.materials.append(mat)
        layer = gp_data.layers.new("Lines")
        layer.frames.new(1)
        mod = gp_obj.modifiers.new("LineArt", type="LINEART")
        mod.source_type = "COLLECTION"
        mod.source_collection = scene.collection
        mod.target_layer = layer.name
        mod.target_material = mat
        mod.thickness = int(max(4, thickness * 4))
    except Exception:
        # Freestyle remains the guaranteed headless outline engine
        return


def apply_style_to_scene(
    scene: bpy.types.Scene,
    style_name: str,
    styles_doc: dict,
    time_of_day: str,
    profile_cfg: dict,
    width: int,
    height: int,
    fps: int,
) -> dict:
    style_cfg = styles_doc["styles"][style_name]
    select_render_engine(scene)

    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.fps = fps
    scene.render.image_settings.file_format = profile_cfg.get("file_format", "PNG")
    scene.render.image_settings.color_mode = profile_cfg.get("color_mode", "RGB")
    if hasattr(scene.render.image_settings, "compression"):
        scene.render.image_settings.compression = int(profile_cfg.get("compression", 15))

    eevee = scene.eevee
    samples = int(profile_cfg.get("samples", 16))
    if hasattr(eevee, "taa_render_samples"):
        eevee.taa_render_samples = samples
    if hasattr(eevee, "use_shadows"):
        eevee.use_shadows = True
    if hasattr(eevee, "shadow_resolution_scale"):
        eevee.shadow_resolution_scale = float(profile_cfg.get("shadow_resolution_scale", 1.0))
    if hasattr(eevee, "use_raytracing"):
        eevee.use_raytracing = bool(profile_cfg.get("use_raytracing", False))

    # Color management with safe fallback across Blender 4.x / 5.x builds
    vs = scene.view_settings
    preferred_vt = [style_cfg.get("view_transform", "AgX")] + list(style_cfg.get("view_transform_fallbacks", ["Filmic", "Standard"]))
    for vt in preferred_vt:
        try:
            vs.view_transform = vt
            break
        except TypeError:
            continue
    desired_look = style_cfg.get("look", "None")
    try:
        vs.look = desired_look
    except TypeError:
        try:
            vs.look = "None"
        except TypeError:
            pass
    vs.exposure = float(style_cfg.get("exposure", 0.0))
    vs.gamma = float(style_cfg.get("gamma", 1.0))

    build_lighting_rig(scene, style_cfg, time_of_day)
    configure_outlines(scene, style_cfg, profile_cfg)
    return style_cfg
