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


def test_weekly_schedule():
    assert [lf.channel_for_weekday(d) for d in range(7)] == ["finance", None, "tech", None, "luxury", None, None]


def test_place_pending_covers_retries_only_unset(tmp_path, monkeypatch):
    from unittest.mock import patch
    monkeypatch.setattr(lf, "ROOT", tmp_path)
    (tmp_path / "c.jpg").write_bytes(b"x")
    log = tmp_path / "log.jsonl"
    rows = [{"channel": "finance", "video_id": "a", "covers": ["c.jpg"], "thumbnail_set": False},
            {"channel": "tech", "video_id": "b", "covers": ["c.jpg"], "thumbnail_set": True}]
    log.write_text("".join(json.dumps(r) + "\n" for r in rows))
    with patch.object(lf, "set_thumbnail", return_value=True) as st:
        assert lf.place_pending_covers(log) == 1
    st.assert_called_once()
    assert all(r["thumbnail_set"] for r in lf.read_log(log))


def test_long_videos_always_upload_private():
    src = Path(lf.__file__).read_text()
    assert 'privacy_status="private"' in src and "publish_at" not in src
