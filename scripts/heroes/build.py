"""Models and renders the NDCH 3D objects used in openings and covers (free: Blender, `pip install bpy`).

    python scripts/heroes/build.py --out /tmp/h --only phone,key --still   # one frame each
    python scripts/heroes/build.py --out /tmp/h                            # every frame

Each object faces -Y, stands about 2 units tall and is centred on the origin.
"""
import argparse
import math
import sys
from pathlib import Path

import bpy

FONTS = Path(__file__).resolve().parents[2] / "assets" / "fonts"
PI = math.pi


# ---------------------------------------------------------------- materials
def mat(name, color, metal=1.0, rough=0.25, emit=0.0, coat=0.0, trans=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*(c * (0.15 if emit else 1) for c in color), 1)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Transmission Weight"].default_value = trans
    if emit:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = emit
    return m


class M:  # filled by materials()
    pass


def materials():
    M.gold = mat("gold", (0.83, 0.50, 0.13), 1, 0.20)
    M.gold2 = mat("gold2", (0.60, 0.33, 0.07), 1, 0.34)
    M.black = mat("black", (0.012, 0.012, 0.014), 0.75, 0.30, coat=0.6)
    M.steel = mat("steel", (0.40, 0.44, 0.50), 1, 0.22)
    M.dark = mat("dark", (0.035, 0.040, 0.050), 0.9, 0.32, coat=0.4)
    M.leather = mat("leather", (0.020, 0.012, 0.008), 0.0, 0.42, coat=0.25)
    M.ivory = mat("ivory", (0.80, 0.74, 0.63), 0.0, 0.38, coat=0.4)
    M.cyan = mat("cyan", (0.0, 0.60, 1.0), 0.0, 0.4, emit=0.80)
    M.red = mat("red", (0.85, 0.010, 0.008), 0.0, 0.4, emit=0.62)
    M.amber = mat("amber", (1.0, 0.36, 0.04), 0.0, 0.4, emit=0.75)
    M.glass = mat("glass", (0.95, 0.97, 1.0), 0.0, 0.03, trans=1.0)
    M.wine = mat("wine", (0.55, 0.27, 0.04), 0.0, 0.05, trans=0.6)
    M.gem = mat("gem", (0.92, 0.97, 1.0), 0.0, 0.0, trans=1.0)


# ---------------------------------------------------------------- shapes
def fin(o, m, bevel=0.0, seg=4, smooth=True):
    o.data.materials.clear()
    o.data.materials.append(m)
    if bevel:
        b = o.modifiers.new("b", "BEVEL")
        b.width, b.segments, b.limit_method, b.angle_limit = bevel, seg, "ANGLE", math.radians(40)
    if smooth and o.type == "MESH":
        for p in o.data.polygons:
            p.use_smooth = True
        w = o.modifiers.new("n", "WEIGHTED_NORMAL")
        w.keep_sharp = True
    return o


def box(x, y, z, sx, sy, sz, m, bevel=0.03, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, z), rotation=rot)
    o = bpy.context.object
    o.scale = (sx, sy, sz)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return fin(o, m, bevel)


def cyl(x, y, z, r, d, m, bevel=0.02, rot=(PI / 2, 0, 0), r2=None, v=96):
    if r2 is None:
        bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=d, vertices=v, location=(x, y, z), rotation=rot)
    else:
        bpy.ops.mesh.primitive_cone_add(radius1=r, radius2=r2, depth=d, vertices=v, location=(x, y, z), rotation=rot)
    return fin(bpy.context.object, m, bevel)


def tor(x, y, z, R, r, m, rot=(PI / 2, 0, 0)):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, major_segments=128, minor_segments=24,
                                     location=(x, y, z), rotation=rot)
    return fin(bpy.context.object, m)


def ball(x, y, z, r, m, scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=(x, y, z), segments=64, ring_count=32)
    o = bpy.context.object
    o.scale = scale
    return fin(o, m)


def plate(pts, y, depth, m, bevel=0.02, holes=(), closed=True, round_=0):
    """A flat outline in x/z, extruded toward the viewer. Holes are more outlines."""
    c = bpy.data.curves.new("p", "CURVE")
    c.dimensions, c.fill_mode = "2D", "BOTH"
    c.extrude, c.bevel_depth, c.bevel_resolution = max(depth / 2 - bevel, 0.001), bevel, 4
    for ring in (pts, *holes):
        s = c.splines.new("POLY")
        s.points.add(len(ring) - 1)
        for p, (x, z) in zip(s.points, ring):
            p.co = (x, z, 0, 1)
        s.use_cyclic_u = True
    o = bpy.data.objects.new("p", c)
    bpy.context.collection.objects.link(o)
    o.location, o.rotation_euler = (0, y, 0), (PI / 2, 0, 0)
    c.materials.append(m)
    return o


def tube(pts, r, m, cyclic=False, smooth=True):
    c = bpy.data.curves.new("t", "CURVE")
    c.dimensions, c.bevel_depth, c.bevel_resolution, c.resolution_u = "3D", r, 8, 24
    s = c.splines.new("BEZIER" if smooth else "POLY")
    if smooth:
        s.bezier_points.add(len(pts) - 1)
        for p, co in zip(s.bezier_points, pts):
            p.co, p.handle_left_type, p.handle_right_type = co, "AUTO", "AUTO"
    else:
        s.points.add(len(pts) - 1)
        for p, co in zip(s.points, pts):
            p.co = (*co, 1)
    s.use_cyclic_u, c.use_fill_caps = cyclic, True
    o = bpy.data.objects.new("t", c)
    bpy.context.collection.objects.link(o)
    c.materials.append(m)
    return o


