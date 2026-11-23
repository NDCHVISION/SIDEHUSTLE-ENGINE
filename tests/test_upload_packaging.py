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


def test_scheduled_upload_is_private_with_publish_at():
    yt = MagicMock()
    with patch.object(uy, "_get_credentials", return_value=object()), \
         patch.object(uy, "build", return_value=yt), \
         patch.object(uy, "MediaFileUpload"), \
         patch.object(uy, "_resumable_upload", return_value="vid123"):
        uy.upload_video("x.mp4", "T", "d", [], "finance", category_id="27", publish_at="2026-11-23T23:00:00Z")
    body = yt.videos().insert.call_args.kwargs["body"]
    assert body["status"]["privacyStatus"] == "private"
    assert body["status"]["publishAt"] == "2026-11-23T23:00:00Z"


def test_immediate_upload_unchanged():
    yt = MagicMock()
    with patch.object(uy, "_get_credentials", return_value=object()), \
         patch.object(uy, "build", return_value=yt), \
         patch.object(uy, "MediaFileUpload"), \
         patch.object(uy, "_resumable_upload", return_value="vid123"):
        uy.upload_video("x.mp4", "T", "d", [], "finance", category_id="27")
    body = yt.videos().insert.call_args.kwargs["body"]
    assert body["status"]["privacyStatus"] == "public"
    assert "publishAt" not in body["status"]


def test_description_spec_in_short_prompt():
    assert "DESCRIPTION: 60–120 words" in gs.SYSTEM_PROMPT_SHORT
