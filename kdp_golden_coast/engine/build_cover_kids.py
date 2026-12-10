"""Kids' edition wraparound paperback cover, all vector: night-sky family look, bright letter-tile puzzle art."""
import sys, random
from reportlab.pdfgen import canvas
from reportlab.lib.units import inch
from reportlab.lib.colors import HexColor, Color, white
from reportlab.pdfbase import pdfmetrics
import build_book  # registers fonts

PAGES = int(sys.argv[2]) if len(sys.argv) > 2 else 53
TRIM_W, TRIM_H, BLEED = 8.5 * inch, 11 * inch, 0.125 * inch
SPINE = PAGES * 0.002252 * inch
W, H = BLEED * 2 + TRIM_W * 2 + SPINE, BLEED * 2 + TRIM_H
SAFE = 0.5 * inch
NIGHT, NIGHT2 = HexColor("#0A0E1C"), HexColor("#1A2246")
GOLD = HexColor("#F2C14E")
POP = [HexColor("#FF7A59"), HexColor("#3EC1D3"), HexColor("#9BE15D"), HexColor("#F2C14E"), HexColor("#C77DFF")]
INK = HexColor("#1B1F33")


def sky(c, x0, w, seed):
    steps = 60
    for i in range(steps):
        t = i / steps
        col = Color(0.04 + 0.06 * t, 0.055 + 0.08 * t, 0.11 + 0.16 * t)
        c.setFillColor(col)
        c.rect(x0, H * (1 - (i + 1) / steps), w, H / steps + 1, stroke=0, fill=1)
    rng = random.Random(seed)
    for _ in range(160):
        x, y = x0 + rng.random() * w, rng.random() * H
        r = rng.choice([0.6, 0.8, 1.0, 1.4])
        c.setFillColor(Color(1, 1, 0.9, alpha=rng.uniform(0.35, 0.9)))
        c.circle(x, y, r, stroke=0, fill=1)


def star(c, cx, cy, r, color):
    import math
    p = c.beginPath()
    for k in range(10):
        a = math.pi / 2 + k * math.pi / 5
        rr = r if k % 2 == 0 else r * 0.45
        (p.moveTo if k == 0 else p.lineTo)(cx + rr * math.cos(a), cy + rr * math.sin(a))
    p.close()
    c.setFillColor(color); c.drawPath(p, stroke=0, fill=1)


def centered(c, txt, font, size, cx, y, color=white, max_w=None):
    if max_w:
        while pdfmetrics.stringWidth(txt, font, size) > max_w:
            size -= 1
    c.setFont(font, size); c.setFillColor(color); c.drawCentredString(cx, y, txt)
    return size


def tile_grid(c, cx, top, n_cols, n_rows, cell):
    """Letter tiles with hidden names highlighted in bright capsules."""
    rng = random.Random(7)
    grid = [[rng.choice("ABCDEFGHIKLMNOPRSTUVWY") for _ in range(n_cols)] for _ in range(n_rows)]
    words = [("TUBMAN", 0, 1, 0, 1), ("KING", 2, 5, 0, 1), ("PARKS", 4, 0, 0, 1), ("JEMISON", 1, 8, 1, 0),
             ("CARVER", 6, 2, 0, 1), ("OWENS", 3, 3, 1, 1)]
    used = {}
    ok = []
    for w, r, col, dr, dc in words:
        cells = [(r + dr * i, col + dc * i) for i in range(len(w))]
        if any(not (0 <= a < n_rows and 0 <= b < n_cols) for a, b in cells):
            continue
        if any(used.get(rc, ch) != ch for rc, ch in zip(cells, w)):
            continue
        for rc, ch in zip(cells, w):
            used[rc] = ch; grid[rc[0]][rc[1]] = ch
        ok.append((w, cells))
    gw = n_cols * cell
    x0 = cx - gw / 2
    # board
    c.setFillColor(Color(1, 1, 1, alpha=0.08))
    c.roundRect(x0 - 12, top - n_rows * cell - 12, gw + 24, n_rows * cell + 24, 18, stroke=0, fill=1)
    # capsules behind words
    for k, (w, cells) in enumerate(ok):
        (r1, c1), (r2, c2) = cells[0], cells[-1]
        xa, ya = x0 + c1 * cell + cell / 2, top - r1 * cell - cell / 2
        xb, yb = x0 + c2 * cell + cell / 2, top - r2 * cell - cell / 2
        c.saveState(); c.setLineCap(1); c.setLineWidth(cell * 0.86)
        c.setStrokeColor(POP[k % len(POP)]); c.line(xa, ya, xb, yb); c.restoreState()
    hit = {rc for _, cells in ok for rc in cells}
    for r in range(n_rows):
        for col in range(n_cols):
            x, y = x0 + col * cell + cell / 2, top - r * cell - cell / 2
            if (r, col) not in hit:
                c.setFillColor(Color(1, 1, 1, alpha=0.92))
                c.roundRect(x - cell * 0.4, y - cell * 0.4, cell * 0.8, cell * 0.8, 6, stroke=0, fill=1)
            c.setFillColor(INK)
            c.setFont("Head", cell * 0.5)
            c.drawCentredString(x, y - cell * 0.18, grid[r][col])
    return top - n_rows * cell - 12


