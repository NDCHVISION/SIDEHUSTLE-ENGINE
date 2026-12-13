"""Fill tiny white pockets with black inside one box of a coloring page.

For hair curls, music notation and similar texture where tiny enclosed spaces
can't be colored and solid black is the natural look. Never use it on faces,
eyes or hands; check the result by eye.

    python fill_pockets.py PAGE.png X0 Y0 X1 Y1 [--max-mm2 6] [--placed-width 7.5]

Pockets are white regions between 0.3 mm2 and --max-mm2 at print size (the same
rule coloring_check.py counts against the profile limit), whose bounding-box
centre lies inside the box. The page is overwritten; keep a copy first.
"""
import argparse
import numpy as np
from PIL import Image
from scipy import ndimage


def fill(path, box, max_mm2=6.0, placed_width_in=7.5):
    a = np.array(Image.open(path).convert("L"))
    b = a < 128
    mm = placed_width_in * 25.4 / a.shape[1]
    lab, n = ndimage.label(~b)
    if not n:
        return 0
    areas = ndimage.sum(~b, lab, range(1, n + 1)) * mm * mm
    x0, y0, x1, y1 = box
    count = 0
    for i, (ar, sl) in enumerate(zip(areas, ndimage.find_objects(lab)), 1):
        if 0.3 < ar < max_mm2:
            cy = (sl[0].start + sl[0].stop) / 2
            cx = (sl[1].start + sl[1].stop) / 2
            if x0 <= cx <= x1 and y0 <= cy <= y1:
                a[lab == i] = 0
                count += 1
    Image.fromarray(a).convert("RGB").save(path)
    return count


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("page")
    ap.add_argument("box", nargs=4, type=int, metavar=("X0", "Y0", "X1", "Y1"))
    ap.add_argument("--max-mm2", type=float, default=6.0)
    ap.add_argument("--placed-width", type=float, default=7.5)
    args = ap.parse_args()
    print("filled", fill(args.page, args.box, args.max_mm2, args.placed_width))
