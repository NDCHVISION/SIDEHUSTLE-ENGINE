"""
tests/test_credits_check.py
Early warnings: ElevenLabs balance and 2-day dead air (youtube/credits_check.py).

Run: PYTHONPATH=youtube python -m pytest tests/test_credits_check.py -v
"""

import json
from datetime import date

import credits_check as cc

TODAY = date(2026, 12, 22)  # Central; UTC-6


def _row(channel, ts, status):
    return json.dumps({"timestamp": ts, "channel": channel, "status": status})


def test_two_failed_days_after_all_attempts_is_dead_air():
    lines = [
        _row("tech", "2026-12-21T21:45:00+00:00", "failed"),
        _row("tech", "2026-12-21T23:17:00+00:00", "failed"),
        _row("tech", "2026-12-22T14:00:00+00:00", "failed"),
        _row("tech", "2026-12-22T17:00:00+00:00", "failed"),
    ]
    assert cc.dead_air(lines, TODAY) == ["tech"]


def test_one_failure_today_waits_for_the_retry():
    lines = [
        _row("tech", "2026-12-21T21:45:00+00:00", "failed"),
        _row("tech", "2026-12-22T14:00:00+00:00", "failed"),
    ]
    assert cc.dead_air(lines, TODAY) == []


def test_a_post_yesterday_or_a_held_video_is_not_dead_air():
    lines = [
        _row("finance", "2026-12-21T14:00:00+00:00", "success"),
        _row("finance", "2026-12-22T14:00:00+00:00", "failed"),
        _row("finance", "2026-12-22T17:00:00+00:00", "failed"),
        _row("luxury", "2026-12-21T14:00:00+00:00", "held_for_review"),
        _row("luxury", "2026-12-22T14:00:00+00:00", "failed"),
        _row("luxury", "2026-12-22T17:00:00+00:00", "failed"),
    ]
    assert cc.dead_air(lines, TODAY) == []


def test_central_day_boundary():
    # 03:00 UTC Dec 22 is 21:00 CT Dec 21: counts as yesterday's success.
    lines = [
        _row("tech", "2026-12-22T03:00:00+00:00", "success"),
        _row("tech", "2026-12-22T14:00:00+00:00", "failed"),
        _row("tech", "2026-12-22T17:00:00+00:00", "failed"),
    ]
    assert cc.dead_air(lines, TODAY) == []


def test_messages():
    assert cc.messages(None, 15000, []) == []
    assert cc.messages(20000, 15000, []) == []
    low = cc.messages(4000, 15000, [])
    assert len(low) == 1 and "4,000" in low[0]
    dark = cc.messages(None, 15000, ["finance", "tech"])
    assert len(dark) == 1 and "Finance, Tech" in dark[0]
    assert all("\u2014" not in m for m in low + dark)


def test_bad_log_lines_are_skipped():
    assert cc.dead_air(["", "not json", json.dumps({"channel": "tech"})], TODAY) == []
