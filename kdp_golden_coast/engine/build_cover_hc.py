"""KDP full-wrap cover v2: painted front art, midnight back with star field."""
import sys, random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from reportlab.pdfgen import canvas
from reportlab.lib.units import inch
from reportlab.lib.colors import HexColor, Color, white
from reportlab.pdfbase import pdfmetrics
import build_book  # registers fonts

# KDP cover calculator, hardcover 8.25 x 11, B&W white, 104 pages:
# full 18.498 x 12.417, panel 8.447 x 11.236, wrap 0.591, hinge 0.394, spine 0.423
TRIM_W, TRIM_H, BLEED = 8.447 * inch, 11.236 * inch, 0.591 * inch
SPINE = 0.423 * inch
HINGE = 0.394 * inch
W = BLEED * 2 + TRIM_W * 2 + SPINE
H = BLEED * 2 + TRIM_H
SAFE = 0.8 * inch
GOLD = HexColor("#D6AD50")
NIGHT = (10, 14, 28)
DPI = 300


def front_art(path, out, shift_in=0.6):
    """Scale art to the front panel width, push it down by shift_in inches and fill the top with matching night sky."""
    fw, fh = int((TRIM_W + BLEED) / inch * DPI), int(H / inch * DPI)
    art = Image.open(path).convert("RGB")
    scale = fw / art.width
    art = art.resize((fw, round(art.height * scale)), Image.LANCZOS)
    off = int(shift_in * DPI)
    top_color = tuple(int(v) for v in np.asarray(art.crop((0, 0, fw, 40))).reshape(-1, 3).mean(axis=0))
    canvas_img = Image.new("RGB", (fw, fh), top_color)
    # feather the top edge of the art into the sky fill
    feather = Image.new("L", art.size, 255)
    fd = ImageDraw.Draw(feather)
    for y in range(200):
        fd.line([(0, y), (fw, y)], fill=int(255 * y / 200))
    canvas_img.paste(art, (0, off), feather)
    shade = Image.new("L", (fw, fh), 0)
    d = ImageDraw.Draw(shade)
    for y in range(fh):
        t = y / fh
        a = int(90 * (1 - t / 0.2)) if t < 0.2 else 0
        if t > 0.84:
            a = max(a, int(215 * ((t - 0.84) / 0.16) ** 1.1))
        d.line([(0, y), (fw, y)], fill=a)
    canvas_img = Image.composite(Image.new("RGB", (fw, fh), NIGHT), canvas_img, shade)
    canvas_img.save(out, quality=95, dpi=(DPI, DPI))
    return canvas_img.size


def star_back(out, seed=11):
    bw, bh = int((BLEED + TRIM_W + SPINE) / inch * DPI), int(H / inch * DPI)
    im = Image.new("RGB", (bw, bh), NIGHT)
    d = ImageDraw.Draw(im)
    rng = random.Random(seed)
    # faint vertical gradient toward the bottom
    for y in range(bh):
        k = y / bh
        d.line([(0, y), (bw, y)], fill=(int(10 + 8 * k), int(14 + 10 * k), int(28 + 14 * k)))
    for _ in range(900):
        x, y = rng.randrange(bw), rng.randrange(int(bh * 0.95))
        r = rng.choice([1, 1, 1, 2, 2, 3])
        v = rng.randint(90, 200)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(v, v, int(v * 0.9)))
    im = im.filter(ImageFilter.GaussianBlur(0.6))
    im.save(out, quality=95, dpi=(DPI, DPI))


def centered(c, txt, font, size, cx, y, color=white, max_w=None, shadow=False):
    if max_w:
        while pdfmetrics.stringWidth(txt, font, size) > max_w:
            size -= 1
    c.setFont(font, size)
    if shadow:
        c.setFillColor(Color(0, 0, 0, alpha=0.55))
        c.drawCentredString(cx + 1.5, y - 1.5, txt)
    c.setFillColor(color)
    c.drawCentredString(cx, y, txt)


