import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "youtube"))
import handmade_scripts as hs  # noqa: E402

NOW = datetime(2026, 12, 1, 18, 0, tzinfo=timezone.utc)  # Dec 1, Central
GOOD = {
    "for_date": "2026-12-01", "topic": "Tax credit vs deduction", "video_format_style": "the_math",
    "title_a": "A", "title_b": "B", "on_screen_hook": "Same $1,000, different value",
    "description": "d #Shorts", "script": "one two three four", "tags": ["x"], "broll_queries": ["a b"],
}


def _write(tmp_path, data):
    (tmp_path / "finance.json").write_text(json.dumps(data))


def test_no_file(tmp_path):
    assert hs.load_for_today("finance", NOW, tmp_path) is None


def test_today_file_is_used(tmp_path):
    _write(tmp_path, GOOD)
    got = hs.load_for_today("finance", NOW, tmp_path)
    data = hs.as_script_data(got)
    assert got["topic"] == "Tax credit vs deduction"
    assert data["word_count"] == 4 and data["affiliate"] == {} and data["on_screen_hook"]


def test_other_day_is_ignored(tmp_path):
    _write(tmp_path, {**GOOD, "for_date": "2026-11-30"})
    assert hs.load_for_today("finance", NOW, tmp_path) is None


def test_incomplete_file_fails_loudly(tmp_path):
    _write(tmp_path, {**GOOD, "script": ""})
    with pytest.raises(ValueError):
        hs.load_for_today("finance", NOW, tmp_path)


def test_non_us_content_fails(tmp_path):
    _write(tmp_path, {**GOOD, "script": "It costs £100 a month"})
    with pytest.raises(ValueError):
        hs.load_for_today("finance", NOW, tmp_path)