def text(s, x, y, z, size, m, depth=0.05, font="ArchivoBlack-Regular.ttf", rot=0.0, bevel=0.008):
    c = bpy.data.curves.new("txt", "FONT")
    c.body, c.size, c.extrude, c.bevel_depth, c.bevel_resolution = s, size, depth / 2, bevel, 3
    c.align_x, c.align_y = "CENTER", "CENTER"
    c.font = bpy.data.fonts.load(str(FONTS / font), check_existing=True)
    o = bpy.data.objects.new("txt", c)
    bpy.context.collection.objects.link(o)
    o.location, o.rotation_euler = (x, y, z), (PI / 2, rot, 0)
    c.materials.append(m)
    return o


def lathe(profile, m, z0=0.0, curve=True):
    """Spin an (r, z) outline round the vertical axis."""
    from scipy.interpolate import PchipInterpolator
    import numpy as np
    if len(profile) > 4 and curve:                       # round the outline off
        t = np.linspace(0, 1, len(profile))
        tt = np.linspace(0, 1, 60)
        profile = list(zip(PchipInterpolator(t, [p[0] for p in profile])(tt), PchipInterpolator(t, [p[1] for p in profile])(tt)))
    n, vs, fs = 96, [], []
    for k in range(n):
        a = 2 * PI * k / n
        vs += [(r * math.cos(a), r * math.sin(a), z + z0) for r, z in profile]
    q = len(profile)
    for k in range(n):
        for i in range(q - 1):
            a, b = k * q + i, ((k + 1) % n) * q + i
            fs.append((a, b, b + 1, a + 1))
    me = bpy.data.meshes.new("l")
    me.from_pydata(vs, [], fs)
    me.validate()
    o = bpy.data.objects.new("l", me)
    bpy.context.collection.objects.link(o)
    bpy.context.view_layer.objects.active = o
    fin(o, m, 0, smooth=True)
    o.modifiers.clear()
    return o


def rrect(cx, cz, w, h, r, n=10):
    out = []
    for sx, sz, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n)
            out.append((cx + sx * (w / 2 - r) + r * math.cos(a), cz + sz * (h / 2 - r) + r * math.sin(a)))
    return out


def circ(cx, cz, r, n=72, a0=0, a1=360):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * k / n)), cz + r * math.sin(math.radians(a0 + (a1 - a0) * k / n)))
            for k in range(n + (a1 - a0 != 360))]


def arc_band(cx, cz, r0, r1, a0, a1):
    return circ(cx, cz, r1, 48, a0, a1) + circ(cx, cz, r0, 48, a0, a1)[::-1]


def framed(outline, y, depth, inner, body, edge, inset=0.94):
    """A dark slab with a bright metal rim, the house look."""
    plate(outline, y, depth, edge, 0.03)
    cx = sum(p[0] for p in outline) / len(outline)
    cz = sum(p[1] for p in outline) / len(outline)
    small = [(cx + (x - cx) * inset, cz + (z - cz) * inset) for x, z in outline]
    plate(small, y - depth / 2, 0.05, body, 0.015)


# ---------------------------------------------------------------- objects
def shackle(x, z, w, h, r, m, y=0):
    tube([(x - w, y, z), (x - w, y, z + h * 0.55), (x - w * 0.72, y, z + h * 0.9), (x, y, z + h),
          (x + w * 0.72, y, z + h * 0.9), (x + w, y, z + h * 0.55), (x + w, y, z)], r, m)


def padlock(edge=None, glow=None):
    edge, glow = edge or M.steel, glow or M.cyan
    shackle(0, 0.05, 0.46, 0.95, 0.105, edge)
    framed(rrect(0, -0.42, 1.5, 1.15, 0.2), 0, 0.5, None, M.black, edge, 0.93)
    cyl(0, -0.29, -0.34, 0.15, 0.06, glow, 0.01)
    plate([(-0.06, -0.36), (0.06, -0.36), (0.1, -0.72), (-0.1, -0.72)], -0.29, 0.06, glow, 0.01)


def phone(edge=None, glow=None, icon="lock"):
    edge, glow = edge or M.steel, glow or M.cyan
    plate(rrect(0, 0, 1.08, 2.16, 0.17), 0, 0.15, edge, 0.03)
    plate(rrect(0, 0, 1.01, 2.09, 0.14), -0.075, 0.02, M.black, 0.006)
    plate(rrect(0, 0.93, 0.3, 0.075, 0.037), -0.09, 0.012, M.dark, 0.003)
    y = -0.10
    if icon == "lock":
        plate(rrect(0, -0.1, 0.5, 0.4, 0.06), y, 0.05, glow, 0.012)
        tube([(-0.16, y, 0.08), (-0.16, y, 0.24), (0, y, 0.38), (0.16, y, 0.24), (0.16, y, 0.08)], 0.036, glow)
    elif icon == "alert":
        plate([(0, 0.42), (0.42, -0.32), (-0.42, -0.32)], y, 0.05, M.red, 0.02)
        text("!", 0, y - 0.04, 0.0, 0.52, M.black, 0.03)
    elif icon == "bars":
        for i, h in enumerate((0.18, 0.32, 0.46, 0.60)):
            plate(rrect(-0.27 + i * 0.18, -0.3 + h / 2, 0.12, h, 0.03), y, 0.05, glow if i < 1 else M.dark, 0.01)
        for a in (45, -45):
            box(0.14, y - 0.03, 0.18, 0.62, 0.03, 0.07, M.red, 0.01, rot=(0, math.radians(a), 0))
    elif icon == "text":
        plate(rrect(-0.06, 0.34, 0.68, 0.3, 0.1), y, 0.05, M.steel, 0.012)
        plate(rrect(0.08, -0.06, 0.68, 0.3, 0.1), y, 0.05, glow, 0.012)
        plate(rrect(-0.1, -0.46, 0.6, 0.3, 0.1), y, 0.05, M.red, 0.012)
    elif icon == "photos":
        for i in range(3):
            for j in range(4):
                plate(rrect(-0.3 + i * 0.3, 0.48 - j * 0.3, 0.25, 0.25, 0.03), y, 0.03,
                      glow if (i, j) in ((1, 1), (0, 2)) else M.dark, 0.008)


