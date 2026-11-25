"""Shorts title test: learn which title style reaches viewers, never stop exploring."""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "youtube"))

import title_test as tt  # noqa: E402


def _rows(arm, n, reached, channel="finance"):
    return [{"evaluated": True, "title_used": arm, "upload_channel": channel,
             "views": 30 if i < reached else 2} for i in range(n)]


def test_stats_skip_unknown_views_and_other_channels():
    rows = _rows("a", 3, 1) + [{"evaluated": True, "title_used": "b", "views": None},
                               {"evaluated": False, "title_used": "b", "views": 99}] + _rows("b", 2, 2, "tech")
    s = tt.arm_stats(rows, "finance")
    assert s["a"]["n"] == 3 and s["a"]["reached"] == 1 and s["b"]["n"] == 0


def test_fifty_fifty_until_enough_results():
    assert tt.b_share(tt.arm_stats(_rows("a", 5, 0) + _rows("b", 5, 5))) == 0.5


def test_leans_to_the_style_that_reaches_more_but_keeps_exploring():
    rows = _rows("a", 289, 11) + _rows("b", 258, 20)
    share = tt.b_share(tt.arm_stats(rows), random.Random(1))
    assert 0.5 < share <= 1 - tt.MIN_SHARE
    worse = tt.b_share(tt.arm_stats(_rows("a", 100, 40) + _rows("b", 100, 1)), random.Random(1))
    assert worse == tt.MIN_SHARE


def test_choose_arm_uses_the_share():
    rows = _rows("a", 100, 40) + _rows("b", 100, 1)
    picks = [tt.choose_arm(rows, rng=random.Random(i))[0] for i in range(200)]
    assert 20 <= picks.count("b") <= 70
