"""Lessons from the Dec 30, 2026 Gemini review, held in code so they can't quietly come back."""
import json
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "youtube"))

import clip_rules as cr  # noqa: E402
import longform as lf  # noqa: E402

PHONE = "Go to Transfer or Reset iPhone. She opens a PDF. Someone without access calls the front desk."


@pytest.mark.parametrize("name,said", [
    ("cardboard-boxes-on-the-floor-7205601", PHONE),
    ("a-person-taping-a-box-7205591", PHONE),
    ("close-up-video-of-a-person-using-calculator-7593891", PHONE),
    ("man-leaning-on-a-fence-and-waiting-5544507", PHONE),
    ("rotary-dial-phone-with-hand-dialing-indoors-36135749", PHONE),
    ("sleek-private-jet-exterior-with-blue-sky-28586474", "New York after dark. The jet has landed."),
])
def test_the_clips_gemini_flagged_are_refused(name, said):
    assert cr.clip_check(said)({"page_url": f"https://www.pexels.com/video/{name}/", "tags": ""})


@pytest.mark.parametrize("name,said", [
    ("hand-using-calculator", "Calculate what the fee costs you in a year."),
    ("cardboard-boxes", "Put the phone in the box they mailed you."),
    ("vintage-watch-closeup", "The watch was made in 1952."),
    ("city-at-sunrise", "She arrived at night and left at dawn."),
    ("yacht-at-sunset", "The crew costs more than the fuel."),
    ("old-fashioned-cocktail", "The bartender knows his order."),
])
def test_what_the_narration_talks_about_is_allowed(name, said):
    assert cr.mismatch(name, said) is None


def test_searches_drop_only_the_wrong_ones():
    assert cr.searches(["person holding phone", "calculator hand desk"], PHONE) == ["person holding phone"]


def test_settings_steps_need_a_graphic(monkeypatch):
    monkeypatch.setattr(lf, "TEACHES_GRAPHICS", True)
    text = "On an iPhone, open Settings, then General, and tap Erase."
    data = {"thumbnail_texts": ["WAIT"], "sections": [{"title": "A", "text": "Hi."}, {"title": "B", "text": text}]}
    assert "no graphic" in " ".join(lf.craft_problems(data))
    data["sections"][1]["graphics"] = [{"at": "open Settings", "title": "Erase", "rows": ["Settings", "General"], "kind": "path"}]
    assert lf.craft_problems(data) == []


def test_repair_keeps_only_a_better_version(monkeypatch):
    bad = {"thumbnail_texts": ["9 FEES"], "sections": [{"title": "A", "text": "Hi."}]}
    good = {"thumbnail_texts": ["9 FEES"], "sections": [{"title": "A", "text": "There are 9 of them."}]}
    asked = []
    monkeypatch.setattr(lf, "revise_script", lambda *a, fix=None, **k: asked.append(fix) or good)
    assert lf.repair(MagicMock(), bad, "t", "", {})["sections"] == good["sections"] and len(asked) == 1
    monkeypatch.setattr(lf, "revise_script", lambda *a, fix=None, **k: dict(bad))
    assert lf.repair(MagicMock(), bad, "t", "", {}) == bad


def test_the_rules_stay_wired_in():
    src = Path(lf.__file__).read_text(encoding="utf-8")
    for line in ("data = repair(", "accept=belongs", "clip_rules.searches(", 'entry["craft_notes"]',
                 "Fix before scheduling", "review_parts(final"):
        assert line in src, f"a lesson was unplugged: {line}"
    assert "review/part_" in (
        Path(lf.__file__).parent.parent / ".github/workflows/longform.yml").read_text(encoding="utf-8")