def shield(glow=None, crack=False):
    glow = glow or M.cyan
    r = [(0, 1.1), (0.35, 0.93), (0.92, 0.78), (0.92, 0.05), (0.78, -0.42), (0.45, -0.82), (0, -1.12)]
    pts = r + [(-x, z) for x, z in r[-2:0:-1]]
    plate(pts, 0, 0.34, M.steel, 0.07)
    plate([(x * 0.86, z * 0.87) for x, z in pts], -0.17, 0.05, M.black, 0.02)
    for R in (0.62, 0.40, 0.18):
        plate(arc_band(0, -0.42, R + 0.05 if R < 0.2 else R + 0.02, R + 0.18 if R < 0.2 else R + 0.15, 48, 132), -0.21, 0.06, glow, 0.015)
    cyl(0, -0.21, -0.36, 0.09, 0.07, glow, 0.01)


def key(m=None):
    m = m or M.gold
    tor(0, 0, 0.72, 0.30, 0.085, m)
    for dx, dz in ((0, 0.40), (0.36, -0.06), (-0.36, -0.06)):
        tor(dx * 0.95, 0, 0.72 + dz * 0.9, 0.115, 0.05, m)
    cyl(0, 0, 0.30, 0.15, 0.14, m, 0.03, rot=(0, 0, 0))
    cyl(0, 0, -0.32, 0.075, 1.25, m, 0.02, rot=(0, 0, 0))
    ball(0, 0, -0.97, 0.10, m)
    for z, w in ((-0.62, 0.40), (-0.84, 0.30)):
        box(w / 2, 0, z, w, 0.09, 0.13, m, 0.02)


def card(m=None, glow=None):
    m = m or M.gold
    root = bpy.data.objects.new("r", None)
    bpy.context.collection.objects.link(root)
    before = set(bpy.data.objects)
    plate(rrect(0, 0, 2.0, 1.26, 0.13), 0, 0.075, m, 0.02)
    plate(rrect(0, 0, 1.93, 1.19, 0.10), -0.035, 0.02, M.black, 0.006)
    plate(rrect(-0.62, 0.10, 0.36, 0.28, 0.05), -0.055, 0.03, M.gold, 0.01)
    for dz in (-0.05, 0.05):
        box(-0.62, -0.075, 0.10 + dz, 0.36, 0.006, 0.012, M.gold2, 0)
    box(-0.62, -0.075, 0.10, 0.012, 0.006, 0.28, M.gold2, 0)
    for i in range(3):
        plate(arc_band(0.55, 0.12, 0.10 + i * 0.085, 0.135 + i * 0.085, -42, 42), -0.05, 0.02, m, 0.005)
    for k in range(4):
        for j in range(4):
            cyl(-0.78 + k * 0.40 + j * 0.075, -0.05, -0.26, 0.022, 0.02, m, 0.004, v=24)
    for o in set(bpy.data.objects) - before:
        o.parent = root
    root.rotation_euler = (0, math.radians(-14), 0)


def coin(x, y, z, r=0.42, m=None, stand=False, sign=True):
    m = m or M.gold
    rot = (PI / 2, 0, 0) if stand else (0, 0, 0)
    cyl(x, y, z, r, 0.115, m, 0.02, rot=rot)
    if stand:
        tor(x, y - 0.058, z, r * 0.86, 0.02, M.gold2)
        if sign:
            text("$", x, y - 0.06, z, r * 1.45, M.gold2, 0.04)
    else:
        tor(x, y, z + 0.058, r * 0.86, 0.018, M.gold2, rot=(0, 0, 0))


def coins():
    for i, (x, n) in enumerate(((-0.78, 3), (0.0, 6), (0.78, 10))):
        for k in range(n):
            coin(x + 0.012 * math.sin(k * 2.1 + i), 0.012 * math.cos(k * 1.7), -0.95 + k * 0.122, 0.36)
    coin(-0.62, -0.52, -0.48, 0.44, stand=True)


def gauge():
    seg = [(180, 146, M.red), (144, 110, M.dark), (108, 72, M.dark), (70, 36, M.gold2), (34, 0, M.gold)]
    plate(arc_band(0, -0.45, 1.06, 1.16, 0, 180), 0, 0.26, M.gold, 0.03)
    for a, b, m in seg:
        plate(arc_band(0, -0.45, 0.60, 1.0, b, a), 0, 0.16, m, 0.02)
    a = math.radians(152)
    c, s = math.cos(a), math.sin(a)
    plate([(0.92 * c, -0.45 + 0.92 * s), (-0.06 * s, -0.45 + 0.06 * c), (0.06 * s, -0.45 - 0.06 * c)], -0.18, 0.06, M.gold, 0.012)
    cyl(0, -0.18, -0.45, 0.17, 0.18, M.gold, 0.03)


def house(glow=None):
    glow = glow or M.amber
    framed([(-0.85, -0.95), (0.85, -0.95), (0.85, 0.22), (0, 0.88), (-0.85, 0.22)], 0, 0.7, None, M.black, M.gold, 0.94)
    plate([(-1.12, 0.12), (0, 1.0), (1.12, 0.12), (1.12, 0.30), (0, 1.18), (-1.12, 0.30)], 0, 0.95, M.gold, 0.03)
    plate(rrect(0, -0.62, 0.40, 0.66, 0.03), -0.38, 0.06, M.gold2, 0.015)
    ball(0.12, -0.43, -0.62, 0.03, M.gold)
    for x in (-0.52, 0.52):
        plate(rrect(x, -0.28, 0.36, 0.36, 0.02), -0.37, 0.05, glow, 0.01)
        box(x, -0.41, -0.28, 0.03, 0.02, 0.36, M.gold, 0)
        box(x, -0.41, -0.28, 0.36, 0.02, 0.03, M.gold, 0)
    cyl(0, -0.37, 0.36, 0.15, 0.05, glow, 0.01)


