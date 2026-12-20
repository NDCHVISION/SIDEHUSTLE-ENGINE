import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "engine"))
from reportlab.pdfgen import canvas
import quality_gate as q


def _pdf(path, cover_old):
    c = canvas.Canvas(path, pagesize=(612, 792))
    c.setFont("Helvetica", 14)
    c.drawString(72, 700, "Answers start on page 57.")
    if cover_old:  # the Dec 19 mistake: a white box over old text, new text on top
        c.setFillColorRGB(1, 1, 1); c.rect(60, 690, 400, 30, stroke=0, fill=1); c.setFillColorRGB(0, 0, 0)
        c.drawString(72, 700, "Answers start on page 85.")
    c.showPage(); c.save()
    return path


def test_covered_text_holds(tmp_path):
    rep = q.Report("t")
    q.check_hidden_text(q.bbox_pages(_pdf(str(tmp_path / "a.pdf"), True)), rep)
    assert any("hidden or overlapping text" in h for h in rep.holds)


def test_clean_page_passes(tmp_path):
    rep = q.Report("t")
    q.check_hidden_text(q.bbox_pages(_pdf(str(tmp_path / "b.pdf"), False)), rep)
    assert not rep.holds


def test_copyright_symbol_is_read(tmp_path):
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    path = str(tmp_path / "c.pdf")
    c = canvas.Canvas(path, pagesize=(612, 792)); c.setFont("Helvetica", 10)
    c.drawString(72, 100, "Copyright \u00a9 2027 NDCH Golden Studios. All rights reserved."); c.showPage(); c.save()
    rep = q.Report("t")
    q.check_front_matter(q.bbox_pages(path), {"first_published": "2027-01-05"}, rep)
    assert any("copyright year 2027 matches" in ok for ok in rep.passes), (rep.passes, rep.holds)
