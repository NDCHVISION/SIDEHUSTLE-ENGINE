"""Finance Shorts test: one mid-video open loop, every other day."""
import sys
from datetime import date, timedelta
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "youtube"))

import generate_script as gs  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def _cfg(ch):
    return yaml.safe_load((ROOT / f"youtube/channels/{ch}.yaml").read_text(encoding="utf-8"))


def test_only_finance_is_in_the_test():
    days = [date(2026, 12, 24) + timedelta(days=i) for i in range(20)]
    finance = [gs.short_script_structure(_cfg("finance"), d) for d in days]
    assert finance.count("open_loop") == finance.count("classic") == 10
    assert all(a != b for a, b in zip(finance, finance[1:]))
    for ch in ("tech", "luxury"):
        assert {gs.short_script_structure(_cfg(ch), d) for d in days} == {"classic"}


def test_without_alternation_it_is_always_on():
    assert gs.short_script_structure({"script_structure": "open_loop"}) == "open_loop"


def test_classic_prompts_are_unchanged():
    for prompt in (gs.SYSTEM_PROMPT_SHORT, gs.EDITOR_PROMPT_SHORT):
        assert gs.with_structure(prompt, "classic") == prompt


def test_writer_prompt_gets_one_loop_and_keeps_the_rest():
    p = gs.with_structure(gs.SYSTEM_PROMPT_SHORT, "open_loop")
    order = ["1. HOOK", "VALUE, PART ONE", "OPEN LOOP (one", "VALUE, PART TWO",
             "3. SOFT CTA", "4. LOOP LINE", "STYLE:"]
    spots = [p.index(x) for x in order]
    assert spots == sorted(spots)
    assert "VALUE DELIVERY" not in p
    assert "70–90 words total" in p


def test_editor_protects_the_loop():
    p = gs.with_structure(gs.EDITOR_PROMPT_SHORT, "open_loop")
    assert p.index("Mid-video open loop") < p.index("7. Loop:")


def test_works_with_a_longer_word_target():
    p = gs.with_structure(gs.with_word_target(gs.SYSTEM_PROMPT_SHORT, 100, 120), "open_loop")
    assert "100–120 words total" in p and "OPEN LOOP (one" in p
