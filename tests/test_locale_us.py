import sys
from pathlib import Path
from unittest.mock import MagicMock, patch
import json

sys.path.insert(0, str(Path(__file__).parent.parent / "youtube"))

import generate_script as gs  # noqa: E402
import trending_topics  # noqa: E402
from locale_us import US_AUDIENCE_RULES, find_non_us_markers  # noqa: E402


def test_flags_the_uk_videos_that_shipped():
    assert find_non_us_markers({"title_a": "How UK CPIH Measures Inflation"}) == ["UK", "CPIH"]
    assert "£" in find_non_us_markers({"title_a": "The £105 Cost Hidden in a UK Energy Bill"})
    assert find_non_us_markers({"broll_queries": ["UK dual fuel energy bill"]}) == ["UK"]
    assert find_non_us_markers("Put it in a Stocks and Shares ISA") == ["ISA"]


def test_us_content_passes():
    clean = {
        "title_a": "How the BLS Measures CPI Inflation",
        "script": "A $100 bill buys less every year. Your 401(k) and IRA fight that. Ukraine and the Fed.",
        "tags": ["inflation", "cpi"], "broll_queries": ["grocery receipt close up"],
        "description": "British craftsmanship meets a $5,000 watch. Visit a museum.",
    }
    assert find_non_us_markers(clean) == []


def test_every_prompt_carries_the_us_rules():
    for prompt in (gs.SYSTEM_PROMPT_SHORT, gs.SYSTEM_PROMPT_LONG, gs.EDITOR_PROMPT_SHORT):
        assert US_AUDIENCE_RULES in prompt
    import longform
    assert US_AUDIENCE_RULES in longform.SYSTEM_PROMPT_LONGFORM
    assert US_AUDIENCE_RULES in longform.EXPAND_PROMPT
    longform.EXPAND_PROMPT.format(add=100)  # still formats cleanly


def test_trends_are_us_only():
    assert trending_topics.GEO_TARGETS == ["US"]


def _resp(obj):
    r = MagicMock()
    r.choices[0].message.content = json.dumps(obj)
    return r


def test_generate_script_retries_until_us_only(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "x")
    monkeypatch.setenv("SCRIPT_EDITOR", "off")
    monkeypatch.setattr(gs.time, "sleep", lambda *_: None)
    base = {"title_b": "b", "description": "d", "tags": [], "broll_queries": [], "script": "words here"}
    uk = {**base, "title_a": "How UK CPIH Measures Inflation"}
    us = {**base, "title_a": "How CPI Measures Inflation"}
    with patch.object(gs.openai, "OpenAI"), \
         patch.object(gs, "_create_script_completion", side_effect=[_resp(uk), _resp(us)]) as call:
        out = gs.generate_script({"niche": "finance"}, "hook", "inflation", [])
    assert out["title_a"] == "How CPI Measures Inflation"
    assert call.call_count == 2
