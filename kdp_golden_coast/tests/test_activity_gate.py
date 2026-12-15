import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "engine"))
from reportlab.pdfgen import canvas
import quality_gate as q


def _pdf(path, inked):
    c = canvas.Canvas(path, pagesize=(612, 792))
    for ink in inked:
        if ink:
            c.drawString(300, 400, "x")
        c.showPage()
    c.save()
    return path


def _run(tmp_path, inked, coloring_pages, fmt="kdp_paperback"):
    pdf = _pdf(str(tmp_path / "b.pdf"), inked)
    rep = q.Report("t")
    m = {"activity_book": {"themes_module": "themes_bh_activity", "units": 20, "coloring_pages": coloring_pages}}
    q.check_activity_book(pdf, m, rep, fmt)
    return rep


def test_real_content_passes_and_blank_backs_pass(tmp_path):
    rep = _run(tmp_path, [1, 1, 0, 1, 0], [2, 4])
    assert not rep.holds, rep.holds


def test_ink_behind_coloring_page_holds(tmp_path):
    rep = _run(tmp_path, [1, 1, 1, 1, 0], [2, 4])
    assert any("blank backs" in h for h in rep.holds)


def test_printable_skips_blank_back_rule(tmp_path):
    rep = _run(tmp_path, [1, 1, 1], [2], fmt="printable")
    assert not rep.holds


def test_wrong_unit_count_holds(tmp_path):
    pdf = _pdf(str(tmp_path / "b.pdf"), [1])
    rep = q.Report("t")
    q.check_activity_book(pdf, {"activity_book": {"themes_module": "themes_bh_activity", "units": 19}}, rep, "printable")
    assert any("hero units" in h for h in rep.holds)
