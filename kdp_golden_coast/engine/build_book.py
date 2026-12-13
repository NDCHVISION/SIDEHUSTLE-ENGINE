"""Builds a KDP-ready 8.5 x 11 in interior (no bleed) for a large-print word search book."""
import os
import sys
from reportlab.pdfgen import canvas
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import Color, black

from wordsearch import generate, verify, PuzzleError

F = "/usr/share/fonts/truetype/google-fonts/ofl/"
pdfmetrics.registerFont(TTFont("Head", F + "archivoblack/ArchivoBlack-Regular.ttf"))
pdfmetrics.registerFont(TTFont("Grid", F + "firasans/FiraSans-SemiBold.ttf"))
pdfmetrics.registerFont(TTFont("Body", F + "firasans/FiraSans-Regular.ttf"))
pdfmetrics.registerFont(TTFont("BodyMed", F + "firasans/FiraSans-Medium.ttf"))

W, H = float(os.environ.get("TRIM_W", "8.5")) * inch, 11 * inch
# Copyright year = the year the edition is first published (Dec 12, 2026 audit). Vol 1 used 2027.
COPYRIGHT_YEAR = os.environ.get("COPYRIGHT_YEAR", str(__import__("datetime").date.today().year))
INSIDE, OUTSIDE, TOP, BOTTOM = 0.75 * inch, 0.5 * inch, 0.6 * inch, 0.6 * inch
GRID_PT, LIST_PT = 20, 16           # large print: grid letters 20 pt, word list 16 pt
CAPSULE = Color(0.15, 0.15, 0.15, alpha=0.9)


class Book:
    def __init__(self, path, title):
        self.c = canvas.Canvas(path, pagesize=(W, H), initialFontName="Body", initialFontSize=11)
        self.c.setTitle(title)
        self.page = 0

    def frame(self):
        """Left/right edges for the current page (mirror margins: odd pages are right-hand)."""
        right_hand = (self.page + 1) % 2 == 1
        left = INSIDE if right_hand else OUTSIDE
        right = W - (OUTSIDE if right_hand else INSIDE)
        return left, right

    def finish_page(self, number=True):
        if number:
            self.c.setFont("Body", 11)
            self.c.drawCentredString(W / 2, BOTTOM - 0.25 * inch, str(self.page + 1))
        self.c.showPage()
        self.page += 1


def text_page(b, lines):
    left, right = b.frame()
    y = H - TOP - 1.6 * inch
    for font, size, txt, gap in lines:
        if font == "IMG":
            b.c.drawImage(txt, (left + right) / 2 - size / 2, y - size, width=size, height=size * 741 / 801, mask="auto")
            y -= size + gap
            continue
        while pdfmetrics.stringWidth(txt, font, size) > (right - left) and size > 8:
            size -= 1
        b.c.setFont(font, size)
        b.c.drawCentredString((left + right) / 2, y, txt)
        y -= gap
    b.finish_page(number=False)


