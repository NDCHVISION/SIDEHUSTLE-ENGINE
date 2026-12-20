"""Black History Activity Book for Kids, Vol. 1: wrap cover (same family as the Word Search for Kids cover).
Front art: ChatGPT NDCH COVERS project, chat "Create Cover Art", FRONT ART V3.0, locked at 9.44/10 on Dec 19, 2026.
Usage: python build_cover_activity.py FRONT_ART.png OUT.pdf [PAGES]"""
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from reportlab.pdfgen import canvas
from reportlab.lib.units import inch
from reportlab.lib.colors import white, Color
import build_book  # registers fonts
import build_cover_kids2 as k2

PAGES = int(sys.argv[3]) if len(sys.argv) > 3 else 100
TRIM_W, TRIM_H, BLEED, SAFE, DPI = k2.TRIM_W, k2.TRIM_H, k2.BLEED, k2.SAFE, k2.DPI
SPINE = PAGES * 0.002252 * inch          # white paper
W = BLEED * 2 + TRIM_W * 2 + SPINE
H = BLEED * 2 + TRIM_H
GOLD, CORAL, TEAL, NIGHT = k2.GOLD, k2.CORAL, k2.TEAL, k2.NIGHT
k2.TRIM_W, k2.SPINE, k2.H = TRIM_W, SPINE, H   # star_back() reads these


def front_art(path, out, crop_top=0.39):
    """Fill the front panel (trim + outer bleed) with the art: scale to width, then trim the extra height,
    crop_top of it from the sky and the rest from the rug, so the title sits on open sky."""
    fw, fh = int(round((TRIM_W + BLEED) / inch * DPI)), int(round(H / inch * DPI))
    art = Image.open(path).convert("RGB")
    art = art.resize((fw, round(art.height * fw / art.width)), Image.LANCZOS)
    art = art.filter(ImageFilter.UnsharpMask(radius=2, percent=60, threshold=2))
    extra = art.height - fh
    assert extra >= 0, "art is too short for the panel"
    top = int(extra * crop_top)
    art = art.crop((0, top, fw, top + fh))
    shade = Image.new("L", (fw, fh), 0)
    d = ImageDraw.Draw(shade)
    for y in range(fh):
        t = y / fh
        a = int(80 * (1 - t / 0.22)) if t < 0.22 else 0
        if t > 0.86:
            a = max(a, int(205 * ((t - 0.86) / 0.14) ** 1.1))
        d.line([(0, y), (fw, y)], fill=a)
    art = Image.composite(Image.new("RGB", (fw, fh), NIGHT), art, shade)
    art.save(out, quality=95, dpi=(DPI, DPI))


def build(art_path, out_pdf):
    front_art(art_path, "assets/_front.jpg")
    k2.star_back("assets/_back.jpg")
    c = canvas.Canvas(out_pdf, pagesize=(W, H), initialFontName="Body")
    c.setTitle("Black History Activity Book for Kids, Vol. 1 - Cover")
    c.setAuthor("NDCH Golden Studios")
    c.drawImage("assets/_back.jpg", 0, 0, width=BLEED + TRIM_W + SPINE, height=H)
    fx0 = BLEED + TRIM_W + SPINE
    c.drawImage("assets/_front.jpg", fx0, 0, width=TRIM_W + BLEED, height=H)
    ctr = k2.centered

    # FRONT
    fcx = fx0 + TRIM_W / 2
    tw = TRIM_W - 2 * SAFE
    top = H - BLEED - SAFE
    ctr(c, "BLACK HISTORY", "Head", 60, fcx, top - 0.62 * inch, white, tw, shadow=True)
    ctr(c, "ACTIVITY BOOK", "Head", 60, fcx, top - 1.38 * inch, GOLD, tw, shadow=True)
    bw, bh = 2.5 * inch, 0.6 * inch
    c.setFillColor(Color(0, 0, 0, alpha=0.35)); c.roundRect(fcx - bw / 2 + 2, top - 2.22 * inch - 3, bw, bh, bh / 2, stroke=0, fill=1)
    c.setFillColor(CORAL); c.roundRect(fcx - bw / 2, top - 2.22 * inch, bw, bh, bh / 2, stroke=0, fill=1)
    ctr(c, "FOR KIDS", "Head", 30, fcx, top - 2.04 * inch, white)
    c.setFillColor(Color(10 / 255, 14 / 255, 28 / 255, alpha=0.55))
    c.roundRect(fcx - tw / 2 - 0.1 * inch, BLEED + 0.7 * inch, tw + 0.2 * inch, 0.7 * inch, 0.2 * inch, stroke=0, fill=1)
    ctr(c, "20 Heroes: Stories, Puzzles, Mazes and Coloring Pages", "BodyMed", 19, fcx, BLEED + 1.12 * inch, white, tw, shadow=True)
    ctr(c, "AGES 6 TO 10  |  READ, DRAW, SOLVE, COLOR", "BodyMed", 13, fcx, BLEED + 0.82 * inch, GOLD, shadow=True)
    lw = 0.3 * inch
    c.drawImage("assets/logo_gold.png", fcx - lw / 2, BLEED + 0.36 * inch, width=lw, height=lw * 741 / 801, mask="auto")
    ctr(c, "NDCH GOLDEN STUDIOS", "Head", 7, fcx, BLEED + 0.24 * inch, white)

    # BACK
    bcx = BLEED + TRIM_W / 2
    btw = TRIM_W - 2 * SAFE - 0.3 * inch
    y = H - BLEED - 1.3 * inch
    ctr(c, "MEET 20 HEROES", "Head", 32, bcx, y, white, btw); y -= 0.55 * inch
    ctr(c, "WHO CHANGED HISTORY", "Head", 32, bcx, y, GOLD, btw); y -= 0.75 * inch
    for line in ["Harriet Tubman, Garrett Morgan, Bessie Coleman, Jackie Robinson,",
                 "Katherine Johnson, Ronald McNair and 14 more.",
                 "",
                 "Each hero gets a short true story for young readers, a drawing",
                 "or writing idea, a puzzle and a picture to color."]:
        ctr(c, line, "Body", 16, bcx, y, white, btw); y -= 0.3 * inch
    y -= 0.25 * inch
    bx = BLEED + SAFE + 0.6 * inch
    c.setFont("BodyMed", 15)
    for kk, b in enumerate(["20 true stories, every fact checked against trusted sources",
                            "Mazes, word searches, scrambles and matching games",
                            "20 coloring pages with blank backs for markers",
                            "Answer keys, a hero drawing page and a certificate",
                            "Made for ages 6 to 10, at home or in class"]):
        c.setFillColor([GOLD, CORAL, TEAL][kk % 3]); c.circle(bx, y + 5, 3.5, stroke=0, fill=1)
        c.setFillColor(white); c.drawString(bx + 14, y, b); y -= 0.36 * inch
    c.drawImage("assets/logo_gold.png", BLEED + SAFE + 0.15 * inch, BLEED + SAFE + 0.15 * inch,
                width=0.4 * inch, height=0.4 * inch * 741 / 801, mask="auto")
    c.setFillColor(white); c.setFont("Head", 8)
    c.drawString(BLEED + SAFE + 0.65 * inch, BLEED + SAFE + 0.27 * inch, "NDCH GOLDEN STUDIOS")
    # bottom right of the back stays empty for KDP's barcode; no spine text (spine under 0.25 in)
    c.showPage(); c.save()


if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2])
    print("ok", round(W / inch, 3), "x", round(H / inch, 3), "in, spine", round(SPINE / inch, 4), "in")