def envelope(edge=None, seal=None):
    edge, seal = edge or M.gold, seal or M.gold
    framed(rrect(0, 0, 2.1, 1.4, 0.07), 0, 0.12, None, M.black, edge, 0.965)
    tube([(-0.99, -0.10, 0.63), (0, -0.10, -0.12), (0.99, -0.10, 0.63)], 0.022, edge, smooth=False)
    tube([(-0.99, -0.10, -0.63), (-0.28, -0.10, 0.02)], 0.014, edge, smooth=False)
    tube([(0.99, -0.10, -0.63), (0.28, -0.10, 0.02)], 0.014, edge, smooth=False)
    cyl(0, -0.13, -0.06, 0.24, 0.10, seal, 0.03)


def mail_alert():
    envelope(M.steel, M.red)
    text("!", 0, -0.2, -0.06, 0.40, M.black, 0.03)


def calendar(edge=None, label="15", glow=None):
    edge = edge or M.gold
    framed(rrect(0, -0.08, 1.75, 1.8, 0.14), 0, 0.26, None, M.black, edge, 0.95)
    plate(rrect(0, 0.60, 1.64, 0.40, 0.08), -0.17, 0.05, edge, 0.012)
    for x in (-0.48, 0.48):
        tor(x, -0.12, 0.86, 0.13, 0.035, M.steel, rot=(0, PI / 2, 0))
    text(label, 0, -0.18, -0.24, 1.0, glow or edge, 0.05, "Anton-Regular.ttf")


def document(edge=None, glow=None):
    edge = edge or M.gold
    pts = [(-0.75, -1.05), (0.75, -1.05), (0.75, 0.68), (0.38, 1.05), (-0.75, 1.05)]
    plate(pts, 0, 0.12, edge, 0.02)
    plate([(x * 0.955, z * 0.965) for x, z in pts], -0.06, 0.02, M.ivory, 0.006)
    plate([(0.38, 1.05), (0.75, 0.68), (0.38, 0.68)], -0.09, 0.03, edge, 0.008)
    for i, w in enumerate((0.7, 1.1, 1.1, 0.95, 1.1, 0.6)):
        plate(rrect(-0.56 + w / 2, 0.62 - i * 0.22, w, 0.07, 0.03), -0.08, 0.02, M.dark, 0.004)
    cyl(0.36, -0.12, -0.72, 0.21, 0.07, glow or edge, 0.02)


def percent():
    for x, z in ((-0.58, 0.55), (0.58, -0.55)):
        plate(circ(x, z, 0.43), 0, 0.42, M.gold, 0.05, holes=[circ(x, z, 0.19)[::-1]])
    plate([(0.42, 1.02), (0.74, 1.02), (-0.42, -1.02), (-0.74, -1.02)], 0, 0.42, M.black, 0.05)
    plate([(0.47, 0.95), (0.67, 0.95), (-0.47, -0.95), (-0.67, -0.95)], -0.2, 0.06, M.gold, 0.015)


def hourglass():
    glass = [(0.02, 0.0), (0.10, 0.05), (0.42, 0.42), (0.52, 0.72), (0.50, 0.86)]
    lathe([(r, -z) for r, z in glass[::-1]] + glass, M.glass)
    lathe([(0.001, -0.84), (0.46, -0.84), (0.40, -0.60), (0.12, -0.40), (0.001, -0.36)], M.gold)
    lathe([(0.001, 0.08), (0.10, 0.12), (0.30, 0.36), (0.28, 0.40), (0.001, 0.36)], M.gold)
    cyl(0, 0, -0.2, 0.012, 0.6, M.gold, 0, rot=(0, 0, 0), v=16)
    for z in (-0.95, 0.95):
        cyl(0, 0, z, 0.72, 0.16, M.black, 0.03, rot=(0, 0, 0))
        tor(0, 0, z, 0.72, 0.035, M.gold, rot=(0, 0, 0))
    for a in (30, 150, 270):
        x, y = 0.60 * math.cos(math.radians(a)), 0.60 * math.sin(math.radians(a))
        cyl(x, y, 0, 0.04, 1.8, M.gold, 0, rot=(0, 0, 0), v=32)


def umbrella():
    prof = [(1.12 * math.sin(math.radians(a)), 0.10 + 0.82 * math.cos(math.radians(a))) for a in range(0, 91, 5)]
    lathe(prof, M.black)
    for k in range(8):
        a = 2 * PI * k / 8 + 0.2
        tube([(r * 1.012 * math.cos(a), r * 1.012 * math.sin(a), z + 0.01) for r, z in prof[::3]], 0.022, M.gold)
    tor(0, 0, 0.10, 1.12, 0.03, M.gold, rot=(0, 0, 0))
    ball(0, 0, 0.98, 0.06, M.gold)
    tube([(0, 0, 0.9), (0, 0, 0.2), (0, 0, -0.75), (0.08, 0, -0.98), (0.24, 0, -1.02), (0.36, 0, -0.86)], 0.045, M.gold)


def vault():
    framed(rrect(0, 0, 2.05, 2.05, 0.22), 0.1, 0.5, None, M.dark, M.gold, 0.94)
    cyl(0, -0.22, 0, 0.80, 0.22, M.black, 0.05)
    tor(0, -0.32, 0, 0.80, 0.05, M.gold)
    for k in range(12):
        a = 2 * PI * k / 12
        cyl(0.66 * math.cos(a), -0.35, 0.66 * math.sin(a), 0.045, 0.08, M.gold, 0.012, v=32)
    for k in range(3):
        a = PI * k / 3 + 0.25
        cyl(0, -0.48, 0, 0.038, 1.0, M.gold, 0, rot=(0, PI / 2 - a, 0), v=32)
    tor(0, -0.48, 0, 0.38, 0.045, M.gold)
    cyl(0, -0.48, 0, 0.13, 0.18, M.gold, 0.03)


def dollar():
    text("$", 0, 0, -0.02, 3.9, M.gold, 0.5, "Anton-Regular.ttf", bevel=0.045)


