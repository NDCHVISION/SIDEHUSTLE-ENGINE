"""Etsy listing photos for the Black History printable bundle (run from this folder)."""
import os, subprocess
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); KGC = os.path.dirname(os.path.dirname(HERE))
J = lambda *a: os.path.join(KGC, *a)
LOGO = J("engine", "assets", "logo_gold.png")
F = "/usr/share/fonts/truetype/google-fonts/ofl/"
HEAD = lambda s: ImageFont.truetype(F + "archivoblack/ArchivoBlack-Regular.ttf", s)
BODY = lambda s: ImageFont.truetype(F + "firasans/FiraSans-Medium.ttf", s)
NIGHT = (14, 19, 38); GOLD = (242, 193, 78); W, H = 2000, 1600
COVERS = [  # (cover pdf, fraction of the wrap that is the front)
    (J("books", "black-history-vol1", "BlackHistoryWordSearch_Vol1_Cover_v2.pdf"), None),
    (J("books", "black-history-kids-vol1", "BlackHistoryWordSearchKids_Vol1_Cover.pdf"), None),
    (J("books", "black-history-coloring-adults", "BlackHistoryColoring_Adults_Cover.pdf"), 8.625 / 17.466),
]


def front(pdf, frac, dpi=130):
    subprocess.run(["pdftoppm", "-r", str(dpi), "-png", "-singlefile", pdf, "/tmp/bun_cv"], check=True)
    im = Image.open("/tmp/bun_cv.png").convert("RGB"); w, h = im.size
    return im.crop((w // 2, 0, w, h)) if frac is None else im.crop((w - int(w * frac), 0, w, h))


def shadowed(c, im, xy):
    x, y = xy; sh = Image.new("RGB", im.size, (0, 0, 0))
    c.paste(Image.blend(c.crop((x + 14, y + 14, x + 14 + im.width, y + 14 + im.height)), sh, 0.4), (x + 14, y + 14)); c.paste(im, xy)


def base(title, sub):
    c = Image.new("RGB", (W, H), NIGHT); d = ImageDraw.Draw(c)
    d.text((W // 2, 90), title, font=HEAD(76), fill=(255, 255, 255), anchor="mm")
    d.text((W // 2, 168), sub, font=BODY(44), fill=GOLD, anchor="mm")
    lg = Image.open(LOGO).convert("RGBA"); lg = lg.resize((70, int(70 * lg.height / lg.width)))
    c.paste(lg, (W - 120, H - 40 - lg.height), lg)
    d.text((W // 2, H - 110), "Instant download  |  Print at home or school  |  NDCH Golden Studios", font=BODY(40), fill=GOLD, anchor="mm")
    return c, d


fronts = [front(p, f) for p, f in COVERS]
# 1 hero: three covers fanned
c, d = base("BLACK HISTORY PRINTABLE BUNDLE", "3 PDFs, 212 pages, one download")
ims = [f.resize((int(f.width * 800 / f.height), 800)) for f in fronts]
gap = 40; x = (W - sum(i.width for i in ims) - 2 * gap) // 2
for im in ims:
    shadowed(c, im, (x, 330)); x += im.width + gap
d.text((W // 2, 1250), "Large Print Word Search  +  Kids Word Search  +  Coloring Pages", font=BODY(46), fill=(255, 255, 255), anchor="mm")
c.save("bundle_1.jpg", quality=92)

# 2 what you get
c, d = base("WHAT YOU GET", "Everything in the three Black History printables")
blocks = [
    ("Large Print Word Search", ["80 puzzles, 20 point letters", "15 x 15 grids, answer keys", "For adults and seniors"]),
    ("Word Search for Kids", ["40 puzzles, ages 8 to 12", "A fun fact on every page", "Answer keys, classroom OK"]),
    ("Coloring Pages", ["40 large print scenes", "Short biographies of all 40", "Bold lines for adults and seniors"]),
]
for k, (h, lines) in enumerate(blocks):
    im = fronts[k].resize((int(fronts[k].width * 560 / fronts[k].height), 560))
    x0 = 120 + k * 610
    shadowed(c, im, (x0 + (560 - im.width) // 2, 260))
    d.text((x0 + 280, 900), h, font=HEAD(40), fill=(255, 255, 255), anchor="mm")
    for j, t in enumerate(lines):
        d.text((x0 + 280, 975 + j * 62), t, font=BODY(36), fill=(230, 230, 230), anchor="mm")
d.text((W // 2, 1290), "US Letter (8.5 x 11 in)  |  Print one page or all 212", font=BODY(42), fill=GOLD, anchor="mm")
c.save("bundle_2.jpg", quality=92)

# 3 who it is for
c, d = base("ONE BUNDLE, EVERY AGE", "Black History Month, Juneteenth and all year")
rows = [("Classrooms", "Kids word search pages for students, answer keys for the teacher"),
        ("Senior centers", "Large print puzzles and coloring with no tiny details"),
        ("Families", "Something for the kids and the grown-ups at the same table"),
        ("Homeschool", "Print one page a day or the whole set, as often as you like")]
for j, (h, t) in enumerate(rows):
    y = 330 + j * 230
    d.ellipse((220, y + 10, 270, y + 60), fill=GOLD)
    d.text((310, y), h, font=HEAD(48), fill=(255, 255, 255))
    d.text((310, y + 80), t, font=BODY(40), fill=(220, 220, 220))
c.save("bundle_3.jpg", quality=92)
print("ok")
