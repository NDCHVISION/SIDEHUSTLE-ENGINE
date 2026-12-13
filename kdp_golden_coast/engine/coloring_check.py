"""Automated checks for one coloring page image (UCBIS V1.0 section 17, power-up 01).

What a machine can check reliably, so a human or AI audit only has to judge what it can't:
  - pure black line art (no gray shading, no gradients)
  - a clear white margin around the art
  - line weight thick enough to print at the placed size (KDP minimum 0.75 pt)
  - effective resolution at the placed size
  - no large solid-black fills
  - not too many tiny enclosed pockets for the book's audience profile

What it can NOT check (always needs the zone-by-zone eye audit in coloring/ROUTINE.md):
  anatomy, extra or missing limbs, merged objects, broken tools, wrong maps, history.

Usage:
  python coloring_check.py PAGE.png [PAGE2.png ...] --profile seniors --placed-width 7.5
Exit code 1 if any page is on HOLD.
"""
import argparse
import json
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

# Audience profiles (UCBIS section 4). pocket_mm2: a white region smaller than this at print
# size counts as a "tiny pocket"; max_pockets: how many are allowed per page.
PROFILES = {
    "toddlers": {"pocket_mm2": 25.0, "max_pockets": 5, "min_line_pt": 2.0},
    "kids":     {"pocket_mm2": 12.0, "max_pockets": 15, "min_line_pt": 1.5},
    "older_kids": {"pocket_mm2": 6.0, "max_pockets": 40, "min_line_pt": 1.0},
    "adults":   {"pocket_mm2": 3.0, "max_pockets": 120, "min_line_pt": 0.75},
    "seniors":  {"pocket_mm2": 6.0, "max_pockets": 40, "min_line_pt": 1.5},
    "advanced": {"pocket_mm2": 1.0, "max_pockets": 600, "min_line_pt": 0.75},
}

GRAY_LIMIT = 0.02        # share of non-white pixels that sit between black and white
MARGIN_FRAC = 0.06       # UCBIS default safety margin on each side of the generated image
SOLID_BLACK_MM2 = 150.0  # one solid ink blob bigger than this (print size) is a fill, not a line
MIN_PPI_HOLD, MIN_PPI_WARN = 200, 300


def check_page(path, profile="adults", placed_width_in=7.5, margin_frac=MARGIN_FRAC):
    p = PROFILES[profile]
    im = Image.open(path).convert("L")
    a = np.asarray(im)
    h, w = a.shape
    ppi = w / placed_width_in
    mm_per_px = 25.4 / ppi
    holds, notes = [], []

    # 1. Gray shading
    ink = a < 215
    gray = (a >= 40) & (a < 215)
    gray_share = gray.sum() / max(ink.sum(), 1)
    # thin antialiased edges are fine; measure gray pixels NOT touching a black pixel
    black = a < 40
    near_black = ndimage.binary_dilation(black, iterations=2)
    loose_gray = (gray & ~near_black).sum() / max(ink.sum(), 1)
    if loose_gray > GRAY_LIMIT:
        holds.append(f"gray shading: {loose_gray:.1%} of ink is gray away from lines (limit {GRAY_LIMIT:.0%})")

    # binarize for the rest
    b = a < 128

    # 2. Margin
    my, mx = int(h * margin_frac), int(w * margin_frac)
    border = np.zeros_like(b)
    border[:my, :] = border[-my:, :] = True
    border[:, :mx] = border[:, -mx:] = True
    edge_ink = (b & border).sum()
    if edge_ink > 0.0005 * b.size:
        holds.append(f"art inside the {margin_frac:.0%} margin ({edge_ink} ink px)")

    # 3. Line weight: median stroke width from the distance transform on the ink skeleton
    dist = ndimage.distance_transform_edt(b)
    ridge = (dist >= ndimage.maximum_filter(dist, size=3)) & b
    widths = 2 * dist[ridge]
    if widths.size:
        median_px = float(np.median(widths))
        line_pt = median_px * mm_per_px / 25.4 * 72
        if line_pt < p["min_line_pt"]:
            holds.append(f"lines too thin: median {line_pt:.2f} pt at {placed_width_in} in wide (need {p['min_line_pt']} pt)")
    else:
        line_pt = 0.0
        holds.append("no line art found")

    # 4. Resolution
    if ppi < MIN_PPI_HOLD:
        holds.append(f"resolution {ppi:.0f} ppi at {placed_width_in} in wide (hold under {MIN_PPI_HOLD})")
    elif ppi < MIN_PPI_WARN:
        notes.append(f"resolution {ppi:.0f} ppi at {placed_width_in} in wide; upscale to 300+ before layout")

    # 5. Solid black fills (opening removes lines, keeps blobs)
    k = max(3, int(round(median_px * 2.5))) if widths.size else 9
    blobs = ndimage.binary_opening(b, structure=np.ones((k, k)))
    lab, n = ndimage.label(blobs)
    if n:
        sizes = ndimage.sum(blobs, lab, range(1, n + 1)) * mm_per_px ** 2
        big = [s for s in sizes if s > SOLID_BLACK_MM2]
        if big:
            notes.append(f"{len(big)} solid black area(s) over {SOLID_BLACK_MM2:.0f} mm2; check they are intended (pupils or hair accents only)")

    # 6. Tiny pockets (white regions fully enclosed and too small to color)
    white = ~b
    wlab, wn = ndimage.label(white)
    pockets = 0
    if wn:
        areas = ndimage.sum(white, wlab, range(1, wn + 1)) * mm_per_px ** 2
        # ignore specks under 0.3 mm2 (antialias noise)
        pockets = int(((areas < p["pocket_mm2"]) & (areas > 0.3)).sum())
    if pockets > p["max_pockets"]:
        holds.append(f"{pockets} tiny pockets under {p['pocket_mm2']} mm2 (limit {p['max_pockets']} for {profile})")

    return {
        "file": str(path), "profile": profile, "size_px": [w, h], "ppi_placed": round(ppi),
        "line_pt": round(line_pt, 2), "regions": int(wn), "tiny_pockets": pockets,
        "verdict": "HOLD" if holds else "PASS (machine checks only; eye audit still required)",
        "holds": holds, "notes": notes,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pages", nargs="+")
    ap.add_argument("--profile", default="adults", choices=sorted(PROFILES))
    ap.add_argument("--placed-width", type=float, default=7.5, help="art width on the printed page, inches")
    ap.add_argument("--margin", type=float, default=MARGIN_FRAC, help="required clear margin as a share of the image")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    results = [check_page(f, args.profile, args.placed_width, args.margin) for f in args.pages]
    if args.json:
        print(json.dumps(results, indent=2))
    else:
        for r in results:
            print(f"{r['verdict'][:4]}  {r['file']}  {r['ppi_placed']} ppi  lines {r['line_pt']} pt  pockets {r['tiny_pockets']}")
            for x in r["holds"]:
                print(f"   HOLD  {x}")
            for x in r["notes"]:
                print(f"   note  {x}")
    return 1 if any(r["holds"] for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
