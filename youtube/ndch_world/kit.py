"""NDCH World kit: palette-locked Blender pieces shared by every scene (see STYLE.md)."""
from __future__ import annotations

import math

import bpy

BLACK, GOLD, BONE, CRIMSON = "#1A1A1A", "#C6A94F", "#F5F2EB", "#DC143C"
GEL = "#E2A33C"   # light gel: brand gold as light turns olive on black, this lands on gold
SKIN = {"deep": "#4A2C1D", "brown": "#7A4B30", "tan": "#A9744F", "light": "#D2A283"}


def lin(hex_color: str) -> tuple[float, float, float, float]:
    v = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return (*[c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in v], 1.0)


def reset(width: int = 1920, height: int = 1080, samples: int = 96, exposure: float = 0.0):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.cycles.samples = samples
    s.cycles.use_adaptive_sampling = True
    s.cycles.adaptive_threshold = 0.03
    s.cycles.use_denoising = True
    s.cycles.max_bounces = 6
    s.cycles.sample_clamp_indirect = 4
    s.render.resolution_x, s.render.resolution_y = width, height
    s.render.use_persistent_data = True
    # Standard keeps brand hexes true; AgX and Filmic wash gold and crimson out.
    s.view_settings.view_transform = "Standard"
    s.view_settings.look = "None"
    s.view_settings.exposure = exposure
    w = bpy.data.worlds.new("World")
    s.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background") or w.node_tree.nodes.new("ShaderNodeBackground")
    bg.inputs[0].default_value = lin(BONE)
    bg.inputs[1].default_value = 0.012
    return s


