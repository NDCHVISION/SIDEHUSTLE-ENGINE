"""Free voice vs ElevenLabs report, and the percent-watched reading behind it."""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "youtube"))

import ab_test  # noqa: E402
import voice_report as vr  # noqa: E402


def _log(vid, day, channel="finance", voice=None, **kw):
    return json.dumps({"timestamp": f"{day}T18:00:00+00:00", "channel": channel, "upload_channel": channel,
                       "status": "success", "youtube_video_id": vid, "title_a": vid, "voice_provider": voice, **kw})


def _rows(free, paid, channel="tech", plan=True):
    return ([{"day": "2026-12-29", "channel": channel, "voice": "kokoro", "plan": "kokoro" if plan else None, "id": "k", "title": "k",
              "structure": "classic", "views": v, "watched": None} for v in free]
            + [{"day": "2026-12-28", "channel": channel, "voice": "elevenlabs", "plan": "elevenlabs" if plan else None, "id": "e", "title": "e",
                "structure": "classic", "views": v, "watched": None} for v in paid])


def test_voices_are_labelled_and_unknown_or_held_rows_are_dropped():
    log = "\n".join([
        _log("old", "2026-12-01"), _log("paid", "2026-12-10"), _log("free", "2026-12-23", voice="kokoro"),
        _log("unknown", "2026-12-24"), _log("held", "2026-12-10", status="held_for_review"),
        _log("moved", "2026-12-10", upload_channel="tech"),
    ])
    rows = vr.load_rows(log, [{"video_id": "free", "views_7d": 0, "viewed_pct_7d": 41.0}])
    assert [(r["id"], r["voice"], r["views"]) for r in rows] == [("paid", "elevenlabs", None), ("free", "kokoro", 0)]


def test_the_title_that_ran_is_shown():
    log = _log("x", "2026-12-23", voice="kokoro", title_b="The B title", title_used="b")
    assert vr.load_rows(log, [])[0]["title"] == "The B title"


def test_no_verdict_below_ten_each():
    assert "Too early" in vr.verdict(_rows([1] * 9, [50] * 30))


def test_verdicts():
    assert "clearly lower" in vr.verdict(_rows([20] * 10, [50] * 10))
    assert "No clear difference" in vr.verdict(_rows([40] * 10, [50] * 10))
    assert "clearly higher" in vr.verdict(_rows([90] * 10, [40] * 10))


def test_only_the_tech_test_decides():
    assert "Not started" in vr.verdict(_rows([1] * 20, [500] * 20, channel="luxury"))
    assert "Not started" in vr.verdict(_rows([1] * 20, [500] * 20, plan=False))


def test_free_voice_shorts_before_credits_renew_and_fallback_days_dont_count():
    rows = _rows([20] * 3, [50] * 3)
    early = {**rows[0], "day": "2026-12-26"}
    fallback = {**rows[0], "plan": "elevenlabs"}
    assert len(vr.voice_test_rows(rows + [early, fallback])) == 6


def test_open_loop_split_only_when_the_test_runs():
    rows = _rows([10], [20], channel="finance")
    assert "open-loop test" not in vr.build_report(rows)
    rows[0]["structure"] = "open_loop"
    assert "open-loop test" in vr.build_report(rows)


def test_percent_watched_waits_and_is_recorded_once():
    now = datetime(2027, 1, 10, tzinfo=timezone.utc)
    def e(vid, age, **kw):
        return {"video_id": vid, "channel": "tech", "uploaded_at": (now - timedelta(days=age)).isoformat(), **kw}
    entries = [e("young", 8), e("ready", 12), e("done", 12, viewed_pct_7d=50.0), e("ancient", 40)]
    calls = []
    def fetch(*a):
        calls.append(a)
        return 43.21
    assert ab_test.record_week_retention(entries, now=now, fetch=fetch) == 1
    assert calls == [("tech", "ready", "2026-12-29", "2027-01-05")]
    assert entries[1]["viewed_pct_7d"] == 43.2


def test_percent_watched_needs_enough_views():
    log = "\n".join(_log(v, "2026-12-10") for v in ("few", "zero", "good"))
    rows = vr.load_rows(log, [{"video_id": "few", "views_7d": 19, "viewed_pct_7d": 228.0},
                              {"video_id": "zero", "views_7d": 60, "viewed_pct_7d": 0.0},
                              {"video_id": "good", "views_7d": 60, "viewed_pct_7d": 45.0}])
    assert [r["watched"] for r in rows] == [None, None, 45.0]
    assert [r["views"] for r in rows] == [19, 60, 60]


def test_no_unfilled_placeholders_in_the_report():
    rows = _rows([10], [20])
    rows[0]["structure"] = "open_loop"
    assert "{" not in vr.build_report(rows)
