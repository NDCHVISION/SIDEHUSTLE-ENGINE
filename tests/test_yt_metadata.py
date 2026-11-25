"""Metadata cleaning so YouTube never rejects an upload over its title, description or tags."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "youtube"))

import yt_metadata as md  # noqa: E402


def test_title_keeps_shorts_tag_when_long():
    t = md.clean_title("Why your savings account is quietly losing money every single year and what to do about it now ok")
    assert len(t) <= 100 and t.endswith(" #Shorts")


def test_title_strips_angle_brackets_and_keeps_existing_tag():
    assert md.clean_title("Cash <vs> credit #Shorts") == "Cash vs credit #Shorts"
    assert md.clean_title("Cash vs credit", is_short=False) == "Cash vs credit"


def test_tags_cleaned_deduped_and_within_budget():
    tags = ["#Finance", "finance", "money <tips>", "a,b", "", None] + [f"long tag number {i}" for i in range(60)]
    out = md.clean_tags(tags)
    assert out[:4] == ["Finance", "money tips", "a b", "long tag number 0"]
    cost = sum(len(t) + (2 if " " in t else 0) for t in out) + len(out) - 1
    assert cost <= md.TAGS_MAX_CHARS
    assert all("#" not in t and "<" not in t and "," not in t for t in out)


def test_tags_accept_comma_string_and_none():
    assert md.clean_tags("a, b ,a") == ["a", "b"]
    assert md.clean_tags(None) == []


def test_description_capped_in_bytes():
    d = md.clean_description("é" * 4000 + "<b>")
    assert len(d.encode()) <= md.DESCRIPTION_MAX_BYTES and "<" not in d


def test_hook_card_prefers_short_on_screen_hook():
    assert md.hook_card_text("Your savings are shrinking", "Why savings lose value #Shorts") == "Your savings are shrinking"
    long = "This is a very long hook that nobody could read in two seconds flat"
    assert md.hook_card_text(long, "Savings lose value #Shorts") == "Savings lose value"
    assert md.hook_card_text(None, "Cash vs credit #Shorts #money") == "Cash vs credit"
