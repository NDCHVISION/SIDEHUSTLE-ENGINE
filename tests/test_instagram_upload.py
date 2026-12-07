"""Instagram Reels cross-post (Instagram Login, resumable upload) and token store."""
from pathlib import Path

import pytest
import yaml

import instagram_token
import upload_instagram as ig

ROOT = Path(__file__).parent.parent


class Resp:
    def __init__(self, data=None, ok=True, status=200, text=""):
        self._d, self.ok, self.status_code, self.text = data or {}, ok, status, text

    def json(self):
        return self._d

    def raise_for_status(self):
        if not self.ok:
            raise RuntimeError("http error")


def test_caption_caps_hashtags_and_strips_description_tags():
    c = ig.build_caption("Title", "Line one\n#old #tags", ["a", "#b", "c", "d", "e", "f", "a"])
    assert c.startswith("Title\n\nLine one")
    assert "#old" not in c
    assert c.endswith("#a #b #c #d #e")


def test_caption_never_over_limit():
    c = ig.build_caption("T", "x" * 5000, ["tag"])
    assert len(c) <= ig.CAPTION_LIMIT and c.endswith("#tag")


def test_tech_has_instagram_settings_others_unchanged():
    tech = yaml.safe_load((ROOT / "youtube/channels/tech.yaml").read_text())
    assert tech["instagram"]["enabled"] is True
    assert len(tech["instagram"]["hashtags"]) <= 5
    assert "—" not in tech["instagram"]["first_comment"]


def test_skips_without_token(monkeypatch):
    monkeypatch.setattr(instagram_token, "get_token", lambda ch: "")
    assert ig.upload_to_instagram("v.mp4", "d", "finance") is False


def test_full_flow(monkeypatch, tmp_path):
    video = tmp_path / "v.mp4"
    video.write_bytes(b"0" * 10)
    monkeypatch.setenv("BLOB_READ_WRITE_TOKEN", "BLOB")
    calls = []

    def put(url, **kw):
        calls.append(("PUT", url, kw))
        assert url == ig.BLOB_API + "/" and kw["params"]["pathname"].startswith("ig-handoff/")
        assert kw["headers"]["authorization"] == "Bearer BLOB" and kw["headers"]["x-vercel-blob-access"] == "public"
        assert kw["headers"]["x-ttl-days"] == "1"
        return Resp({"url": "https://x.public.blob.vercel-storage.com/ig-handoff/v.mp4"})

    def post(url, **kw):
        calls.append(("POST", url, kw))
        if url.endswith("/media"):
            assert kw["data"]["video_url"].startswith("https://x.public.blob") and "upload_type" not in kw["data"]
            return Resp({"id": "C1"})
        if url.endswith("/media_publish"):
            return Resp({"id": "M1"})
        if url.endswith("/M1/comments"):
            return Resp({"id": "K1"})
        if url == ig.BLOB_API + "/delete":
            assert kw["json"]["urls"] == ["https://x.public.blob.vercel-storage.com/ig-handoff/v.mp4"]
            return Resp({})
        raise AssertionError(url)

    statuses = iter(["IN_PROGRESS", "FINISHED"])

    def get(url, **kw):
        calls.append(("GET", url, kw))
        if url.endswith("/M1"):
            return Resp({"permalink": "https://www.instagram.com/reel/ABC/"})
        return Resp({"status_code": next(statuses)})

    monkeypatch.setattr(instagram_token, "get_token", lambda ch: "TOK")
    monkeypatch.setattr(instagram_token, "get_user_id", lambda t: "IG1")
    monkeypatch.setattr(ig.requests, "put", put)
    monkeypatch.setattr(ig.requests, "post", post)
    monkeypatch.setattr(ig.requests, "get", get)
    monkeypatch.setattr(ig.time, "sleep", lambda s: None)
    assert ig.upload_to_instagram(str(video), "desc", "tech", title="Title") is True
    urls = [u for _, u, _ in calls]
    assert urls.index(ig.BLOB_API + "/delete") > urls.index(next(u for u in urls if u.endswith("/media_publish")))
    assert urls[-1].endswith("/M1/comments")
    assert calls[-1][2]["data"]["message"].startswith("Save this")


def test_processing_error_returns_false_and_still_deletes_blob(monkeypatch, tmp_path):
    video = tmp_path / "v.mp4"
    video.write_bytes(b"0")
    monkeypatch.setenv("BLOB_READ_WRITE_TOKEN", "BLOB")
    deleted = []
    monkeypatch.setattr(instagram_token, "get_token", lambda ch: "TOK")
    monkeypatch.setattr(instagram_token, "get_user_id", lambda t: "IG1")
    monkeypatch.setattr(ig.requests, "put", lambda url, **kw: Resp({"url": "https://b/v.mp4"}))

    def post(url, **kw):
        if url.endswith("/delete"):
            deleted.append(kw["json"]["urls"])
            return Resp({})
        return Resp({"id": "C1"})

    monkeypatch.setattr(ig.requests, "post", post)
    monkeypatch.setattr(ig.requests, "get", lambda url, **kw: Resp({"status_code": "ERROR", "status": "bad"}))
    assert ig.upload_to_instagram(str(video), "d", "tech") is False
    assert deleted == [["https://b/v.mp4"]]


