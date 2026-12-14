"""The gate must catch the problems competitors get bad reviews for."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "engine"))
import quality_gate as qg

GRID = ["CATX", "XDOG", "XXXX", "XXXX"]


def test_word_found_once():
    assert qg.count_hits(GRID, "CAT") == [(0, 1)]


def test_missing_word_is_caught():
    assert qg.count_hits(GRID, "COW") == []


def test_duplicate_word_is_caught():
    assert len(qg.count_hits(["CATX", "CATX", "XXXX", "XXXX"], "CAT")) == 2


def test_backwards_word_is_seen_as_backwards():
    assert qg.count_hits(["TACX", "XXXX", "XXXX", "XXXX"], "CAT") == [(0, -1)]


def test_bingo_duplicates_and_small_pool_hold():
    r = qg.Report("bingo")
    qg.check_bingo([[1, 2], [1, 2]], list(range(30)), r)
    assert len(r.holds) == 2


def test_listing_without_digital_download_or_ai_note_holds():
    r = qg.Report("listing")
    m = {"format": "printable", "uses_ai": True,
         "listing": {"title": "Word search", "description": "Fun puzzles", "photos": ["a"]}}
    qg.check_listing(m, r)
    assert any("digital download" in h for h in r.holds)
    assert any("AI" in h for h in r.holds)
    assert any("photos" in h for h in r.holds)


# Rules from the Dec 12, 2026 post-publication audit (QUALITY_RULES.md).
THEMES_DUBOIS = [("Leaders", [("DUBOIS", "DUBOIS"), ("PARKS", "PARKS")])]


def test_conventional_spelling_holds_for_a_new_edition():
    r = qg.Report("spelling")
    qg.check_vocabulary(THEMES_DUBOIS, {}, r)
    assert any("DU BOIS" in h for h in r.holds)


def test_locked_edition_exemption_only_before_the_rule_date():
    old = {"locked_edition": {"published": "2026-12-09", "exempt": ["conventional_spelling"]}}
    new = {"locked_edition": {"published": "2027-01-15", "exempt": ["conventional_spelling"]}}
    r1, r2 = qg.Report("old"), qg.Report("new")
    qg.check_vocabulary(THEMES_DUBOIS, old, r1)
    qg.check_vocabulary(THEMES_DUBOIS, new, r2)
    assert not r1.holds and r1.warns
    assert any("not valid" in h for h in r2.holds)


def test_copyright_year_and_editorial_review_required():
    pages = [(612, 792, [(0, 0, 1, 1, "Copyright"), (0, 0, 1, 1, "2027")])]
    r = qg.Report("front")
    qg.check_front_matter(pages, {"first_published": "2026-12-20"}, r)
    assert any("copyright says 2027" in h for h in r.holds)
    assert any("editorial review" in h for h in r.holds)
    r2 = qg.Report("front ok")
    qg.check_front_matter(pages, {"first_published": "2027-02-01",
                                  "editorial_review": {"by": "editor", "date": "2027-01-30"}}, r2)
    assert not r2.holds


def _bundle(tmp_path, comps, total, photos=4):
    import json
    prod = os.path.join(os.path.dirname(__file__), "..", "products")
    m = {"name": "test bundle", "format": "bundle",
         "components": [os.path.relpath(os.path.join(prod, c), tmp_path) for c in comps],
         "total_pages": total, "uses_ai": True,
         "listing": {"title": "Test Bundle, Large Print, PDF",
                     "description": "Made with AI tools, then checked. US Letter (8.5 x 11 in). This is a digital download.",
                     "photos": ["p.jpg"] * photos}}
    p = tmp_path / "b.json"; p.write_text(json.dumps(m)); return str(p)


def test_bundle_passes_when_components_pass(tmp_path):
    assert qg.gate(_bundle(tmp_path, ["etsy-bh-adult-printable.json", "etsy-bh-kids-printable.json"], 156))


def test_bundle_holds_on_wrong_page_total(tmp_path):
    assert not qg.gate(_bundle(tmp_path, ["etsy-bh-adult-printable.json", "etsy-bh-kids-printable.json"], 150))


def test_bundle_holds_with_one_component(tmp_path):
    assert not qg.gate(_bundle(tmp_path, ["etsy-bh-kids-printable.json"], 53))
