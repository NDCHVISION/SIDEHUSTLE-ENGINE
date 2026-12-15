import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "youtube"))

import reschedule as rs  # noqa: E402

NOW = datetime(2026, 12, 15, 0, 0, tzinfo=timezone.utc)
SCHEDULED = {
    "uploadStatus": "processed",
    "privacyStatus": "private",
    "publishAt": "2026-12-19T16:00:00Z",
    "license": "youtube",
    "embeddable": True,
    "publicStatsViewable": True,
    "madeForKids": False,
    "selfDeclaredMadeForKids": False,
}


def test_central_time_to_utc():
    assert rs.to_utc("2026-12-20 10:00") == "2026-12-20T16:00:00Z"
    assert rs.to_utc("2026-12-27 10:00") == "2026-12-27T16:00:00Z"


def test_moves_only_a_video_that_is_still_scheduled():
    assert rs.problem(SCHEDULED, "2026-12-20T16:00:00Z", NOW) is None
    assert "not scheduled" in rs.problem({**SCHEDULED, "privacyStatus": "public"}, "2026-12-20T16:00:00Z", NOW)
    assert "not scheduled" in rs.problem({**SCHEDULED, "publishAt": None}, "2026-12-20T16:00:00Z", NOW)
    assert "passed" in rs.problem({**SCHEDULED, "publishAt": "2026-12-14T16:00:00Z"}, "2026-12-20T16:00:00Z", NOW)
    assert "past" in rs.problem(SCHEDULED, "2026-12-14T16:00:00Z", NOW)


def test_new_status_keeps_settings_and_stays_private():
    body = rs.new_status(SCHEDULED, "2026-12-20T16:00:00Z")
    assert body["privacyStatus"] == "private"
    assert body["publishAt"] == "2026-12-20T16:00:00Z"
    assert body["selfDeclaredMadeForKids"] is False
    assert body["license"] == "youtube"
    for field in rs.READ_ONLY_STATUS:
        assert field not in body


def test_uses_a_helper_the_uploader_really_has():
    import upload_youtube as uy

    assert callable(getattr(uy, "_get_credentials", None))
    assert callable(rs.youtube_service)


def test_moved_only_when_private_with_the_new_time():
    assert rs.moved({"privacyStatus": "private", "publishAt": "2026-12-20T16:00:00.000Z"}, "2026-12-20T16:00:00Z")
    assert not rs.moved({"privacyStatus": "private", "publishAt": "2026-12-19T16:00:00Z"}, "2026-12-20T16:00:00Z")
    assert not rs.moved({"privacyStatus": "public", "publishAt": "2026-12-20T16:00:00Z"}, "2026-12-20T16:00:00Z")
    assert not rs.moved({"privacyStatus": "private"}, "2026-12-20T16:00:00Z")
