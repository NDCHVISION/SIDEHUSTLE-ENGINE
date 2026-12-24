"""Jan 14 test frames: What Happens Inside a Hotel When a Billionaire Checks In.

    python youtube/ndch_world/hotel.py --shot arrival --out frame.png [--scale 50] [--samples 32]
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from kit import (BLACK, BONE, CRIMSON, GEL, GOLD, area, ball, box, bulb, camera, clay, cyl, finish, glow,  # noqa: E402
                 man, render, reset, ring)


def car(x, y):
    body, glass, tire = clay("car", "#222222", 0.25), clay("glass", "#070707", 0.08), clay("tire", "#0A0A0A", 0.9)
    box((x, y, 0.64), (5.3, 1.95, 0.58), body, 0.22)
    cabin = box((x + .2, y, 1.17), (3.0, 1.62, 0.6), body, 0.12)
    for v in cabin.data.vertices:
        if v.co.z > 0:
            v.co.x *= .68
            v.co.y *= .86
    for dx, ww in ((-.36, .82), (.6, .82)):
        box((x + dx, y - .79, 1.16), (ww, .05, 0.34), glass, 0.04, (math.radians(-11), 0, 0))
    for dx in (-1.65, 1.65):
        cyl((x + dx, y - .82, 0.37), 0.37, 0.34, tire, (math.pi / 2, 0, 0), 0.05)
        cyl((x + dx, y - .99, 0.37), 0.22, 0.04, clay("rim", BONE, 0.4), (math.pi / 2, 0, 0), 0.01)
    box((x, y - .985, 0.62), (4.7, 0.015, 0.02), clay("trim", BONE, 0.35), 0)


def arrival():
    """The whole hotel is asleep except one window."""
    wall, trim = clay("wall", "#4A4845", 0.85), clay("trimstone", "#6A665F", 0.8)
    pane, dark = clay("pane", "#0B0B0B", 0.45), clay("frame", "#1F1F1F", 0.6)
    box((0, 10, -0.05), (120, 60, 0.1), clay("street", "#1D1D1D", 0.38), 0)
    box((0, 2.1, 0.07), (60, 4.4, 0.16), clay("walk", "#33312F", 0.7), 0.03)
    floors, cols, w, h = 7, 11, 2.3, 2.75
    base = 4.6
    box((0, 8, base / 2), (cols * w + 1.4, 8, base), wall, 0.05)
    box((0, 8.1, base + floors * h / 2), (cols * w + .8, 7.8, floors * h), wall, 0.05)
    for z, d in ((base, .5), (base + h * (floors - 1), .35), (base + h * floors, .75)):
        box((0, 4.1, z), (cols * w + 1.4 + d, .5 + d, 0.28), trim, 0.05)
    lit = (4, 7)
    for f in range(floors):
        for c in range(cols):
            x, z = (c - (cols - 1) / 2) * w, base + f * h + 1.42
            on = (f, c) == lit
            box((x, 4.15, z), (1.24, .12, 1.86), trim, 0.03)
            box((x, 4.075, z), (1.0, .06, 1.62), glow("goldpane", GOLD, .8) if on else pane, 0)
            box((x, 4.03, z), (0.05, .04, 1.62), dark, 0)
            box((x, 4.03, z + .3), (1.0, .04, 0.05), dark, 0)
            box((x, 4.0, z - .98), (1.42, .34, 0.1), trim, 0.03)
            if on:
                bulb((x, 3.1, z - .1), 190, GEL, .25)
    for i in range(cols):
        x = (i - (cols - 1) / 2) * w
        if abs(x) > 2.4:
            box((x, 3.99, 2.05), (1.5, .1, 2.7), trim, 0.04)
            box((x, 3.93, 2.05), (1.26, .06, 2.46), pane, 0)
    # neighbors, so the hotel stands in a city
    for x, hh, d in ((-22, 17, 9), (-31, 24, 14), (21.5, 14, 8), (30, 21, 13)):
        box((x, 5 + d / 2, hh / 2), (9, d, hh), clay("city", "#2B2A29", .9), .05)
    # entrance
    box((0, 3.9, 1.75), (3.5, .3, 3.3), trim, 0.05)
    for s in (-1, 1):
        box((s * .68, 3.73, 1.6), (1.26, .08, 2.85), pane, 0.02)
        box((s * .16, 3.66, 1.5), (0.04, .06, 1.1), clay("handle", BONE, 0.3), 0.01)
        cyl((s * 2.15, 1.5, 1.7), 0.09, 3.3, trim)
        cyl((s * 2.15, 1.5, .2), 0.17, .14, trim)
    box((0, 2.5, 3.42), (5.0, 3.0, 0.26), dark, 0.05)
    area((0, 2.4, 3.25), (0, 2.4, 0), 2.6, 230, BONE)
    box((0, 1.6, .165), (2.0, 3.6, 0.03), clay("runner", BLACK, 0.95), 0.01)
    car(-3.4, -1.5)
    man((.85, .75, .15), math.radians(-18), "deep", stride=0.0)
    man((-1.15, 1.0, .15), math.radians(25), "tan", stride=0.0)
    area((-30, -16, 30), (0, 4, 10), 9, 26000, BONE)
    area((24, -26, 9), (0, 2, 3), 10, 3800, BONE)
    camera((7.5, -31, 1.7), (0.4, 4, 1.7), 25.5, shift_y=.215)


def corridor():
    """One door is open. He already knows which one."""
    wall, panel = clay("cwall", "#5A5650", 0.8), clay("panel", "#67625B", 0.75)
    door, trim = clay("door", "#201F1E", 0.45), clay("ctrim", "#8A847A", 0.7)
    L, W, H = 30, 1.75, 3.1
    box((0, L / 2 - 4, -0.05), (W * 2, L + 8, 0.1), clay("cfloor", "#24211F", 0.5), 0)
    box((0, L / 2 - 4, 0.012), (1.9, L + 8, 0.024), clay("crunner", BLACK, 0.95), 0.008)
    for s in (-1, 1):
        box((s * .86, L / 2 - 4, 0.027), (0.035, L + 8, 0.006), clay("cbone", BONE, 0.8), 0)
    box((0, L / 2 - 4, H + .05), (W * 2, L + 8, 0.1), wall, 0)
    lit_y = -3.0 + 3.44 * 4
    for s in (-1, 1):
        y = -3.0
        while y < L:
            is_lit = s == 1 and abs(y - lit_y) < .1
            if is_lit:
                box((s * (W + .1), y - 1.15, H / 2), (.2, 1.2, H), wall, 0)
                box((s * (W + .1), y + 1.15, H / 2), (.2, 1.2, H), wall, 0)
                box((s * (W + .1), y, 2.75), (.2, 1.2, .75), wall, 0)
                # the room behind it
                g = clay("room", BONE, 0.9)
                box((s * (W + 3.2), y, -.02), (6, 5, .06), g, 0)
                box((s * (W + 3.2), y + 2.4, H / 2), (6, .1, H), g, 0)
                area((s * (W + 2.6), y - .3, 2.6), (s * W, y, .9), 1.0, 1700, GEL)
                box((s * (W + .62), y + .56, 1.18), (.95, .06, 2.3), door, .02)
            else:
                box((s * (W + .1), y, H / 2), (.2, 3.45, H), wall, 0)
                box((s * (W - .005), y, 1.19), (.05, .98, 2.32), door, 0.01)
                for z, hh in ((.62, .72), (1.65, .98)):
                    box((s * (W - .035), y, z), (.03, .66, hh), clay("doorp", "#262525", .4), 0.012)
                ball((s * (W - .08), y - .38, 1.05), .034, clay("knob", BONE, .3))
            for dy in (-.56, .56):
                box((s * (W - .02), y + dy, 1.22), (.08, .12, 2.44), trim, 0.015)
            box((s * (W - .02), y, 2.44), (.1, 1.28, .14), trim, 0.015)
            for z, hh in ((.55, .62), (1.95, 1.75)):
                box((s * (W - .012), y + 1.72, z), (.03, 1.3, hh), panel, 0.012)
            cyl((s * (W - .12), y + 1.72, 2.02), .07, .3, glow("shade", "#CFC9BC", .8), r2=.05)
            bulb((s * (W - .3), y + 1.72, 2.3), 9, BONE, .08)
            y += 3.44
        box((s * (W - .015), L / 2 - 4, .09), (.05, L + 8, .18), trim, 0)
        box((s * (W - .04), L / 2 - 4, H - .07), (.12, L + 8, .14), trim, 0)
    box((0, L - 1, H / 2), (W * 2, .2, H), wall, 0)
    box((0, L - 1.14, 1.2), (1.5, .06, 2.4), door, .02)
    man((-.1, 7.9, .03), math.pi, "deep", stride=.34)
    area((-.9, 5.6, 2.95), (0, 7.9, 1.2), .7, 40, BONE)
    camera((-.55, 1.6, 1.15), (.22, 10, 1.45), 32, 4.0, (0, 7.9, 1.2))


def keys():
    """Every key is on its hook. Except one."""
    wood, back = clay("wood", "#2A2725", 0.5), clay("kback", "#171615", 0.8)
    bone, brass = clay("tag", BONE, 0.55), clay("gold", GOLD, 0.28, 0.85)
    cols, rows, cw, ch = 17, 6, .34, .42
    turn = (10, 3)
    box((0, .34, 1.9), (cols * cw + .3, .06, rows * ch + .3), back, 0)
    for c in range(cols + 1):
        box(((c - cols / 2) * cw, .16, 1.9), (.03, .36, rows * ch), wood, .006)
    for r in range(rows + 1):
        box((0, .16, 1.9 + (r - rows / 2) * ch), (cols * cw + .03, .36, .03), wood, .006)
    for c in range(cols):
        for r in range(rows):
            x, z = (c - (cols - 1) / 2) * cw, 1.9 + (r - (rows - 1) / 2) * ch
            hot = (c, r) == turn
            cyl((x, .1, z + .12), .008, .2, wood if hot else bone, (math.pi / 2, 0, 0), 0)
            if hot:
                m = glow("turn", CRIMSON, .62)
                box((x, .3, z), (cw - .03, .012, ch - .03), m, 0)
                for dx in (-1, 1):
                    box((x + dx * (cw / 2 - .018), .16, z), (.006, .3, ch - .03), clay("lacquer", CRIMSON, .6), 0)
                    box((x, .16, z + dx * (ch / 2 - .018)), (cw - .03, .3, .006), clay("lacquer", CRIMSON, .6), 0)
                bulb((x, .06, z + .05), 2.2, "#FF5A5A", .05)
                continue
            tilt = math.radians(((c * 7 + r * 11) % 9 - 4) * 1.6)
            ring((x, .01, z + .085), .03, .0055, bone, (math.pi / 2, 0, 0))
            box((x + math.sin(tilt) * .07, .01, z - .02), (.072, .018, .15), bone, .012, (0, -tilt, 0))
    # desk, and the bell that opened the story
    box((0, -1.35, .52), (7, .95, 1.04), wood, .03)
    box((0, -1.35, 1.065), (7.2, 1.1, .07), clay("marble", "#0F0F0F", .12), .02)
    bx, by, bz = -.82, -1.42, 1.1
    cyl((bx, by, bz + .012), .115, .025, clay("bellbase", "#0E0E0E", .3), bevel=.006)
    bpy_dome(bx, by, bz + .03, .098, brass)
    cyl((bx, by, bz + .14), .011, .035, brass)
    ball((bx, by, bz + .163), .017, brass)
    box((.75, -1.45, 1.112), (.52, .36, .02), bone, .006, (0, 0, math.radians(-9)))
    cyl((.8, -1.47, 1.132), .009, .3, clay("pen", "#0E0E0E", .25), (0, math.pi / 2, math.radians(24)), .002)
    area((-2.6, -2.6, 3.8), (0, .2, 1.9), 1.2, 130, BONE)
    area((2.8, -1.4, 3.0), (.6, .2, 1.7), .9, 26, BONE)
    area((-1.6, -3.4, 2.1), (bx, by, bz), .8, 16, BONE, glossy=True)
    camera((-.5, -4.35, 1.66), (.1, 0, 1.66), 42, 3.2, (0.5, .1, 1.9))


def bpy_dome(x, y, z, r, mat):
    import bpy
    o = ball((x, y, z), r, mat, (1, 1, .95))
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.bisect(plane_co=(x, y, z), plane_no=(0, 0, 1), clear_inner=True, use_fill=True)
    bpy.ops.object.mode_set(mode="OBJECT")
    return o


SHOTS = {"arrival": arrival, "corridor": corridor, "keys": keys}

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--shot", choices=SHOTS, required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--scale", type=int, default=100)
    ap.add_argument("--samples", type=int, default=128)
    a = ap.parse_args()
    s = reset(samples=a.samples)
    s.render.resolution_percentage = a.scale
    SHOTS[a.shot]()
    out = str(Path(a.out).resolve())
    raw = out.replace(".png", "_raw.png")
    render(raw)
    finish(raw, out)
