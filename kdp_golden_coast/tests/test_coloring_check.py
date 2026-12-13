import os
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "engine"))
import coloring_check as cc  # noqa: E402


def page(tmp_path, name="p.png", w=2250, h=3375, draw=None):
    im = Image.new("L", (w, h), 255)
    d = ImageDraw.Draw(im)
    if draw:
        draw(d, w, h)
    path = tmp_path / name
    im.save(path)
    return str(path)


def good(d, w, h):
    # a big circle and a square with bold lines, well inside the margin
    d.ellipse([w * 0.2, h * 0.2, w * 0.8, h * 0.55], outline=0, width=14)
    d.rectangle([w * 0.3, h * 0.6, w * 0.7, h * 0.85], outline=0, width=14)


def test_clean_page_passes(tmp_path):
    r = cc.check_page(page(tmp_path, draw=good), "seniors", 7.5)
    assert r["holds"] == [], r


def test_gray_shading_holds(tmp_path):
    def shaded(d, w, h):
        good(d, w, h)
        d.rectangle([w * 0.35, h * 0.3, w * 0.65, h * 0.45], fill=150)
    r = cc.check_page(page(tmp_path, draw=shaded), "seniors", 7.5)
    assert any("gray" in x for x in r["holds"])


def test_art_in_margin_holds(tmp_path):
    def edge(d, w, h):
        good(d, w, h)
        d.rectangle([0, 0, w, h * 0.03], fill=0)
    r = cc.check_page(page(tmp_path, draw=edge), "seniors", 7.5)
    assert any("margin" in x for x in r["holds"])


def test_thin_lines_hold(tmp_path):
    def thin(d, w, h):
        d.ellipse([w * 0.2, h * 0.2, w * 0.8, h * 0.6], outline=0, width=2)
    r = cc.check_page(page(tmp_path, draw=thin), "seniors", 7.5)
    assert any("thin" in x for x in r["holds"])


def test_low_resolution_holds(tmp_path):
    r = cc.check_page(page(tmp_path, w=1024, h=1536, draw=good), "seniors", 7.5)
    assert any("resolution" in x for x in r["holds"])


def test_tiny_pockets_hold_for_seniors(tmp_path):
    def grid(d, w, h):
        good(d, w, h)
        for i in range(10):
            for j in range(10):
                x, y = w * 0.25 + i * 40, h * 0.62 + j * 40
                d.rectangle([x, y, x + 30, y + 30], outline=0, width=6)
    r = cc.check_page(page(tmp_path, draw=grid), "seniors", 7.5)
    assert any("pockets" in x for x in r["holds"])


def test_cli_exit_codes(tmp_path):
    assert cc.main([page(tmp_path, "a.png", draw=good), "--profile", "seniors"]) == 0
    assert cc.main([page(tmp_path, "b.png", w=1024, h=1536, draw=good), "--profile", "seniors"]) == 1


def test_open_line_end_is_reported(tmp_path):
    def dangling(d, w, h):
        good(d, w, h)
        d.line([w * 0.1, h * 0.9, w * 0.45, h * 0.93], fill=0, width=14)  # a path line that stops in open space
    r = cc.check_page(page(tmp_path, draw=dangling), "seniors", 7.5)
    assert len(r["open_ends"]) >= 1
    assert any("open line end" in x for x in r["notes"])


def test_closed_shapes_have_no_open_ends(tmp_path):
    r = cc.check_page(page(tmp_path, draw=good), "seniors", 7.5)
    assert r["open_ends"] == []


def test_close_gaps_bridges_a_broken_outline_only(tmp_path):
    import close_gaps as cg
    def broken(d, w, h):
        # a big box whose right side has a 10 px break: color would leak between inside and outside
        x0, y0, x1, y1 = int(w * .2), int(h * .2), int(w * .8), int(h * .6)
        d.line([x0, y0, x1, y0], fill=0, width=12); d.line([x0, y1, x1, y1], fill=0, width=12)
        d.line([x0, y0, x0, y1], fill=0, width=12)
        mid = (y0 + y1) // 2
        d.line([x1, y0, x1, mid - 5], fill=0, width=12); d.line([x1, mid + 5, x1, y1], fill=0, width=12)
        # a fold line inside the box that stops short of the outline: must NOT be bridged
        d.line([x0 + 200, y0 + 300, x0 + 200, y1 - 15], fill=0, width=8)
    p = page(tmp_path, draw=broken)
    gaps = cg.close_page(p)
    assert len(gaps) == 1
    import numpy as np
    from PIL import Image
    from scipy import ndimage
    b = np.asarray(Image.open(p).convert("L")) < 128
    _, n = ndimage.label(~b)
    assert n >= 2  # inside and outside are now separate regions


def test_fill_pockets_only_inside_box(tmp_path):
    from PIL import Image, ImageDraw
    from fill_pockets import fill
    im = Image.new("L", (1024, 1536), 255)
    d = ImageDraw.Draw(im)
    for x in (100, 800):  # two small ring pockets, one inside the box, one outside
        d.ellipse([x, 100, x + 18, 118], outline=0, width=4)
    p = tmp_path / "p.png"
    im.save(p)
    assert fill(str(p), (0, 0, 500, 500)) == 1
    a = np.array(Image.open(p).convert("L"))
    assert a[109, 109] < 128 and a[109, 809] > 128


def test_thicken_keeps_protected_box(tmp_path):
    from PIL import Image, ImageDraw
    from thicken_lines import thicken
    im = Image.new("L", (400, 400), 255)
    d = ImageDraw.Draw(im)
    d.line([(50, 50), (50, 350)], fill=0, width=4)
    d.line([(300, 50), (300, 350)], fill=0, width=4)
    p = tmp_path / "t.png"
    im.save(p)
    thicken(str(p), keep=[(250, 0, 400, 400)])
    a = np.array(Image.open(p).convert("L")) < 128
    assert a[200].sum() == 4 + 6  # left line grew by 1 px each side; protected line unchanged
