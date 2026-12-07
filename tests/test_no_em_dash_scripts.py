"""Scripts, titles and hooks never carry em or en dashes (they burn into captions)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "youtube"))

from generate_script import _no_dashes, strip_em_dashes  # noqa: E402


def test_dash_becomes_comma():
    assert strip_em_dashes("It looks like a DATE—BUT a normal one.") == "It looks like a DATE, BUT a normal one."
    assert strip_em_dashes("A — B") == "A, B"


def test_number_ranges_read_as_to():
    assert strip_em_dashes("pay 4–5% APY") == "pay 4 to 5% APY"
    assert strip_em_dashes("$5–$10 a month") == "$5 to $10 a month"


def test_no_stray_punctuation():
    assert strip_em_dashes("Wait—.") == "Wait."
    assert strip_em_dashes("—Start here") == "Start here"


def test_all_text_fields_cleaned_and_hyphens_kept():
    out = _no_dashes({
        "title_a": "Tap to Pay—Safe?", "title_b": "Wi-Fi – risks",
        "on_screen_hook": "STOP—READ", "description": "a—b",
        "script": "one—two", "tags": ["x—y"],
    })
    for key in ("title_a", "title_b", "on_screen_hook", "description", "script"):
        assert "—" not in out[key] and "–" not in out[key]
    assert out["title_b"] == "Wi-Fi, risks"
