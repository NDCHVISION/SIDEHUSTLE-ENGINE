"""Render one themed maze page (8.5 x 11) and its answer-key miniature."""
from reportlab.pdfgen import canvas
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import activities as A

F = "/usr/share/fonts/truetype/google-fonts/ofl/"
pdfmetrics.registerFont(TTFont("Head", F + "archivoblack/ArchivoBlack-Regular.ttf"))
pdfmetrics.registerFont(TTFont("Body", F + "firasans/FiraSans-Medium.ttf"))
W, H = 8.5 * inch, 11 * inch


def draw_maze(c, m, x0, y0, cell, line=3.2, path=None):
    rows, cols = m["rows"], m["cols"]
    c.setLineCap(1); c.setLineWidth(line)
    for (r, col), ws in m["walls"].items():
        x, y = x0 + col * cell, y0 + (rows - 1 - r) * cell


        if "N" in ws: c.line(x, y + cell, x + cell, y + cell)
        if "S" in ws: c.line(x, y, x + cell, y)
        if "W" in ws and (r, col) != m["start"]: c.line(x, y, x, y + cell)
        if "E" in ws and (r, col) != m["finish"]: c.line(x + cell, y, x + cell, y + cell)
    if path:
        c.setStrokeColorRGB(0.55, 0.55, 0.55); c.setLineWidth(line * 1.6)
        pts = [(x0 + col * cell + cell / 2, y0 + (rows - 1 - r) * cell + cell / 2) for r, col in path]
        pts = [(x0 - cell / 2, pts[0][1])] + pts + [(x0 + cols * cell + cell / 2, pts[-1][1])]
        p = c.beginPath(); p.moveTo(*pts[0])
        for q in pts[1:]: p.lineTo(*q)
        c.drawPath(p, stroke=1, fill=0); c.setStrokeColorRGB(0, 0, 0)


def maze_page(path_pdf, title, sub, start_label, finish_label, m, number):
    c = canvas.Canvas(path_pdf, pagesize=(W, H))
    c.setFont("Head", 30); c.drawCentredString(W / 2, H - 1.0 * inch, title)
    c.setFont("Body", 16); c.drawCentredString(W / 2, H - 1.4 * inch, sub)
    rows, cols = m["rows"], m["cols"]
    cell = min((W - 2.0 * inch) / cols, (H - 3.6 * inch) / rows)
    x0 = (W - cols * cell) / 2; y0 = 1.3 * inch
    draw_maze(c, m, x0, y0, cell)
    c.setFont("Head", 14)
    c.drawRightString(x0 - 8, y0 + (rows - 1) * cell + cell / 2 + 18, start_label)
    c.drawString(x0 + cols * cell + 8, y0 + cell / 2 - 26, finish_label)
    c.setFont("Body", 12); c.drawCentredString(W / 2, 0.7 * inch, f"MAZE {number}  |  Answer on page __")
    c.showPage(); c.save()


if __name__ == "__main__":
    m = A.make_good_maze(12, 10, 1)
    maze_page("/tmp/maze_sample.pdf", "Follow the North Star",
              "Help Harriet Tubman find the way to freedom.",
              "START", "FREEDOM", m, 1)
    print(len(A.verify_maze(m)), "cells on the route")
