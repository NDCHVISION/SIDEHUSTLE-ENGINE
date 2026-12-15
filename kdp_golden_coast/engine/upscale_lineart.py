"""Upscale a black-and-white coloring page for print (ROUTINE.md step 8).

Line art has no texture to invent, so a plain Lanczos resize keeps every line exactly where it was.
After the resize, pixels near white are set to pure white and pixels near black to pure black, so the
resize adds no gray haze. Only the anti-aliased edge stays in between.

Usage:  python upscale_lineart.py PAGE.png [...] --width 2250 --out DIR
2250 px = 300 ppi at 7.5 in of art. Run coloring_check.py again on the output.
"""
import argparse, os
import numpy as np
from PIL import Image, ImageFilter


def upscale(path, out_dir, width=2250):
    im = Image.open(path).convert("L")
    h = round(im.height * width / im.width)
    big = im.resize((width, h), Image.LANCZOS).filter(ImageFilter.UnsharpMask(radius=2, percent=60, threshold=2))
    a = np.asarray(big).astype(np.int16)
    a = np.where(a > 225, 255, np.where(a < 45, 0, a)).astype(np.uint8)
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, os.path.basename(path))
    Image.fromarray(a).save(out, dpi=(300, 300))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("pages", nargs="+")
    ap.add_argument("--width", type=int, default=2250)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    for p in a.pages:
        print(upscale(p, a.out, a.width))
