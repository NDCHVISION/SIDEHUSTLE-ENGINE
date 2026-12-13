"""Close small gaps in coloring-page line art.

A gap is a broken outline: two line ends a few pixels apart, facing each other, so color would
leak through. Each is bridged with a short line of the local line weight.
Line ends far from any ink (fold lines, faces) are left alone; those are what coloring_check.py
marks for the eye audit.

Usage:
  python close_gaps.py PAGE.png [PAGE2.png ...] [--max-gap 18] [--mark]
Writes the fixed image over the input (keeps PAGE.orig.png the first time) and, with --mark,
PAGE_gaps.png with every bridge circled in blue for review.
"""
import argparse
import os
import shutil

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from skimage.morphology import skeletonize


def endpoints(sk):
    k = np.ones((3, 3), np.uint8)
    for _ in range(10):  # prune spurs and the forks at thick line ends
        nb = ndimage.convolve(sk.astype(np.uint8), k, mode="constant") - 1
        sk = sk & ~(nb <= 1)
    nb = ndimage.convolve(sk.astype(np.uint8), k, mode="constant") - 1
    return sk, nb, list(zip(*np.nonzero(sk & (nb == 1))))


def walk(sk, nb, y, x, n_max):
    h, w = sk.shape
    walked, cy, cx = [(y, x)], y, x
    seen = {(y, x)}
    for _ in range(n_max):
        nxt = None
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                yy, xx = cy + dy, cx + dx
                if (dy or dx) and 0 <= yy < h and 0 <= xx < w and sk[yy, xx] and (yy, xx) not in seen:
                    nxt = (yy, xx); break
            if nxt: break
        if not nxt or nb[nxt] > 2:
            break
        cy, cx = nxt; seen.add(nxt); walked.append(nxt)
    return walked


def find_gaps(b, max_gap=18, min_branch=30, edge=20):
    h, w = b.shape
    sk, nb, ends = endpoints(skeletonize(b))
    dist = ndimage.distance_transform_edt(b)
    end_mask = np.zeros_like(b)
    for ey, ex in ends:
        end_mask[ey, ex] = True
    near_end = ndimage.binary_dilation(end_mask, iterations=int(dist.max()) + 4)
    gaps, used = [], set()
    for y, x in ends:
        if y < edge or x < edge or y >= h - edge or x >= w - edge:
            continue
        path = walk(sk, nb, y, x, min_branch)
        if len(path) < min_branch:
            continue
        # direction the line was heading at its end
        py, px = path[min(10, len(path) - 1)]
        dy, dx = y - py, x - px
        norm = np.hypot(dy, dx) or 1.0
        dy, dx = dy / norm, dx / norm
        r = max_gap + 12
        y0, y1, x0, x1 = max(0, y - r), min(h, y + r + 1), max(0, x - r), min(w, x + r + 1)
        win = b[y0:y1, x0:x1]
        lab, _ = ndimage.label(win, structure=np.ones((3, 3)))
        own = set()
        for sy, sx in path:
            if y0 <= sy < y1 and x0 <= sx < x1 and lab[sy - y0, sx - x0]:
                own.add(lab[sy - y0, sx - x0])
        other = win & ~np.isin(lab, list(own))
        if not other.any():
            continue
        oy, ox = np.nonzero(other)
        oy, ox = oy + y0, ox + x0
        vy, vx = oy - y, ox - x
        d = np.hypot(vy, vx)
        ahead = (vy * dy + vx * dx) > 0.5 * d  # roughly in front of the line end (within ~60 degrees)
        # only a broken outline counts: the ink we would bridge to must be another line END
        cand = ahead & (d <= max_gap + 2 * dist[y, x]) & near_end[oy, ox]
        if not cand.any():
            continue
        i = np.argmin(np.where(cand, d, np.inf))
        gap_px = d[i] - dist[y, x]
        if gap_px < 1.5:
            continue
        width = max(3, int(round(2 * dist[y, x])))
        # the same break seen from its other end: keep only one bridge
        if any(np.hypot(x - g["to"][0], y - g["to"][1]) < 40 and np.hypot(ox[i] - g["end"][0], oy[i] - g["end"][1]) < 40 for g in gaps):
            continue
        gaps.append({"end": (int(x), int(y)), "to": (int(ox[i]), int(oy[i])), "gap_px": round(float(gap_px), 1), "width": width})
    return gaps


def seals_region(b, g, min_px):
    """True if drawing this bridge splits a white region into two parts of at least min_px each."""
    h, w = b.shape
    x0, y0 = g["end"]; x1, y1 = g["to"]
    pad = 220
    X0, X1, Y0, Y1 = max(0, min(x0, x1) - pad), min(w, max(x0, x1) + pad), max(0, min(y0, y1) - pad), min(h, max(y0, y1) + pad)
    win = ~b[Y0:Y1, X0:X1]
    before, nb = ndimage.label(win)
    tmp = Image.fromarray((~win).astype(np.uint8) * 255)
    ImageDraw.Draw(tmp).line([(x0 - X0, y0 - Y0), (x1 - X0, y1 - Y0)], fill=255, width=g["width"])
    after_ink = np.asarray(tmp) > 0
    after, na = ndimage.label(~after_ink)
    if na <= nb:
        return False
    sizes = np.bincount(after.ravel())[1:]
    # the two new parts are the ones touching the bridge
    line = np.zeros_like(after_ink)
    lt = Image.fromarray(line.astype(np.uint8))
    ImageDraw.Draw(lt).line([(x0 - X0, y0 - Y0), (x1 - X0, y1 - Y0)], fill=1, width=g["width"] + 4)
    touch = set(np.unique(after[np.asarray(lt) > 0])) - {0}
    big = [t for t in touch if sizes[t - 1] >= min_px]
    return len(big) >= 2


def close_page(path, max_gap=18, mark=False, min_region_px=2500):
    im = Image.open(path).convert("L")
    b = np.asarray(im) < 128
    gaps = [g for g in find_gaps(b, max_gap) if seals_region(b, g, min_region_px)]
    if gaps:
        orig = path.rsplit(".", 1)[0] + ".orig.png"
        if not os.path.exists(orig):
            shutil.copy(path, orig)
        d = ImageDraw.Draw(im)
        for g in gaps:
            d.line([g["end"], g["to"]], fill=0, width=g["width"])
            r = g["width"] // 2
            d.ellipse([g["to"][0] - r, g["to"][1] - r, g["to"][0] + r, g["to"][1] + r], fill=0)
        im.save(path)
    if mark:
        rgb = Image.open(path).convert("RGB")
        dd = ImageDraw.Draw(rgb)
        for g in gaps:
            x, y = g["end"]
            dd.ellipse([x - 22, y - 22, x + 22, y + 22], outline=(0, 90, 255), width=4)
        rgb.save(path.rsplit(".", 1)[0] + "_gaps.png")
    return gaps


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pages", nargs="+")
    ap.add_argument("--max-gap", type=int, default=18, help="largest gap to bridge, in pixels")
    ap.add_argument("--mark", action="store_true")
    a = ap.parse_args(argv)
    for p in a.pages:
        g = close_page(p, a.max_gap, a.mark)
        print(f"{p}: {len(g)} gap(s) closed" + ("".join(f"\n   {x['end']} -> {x['to']} ({x['gap_px']} px)" for x in g)))


if __name__ == "__main__":
    main()
