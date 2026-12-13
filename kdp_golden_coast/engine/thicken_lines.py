"""Thicken thin line art by whole pixels so a page matches the book's line weight.

    python thicken_lines.py PAGE.png [--iter 1] [--keep X0 Y0 X1 Y1 ...]

Each --keep box is left exactly as it was: always keep faces (eyes, nostrils and
lips fill in when thickened) and check the whole page by eye afterwards. The page
is overwritten; keep a copy first. Thickening can close small spaces into new
tiny pockets, so run coloring_check.py again.
"""
import argparse
import numpy as np
from PIL import Image
from scipy import ndimage


def thicken(path, iterations=1, keep=()):
    a = np.array(Image.open(path).convert("L"))
    d = ndimage.binary_dilation(a < 128, structure=np.ones((3, 3)), iterations=iterations)
    out = np.minimum(a, np.where(d, 0, 255)).astype(np.uint8)
    for x0, y0, x1, y1 in keep:
        out[y0:y1, x0:x1] = a[y0:y1, x0:x1]
    Image.fromarray(out).convert("RGB").save(path)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("page")
    ap.add_argument("--iter", type=int, default=1)
    ap.add_argument("--keep", type=int, nargs=4, action="append", default=[], metavar=("X0", "Y0", "X1", "Y1"))
    a = ap.parse_args()
    thicken(a.page, a.iter, a.keep)