def build(art_path, out_pdf):
    front_art(art_path, "assets/_front.jpg")
    star_back("assets/_back.jpg")
    c = canvas.Canvas(out_pdf, pagesize=(W, H), initialFontName="Body")
    c.setTitle("Black History Word Search Large Print Vol 1 - Hardcover Cover")
    c.drawImage("assets/_back.jpg", 0, 0, width=BLEED + TRIM_W + SPINE, height=H)
    fx0 = BLEED + TRIM_W + SPINE
    c.drawImage("assets/_front.jpg", fx0, 0, width=TRIM_W + BLEED, height=H)

    # ---------- FRONT ----------
    fcx = fx0 + HINGE + (TRIM_W - HINGE) / 2
    tw = TRIM_W - HINGE - 2 * SAFE
    top = H - BLEED - SAFE
    centered(c, "L A R G E   P R I N T", "BodyMed", 14, fcx, top - 0.05 * inch, GOLD)
    centered(c, "BLACK HISTORY", "Head", 58, fcx, top - 0.85 * inch, white, tw, shadow=True)
    centered(c, "WORD SEARCH", "Head", 58, fcx, top - 1.6 * inch, GOLD, tw, shadow=True)
    # footer
    centered(c, "Inventors, Healers, Leaders and Legacies", "BodyMed", 19, fcx, BLEED + 1.57 * inch, white, tw, shadow=True)
    centered(c, "80 PUZZLES  |  FULL SOLUTIONS", "BodyMed", 13, fcx, BLEED + 1.27 * inch, GOLD, shadow=True)
    lw = 0.3 * inch
    c.drawImage("assets/logo_gold.png", fcx - lw / 2, BLEED + 0.81 * inch, width=lw, height=lw * 741 / 801, mask="auto")
    centered(c, "NDCH GOLDEN COAST STUDIOS", "Head", 7, fcx, BLEED + 0.69 * inch, white)

    # ---------- BACK ----------
    bcx = BLEED + (TRIM_W - HINGE) / 2
    btw = TRIM_W - HINGE - 2 * SAFE - 0.1 * inch
    y = H - BLEED - 1.3 * inch
    centered(c, "FIND THE NAMES THAT", "Head", 30, bcx, y, white, btw); y -= 0.55 * inch
    centered(c, "SHAPED HISTORY", "Head", 30, bcx, y, GOLD, btw); y -= 0.75 * inch
    for line in ["Eighty large print puzzles honoring the people, places and",
                 "moments that shaped Black history in America and beyond.",
                 "",
                 "Search for inventors like Garrett Morgan and Lewis Latimer,",
                 "healers like Charles Drew, leaders like Harriet Tubman,",
                 "Frederick Douglass and Martin Luther King Jr., and the music,",
                 "faith and food that carried a culture forward."]:
        centered(c, line, "Body", 16, bcx, y, white, btw); y -= 0.3 * inch
    y -= 0.25 * inch
    bx = BLEED + SAFE + 0.6 * inch
    c.setFont("BodyMed", 15)
    for b in ["Large 20 point letters on 15 by 15 grids",
              "One puzzle per page, no backwards words",
              "80 themed puzzles with full solutions",
              "A gift for Black History Month, Juneteenth and every day"]:
        c.setFillColor(GOLD); c.circle(bx, y + 5, 3.5, stroke=0, fill=1)
        c.setFillColor(white); c.drawString(bx + 14, y, b); y -= 0.36 * inch
    c.drawImage("assets/logo_gold.png", BLEED + SAFE + 0.15 * inch, BLEED + SAFE + 0.15 * inch,
                width=0.4 * inch, height=0.4 * inch * 741 / 801, mask="auto")
    c.setFillColor(white); c.setFont("Head", 8)
    c.drawString(BLEED + SAFE + 0.65 * inch, BLEED + SAFE + 0.27 * inch, "NDCH GOLDEN COAST STUDIOS")
    # ---------- SPINE ----------
    c.saveState()
    c.translate(BLEED + TRIM_W + SPINE / 2, H / 2)
    c.rotate(-90)
    c.setFont("Head", 12); c.setFillColor(white)
    c.drawCentredString(-0.9 * inch, -4, "BLACK HISTORY WORD SEARCH")
    c.setFillColor(GOLD); c.setFont("Head", 8)
    c.drawCentredString(3.6 * inch, -3, "NDCH GOLDEN COAST STUDIOS")
    c.restoreState()
    # bottom right of the back stays empty for KDP's barcode
    c.showPage(); c.save()


if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2])
    print("ok")