def watch():
    for s in (1, -1):
        plate([(-0.34, s * 0.62), (0.34, s * 0.62), (0.27, s * 1.18), (-0.27, s * 1.18)][::s], 0.05, 0.14, M.leather, 0.04)
        for x in (-0.36, 0.36):
            box(x, 0.0, s * 0.66, 0.09, 0.2, 0.26, M.gold, 0.035)
    cyl(0, 0, 0, 0.74, 0.26, M.gold, 0.05)
    cyl(0, -0.12, 0, 0.66, 0.06, M.ivory, 0.01)
    tor(0, -0.13, 0, 0.69, 0.045, M.gold)
    for k in range(12):
        a = 2 * PI * k / 12
        box(0.55 * math.sin(a), -0.155, 0.55 * math.cos(a), 0.025, 0.012, 0.11, M.gold2, 0, rot=(0, a, 0))
    for a, L, w in ((-0.95, 0.34, 0.045), (0.98, 0.50, 0.03)):
        box(L / 2 * math.sin(a), -0.175, L / 2 * math.cos(a), w, 0.015, L, M.black, 0.004, rot=(0, a, 0))
    cyl(0, -0.18, 0, 0.04, 0.03, M.gold, 0.006, v=32)
    cyl(0.82, 0, 0, 0.09, 0.14, M.gold, 0.02, rot=(0, PI / 2, 0), v=24)


def bell():
    lathe([(0.001, 0.66), (0.20, 0.645), (0.50, 0.50), (0.74, 0.20), (0.84, -0.14), (0.88, -0.32), (0.84, -0.34)], M.gold)
    tor(0, 0, -0.32, 0.86, 0.035, M.gold, rot=(0, 0, 0))
    cyl(0, 0, 0.74, 0.05, 0.18, M.gold, 0, rot=(0, 0, 0), v=32)
    ball(0, 0, 0.87, 0.13, M.gold, (1, 1, 0.75))
    cyl(0, 0, -0.52, 1.02, 0.22, M.black, 0.05, rot=(0, 0, 0))
    tor(0, 0, -0.44, 1.01, 0.028, M.gold, rot=(0, 0, 0))


def suitcase():
    framed(rrect(0, -0.12, 2.1, 1.42, 0.2), 0, 0.62, None, M.leather, M.gold, 0.955)
    for x in (-0.62, 0.62):
        box(x, 0, -0.12, 0.17, 0.72, 1.46, M.leather, 0.03)
        plate(rrect(x, -0.02, 0.24, 0.2, 0.03), -0.38, 0.05, M.gold, 0.012)
    tube([(-0.34, 0, 0.58), (-0.32, 0, 0.84), (0, 0, 0.92), (0.32, 0, 0.84), (0.34, 0, 0.58)], 0.055, M.leather)
    for x in (-0.34, 0.34):
        cyl(x, 0, 0.62, 0.09, 0.1, M.gold, 0.02, rot=(0, 0, 0), v=32)
    for x in (-0.99, 0.99):
        for z in (-0.77, 0.53):
            ball(x, -0.26, z, 0.11, M.gold)


def tag():
    """A leather luggage tag with the name blacked out."""
    body = [(-0.66, -1.05), (0.66, -1.05), (0.72, -0.99), (0.72, 0.42), (0.40, 0.78), (-0.40, 0.78), (-0.72, 0.42), (-0.72, -0.99)]
    framed(body, 0, 0.16, None, M.leather, M.gold, 0.95)
    plate(rrect(0, -0.38, 1.18, 1.02, 0.06), -0.10, 0.05, M.gold, 0.012)          # window frame
    plate(rrect(0, -0.38, 1.08, 0.92, 0.04), -0.125, 0.03, M.ivory, 0.006)        # the card
    text("NAME", -0.33, -0.147, -0.09, 0.13, M.leather, 0.008, bevel=0.001)
    box(0, -0.150, -0.33, 0.94, 0.012, 0.22, M.black, 0.004)                      # the name, blacked out
    for z, w in ((-0.56, 0.94), (-0.70, 0.62)):
        box(-0.47 + w / 2, -0.146, z, w, 0.008, 0.028, M.gold2, 0)
    tor(0, -0.09, 0.53, 0.125, 0.035, M.gold)                                      # eyelet
    cyl(0, -0.085, 0.53, 0.10, 0.02, M.black, 0.004)
    tube([(-0.02, -0.10, 0.53), (-0.17, -0.17, 0.82), (-0.15, -0.05, 1.13), (0.02, 0.05, 1.24), (0.17, 0.08, 1.10),
          (0.14, 0.10, 0.80), (0.02, 0.05, 0.55)], 0.048, M.leather)
    plate(rrect(-0.165, 0.94, 0.17, 0.12, 0.02), -0.13, 0.12, M.gold, 0.012)


def wallet():
    for x, z, m in ((0.05, 0.46, M.gold), (-0.04, 0.34, M.dark)):
        plate(rrect(x, z, 1.6, 0.9, 0.08), 0.03 if m is M.gold else -0.02, 0.03, m, 0.01)
    plate(rrect(0, -0.2, 1.95, 1.4, 0.13), 0.12, 0.10, M.leather, 0.035)
    plate([(-0.975, -0.86), (0.975, -0.86), (0.975, 0.30), (0.62, 0.30), (0.45, 0.20), (0.2, 0.08), (0, 0.05), (-0.2, 0.08),
           (-0.45, 0.20), (-0.62, 0.30), (-0.975, 0.30)], -0.10, 0.10, M.leather, 0.04)
    tube([(-0.93, -0.17, 0.25), (-0.93, -0.17, -0.82), (0.93, -0.17, -0.82), (0.93, -0.17, 0.25)], 0.010, M.gold, smooth=False)
    plate(rrect(0.70, -0.68, 0.24, 0.12, 0.03), -0.165, 0.02, M.gold, 0.005)


