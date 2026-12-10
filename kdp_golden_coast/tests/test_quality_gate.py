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
