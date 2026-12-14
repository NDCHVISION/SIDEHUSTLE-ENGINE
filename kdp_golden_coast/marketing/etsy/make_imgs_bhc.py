"""Etsy listing photos for the Black History Coloring Book printable (run from this folder)."""
import os, subprocess
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); KGC = os.path.dirname(os.path.dirname(HERE))
PDF = os.path.join(KGC, "printables", "Black History Coloring Book for Adults - 40 Printable Pages.pdf")
COVER = os.path.join(KGC, "books", "black-history-coloring-adults", "BlackHistoryColoring_Adults_Cover.pdf")
LOGO = os.path.join(KGC, "engine", "assets", "logo_gold.png")
F = "/usr/share/fonts/truetype/google-fonts/ofl/"
HEAD = lambda s: ImageFont.truetype(F + "archivoblack/ArchivoBlack-Regular.ttf", s)
BODY = lambda s: ImageFont.truetype(F + "firasans/FiraSans-Medium.ttf", s)
NIGHT = (14, 19, 38); GOLD = (242, 193, 78); W, H = 2000, 1600

def page(n, dpi=120):
    subprocess.run(["pdftoppm", "-r", str(dpi), "-f", str(n), "-l", str(n), "-png", "-singlefile", PDF, "/tmp/bhc_pg"], check=True)
    return Image.open("/tmp/bhc_pg.png").convert("RGB")
def front(dpi=130):
    subprocess.run(["pdftoppm", "-r", str(dpi), "-png", "-singlefile", COVER, "/tmp/bhc_cv"], check=True)
    im = Image.open("/tmp/bhc_cv.png").convert("RGB"); w, h = im.size
    return im.crop((w - int(w * 8.625 / 17.466), 0, w, h))
def shadowed(c, im, xy):
    x, y = xy; sh = Image.new("RGB", im.size, (0, 0, 0))
    c.paste(Image.blend(c.crop((x + 14, y + 14, x + 14 + im.width, y + 14 + im.height)), sh, 0.4), (x + 14, y + 14)); c.paste(im, xy)
def base(title, sub=None):
    c = Image.new("RGB", (W, H), NIGHT); d = ImageDraw.Draw(c)
    d.text((W // 2, 90), title, font=HEAD(76), fill=(255, 255, 255), anchor="mm")
    if sub: d.text((W // 2, 168), sub, font=BODY(44), fill=GOLD, anchor="mm")
    lg = Image.open(LOGO).convert("RGBA"); lg = lg.resize((70, int(70 * lg.height / lg.width)))
    c.paste(lg, (W - 120, H - 40 - lg.height), lg)
    return c, d
def tall(im, h):
    return im.resize((int(im.width * h / im.height), h))

c, d = base("BLACK HISTORY COLORING BOOK", "40 large print printable pages for adults and seniors")
shadowed(c, tall(page(6), 1080), (1080, 360)); shadowed(c, tall(front(), 1150), (180, 300)); c.save("bhc_1.jpg", quality=92)
c, d = base("A LOOK INSIDE", "Bold outlines and big, open spaces")
p = tall(page(32, 150), 1330); shadowed(c, p, ((W - p.width) // 2, 230)); c.save("bhc_2.jpg", quality=92)
c, d = base("40 LEGACY SCENES", "Inventors, healers, leaders and artists")
y0 = 240; th = 245; tw = int(th * 8.5 / 11); gap = 18; cols = 8
x0 = (W - (cols * tw + (cols - 1) * gap)) // 2
for i in range(40):
    im = tall(page(5 + i, 40), th); c.paste(im, (x0 + (i % cols) * (tw + gap), y0 + (i // cols) * (th + gap)))
c.save("bhc_3.jpg", quality=92)
c, d = base("SHORT BIOGRAPHIES", "Every person's story, in large print")
p = tall(page(45, 150), 1330); shadowed(c, p, ((W - p.width) // 2, 230)); c.save("bhc_4.jpg", quality=92)
c, d = base("WHAT YOU GET"); y = 320
for b in ["40 coloring pages (PDF, US Letter 8.5 x 11 in)", "Large print names and captions", "Short biographies of all 40 people",
          "Color test page and a further reading list", "No blank backs: print only what you need", "AI-assisted art, checked by hand page by page"]:
    d.ellipse((230, y + 16, 262, y + 48), fill=GOLD); d.text((300, y), b, font=BODY(54), fill=(255, 255, 255)); y += 125
d.text((W // 2, H - 110), "Instant download  |  Print at home  |  NDCH Golden Studios", font=BODY(40), fill=GOLD, anchor="mm")
c.save("bhc_5.jpg", quality=92)
print("ok")
