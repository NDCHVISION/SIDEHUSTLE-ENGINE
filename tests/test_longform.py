import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "youtube"))

import longform as lf  # noqa: E402


def _script(words_per_section=230, n=6):
    return {
        "title_a": "New car depreciation explained", "description": "d" * 50,
        "thumbnail_texts": ["Lose $9K overnight"],
        "sections": [{"title": f"Part {i}", "text": " ".join(["w"] * words_per_section), "broll": ["car lot"]} for i in range(n)],
    }


def test_timestamps_and_chapters():
    assert lf.format_timestamp(0) == "0:00"
    assert lf.format_timestamp(75.4) == "1:15"
    assert lf.format_timestamp(3725) == "1:02:05"
    ch = lf.build_chapters(["Hook", "Math", "Close"], [31.2, 200.0, 60.0])
    assert ch.splitlines() == ["Chapters:", "0:00 Hook", "0:31 Math", "3:51 Close"]


def test_validate_script():
    assert lf.validate_script(_script()) == []
    assert any("words" in p for p in lf.validate_script(_script(words_per_section=50)))
    assert any("sections" in p for p in lf.validate_script(_script(n=3, words_per_section=400)))


def test_next_topic_skips_done(tmp_path):
    f = tmp_path / "t.yaml"
    f.write_text("finance:\n  - A\n  - B\n")
    assert lf.next_topic("finance", f, log=[]) == "A"
    assert lf.next_topic("finance", f, log=[{"channel": "finance", "topic": "A"}]) == "B"


def test_thumbnail_renders_all_variants_without_photo(tmp_path):
    from PIL import Image
    for v in "ABC":
        out = lf.render_thumbnail(None, "Handbags beat cars", v, "luxury", str(tmp_path / f"{v}.jpg"))
        im = Image.open(out)
        assert im.size == (1280, 720)
        assert Path(out).stat().st_size < 2 * 1024 * 1024


def test_long_upload_is_not_tagged_as_short():
    from unittest.mock import MagicMock, patch
    import upload_youtube as uy
    yt = MagicMock()
    with patch.object(uy, "_get_credentials", return_value=object()), patch.object(uy, "build", return_value=yt), \
         patch.object(uy, "MediaFileUpload"), patch.object(uy, "_resumable_upload", return_value="v"):
        uy.upload_video("x.mp4", "RSUs Explained", "d", [], "finance", privacy_status="private", category_id="27", is_short=False)
    body = yt.videos().insert.call_args.kwargs["body"]
    assert "#Shorts" not in body["snippet"]["title"]
    assert body["status"]["privacyStatus"] == "private"


def test_topics_file_has_every_channel():
    import yaml
    data = yaml.safe_load(lf.TOPICS_FILE.read_text())
    assert all(len(data[c]) >= 3 for c in ("finance", "luxury", "tech"))
