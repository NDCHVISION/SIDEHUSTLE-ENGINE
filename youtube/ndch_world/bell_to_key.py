"""5 s test: glide past the gold bell to the one missing key.
blender -b --factory-startup -P bell_to_key.py -- preview|full"""
import os, sys, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bpy
from mathutils import Vector
import hotel, kit

mode = sys.argv[-1]
FPS, N = 24, 120
s = kit.reset(samples=16 if mode == "preview" else 32)
s.render.resolution_percentage = 50 if mode == "preview" else 100
s.render.image_settings.file_format = "PNG"
hotel.keys()
cam = s.camera
turn = next(n for n in bpy.data.materials["turn"].node_tree.nodes if n.type == "BSDF_PRINCIPLED")
red = min((l for l in bpy.data.lights if l.type == "POINT"), key=lambda l: l.color[1])
red_w = red.energy
bell, slot = Vector((-.82, -1.42, 1.17)), Vector((.68, .22, 2.11))
P = [Vector((-1.36, -2.36, 1.27)), Vector((-.80, -2.55, 1.36)), Vector((.25, -2.35, 1.90)), Vector((.56, -1.45, 2.04))]


def ease(a, b, x):
    x = min(max((x - a) / (b - a), 0), 1)
    return x * x * (3 - 2 * x)


def pose(f):
    t = f / (N - 1)
    x = min(t / .95, 1)
    u = .35 * (x**3 - 2 * x * x + x) + 3 * x * x - 2 * x**3   # moving from frame one, soft landing
    a = 1 - u
    cam.location = P[0] * a**3 + P[1] * 3 * a * a * u + P[2] * 3 * a * u * u + P[3] * u**3
    k = ease(.16, .86, u)
    kit.aim(cam, bell.lerp(slot, k))
    cam.data.dof.focus_distance = (bell.lerp(slot, ease(.2, .66, u)) - cam.location).length
    g = ease(.5, .72, t)      # the slot is dark, then the turn
    turn.inputs["Emission Strength"].default_value = .015 + .605 * g
    red.energy = red_w * (.01 + .99 * g)


frames = [0, 30, 55, 72, 90, 119] if mode == "preview" else range(N)
out = HERE / ("preview" if mode == "preview" else "frames")
for f in frames:
    p = out / f"f{f:04d}.png"
    if p.exists() and mode != "preview":
        continue
    t0 = time.time()
    pose(f)
    kit.render(str(out / "part.png"))
    os.replace(out / "part.png", p)
    with open(HERE / f"{mode}.log", "a") as h:
        h.write(f"{f} {time.time() - t0:.1f}s\n")
with open(HERE / f"{mode}.log", "a") as h:
    h.write("DONE\n")
