import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "engine"))
import pytest
from activities import verify_fact_box, ActivityError, make_scramble, verify_scramble
from themes_bh_activity import HEROES, MATCHES

def test_twenty_heroes_unique():
    names = [h["name"] for h in HEROES]
    assert len(names) == 20 and len(set(names)) == 20

@pytest.mark.parametrize("h", HEROES, ids=lambda h: h["name"])
def test_fact_box_reading_level(h):
    verify_fact_box(h["meet"] + " " + h["did_you_know"])

@pytest.mark.parametrize("h", HEROES, ids=lambda h: h["name"])
def test_every_hero_has_sources(h):
    assert h["sources"] and all(s.startswith("https://") for s in h["sources"])

def test_no_em_dashes_in_copy():
    for h in HEROES:
        for k in ("meet", "did_you_know"):
            assert "—" not in h[k] and "–" not in h[k], h["name"]

def test_match_people_are_in_book():
    names = {h["name"] for h in HEROES}
    for pairs in MATCHES.values():
        assert len(pairs) == 5
        for person, _ in pairs:
            assert person in names

def test_hard_text_holds():
    with pytest.raises(ActivityError):
        verify_fact_box("The jurisprudential ramifications of constitutional adjudication were extraordinarily consequential for institutional desegregation.")

@pytest.mark.parametrize("h", [h for h in HEROES if h["puzzle"] == "scramble"], ids=lambda h: h["name"])
def test_scrambles_solve(h):
    words = h["words"].split("|")
    sc = make_scramble(words, seed=len(h["name"]))
    verify_scramble(sc)
