"""
tests/test_channel_catalog.py
docs/YOUTUBE_SCHEDULE.md and the "already published on this channel" check.

Run: PYTHONPATH=youtube python -m pytest tests/test_channel_catalog.py -v
"""

import channel_catalog as cc

ROWS = [
    {"timestamp": "2026-12-01T18:43:20+00:00", "channel": "finance", "status": "success",
     "topic": "Why a tax credit beats a deduction", "title_a": "Tax Credit vs Deduction", "title_b": "B", "title_used": "a",
     "youtube_video_id": "AAAAAAAAAAA", "youtube_channel_title": "NDCH Finance"},
    {"timestamp": "2026-12-01T22:18:43+00:00", "channel": "finance", "status": "success",
     "topic": "Why a tax credit beats a deduction!", "title_a": "Other title", "title_b": "B", "title_used": "a",
     "youtube_video_id": "BBBBBBBBBBB", "youtube_channel_title": "NDCH Finance"},
    {"timestamp": "2026-12-02T21:32:20+00:00", "channel": "finance", "status": "success",
     "topic": "Extended warranty math", "title_a": "A", "title_b": "The 40% Warranty Break-Even Test", "title_used": "b",
     "youtube_video_id": "CCCCCCCCCCC", "youtube_channel_title": "NDCH Tech", "upload_channel": "tech"},
    {"timestamp": "2026-12-02T13:00:00+00:00", "channel": "tech", "status": "failed", "topic": "never uploaded"},
]


def test_videos_are_filed_under_the_channel_they_went_to():
    items = cc.shorts(ROWS)
    assert [s["channel"] for s in items] == ["finance", "finance", "tech"]
    assert items[2]["title"] == "The 40% Warranty Break-Even Test"


def test_published_before_matches_topic_or_title_on_the_same_channel_only():
    assert cc.published_before("finance", "why a TAX credit beats a deduction", "new", ROWS)
    assert cc.published_before("finance", "new topic", "Tax Credit vs. Deduction", ROWS)
    assert cc.published_before("finance", "Extended warranty math", "x", ROWS) == []  # that one went to Tech
    assert cc.published_before("tech", "Extended warranty math", "x", ROWS)


def test_repeats_and_render():
    reps = cc.repeats(cc.shorts(ROWS))
    assert len(reps["finance"]) == 1 and len(reps["finance"][0][1]) == 2
    md = cc.render(ROWS, [], [], {"BBBBBBBBBBB": "2026-11-22"})
    assert "## NDCH Finance" in md and "## NDCH Tech" in md and "## NDCH Luxury" in md
    assert "Repeated topics on this channel:** 1 topics" in md
    assert "made private 2026-11-22" in md
    assert "never uploaded" not in md



def test_longform_status_comes_from_the_release_chart(tmp_path):
    chart = tmp_path / "longform_releases.md"
    chart.write_text(
        "| Video | Channel | Title | Status | When (CT) |\n| --- | --- | --- | --- | --- |\n"
        "| LLLLLLLLLLL | luxury | Bags vs Cars | public | 2026-12-02 19:03 |\n"
        "| MMMMMMMMMMM | luxury | Next one | scheduled | 2026-12-05 10:00 |\n"
        "| not-an-id | luxury | x | public | y |\n", encoding="utf-8")
    rel = cc.longform_releases(chart)
    assert rel == {"LLLLLLLLLLL": "public 2026-12-02 19:03 CT", "MMMMMMMMMMM": "scheduled 2026-12-05 10:00 CT"}
    lf = [{"timestamp": "2026-11-23T05:00:00+00:00", "channel": "luxury", "title": "Bags vs Cars",
           "video_id": "LLLLLLLLLLL", "duration_s": 457},
          {"timestamp": "2026-12-03T00:46:00+00:00", "channel": "luxury", "title": "Island",
           "video_id": "NNNNNNNNNNN", "duration_s": 650}]
    md = cc.render([], lf, [], {}, rel)
    assert "[LLLLLLLLLLL](https://youtu.be/LLLLLLLLLLL) | public 2026-12-02 19:03 CT |" in md
    assert "[NNNNNNNNNNN](https://youtu.be/NNNNNNNNNNN) | private for review |" in md
    assert cc.longform_releases(tmp_path / "missing.md") == {}
