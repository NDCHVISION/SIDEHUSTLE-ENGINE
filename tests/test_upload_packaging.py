import sys
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).parent.parent / "youtube"))

import upload_youtube as uy  # noqa: E402
import generate_script as gs  # noqa: E402


def test_scheduled_publish_time():
    now = datetime(2026, 11, 23, 21, 0, tzinfo=timezone.utc)
    assert uy.scheduled_publish_time(120, now) == "2026-11-23T23:00:00Z"
    assert uy.scheduled_publish_time(0, now) is None


def test_keyword_filename():
    assert uy.keyword_filename("Why New Cars Lose Value Instantly #Shorts") == "why-new-cars-lose-value-instantly.mp4"
    assert uy.keyword_filename("$50K Hotel Room: What They Don't Tell You") == "50k-hotel-room-what-they-don-t-tell-you.mp4"
    assert uy.keyword_filename("###", fallback="luxury_x") == "luxury_x.mp4"


def test_upload_refuses_a_file_name_that_does_not_describe_the_video():
    title = "Why New Cars Lose Value Instantly #Shorts"
    assert uy.filename_problem(uy.keyword_filename(title), title) is None
    assert uy.filename_problem("/tmp/out/new-cars-lose-value-fast.mp4", title) is None
    for bad in ("MhBrhAjHpXg.mp4", "finance_20261205_120000.mp4", "final.mp4", "video.mp4", "cars.mp4", "x.mp4"):
        assert uy.filename_problem(bad, title), bad
    with patch.object(uy, "_get_credentials") as creds, patch.object(uy, "MediaFileUpload") as media:
        try:
            uy.upload_video("final.mp4", title, "d", [], "finance")
        except ValueError as exc:
            assert "file name" in str(exc)
        else:
            raise AssertionError("upload_video sent a file named final.mp4")
    creds.assert_not_called()
    media.assert_not_called()


def test_scheduled_upload_is_private_with_publish_at():
    yt = MagicMock()
    with patch.object(uy, "_get_credentials", return_value=object()), \
         patch.object(uy, "build", return_value=yt), \
         patch.object(uy, "MediaFileUpload"), \
         patch.object(uy, "_resumable_upload", return_value="vid123"):
        uy.upload_video("why-new-cars-lose-value.mp4", "Why New Cars Lose Value", "d", [], "finance", category_id="27",
                        publish_at="2026-11-23T23:00:00Z")
    body = yt.videos().insert.call_args.kwargs["body"]
    assert body["status"]["privacyStatus"] == "private"
    assert body["status"]["publishAt"] == "2026-11-23T23:00:00Z"


def test_immediate_upload_unchanged():
    yt = MagicMock()
    with patch.object(uy, "_get_credentials", return_value=object()), \
         patch.object(uy, "build", return_value=yt), \
         patch.object(uy, "MediaFileUpload"), \
         patch.object(uy, "_resumable_upload", return_value="vid123"):
        uy.upload_video("why-new-cars-lose-value.mp4", "Why New Cars Lose Value", "d", [], "finance", category_id="27")
    body = yt.videos().insert.call_args.kwargs["body"]
    assert body["status"]["privacyStatus"] == "public"
    assert "publishAt" not in body["status"]


def test_description_spec_in_short_prompt():
    assert "DESCRIPTION: 60–120 words" in gs.SYSTEM_PROMPT_SHORT
