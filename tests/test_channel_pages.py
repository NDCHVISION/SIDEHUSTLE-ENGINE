"""Channel pages: the words follow the rules, the list is read right, and nothing is changed on a dry run."""
import re
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).parent.parent / "youtube"))

import channel_pages as cp  # noqa: E402

CONF = yaml.safe_load(cp.PAGES.read_text(encoding="utf-8"))
REVIEW = (cp.REVIEWS / "2026-12-24_retired_shorts.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("ch", cp.CHANNELS)
def test_page_words(ch):
    c = CONF[ch]
    text = c["description"] + " ".join(p["title"] + p["about"] for p in c["playlists"])
    assert len(c["description"]) <= 1000 and len(c["keywords"]) <= 500
    assert "\u2014" not in text and "\u2013" not in text
    assert not re.search(r"welcome|every (day|week)|daily|weekly|new (shorts|videos)", text, re.I)
    assert 20 < len(c["description"].split("\n")[0]) <= 100
    videos = [v for p in c["playlists"] for v in p["videos"]]
    assert len(videos) == len(set(videos)) and all(re.fullmatch(r"[\w-]{11}", v) for v in videos)


def test_retired_lists_are_read_per_channel_and_spare_the_playlists():
    got = {ch: cp.retired_ids(REVIEW, ch) for ch in cp.CHANNELS}
    assert {k: len(v) for k, v in got.items()} == {"finance": 17, "tech": 22, "luxury": 75}
    for ch, ids in got.items():
        assert not set(ids) & {v for p in CONF[ch]["playlists"] for v in p["videos"]}


class FakeVideos:
    def __init__(self, items):
        self.items, self.sent = items, []

    def videos(self):
        return self

    def list(self, **kw):
        return Reply({"items": self.items})

    def update(self, **kw):
        self.sent.append(kw["body"])
        return Reply({})


class Reply:
    def __init__(self, r):
        self.r = r

    def execute(self):
        return self.r


def _v(i, privacy="public", length="PT34S"):
    return {"id": i, "status": {"privacyStatus": privacy, "license": "youtube", "uploadStatus": "processed"},
            "snippet": {"title": i}, "contentDetails": {"duration": length}}


def test_retire_only_touches_public_shorts_and_never_deletes():
    yt = FakeVideos([_v("a" * 11), _v("b" * 11, "private"), _v("c" * 11, length="PT10M31S")])
    ids = ["a" * 11, "b" * 11, "c" * 11]
    assert cp.do_retire(yt, "tech", ids, cp.Writer(False, 99)) == ["a" * 11] and yt.sent == []
    cp.do_retire(yt, "tech", ids, cp.Writer(True, 99))
    assert [(b["id"], b["status"]["privacyStatus"]) for b in yt.sent] == [("a" * 11, "private")]
    assert "uploadStatus" not in yt.sent[0]["status"]
    assert "delete(" not in Path(cp.__file__).read_text(encoding="utf-8")


def test_stops_at_the_write_limit():
    yt = FakeVideos([_v(c * 11) for c in "abc"])
    with pytest.raises(cp.Budget):
        cp.do_retire(yt, "tech", [c * 11 for c in "abc"], cp.Writer(True, 2))
    assert len(yt.sent) == 2