def clay(name: str, color: str, rough: float = 0.72, metal: float = 0.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    p.inputs["Base Color"].default_value = lin(color)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    return m


def glow(name: str, color: str, strength: float = 1.0):
    m = clay(name, color)
    p = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    p.inputs["Base Color"].default_value = (0, 0, 0, 1)
    p.inputs["Emission Color"].default_value = lin(color)
    p.inputs["Emission Strength"].default_value = strength
    p.inputs["Specular IOR Level"].default_value = 0
    return m


def _finish(o, mat, bevel, smooth=True):
    if mat:
        o.data.materials.append(mat)
    if bevel:
        b = o.modifiers.new("Bevel", "BEVEL")
        b.width, b.segments, b.limit_method = bevel, 3, "ANGLE"
    if smooth:
        for f in o.data.polygons:
            f.use_smooth = True
        if bevel:
            o.modifiers.new("WN", "WEIGHTED_NORMAL")
    return o


def box(loc, size, mat, bevel=0.02, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return _finish(o, mat, bevel)


def cyl(loc, r, h, mat, rot=(0, 0, 0), bevel=0.01, r2=None, verts=48):
    if r2 is None:
        bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=h, location=loc, rotation=rot, vertices=verts)
    else:
        bpy.ops.mesh.primitive_cone_add(radius1=r, radius2=r2, depth=h, location=loc, rotation=rot, vertices=verts)
    return _finish(bpy.context.object, mat, bevel)


def ball(loc, r, mat, scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=48, ring_count=24)
    o = bpy.context.object
    o.scale = scale
    return _finish(o, mat, 0)


def ring(loc, r, thick, mat, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_torus_add(major_radius=r, minor_radius=thick, location=loc, rotation=rot,
                                     major_segments=48, minor_segments=14)
    return _finish(bpy.context.object, mat, 0)


def limb(points, radii, mat):
    """One rounded tube through points: arms, legs, torsos."""
    c = bpy.data.curves.new("limb", "CURVE")
    c.dimensions, c.bevel_depth, c.bevel_resolution, c.use_fill_caps = "3D", 1.0, 8, True
    s = c.splines.new("NURBS")
    s.points.add(len(points) - 1)
    for p, xyz, r in zip(s.points, points, radii):
        p.co, p.radius = (*xyz, 1), r
    s.use_endpoint_u, s.order_u, s.resolution_u = True, 3, 12
    o = bpy.data.objects.new("limb", c)
    bpy.context.collection.objects.link(o)
    c.materials.append(mat)
    return o


def man(loc, heading=0.0, skin="deep", suit=None, stride=0.32, scale=1.0, shirt=True):
    """Upright figure in a suit, mid-stride (stride=0 stands square). Never soft poses. Faces -Y."""
    suit = suit or clay("suit", "#242424", 0.6)
    skin_m, shirt_m = clay("skin_" + skin, SKIN[skin], 0.5), clay("shirt", BONE, 0.7)
    shoe = clay("shoe", "#0E0E0E", 0.25)
    before = set(bpy.data.objects)
    t = stride
    for side, d in ((-1, 1), (1, -1)):
        x = side * 0.105
        limb([(x, 0, 0.98), (x, -d * t * .4, 0.54), (x, -d * t * .85 + .02, 0.09)], [0.105, 0.078, 0.062], suit)
        ball((x, -d * t * .85 - .06, 0.05), 0.06, shoe, (0.85, 2.0, 0.8))
        limb([(side * .205, 0, 1.415), (side * .285, d * t * .28 + .01, 1.19), (side * .275, d * t * .62 - .05, 0.93)],
             [0.072, 0.058, 0.046], suit)
        ball((side * .198, 0, 1.418), 0.076, suit, (1, 1, .95))
        ball((side * .275, d * t * .66 - .06, 0.865), 0.045, skin_m, (0.8, 1, 1.35))
    torso = limb([(0, 0, 0.80), (0, 0, 0.92), (0, 0, 1.12), (0, 0, 1.34), (0, 0, 1.47), (0, 0, 1.56)],
                 [0.212, 0.208, 0.172, 0.215, 0.232, 0.06], suit)
    torso.scale = (1.08, 0.76, 1)
    limb([(0, 0, 1.52), (0, -.005, 1.66)], [0.062, 0.058], skin_m)
    if shirt:
        ring((0, -0.004, 1.572), 0.066, 0.016, shirt_m)
        box((0, -0.147, 1.44), (0.075, 0.02, 0.2), shirt_m, 0.008, (math.radians(-9), 0, 0))
        box((0, -0.159, 1.42), (0.026, 0.02, 0.24), clay("tie", "#0E0E0E"), 0.006, (math.radians(-9), 0, 0))
    ball((0, -0.016, 1.76), 0.108, skin_m, (0.88, 1.0, 1.22))
    ball((0, 0.018, 1.795), 0.109, clay("hair", "#14100E", 0.95), (0.91, 0.98, 1.05))
    for side in (-1, 1):
        ball((side * .094, 0.0, 1.755), 0.024, skin_m, (0.5, 0.9, 1.3))
    ball((0, -0.117, 1.748), 0.018, skin_m, (0.8, 1, 1.4))
    root = bpy.data.objects.new("man", None)
    bpy.context.collection.objects.link(root)
    for o in set(bpy.data.objects) - before - {root}:
        o.parent = root
    root.location, root.rotation_euler, root.scale = loc, (0, 0, heading), (scale,) * 3
    return root


def area(loc, target, size, watts, color=BONE, spread=math.pi, glossy=False):
    d = bpy.data.lights.new("area", "AREA")
    d.energy, d.size, d.color, d.spread = watts, size, lin(color)[:3], spread
    o = bpy.data.objects.new("area", d)
    bpy.context.collection.objects.link(o)
    o.location = loc
    aim(o, target)
    o.visible_glossy = glossy   # off by default: no softbox reflections in windows
    o.visible_camera = False
    return o


def bulb(loc, watts, color=GEL, r=0.1):
    d = bpy.data.lights.new("bulb", "POINT")
    d.energy, d.color, d.shadow_soft_size = watts, lin(color)[:3], r
    o = bpy.data.objects.new("bulb", d)
    bpy.context.collection.objects.link(o)
    o.location = loc
    return o


def aim(o, target):
    from mathutils import Vector
    o.rotation_euler = (Vector(target) - Vector(o.location)).to_track_quat("-Z", "Y").to_euler()


def camera(loc, target, lens=35, fstop=None, focus=None, shift_y=0.0):
    d = bpy.data.cameras.new("Cam")
    d.lens, d.shift_y = lens, shift_y
    o = bpy.data.objects.new("Cam", d)
    bpy.context.collection.objects.link(o)
    o.location = loc
    aim(o, target)
    if fstop:
        from mathutils import Vector
        d.dof.use_dof, d.dof.aperture_fstop = True, fstop
        d.dof.focus_distance = (Vector(focus or target) - Vector(loc)).length
    bpy.context.scene.camera = o
    return o


def render(path: str):
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def finish(src: str, dst: str, glow_amount: float = 0.35, grain: float = 2.2, seed: int = 7):
    """House finish: soft bloom from bright color, light vignette, fine grain."""
    import cv2
    import numpy as np
    img = cv2.imread(src)
    h, w = img.shape[:2]
    small = cv2.resize(img, (w // 4, h // 4), interpolation=cv2.INTER_AREA)
    sat = small.max(2).astype(int) - small.min(2)
    mask = ((sat > 70) & (small.max(2) > 120)).astype(np.uint8) * 255
    hot = cv2.bitwise_and(small, small, mask=mask)
    k = w / 1920
    blur = cv2.addWeighted(cv2.GaussianBlur(hot, (0, 0), 7 * k), .55, cv2.GaussianBlur(hot, (0, 0), 28 * k), .8, 0)
    img = cv2.addWeighted(img, 1, cv2.resize(blur, (w, h), interpolation=cv2.INTER_CUBIC), glow_amount, 0)
    y, x = np.ogrid[-1:1:h * 1j, -1:1:w * 1j]
    v = (255 * (1 - .26 * np.clip((x * x + y * y) - .55, 0, 1.4) / 1.4)).astype(np.uint8)
    img = cv2.multiply(img, cv2.merge([v] * 3), scale=1 / 255)
    n = np.random.default_rng(seed).normal(0, grain, (h, w)).astype(np.int16)
    img = np.clip(img.astype(np.int16) + n[..., None], 0, 255).astype(np.uint8)
    cv2.imwrite(dst, img)
