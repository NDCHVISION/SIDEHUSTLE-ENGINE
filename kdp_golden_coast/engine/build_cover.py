"""KDP full-wrap paperback cover: back + spine + front, 0.125 in bleed, black ink on white paper."""
import random
from reportlab.pdfgen import canvas
from reportlab.lib.units import inch
from reportlab.lib.colors import Color, HexColor, white
from reportlab.pdfbase import pdfmetrics
import build_book  # registers fonts

PAGES = 103
TRIM_W, TRIM_H, BLEED = 8.5 * inch, 11 * inch, 0.125 * inch
SPINE = PAGES * 0.002252 * inch            # KDP white paper factor
W = BLEED * 2 + TRIM_W * 2 + SPINE
H = BLEED * 2 + TRIM_H
SAFE = 0.5 * inch                          # keep text well inside trim
BG = HexColor("#0E0E0E")
GOLD = HexColor("#D6AD50")
GRIDTXT = HexColor("#262626")


def centered(c, txt, font, size, cx, y, color=white, max_w=None):
    if max_w:
        while pdfmetrics.stringWidth(txt, font, size) > max_w:
            size -= 1
    c.setFillColor(color)
    c.setFont(font, size)
    c.drawCentredString(cx, y, txt)
    return size


def letter_field(c, x0, y0, w, h, words, seed=7):
    """Faint word-search grid with a few gold-ringed words, as a texture."""
    rng = random.Random(seed)
    cell = 0.42 * inch
    cols, rows = int(w // cell), int(h // cell)
    grid = [[rng.choice("ABCDEFGHIJKLMNOPRSTUVWY") for _ in range(cols)] for _ in range(rows)]
    marks = []
    for word, r, col in words:
        for i, ch in enumerate(word):
            grid[r][col + i] = ch
        marks.append((r, col, len(word)))
    c.setFont("Grid", 17)
    for r in range(rows):
        for col in range(cols):
            on = any(r == mr and mc <= col < mc + ml for mr, mc, ml in marks)
            c.setFillColor(GOLD if on else GRIDTXT)
            c.drawCentredString(x0 + col * cell + cell / 2, y0 + h - (r + 1) * cell + cell * 0.3, grid[r][col])
    c.setStrokeColor(GOLD)
    c.setLineWidth(1.6)
    for mr, mc, ml in marks:
        x = x0 + mc * cell + 3
        y = y0 + h - (mr + 1) * cell + 2
        c.roundRect(x, y, ml * cell - 6, cell - 4, (cell - 4) / 2, stroke=1, fill=0)


def build(path):
    c = canvas.Canvas(path, pagesize=(W, H), initialFontName="Body")
    c.setTitle("Black History Word Search Large Print Vol 1 - Cover")
    c.setFillColor(BG)
    c.rect(0, 0, W, H, stroke=0, fill=1)

    # ---------- FRONT ----------
    fx0 = BLEED + TRIM_W + SPINE           # front trim left
    fcx = fx0 + TRIM_W / 2
    letter_field(c, fx0, 0, TRIM_W + BLEED, H,
                 [("FREEDOM", 2, 2), ("LEGACY", 4, 10), ("COURAGE", 18, 1), ("PRIDE", 20, 12)])
    # title panel
    pw, ph = TRIM_W - 2 * SAFE, 4.55 * inch
    py = BLEED + 4.15 * inch
    c.setFillColor(BG)
    c.setStrokeColor(GOLD)
    c.setLineWidth(2)
    c.roundRect(fcx - pw / 2, py, pw, ph, 14, stroke=1, fill=1)
    centered(c, "LARGE PRINT", "BodyMed", 20, fcx, py + ph - 0.62 * inch, GOLD)
    centered(c, "BLACK HISTORY", "Head", 64, fcx, py + ph - 1.55 * inch, white, pw - 0.5 * inch)
    centered(c, "WORD SEARCH", "Head", 64, fcx, py + ph - 2.45 * inch, GOLD, pw - 0.5 * inch)
    centered(c, "Inventors, Healers, Leaders and Legacies", "Body", 22, fcx, py + ph - 3.2 * inch, white, pw - 0.6 * inch)
    centered(c, "80 PUZZLES  |  FULL SOLUTIONS", "BodyMed", 17, fcx, py + 0.45 * inch, GOLD)
    # imprint
    lw = 0.95 * inch
    c.setFillColor(BG)
    c.roundRect(fcx - 1.9 * inch, BLEED + 0.55 * inch, 3.8 * inch, 1.75 * inch, 12, stroke=0, fill=1)
    c.drawImage("assets/logo_gold.png", fcx - lw / 2, BLEED + 1.15 * inch, width=lw, height=lw * 741 / 801, mask="auto")
    centered(c, "NDCH GOLDEN COAST STUDIOS", "Head", 10, fcx, BLEED + 0.8 * inch, white, 3.5 * inch)

    # ---------- BACK ----------
    bx0 = BLEED
    bcx = bx0 + TRIM_W / 2
    tw = TRIM_W - 2 * SAFE - 0.3 * inch
    y = H - BLEED - 1.3 * inch
    centered(c, "FIND THE NAMES THAT", "Head", 30, bcx, y, white, tw); y -= 0.55 * inch
    centered(c, "SHAPED HISTORY", "Head", 30, bcx, y, GOLD, tw); y -= 0.75 * inch
    para = [
        "Eighty large print puzzles honoring the people, places and",
        "moments that shaped Black history in America and beyond.",
        "",
        "Search for inventors like Garrett Morgan and Lewis Latimer,",
        "healers like Charles Drew, leaders like Harriet Tubman,",
        "Frederick Douglass and Martin Luther King Jr., and the music,",
        "faith and food that carried a culture forward.",
    ]
    for line in para:
        centered(c, line, "Body", 16, bcx, y, white, tw); y -= 0.3 * inch
    y -= 0.25 * inch
    bullets = ["Large 20 point letters on 15 by 15 grids",
               "One puzzle per page, no backwards words",
               "80 themed puzzles with full solutions",
               "A gift for Black History Month, Juneteenth and every day"]
    c.setFont("BodyMed", 15)
    bx = bx0 + SAFE + 0.6 * inch
    for btxt in bullets:
        c.setFillColor(GOLD); c.circle(bx, y + 5, 3.5, stroke=0, fill=1)
        c.setFillColor(white); c.drawString(bx + 14, y, btxt); y -= 0.36 * inch
    # back imprint, bottom left (barcode zone is bottom right)
    c.drawImage("assets/logo_gold.png", bx0 + SAFE + 0.15 * inch, BLEED + SAFE + 0.15 * inch,
                width=0.55 * inch, height=0.55 * inch * 741 / 801, mask="auto")
    c.setFillColor(white); c.setFont("Head", 9)
    c.drawString(bx0 + SAFE + 0.85 * inch, BLEED + SAFE + 0.25 * inch, "NDCH GOLDEN COAST STUDIOS")
    # bottom right of the back is left empty: KDP prints its barcode there

    c.showPage()
    c.save()
    return W / inch, H / inch, SPINE / inch


if __name__ == "__main__":
    w, h, s = build("Black History Word Search Large Print Vol 1 - Cover.pdf")
    print(f"cover {w:.3f} x {h:.3f} in, spine {s:.3f} in")
