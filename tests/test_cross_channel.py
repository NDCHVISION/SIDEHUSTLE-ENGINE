import sys
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).parent.parent / "youtube"))

import cross_channel as cc  # noqa: E402
import polish_gate  # noqa: E402
import upload_youtube as uy  # noqa: E402

NOW = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)
BASE = ("Your savings account is paying you less than prices are rising. That gap is a loss you never see "
        "on a statement. Every month the same dollars buy a little less rent, a little less food, a little "
        "less fuel. The fix is not a better app. It is knowing your fixed-cost floor and building the buffer above it.")


def _row(**kw):
    row = {"timestamp": "2026-12-10T13:00:00+00:00", "status": "success", "channel": "finance",
           "upload_channel": "finance", "youtube_video_id": "abc123"}
    row.update(kw)
    return row


def test_same_script_on_another_channel_is_caught():
    rows = [_row(script=BASE)]
    hits = cc.check(BASE.replace("rent", "housing"), rows=rows, now=NOW)
    assert hits and "abc123 on FINANCE" in hits[0]


def test_own_angle_on_the_same_topic_passes():
    other = ("A luxury watch owner checks one number before buying: what the piece costs to keep. Servicing, "
             "insurance and the strap add up. The collectors who stay rich price the upkeep first, then the "
             "purchase, and walk away when the yearly cost beats what they would pay to rent the status.")
    assert cc.check(other, rows=[_row(script=BASE)], now=NOW) == []


def test_old_rows_compare_on_the_opening_line():
    line = "That $5,000 monthly salary is not $5,000 you can spend."
    rows = [_row(opening_line=line)]
    assert cc.check("different body", opening_line=line, rows=rows, now=NOW)
    assert cc.check("different body", opening_line="Rich people rent art they could buy.", rows=rows, now=NOW) == []


def test_window_and_status_filters():
    old = _row(script=BASE, timestamp="2026-10-01T00:00:00+00:00")
    failed = _row(script=BASE, status="failed")
    assert cc.check(BASE, rows=[old, failed], now=NOW) == []
    held = _row(script=BASE, status="held_for_review")
    assert cc.check(BASE, rows=[held], now=NOW)


def test_polish_gate_holds_on_near_duplicates():
    holds, _ = polish_gate.assess({}, [], {"near_duplicates": ["script 90% the same as abc123 on FINANCE"]})
    assert any("too close to an earlier Short" in h for h in holds)
    holds, _ = polish_gate.assess({}, [], {"near_duplicates": []})
    assert not any("too close" in h for h in holds)


def _upload(**kw):
    yt = MagicMock()
    with patch.object(uy, "_get_credentials", return_value=object()), \
         patch.object(uy, "build", return_value=yt), \
         patch.object(uy, "MediaFileUpload"), \
         patch.object(uy, "_resumable_upload", return_value="vid123"):
        uy.upload_video("why-new-cars-lose-value.mp4", "Why New Cars Lose Value", "d", [], "finance", **kw)
    return yt.videos().insert.call_args.kwargs


def test_notify_subscribers_defaults_on_and_can_be_turned_off():
    assert _upload()["notifySubscribers"] is True
    assert _upload(notify_subscribers=False)["notifySubscribers"] is False