def diamond():
    n = 8
    ring = lambda r, z, o=0.0: [(r * math.cos(2 * PI * (k + o) / n), r * math.sin(2 * PI * (k + o) / n), z) for k in range(n)]
    vs = ring(0.56, 0.62) + ring(0.92, 0.38, 0.5) + ring(1.08, 0.18) + [(0, 0, -0.98)]
    fs = [tuple(range(n))]
    for k in range(n):
        j = (k + 1) % n
        fs += [(k, n + k, j), (j, n + k, n + j), (n + k, 2 * n + j, n + j) if False else (n + k, 2 * n + j, n + j),
               (n + (k - 1) % n, 2 * n + k, n + k), (n + k, 2 * n + k, 2 * n + j), (2 * n + k, 3 * n, 2 * n + j)]
    me = bpy.data.meshes.new("g")
    me.from_pydata(vs, [], fs)
    me.validate()
    o = bpy.data.objects.new("g", me)
    bpy.context.collection.objects.link(o)
    me.materials.append(M.gem)
    s = o.modifiers.new("w", "WIREFRAME")
    s.thickness, s.use_replace, s.material_offset = 0.028, False, 1
    me.materials.append(M.gold)


def flute():
    lathe([(0.001, -0.02), (0.05, 0.0), (0.20, 0.18), (0.29, 0.60), (0.27, 1.12), (0.255, 1.12), (0.275, 0.60), (0.18, 0.20), (0.001, 0.03)], M.glass)
    lathe([(0.001, 0.05), (0.16, 0.20), (0.262, 0.60), (0.262, 0.84), (0.001, 0.84)], M.wine)
    cyl(0, 0, -0.45, 0.032, 0.9, M.gold, 0, rot=(0, 0, 0), v=32)
    lathe([(0.001, -0.88), (0.05, -0.88), (0.42, -0.97), (0.42, -1.0), (0.001, -1.0)], M.gold)
    tor(0, 0, 1.12, 0.262, 0.014, M.gold, rot=(0, 0, 0))


def sim(glow=None):
    glow = glow or M.cyan
    pts = [(-0.72, -1.0), (0.72, -1.0), (0.72, 1.0), (-0.22, 1.0), (-0.72, 0.5)]
    plate(pts, 0, 0.16, M.steel, 0.04)
    plate([(x * 0.94, z * 0.955) for x, z in pts], -0.08, 0.03, M.black, 0.01)
    plate(rrect(0, -0.22, 0.98, 1.0, 0.14), -0.11, 0.04, M.gold, 0.012)
    for dz in (-0.17, 0.17):
        box(0, -0.137, -0.22 + dz, 0.98, 0.012, 0.028, M.black, 0)
    for dx in (-0.17, 0.17):
        box(dx, -0.137, -0.22, 0.028, 0.012, 1.0, M.black, 0)
    plate(rrect(0, -0.22, 0.30, 0.30, 0.03), -0.14, 0.03, glow, 0.008)


def qr(glow=None):
    glow = glow or M.cyan
    framed(rrect(0, 0, 2.05, 2.05, 0.16), 0, 0.2, None, M.black, M.steel, 0.95)
    n, s = 13, 0.128
    at = lambda i, j: ((i - 6) * s, (6 - j) * s)
    eyes = ((1.5, 1.5), (10.5, 1.5), (1.5, 10.5))
    for ex, ej in eyes:
        x, z = at(ex, ej)
        plate(rrect(x, z, 4 * s, 4 * s, 0.05), -0.13, 0.05, glow, 0.01, holes=[rrect(x, z, 2.5 * s, 2.5 * s, 0.03)[::-1]])
        plate(rrect(x, z, 1.4 * s, 1.4 * s, 0.03), -0.13, 0.05, glow, 0.01)
    seed = 7
    for i in range(n):
        for j in range(n):
            if (i < 5 and j < 5) or (i > 7 and j < 5) or (i < 5 and j > 7):
                continue
            seed = (seed * 1103515245 + 12345) % 2147483648
            if (seed >> 16) % 100 < 46:
                x, z = at(i, j)
                plate(rrect(x, z, s * 0.86, s * 0.86, 0.015), -0.13, 0.05, M.red if (i, j) in ((9, 9), (10, 9), (9, 10)) else glow, 0.008)


def router(glow=None):
    glow = glow or M.cyan
    box(0, 0, -0.62, 2.0, 0.9, 0.34, M.black, 0.09)
    box(0, 0, -0.46, 2.02, 0.92, 0.035, M.steel, 0.012)
    for x in (-0.82, 0, 0.82):
        cyl(x, 0.3, 0.12, 0.05, 1.15, M.dark, 0.02, rot=(0, 0, 0), v=32)
        ball(x, 0.3, 0.71, 0.055, M.steel)
    for k in range(5):
        cyl(-0.4 + k * 0.2, -0.455, -0.62, 0.032, 0.03, M.red if k == 4 else glow, 0.005, v=24)
    for R in (0.34, 0.56, 0.78):
        plate(arc_band(0, 0.28, R - 0.045, R + 0.045, 42, 138), -0.1, 0.05, glow, 0.014)


def laptop(glow=None, icon="lock"):
    glow = glow or M.cyan
    plate(rrect(0, 0.28, 2.05, 1.32, 0.09), 0.2, 0.09, M.steel, 0.02)
    plate(rrect(0, 0.28, 1.95, 1.22, 0.06), 0.15, 0.02, M.black, 0.006)
    box(0, -0.42, -0.46, 2.3, 1.3, 0.09, M.steel, 0.04)
    box(0, -0.30, -0.41, 1.95, 0.62, 0.012, M.black, 0.004)
    for j in range(4):
        for i in range(12):
            box(-0.88 + i * 0.16, -0.09 - j * 0.145, -0.40, 0.125, 0.115, 0.02, M.dark, 0.01)
    if icon == "lock":
        plate(rrect(0, 0.14, 0.52, 0.42, 0.06), 0.11, 0.05, glow, 0.012)
        tube([(-0.17, 0.11, 0.33), (-0.17, 0.11, 0.48), (0, 0.11, 0.62), (0.17, 0.11, 0.48), (0.17, 0.11, 0.33)], 0.036, glow)
    else:
        plate(circ(0, 0.28, 0.36), 0.11, 0.05, M.red, 0.012, holes=[circ(0, 0.28, 0.27)[::-1]])
        box(0, 0.09, 0.28, 0.6, 0.04, 0.08, M.red, 0.01, rot=(0, math.radians(45), 0))