def puzzle_page(b, num, title, puzzle, display):
    c = b.c
    left, right = b.frame()
    cx = (left + right) / 2
    c.setFont("Body", 13)
    c.drawCentredString(cx, H - TOP - 4, f"PUZZLE {num}")
    c.setFont("Head", 24)
    c.drawCentredString(cx, H - TOP - 34, title)

    n = puzzle["size"]
    cell = min((right - left) / n, 31)
    gw = cell * n
    gx, gy_top = cx - gw / 2, H - TOP - 58
    c.setLineWidth(1.4)
    c.roundRect(gx - 8, gy_top - gw - 8, gw + 16, gw + 16, 10)
    c.setFont("Grid", GRID_PT)
    for r in range(n):
        for col in range(n):
            x = gx + col * cell + cell / 2
            y = gy_top - r * cell - cell / 2 - GRID_PT * 0.35
            c.drawCentredString(x, y, puzzle["grid"][r][col])

    # word list, 3 columns, sorted alphabetically
    words = sorted(display, key=lambda d: d.replace(" ", ""))
    cols = 3
    rows = -(-len(words) // cols)
    colw = gw / cols
    y0 = gy_top - gw - 40
    c.setFont("BodyMed", LIST_PT)
    for i, w in enumerate(words):
        col, row = divmod(i, rows)
        c.drawString(gx + col * colw + 6, y0 - row * (LIST_PT + 9), w)
    if y0 - (rows - 1) * (LIST_PT + 9) < BOTTOM + 10:
        raise PuzzleError(f"word list for '{title}' runs into the bottom margin")
    b.finish_page()


def solution_block(c, x, y_top, size_pt, num, title, puzzle, letter_scale=0.62):
    n = puzzle["size"]
    cell = size_pt / n
    c.setFont("BodyMed", 12)
    c.drawString(x, y_top + 8, f"{num}. {title}")
    c.setStrokeColor(CAPSULE)
    c.setLineWidth(cell * 0.08)
    for w, (r, col, dr, dc) in puzzle["placements"].items():
        x1 = x + col * cell + cell / 2
        y1 = y_top - r * cell - cell / 2
        x2 = x + (col + dc * (len(w) - 1)) * cell + cell / 2
        y2 = y_top - (r + dr * (len(w) - 1)) * cell - cell / 2
        # capsule: thick translucent line with round caps around the word
        c.saveState()
        c.setLineCap(1)
        c.setLineWidth(cell * 0.78)
        c.setStrokeColor(Color(0.6, 0.6, 0.6, alpha=0.28))
        c.line(x1, y1, x2, y2)
        c.restoreState()
    c.setStrokeColor(black)
    hit = set()
    for w, (r, col, dr, dc) in puzzle["placements"].items():
        for i in range(len(w)):
            hit.add((r + dr * i, col + dc * i))
    for r in range(n):
        for col in range(n):
            on = (r, col) in hit
            c.setFillColor(black if on else Color(0.72, 0.72, 0.72))
            c.setFont("Grid" if on else "Body", cell * letter_scale)
            c.drawCentredString(x + col * cell + cell / 2, y_top - r * cell - cell * 0.72, puzzle["grid"][r][col])
    c.setFillColor(black)


def solutions_pages(b, solved):
    """Answer key. Default 2 per page so answer letters stay >= 14 pt (large-print rule, Dec 12, 2026 audit).
    SOLUTIONS_PER_PAGE=4 rebuilds the Vol 1 edition exactly as published."""
    per_page = int(os.environ.get("SOLUTIONS_PER_PAGE", "2"))
    for start in range(0, len(solved), per_page):
        left, right = b.frame()
        c = b.c
        if start == 0:
            c.setFont("Head", 24)
            c.drawCentredString((left + right) / 2, H - TOP - 20, "SOLUTIONS")
        if per_page == 4:
            size = (right - left - 0.5 * inch) / 2
            for k, (num, title, p) in enumerate(solved[start:start + per_page]):
                col, row = k % 2, k // 2
                x = left + col * (size + 0.5 * inch)
                y_top = H - TOP - 70 - row * (size + 0.75 * inch)
                solution_block(c, x, y_top, size, num, title, p)
        else:
            avail = H - TOP - BOTTOM - 70 - 0.6 * inch
            size = min(right - left, (avail - 0.5 * inch) / 2)
            x = (left + right) / 2 - size / 2
            for k, (num, title, p) in enumerate(solved[start:start + per_page]):
                y_top = H - TOP - 70 - k * (size + 0.5 * inch)
                solution_block(c, x, y_top, size, num, title, p, letter_scale=0.8)
        b.finish_page()


def build(path, book_title, subtitle, themes, seed=2027):
    b = Book(path, book_title)
    text_page(b, [("Head", 34, book_title.upper(), 48), ("BodyMed", 20, subtitle, 40),
                  ("Body", 16, "Large Print Edition", 250),
                  ("IMG", 80, "assets/logo_black.png", 26),
                  ("Head", 16, "NDCH GOLDEN STUDIOS", 0)])
    text_page(b, [("Body", 11, f"Copyright {COPYRIGHT_YEAR} NDCH Golden Studios. All rights reserved.", 18),
                  ("Body", 11, "No part of this book may be reproduced without written permission,", 16),
                  ("Body", 11, "except for brief quotations in reviews.", 0)])
    text_page(b, [("Head", 22, "HOW TO PLAY", 44),
                  ("Body", 16, "Find every word from the list hidden in the grid.", 26),
                  ("Body", 16, "Words read left to right, top to bottom,", 26),
                  ("Body", 16, "or diagonally. No backwards words.", 26),
                  ("Body", 16, "Names with spaces are hidden without the spaces.", 26),
                  ("Body", 16, "Solutions are at the back of the book.", 0)])
    solved = []
    for i, (title, entries) in enumerate(themes, 1):
        display = [d for d, _ in entries]
        p = generate(display, size=15, seed=seed + i)
        problems = verify(p)
        if problems:
            raise PuzzleError(f"{title}: {problems}")
        puzzle_page(b, i, title, p, display)
        solved.append((i, title, p))
    solutions_pages(b, solved)
    b.c.save()
    return b.page, solved


if __name__ == "__main__":
    from themes_bh_v2 import THEMES
    out = sys.argv[1] if len(sys.argv) > 1 else "sample.pdf"
    pages, solved = build(out, "Black History Word Search",
                          "Inventors, Healers, Leaders and Legacies", THEMES)
    print(f"{pages} pages written to {out}; {len(solved)} puzzles verified")
