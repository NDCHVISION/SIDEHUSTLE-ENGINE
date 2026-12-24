"""Luxury voice test (Dec 7, 2026) and 7-day view snapshots."""
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

import ab_test
import variety

ROOT = Path(__file__).parent.parent


def _h(*titles):
    return [{"title_a": t} for t in titles]


def test_allowed_word_usable_when_recent_titles_clean():
    assert variety.title_words_allowed_now(["secret", "secrets"], _h("A", "B", "C", "D")) == ["secret", "secrets"]


def test_allowed_word_capped_by_recent_use():
    hist = _h("X", "The Secret Rule of Old Money", "Y")
    assert variety.title_words_allowed_now(["secret", "secrets"], hist) == []
    # outside the window it frees up again
    old = _h("A", "B", "C", "D", "The Secret Rule of Old Money")
    assert variety.title_words_allowed_now(["secret"], old) == ["secret"]


def test_cap_reads_the_title_that_actually_ran():
    hist = [{"title_a": "Plain Title", "title_b": "Billionaire Secrets", "title_used": "b"}]
    assert variety.title_words_allowed_now(["secrets"], hist) == []


def test_only_banned_words_can_be_opted_into():
    assert variety.title_words_allowed_now(["luxury", "secret"], []) == ["secret"]
    assert variety.title_words_allowed_now([], []) == []


def test_guidance_lifts_only_the_allowed_word():
    g = variety.build_style_guidance("myth_vs_fact", [], allowed_title_words=["secret"])
    assert '"shocking"' in g
    banned_part = g.split("TITLES:")[1].split("Vary title")[0]
    assert '"secret"' not in banned_part and '"secrets"' in banned_part
    assert "TITLES MAY USE" in g


def test_guidance_default_still_bans_secret():
    g = variety.build_style_guidance("myth_vs_fact", [])
    assert '"secret"' in g and "TITLES MAY USE" not in g


def test_only_luxury_opts_in():
    for ch in ("finance", "tech", "luxury"):
        cfg = yaml.safe_load((ROOT / "youtube" / "channels" / f"{ch}.yaml").read_text())
        if ch == "luxury":
            assert cfg["title_words_allowed"] == ["secret", "secrets"]
            assert cfg["editor_keeps_voice"] is True
            assert "never lecture" in cfg["point_of_view"]
        else:
            assert not cfg.get("title_words_allowed")
            assert bool(cfg.get("editor_keeps_voice")) is (ch == "finance")     # Finance joined on Dec 23, 2026


def _entry(days_old, **kw):
    now = datetime(2026, 12, 20, tzinfo=timezone.utc)
    return {"video_id": f"v{days_old}", "channel": "tech", "evaluated": True,
            "uploaded_at": (now - timedelta(days=days_old)).isoformat(), **kw}, now


def test_week_views_recorded_in_window_only():
    now = datetime(2026, 12, 20, tzinfo=timezone.utc)
    entries = [_entry(d)[0] for d in (3, 8, 40)]
    calls = []

    def fetch(ch, vid):
        calls.append((ch, vid))
        return 99

    assert ab_test.record_week_views(entries, now=now, fetch=fetch) == 1
    assert [e.get("views_7d") for e in entries] == [None, 99, None]
    assert entries[1]["views_7d_age_days"] == 8.0


def test_week_views_use_posted_channel_and_skip_unknown():
    now = datetime(2026, 12, 20, tzinfo=timezone.utc)
    e1 = _entry(9, upload_channel="finance")[0]
    e2 = _entry(10)[0]
    seen = []

    def fetch(ch, vid):
        seen.append(ch)
        return None if vid == e2["video_id"] else 5

    assert ab_test.record_week_views([e1, e2], now=now, fetch=fetch) == 1
    assert seen == ["finance", "tech"] and e2.get("views_7d") is None


def test_week_views_never_overwritten():
    now = datetime(2026, 12, 20, tzinfo=timezone.utc)
    e = _entry(9, views_7d=12)[0]
    assert ab_test.record_week_views([e], now=now, fetch=lambda c, v: 500) == 0
    assert e["views_7d"] == 12