def pin(glow=None):
    glow = glow or M.cyan
    pts = circ(0, 0.35, 0.72, 60, -28, 208) + [(0, -1.08)]
    plate(pts, 0, 0.36, M.steel, 0.07)
    plate([(x * 0.86, 0.33 + (z - 0.33) * 0.86) for x, z in pts], -0.17, 0.06, M.black, 0.02)
    plate(circ(0, 0.35, 0.34), -0.22, 0.07, glow, 0.02, holes=[circ(0, 0.35, 0.17)[::-1]])
    tor(0, 0, -1.08, 0.40, 0.022, glow, rot=(0, 0, 0))
    tor(0, 0, -1.08, 0.64, 0.016, glow, rot=(0, 0, 0))


def camera_eye():
    cyl(0, 0.05, 0.1, 0.92, 0.5, M.black, 0.12)
    tor(0, -0.22, 0.1, 0.80, 0.05, M.steel)
    cyl(0, -0.22, 0.1, 0.55, 0.16, M.dark, 0.04)
    tor(0, -0.31, 0.1, 0.46, 0.035, M.cyan)
    ball(0, -0.18, 0.1, 0.36, M.black, (1, 0.6, 1))
    cyl(0, -0.40, 0.1, 0.09, 0.02, M.red, 0.005, v=48)
    cyl(0, 0.05, -0.92, 0.16, 0.24, M.steel, 0.02, rot=(0, 0, 0))
    cyl(0, 0.05, -1.05, 0.52, 0.09, M.steel, 0.03, rot=(0, 0, 0))


def receipt():
    z0, pts = 1.08, []
    pts = [(-0.66, z0), (0.66, z0)] + [(0.66 - 0.12 * k, -1.05 + (0.09 if k % 2 else 0)) for k in range(12)]
    plate(pts, 0, 0.06, M.ivory, 0.01)
    for i, (a, b) in enumerate(((0.55, 0.22), (0.7, 0.26), (0.48, 0.2), (0.62, 0.28))):
        z = 0.52 - i * 0.24
        plate(rrect(-0.52 + a / 2, z, a, 0.07, 0.02), -0.045, 0.02, M.dark, 0.004)
        plate(rrect(0.52 - b / 2, z, b, 0.07, 0.02), -0.045, 0.02, M.dark, 0.004)
    plate(rrect(0, 0.84, 0.7, 0.12, 0.03), -0.045, 0.02, M.gold2, 0.004)
    text("$", 0, -0.07, -0.70, 0.52, M.gold, 0.06)
    tor(0, -0.05, -0.70, 0.27, 0.02, M.gold)


def carkey():
    """A key fob on a gold ring."""
    outline = []
    for k in range(120):                                   # a soft shield: wide shoulders, narrower foot
        a = 2 * PI * k / 120
        c, d = math.cos(a), math.sin(a)
        x = 0.60 * math.copysign(abs(c) ** 0.62, c)
        z = 0.98 * math.copysign(abs(d) ** 0.62, d)
        outline.append((x * (1 + 0.13 * z), z - 0.28))
    inner = [(x * 0.90, (z + 0.28) * 0.93 - 0.28) for x, z in outline]
    plate(outline, 0, 0.34, M.gold, 0.07)
    plate(inner, -0.10, 0.22, M.black, 0.05)
    y = -0.225
    for z, icon in ((0.24, "lock"), (-0.22, "open"), (-0.68, "bolt")):
        plate(rrect(0, z, 0.66, 0.34, 0.13), y, 0.05, M.dark, 0.02)
        if icon == "bolt":
            plate([(0.05, z + 0.11), (-0.09, z - 0.015), (-0.01, z - 0.015), (-0.05, z - 0.11), (0.09, z + 0.015), (0.01, z + 0.015)],
                  y - 0.035, 0.03, M.gold, 0.004)
            continue
        plate(rrect(0, z - 0.035, 0.17, 0.12, 0.02), y - 0.035, 0.03, M.gold, 0.005)
        dx = 0 if icon == "lock" else 0.075
        tube([(-0.05 + dx, y - 0.04, z + 0.02), (-0.05 + dx, y - 0.04, z + 0.07), (dx, y - 0.04, z + 0.115),
              (0.05 + dx, y - 0.04, z + 0.07), (0.05 + dx, y - 0.04, z + (0.02 if icon == "lock" else 0.055))], 0.013, M.gold)
    tor(0, 0, 0.80, 0.13, 0.035, M.gold2)
    tor(0.10, 0, 1.00, 0.27, 0.026, M.gold, rot=(PI / 2, 0, math.radians(38)))


def tv():
    """A television looking back at the viewer."""
    plate(rrect(0, 0.10, 2.36, 1.42, 0.07), 0, 0.12, M.steel, 0.025)
    plate(rrect(0, 0.10, 2.27, 1.33, 0.04), -0.06, 0.03, M.black, 0.008)
    eye = [(0.62 * math.cos(math.radians(a)), 0.36 * math.sin(math.radians(a)) * abs(math.sin(math.radians(a))) ** 0.35 + 0.10)
           for a in range(0, 360, 4)]
    hole = [(x * 0.87, (z - 0.10) * 0.80 + 0.10) for x, z in eye]
    plate(eye, -0.095, 0.04, M.cyan, 0.01, holes=(hole,))
    cyl(0, -0.10, 0.10, 0.20, 0.05, M.cyan, 0.01)
    cyl(0, -0.13, 0.10, 0.09, 0.05, M.black, 0.01)
    for sx in (-1, 1):
        box(sx * 0.72, 0, -0.74, 0.07, 0.10, 0.30, M.steel, 0.02, rot=(0, math.radians(sx * -20), 0))
        box(sx * 0.77, 0, -0.88, 0.10, 0.62, 0.06, M.steel, 0.02)