def build(out):
    c = canvas.Canvas(out, pagesize=(W, H), initialFontName="Body")
    c.setTitle("Black History Word Search for Kids Vol 1 - Cover")
    sky(c, 0, W, 3)
    fx0 = BLEED + TRIM_W + SPINE
    fcx = fx0 + TRIM_W / 2
    tw = TRIM_W - 2 * SAFE
    top = H - BLEED - SAFE

    # ---------- FRONT ----------
    for (dx, dy, r, col) in [(-3.6, -3.0, 9, GOLD), (3.6, -3.4, 7, POP[1]), (-3.6, -6.9, 6, POP[0]), (3.6, -7.3, 9, POP[2])]:
        star(c, fcx + dx * inch, top + dy * inch, r, col)
    centered(c, "BLACK HISTORY", "Head", 60, fcx, top - 0.75 * inch, white, tw)
    centered(c, "WORD SEARCH", "Head", 60, fcx, top - 1.5 * inch, GOLD, tw)
    # FOR KIDS badge
    bw, bh = 2.6 * inch, 0.62 * inch
    c.setFillColor(POP[0]); c.roundRect(fcx - bw / 2, top - 2.38 * inch, bw, bh, bh / 2, stroke=0, fill=1)
    centered(c, "FOR KIDS", "Head", 30, fcx, top - 2.2 * inch, white)
    bottom_of_grid = tile_grid(c, fcx, top - 2.75 * inch, 9, 7, 0.7 * inch)
    centered(c, "40 Puzzles of Heroes, Inventors, Artists and Athletes", "BodyMed", 20, fcx,
             bottom_of_grid - 0.5 * inch, white, tw)
    centered(c, "AGES 8 TO 12  |  FUN FACT ON EVERY PAGE  |  ANSWERS INCLUDED", "BodyMed", 12.5, fcx,
             bottom_of_grid - 0.85 * inch, GOLD, tw)
    lw = 0.34 * inch
    c.drawImage("assets/logo_gold.png", fcx - lw / 2, BLEED + SAFE + 0.12 * inch, width=lw, height=lw * 741 / 801, mask="auto")
    centered(c, "NDCH GOLDEN COAST STUDIOS", "Head", 8, fcx, BLEED + SAFE - 0.02 * inch, white)

    # ---------- BACK ----------
    bcx = BLEED + TRIM_W / 2
    btw = TRIM_W - 2 * SAFE - 0.3 * inch
    y = top - 0.9 * inch
    centered(c, "MEET THE HEROES", "Head", 34, bcx, y, white, btw); y -= 0.55 * inch
    centered(c, "WHO MADE HISTORY", "Head", 34, bcx, y, GOLD, btw); y -= 0.8 * inch
    for line in ["Search for Harriet Tubman, Dr. Martin Luther King Jr., Ruby Bridges,",
                 "Mae Jemison, Jackie Robinson, Simone Biles and many more.",
                 "Every puzzle comes with a \"Did you know?\" fact, so kids learn",
                 "something new each time they find a word."]:
        centered(c, line, "Body", 16, bcx, y, white, btw); y -= 0.32 * inch
    y -= 0.3 * inch
    bx = BLEED + SAFE + 0.5 * inch
    c.setFont("BodyMed", 16)
    for k, b in enumerate(["40 puzzles on big, easy-to-read 12 by 12 grids",
                           "No backwards words, made for ages 8 to 12",
                           "A fun fact on every page",
                           "Answer keys for every puzzle",
                           "Great for Black History Month at home or school"]):
        star(c, bx, y + 6, 7, POP[k % len(POP)])
        c.setFillColor(white); c.drawString(bx + 18, y, b); y -= 0.42 * inch
    c.drawImage("assets/logo_gold.png", BLEED + SAFE + 0.15 * inch, BLEED + SAFE + 0.15 * inch,
                width=0.4 * inch, height=0.4 * inch * 741 / 801, mask="auto")
    c.setFillColor(white); c.setFont("Head", 8)
    c.drawString(BLEED + SAFE + 0.65 * inch, BLEED + SAFE + 0.27 * inch, "NDCH GOLDEN COAST STUDIOS")
    # bottom right of the back stays empty for KDP's barcode
    c.showPage(); c.save()


if __name__ == "__main__":
    build(sys.argv[1])
    print(f"ok {W / inch:.3f} x {H / inch:.3f} in, spine {SPINE / inch:.3f} in")
