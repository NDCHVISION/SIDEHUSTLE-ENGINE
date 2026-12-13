"""Kids' Black History word search (ages 8-12): 8.5 x 11 interior, 12x12 grids, fact line per puzzle."""
import sys
from reportlab.lib.units import inch
from reportlab.lib.colors import Color, black
from reportlab.pdfbase import pdfmetrics

import build_book as bb
from build_book import Book, text_page, solutions_pages, W, H, TOP, BOTTOM
from wordsearch import generate, verify, PuzzleError

KIDS_DIRS = [(0, 1), (1, 0), (1, 1)]   # right, down, diagonal down-right; never backwards
SIZE, CELL, GRID_PT, LIST_PT = 12, 36, 22, 16
FACT_BG = Color(0.93, 0.93, 0.93)


def wrap(text, font, size, width):
    lines, cur = [], ""
    for word in text.split():
        trial = (cur + " " + word).strip()
        if pdfmetrics.stringWidth(trial, font, size) <= width:
            cur = trial
        else:
            lines.append(cur); cur = word
    return lines + [cur]


def puzzle_page(b, num, title, p, words, fact):
    c = b.c
    left, right = b.frame()
    cx = (left + right) / 2
    c.setFont("Body", 11)
    c.drawString(left, H - TOP - 2, "Name: ______________________")
    c.drawRightString(right, H - TOP - 2, f"PUZZLE {num}")
    size = 26
    while pdfmetrics.stringWidth(title, "Head", size) > right - left and size > 16:
        size -= 1
    c.setFont("Head", size)
    c.drawCentredString(cx, H - TOP - 40, title)

    # fact box
    bw = right - left
    lines = wrap("Did you know? " + fact, "BodyMed", 13, bw - 28)
    bh = 16 * len(lines) + 14
    by = H - TOP - 58 - bh
    c.setFillColor(FACT_BG); c.roundRect(left, by, bw, bh, 8, stroke=0, fill=1)
    c.setFillColor(black)
    y = by + bh - 20
    for i, ln in enumerate(lines):
        if i == 0:
            c.setFont("Head", 13); c.drawString(left + 14, y, "Did you know?")
            off = pdfmetrics.stringWidth("Did you know? ", "Head", 13)
            c.setFont("BodyMed", 13); c.drawString(left + 14 + off, y, ln[len("Did you know? "):])
        else:
            c.setFont("BodyMed", 13); c.drawString(left + 14, y, ln)
        y -= 16

    gw = CELL * SIZE
    gx, gtop = cx - gw / 2, by - 22
    c.setLineWidth(1.6)
    c.roundRect(gx - 8, gtop - gw - 8, gw + 16, gw + 16, 10)
    c.setFont("Grid", GRID_PT)
    for r in range(SIZE):
        for col in range(SIZE):
            c.drawCentredString(gx + col * CELL + CELL / 2, gtop - r * CELL - CELL / 2 - GRID_PT * 0.35, p["grid"][r][col])

    words = sorted(words, key=lambda d: d.replace(" ", ""))
    cols = 3
    rows = -(-len(words) // cols)
    colw = gw / cols
    y0 = gtop - gw - 40
    c.setFont("BodyMed", LIST_PT)
    for i, w in enumerate(words):
        col, row = divmod(i, rows)
        x, y = gx + col * colw, y0 - row * (LIST_PT + 10)
        c.setLineWidth(1); c.rect(x, y - 1, 11, 11)
        c.drawString(x + 18, y, w)
    if y0 - (rows - 1) * (LIST_PT + 10) < BOTTOM + 10:
        raise PuzzleError(f"word list for '{title}' runs into the bottom margin")
    b.finish_page()


def build(path, themes, seed=4100):
    b = Book(path, "Black History Word Search for Kids")
    text_page(b, [("Head", 32, "BLACK HISTORY", 44), ("Head", 32, "WORD SEARCH FOR KIDS", 46),
                  ("BodyMed", 18, "40 Puzzles of Heroes, Inventors, Artists and Athletes", 30),
                  ("Body", 15, "Ages 8 to 12", 230),
                  ("IMG", 80, "assets/logo_black.png", 26),
                  ("Head", 16, "NDCH GOLDEN STUDIOS", 0)])
    text_page(b, [("Body", 11, f"Copyright {bb.COPYRIGHT_YEAR} NDCH Golden Studios. All rights reserved.", 18),
                  ("Body", 11, "No part of this book may be reproduced without written permission,", 16),
                  ("Body", 11, "except that teachers may copy single pages for their own classroom.", 0)])
    text_page(b, [("Head", 24, "HOW TO PLAY", 44),
                  ("Body", 16, "Find every word from the list hidden in the grid.", 26),
                  ("Body", 16, "Words go left to right, top to bottom,", 26),
                  ("Body", 16, "or diagonally down to the right. Never backwards!", 26),
                  ("Body", 16, "Names with spaces are hidden without the spaces.", 26),
                  ("Body", 16, "Check the box next to each word you find.", 26),
                  ("Body", 16, "Read the \"Did you know?\" fact on every page.", 26),
                  ("Body", 16, "Answers are at the back of the book.", 0)])
    solved = []
    for i, (title, entries, fact) in enumerate(themes, 1):
        display = [d for d, _ in entries]
        p = generate(display, size=SIZE, dirs=KIDS_DIRS, seed=seed + i)
        problems = verify(p)
        if problems:
            raise PuzzleError(f"{title}: {problems}")
        puzzle_page(b, i, title, p, display, fact)
        solved.append((i, title, p))
    solutions_pages(b, solved)
    b.c.save()
    return b.page, solved


if __name__ == "__main__":
    from themes_bh_kids import THEMES
    out = sys.argv[1] if len(sys.argv) > 1 else "kids_sample.pdf"
    pages, solved = build(out, THEMES)
    print(f"{pages} pages written to {out}; {len(solved)} puzzles verified")