def test_no_blob_token_fails_cleanly(monkeypatch, tmp_path):
    video = tmp_path / "v.mp4"
    video.write_bytes(b"0")
    monkeypatch.delenv("BLOB_READ_WRITE_TOKEN", raising=False)
    monkeypatch.setattr(instagram_token, "get_token", lambda ch: "TOK")
    monkeypatch.setattr(instagram_token, "get_user_id", lambda t: "IG1")
    monkeypatch.setattr(ig.requests, "post", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no call")))
    assert ig.upload_to_instagram(str(video), "d", "tech") is False


def test_token_prefers_redis_then_secret(monkeypatch):
    monkeypatch.setenv("INSTAGRAM_ACCESS_TOKEN_TECH", "SEED")
    monkeypatch.setattr(instagram_token, "_redis_get", lambda ch: None)
    assert instagram_token.get_token("tech") == "SEED"
    monkeypatch.setattr(instagram_token, "_redis_get", lambda ch: {"access_token": "FRESH"})
    assert instagram_token.get_token("tech") == "FRESH"


def test_refresh_saves_and_never_prints_token(monkeypatch):
    monkeypatch.setattr(instagram_token, "get_token", lambda ch: "OLD")
    saved = {}
    monkeypatch.setattr(instagram_token, "_redis_set", lambda ch, rec: saved.update(rec) or True)
    monkeypatch.setattr(instagram_token.requests, "get",
                        lambda url, **kw: Resp({"access_token": "NEW", "expires_in": 5184000}))
    line = instagram_token.refresh("tech")
    assert saved["access_token"] == "NEW" and "NEW" not in line and "60 days" in line


def test_refresh_flags_unsaved(monkeypatch):
    monkeypatch.setattr(instagram_token, "get_token", lambda ch: "OLD")
    monkeypatch.setattr(instagram_token, "_redis_set", lambda ch, rec: False)
    monkeypatch.setattr(instagram_token.requests, "get",
                        lambda url, **kw: Resp({"access_token": "NEW", "expires_in": 5184000}))
    assert "NOT saved" in instagram_token.refresh("tech")


@pytest.mark.parametrize("raw", ['"vercel_blob_rw_X"', "  vercel_blob_rw_X ", "'vercel_blob_rw_X'",
                                 'BLOB_READ_WRITE_TOKEN="vercel_blob_rw_X"', "vercel_blob_rw_X"])
def test_blob_token_tolerates_pasted_quotes(monkeypatch, raw):
    monkeypatch.setenv("BLOB_READ_WRITE_TOKEN", raw)
    assert ig._blob_token() == "vercel_blob_rw_X"


def test_dry_check_never_publishes(monkeypatch, tmp_path):
    video = tmp_path / "v.mp4"
    video.write_bytes(b"0")
    monkeypatch.setenv("BLOB_READ_WRITE_TOKEN", "BLOB")
    posted = []
    monkeypatch.setattr(instagram_token, "get_token", lambda ch: "TOK")
    monkeypatch.setattr(instagram_token, "get_user_id", lambda t: "IG1")
    monkeypatch.setattr(ig.requests, "put", lambda url, **kw: Resp({"url": "https://b/v.mp4"}))

    def post(url, **kw):
        posted.append(url)
        return Resp({"id": "C1"})

    monkeypatch.setattr(ig.requests, "post", post)
    monkeypatch.setattr(ig.requests, "get", lambda url, **kw: Resp({"status_code": "FINISHED"}))
    assert ig.dry_check("tech", str(video)) is True
    assert not any(u.endswith("/media_publish") or u.endswith("/comments") for u in posted)
    assert posted[-1].endswith("/delete")


def test_caption_drops_inline_youtube_hashtags_and_em_dashes():
    desc = ("Learn what copied tap data can—and can’t—do, plus a practical check. "
            "#TechTips #Privacy #CardSecurity #Shorts")
    c = ig.build_caption("What Stolen Tap Data Can’t Do", desc,
                         ["cybersecurity", "privacy", "techtips", "scamalert", "ndch"])
    assert c.count("#") == 5 and "#Shorts" not in c and "#CardSecurity" not in c
    assert "—" not in c and "–" not in c
    assert "can, and can’t, do" in c
    assert c.endswith("#cybersecurity #privacy #techtips #scamalert #ndch")