HEROES = {
    # gold: Finance and Luxury
    "card": card, "coins": coins, "gauge": gauge, "house": house, "envelope": envelope, "calendar": calendar,
    "document": document, "percent": percent, "hourglass": hourglass, "umbrella": umbrella, "vault": vault,
    "dollar": dollar, "receipt": receipt, "watch": watch, "bell": bell, "suitcase": suitcase, "tag": tag, "wallet": wallet,
    "diamond": diamond, "flute": flute, "key": key, "carkey": carkey,
    # cyan: Tech
    "phone": phone, "phone_alert": lambda: phone(icon="alert"), "phone_nosignal": lambda: phone(icon="bars"),
    "phone_text": lambda: phone(icon="text"), "phone_photos": lambda: phone(icon="photos"), "padlock": padlock,
    "shield": shield, "sim": sim, "qr": qr, "router": router, "laptop": laptop,
    "laptop_blocked": lambda: laptop(icon="no"), "pin": pin, "camera": camera_eye, "mail_alert": mail_alert, "tv": tv,
}
TECH = {"phone", "phone_alert", "phone_nosignal", "phone_text", "phone_photos", "padlock", "shield", "sim", "qr",
        "router", "laptop", "laptop_blocked", "pin", "camera", "mail_alert", "tv"}
# Turn of each saved frame: coarse while it spins in (motion hides it), fine where it settles.
# youtube/heroes.py holds the same list and blends between neighbours.
ANGLES = [66 - 6 * k for k in range(10)] + [9 - 1.6 * k for k in range(17)]
SCALE = {"laptop": 0.86, "laptop_blocked": 0.86, "vault": 0.95, "qr": 0.95, "dollar": 1.0, "phone": 1.06, "phone_alert": 1.06,
         "phone_nosignal": 1.06, "phone_text": 1.06, "phone_photos": 1.06, "coins": 1.05}
TILT = {"coins": 14, "bell": 10, "laptop": 16, "laptop_blocked": 16, "router": 14, "hourglass": 8, "umbrella": 4, "suitcase": 8,
        "vault": 4, "house": 5, "flute": 5, "diamond": 9, "camera": 3}


def area(loc, size, power, color, target=(0, 0, 0)):
    from mathutils import Vector
    d = bpy.data.lights.new("a", "AREA")
    d.shape, d.size, d.size_y, d.energy, d.color = "RECTANGLE", size[0], size[1], power, color
    o = bpy.data.objects.new("a", d)
    bpy.context.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return o


def scene(name, res, samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    w = bpy.data.worlds.new("w")
    s.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.010, 0.010, 0.013, 1)
    materials()
    HEROES[name]()
    objs = [o for o in bpy.context.scene.objects if o.parent is None]
    rig = bpy.data.objects.new("rig", None)
    bpy.context.collection.objects.link(rig)
    for o in objs:
        o.parent = rig
    tech = name in TECH
    warm, cool = (1.0, 0.80, 0.55), ((0.25, 0.85, 1.0) if tech else (1.0, 0.72, 0.42))
    area((-3.4, -2.6, 3.0), (1.2, 3.6), 230, (1, 1, 1) if tech else (1.0, 0.93, 0.84))   # key strip, left
    area((3.6, 1.2, 1.4), (0.7, 4.0), 340, cool)                                          # rim, right
    area((-3.2, 2.2, 0.6), (0.6, 4.0), 260, cool)                                         # rim, left back
    area((0, -1.2, 4.4), (3.4, 0.9), 150, (1, 1, 1))                                      # top sheet
    area((1.6, -5.0, -1.2), (3.0, 0.5), 45, warm if not tech else (0.7, 0.9, 1.0)).visible_glossy = False  # low fill, kept out of reflections
    # Softbox behind the camera: flat metal faces only show what is in front of them.
    area((-2.6, -6.6, 2.4), (4.2, 2.4), 210 if not tech else 120, (1.0, 0.88, 0.72) if not tech else (0.8, 0.92, 1.0))
    cam = bpy.data.cameras.new("c")
    cam.lens, cam.sensor_width = 70, 36
    co = bpy.data.objects.new("c", cam)
    bpy.context.collection.objects.link(co)
    tilt = math.radians(TILT.get(name, 5))
    dist = 5.9
    co.location = (0, -dist * math.cos(tilt), dist * math.sin(tilt))
    co.rotation_euler = (PI / 2 - tilt, 0, 0)
    s.camera = co
    k = SCALE.get(name, 1.0)
    rig.scale = (k, k, k)
    s.render.engine = "CYCLES"
    s.cycles.device, s.cycles.samples, s.cycles.use_denoising = "CPU", samples, True
    s.cycles.use_adaptive_sampling, s.cycles.adaptive_threshold = True, 0.03
    s.cycles.max_bounces, s.cycles.transmission_bounces = 8, 8
    s.render.film_transparent = True
    s.render.resolution_x = s.render.resolution_y = res
    s.render.image_settings.file_format, s.render.image_settings.color_mode = "PNG", "RGBA"
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - High Contrast"
    s.view_settings.exposure = 0.55
    s.render.use_persistent_data = True
    return s, rig


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--only", default="")
    ap.add_argument("--still", action="store_true")
    ap.add_argument("--res", type=int, default=720)
    ap.add_argument("--samples", type=int, default=28)
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else None)
    for name in ([n for n in a.only.split(",") if n] or list(HEROES)):
        s, rig = scene(name, a.res, a.samples)
        out = Path(a.out) / name
        out.mkdir(parents=True, exist_ok=True)
        for f, deg in (list(enumerate(ANGLES))[-4:-3] if a.still else enumerate(ANGLES)):
            p = out / f"{f:03d}.png"
            if p.exists() and not a.still:
                continue
            rig.rotation_euler = (0, 0, math.radians(deg))
            s.render.filepath = str(p)
            bpy.ops.render.render(write_still=True)
        print("done", name, flush=True)


if __name__ == "__main__":
    main()
