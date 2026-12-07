"""
tests/test_daily_guard.py
Daily Upload once-a-day guard (youtube/daily_guard.py).

Run: python -m pytest tests/test_daily_guard.py -v
"""

import json
from datetime import date, datetime, timezone

import daily_guard as g

# Nov 24, 2026: Central is UTC-6.
MORNING = datetime(2026, 11, 24, 13, 30, tzinfo=timezone.utc)   # 07:30 CT
LATE = datetime(2026, 11, 25, 5, 30, tzinfo=timezone.utc)       # 23:30 CT Nov 24
TODAY = date(2026, 11, 24)


def _row(channel, ts, status="success"):
    return json.dumps({"timestamp": ts, "channel": channel, "status": status})


def test_manual_run_posts_everything_even_if_done():
    plan, _ = g.decide("workflow_dispatch", LATE, {"finance", "tech", "luxury"}, {"finance": 9})
    assert plan == {"finance": True, "tech": True, "luxury": True}


def test_first_scheduled_slot_posts_all():
    plan, _ = g.decide("schedule", MORNING, set(), {})
    assert all(plan.values())


def test_backup_slot_only_catches_up_what_is_missing():
    plan, why = g.decide("schedule", MORNING, {"finance", "tech"}, {"finance": 1, "tech": 1, "luxury": 1})
    assert plan == {"finance": False, "tech": False, "luxury": True}
    assert "already posted" in why


def test_failing_channel_gets_one_retry_only():
    plan, why = g.decide("schedule", MORNING, set(), {"luxury": 2})
    assert plan["luxury"] is False and plan["finance"] is True
    assert "tried 2 times" in why


def test_slot_delayed_past_evening_does_not_post():
    plan, why = g.decide("schedule", LATE, set(), {})
    assert not any(plan.values())
    assert "outside the posting window" in why


def test_posted_today_uses_central_day():
    lines = [
        _row("finance", "2026-11-24T02:44:52+00:00"),   # Nov 23 20:44 CT: yesterday
        _row("tech", "2026-11-24T20:00:00+00:00"),      # Nov 24 14:00 CT: today
        _row("luxury", "2026-11-25T05:59:00+00:00"),    # Nov 24 23:59 CT: today
        _row("finance", "2026-11-24T21:00:00+00:00", status="started"),
        "not json",
        "",
    ]
    assert g.posted_today(lines, TODAY) == {"tech", "luxury"}


def test_attempts_count_jobs_that_ran_today_only():
    runs = [
        {"id": 1, "created_at": "2026-11-24T20:40:00Z"},   # today, earlier slot
        {"id": 2, "created_at": "2026-11-24T03:00:00Z"},   # Nov 23 CT
        {"id": 3, "created_at": "2026-11-24T22:00:00Z"},   # this run
    ]
    jobs = {
        1: [
            {"name": "finance", "conclusion": "success"},
            {"name": "luxury", "conclusion": "failure"},
            {"name": "tech", "conclusion": "skipped"},
            {"name": "decide", "conclusion": "success"},
        ],
        2: [{"name": "luxury", "conclusion": "failure"}],
        3: [{"name": "luxury", "conclusion": "failure"}],
    }
    counts = g.attempts_from_runs(runs, jobs, TODAY, current_run_id=3)
    assert counts == {"finance": 1, "tech": 0, "luxury": 1}


def test_main_writes_outputs(tmp_path, monkeypatch):
    log = tmp_path / "pipeline_log.jsonl"
    log.write_text("")
    out = tmp_path / "out.txt"
    monkeypatch.setenv("GITHUB_OUTPUT", str(out))
    g.main(["--event", "workflow_dispatch", "--log", str(log)])
    assert out.read_text().splitlines() == ["finance=true", "tech=true", "luxury=true", "any=true"]


def test_unreadable_api_counts_no_attempts(monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "x")
    monkeypatch.setenv("GITHUB_REPOSITORY", "o/r")

    def boom(*_a, **_k):
        raise OSError("no network")

    monkeypatch.setattr(g, "_api", boom)
    assert g.fetch_attempts(TODAY) == {}


def test_manual_run_can_pick_one_channel():
    from datetime import datetime, timezone
    import daily_guard as g
    now = datetime(2026, 12, 7, 18, 0, tzinfo=timezone.utc)
    plan, why = g.decide("workflow_dispatch", now, {"tech"}, {}, only="tech")
    assert plan == {"finance": False, "tech": True, "luxury": False} and "tech only" in why
    plan, _ = g.decide("workflow_dispatch", now, set(), {}, only="all")
    assert all(plan.values())
    plan, _ = g.decide("workflow_dispatch", now, set(), {})
    assert all(plan.values())
