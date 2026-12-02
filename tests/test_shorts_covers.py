import io
import json

import numpy as np
from PIL import Image

import shorts_covers as sc


def _row(vid, ts="2026-11-30T13:30:00+00:00", title="NDCH Luxury", status="success", up="luxury"):
    return {"youtube_video_id": vid, "timestamp": ts, "status": status, "upload_channel": up,
            "youtube_channel_title": title, "title_used": "T " + vid, "hook": "h", "topic": "t"}


def test_template_follows_destination_channel():
    assert sc.template_for({"youtube_channel_title": "NDCH Luxury", "channel": "finance"}) == "luxury"
    assert sc.template_for({"upload_channel": "tech"}) == "tech"
    assert sc.template_for({"upload_channel": "other"}) is None


def test_select_pending_skips_old_done_failed_and_given_up():
    rows = [
        _row("old", ts="2026-11-29T13:30:00+00:00"),
        _row("fail", status="failed"),
        _row("done"),
        _row("new"),
        _row("bad1"),
        _row("lim"),
        _row("broke"),
    ]
    log = [
        {"video_id": "done", "status": "set"},
        {"video_id": "bad1", "status": "below_bar"},
        {"video_id": "bad1", "status": "below_bar"},
        {"video_id": "lim", "status": "limit", "pending_file": "shorts_covers/pending/luxury_lim.jpg"},
    ] + [{"video_id": "broke", "status": "set_failed", "pending_file": "x.jpg"}] * sc.MAX_SET_FAILS
    out = sc.select_pending(rows, log, start="2026-11-30T12:00:00Z")
    ids = [o["video_id"] for o in out]
    assert ids == ["new", "lim"]
    assert out[1]["pending_file"] == "shorts_covers/pending/luxury_lim.jpg"
    assert out[0]["template"] == "luxury" and out[0]["upload_channel"] == "luxury"


def test_images_today_counts_only_today():
    from datetime import datetime, timezone
    now = datetime(2026, 12, 1, 15, tzinfo=timezone.utc)
    log = [{"timestamp": "2026-12-01T01:00:00+00:00", "images": 3},
           {"timestamp": "2026-11-30T23:00:00+00:00", "images": 3}]
    assert sc.images_today(log, now) == 3


def test_compose_geometry_and_emblem_inside_grid_crop():
    art = Image.new("RGB", (1024, 1536), (10, 10, 10))
    buf = io.BytesIO(); art.save(buf, "PNG")
    out = sc.compose(buf.getvalue())
    assert out.size == (1080, 1920)
    a = np.asarray(out.convert("L"))
    # the grid shows rows 150..1770; the emblem must sit wholly inside, below row 150
    lit = np.where(a[:, :400].max(1) > 60)[0]
    assert lit.min() >= sc.SHIFT and lit.max() < 1920 - sc.SHIFT


def test_save_jpeg_under_limit(tmp_path):
    g = np.linspace(0, 255, 1080, dtype=np.float32)[None, :, None].repeat(1920, 0).repeat(3, 2)
    g += np.random.normal(0, 25, g.shape)
    im = Image.fromarray(np.clip(g, 0, 255).astype(np.uint8))
    p = sc.save_jpeg(im, tmp_path / "c.jpg")
    assert p.stat().st_size <= sc.MAX_BYTES


def test_classify_error():
    class E(Exception):
        pass
    e = E("uploadRateLimitExceeded")
    assert sc.classify_error(e) == "limit"
    r = E("forbidden"); r.resp = type("R", (), {"status": 429})()
    assert sc.classify_error(r) == "limit"
    assert sc.classify_error(E("The authenticated user doesn't have permissions")) == "set_failed"


def test_build_prompt_has_words_and_rules():
    p = sc.build_prompt("tech", {"line1": "CHECK THE", "line2": "REPAIR SCORE", "hero": "a phone"}, "logo area busy")
    assert '"CHECK THE"' in p and '"REPAIR SCORE"' in p and "electric cyan" in p and "logo area busy" in p


def test_title_of_reads_the_ab_arm():
    assert sc.title_of({"title_used": "b", "title_a": "A", "title_b": "B"}) == "B"
    assert sc.title_of({"title_used": "Real Title"}) == "Real Title"
    assert sc.title_of({"topic": "T"}) == "T"


def test_out_of_credits_stops_the_run(monkeypatch, tmp_path):
    monkeypatch.setattr(sc, "COVERS_LOG", tmp_path / "log.jsonl")
    monkeypatch.setattr(sc, "WORK_DIR", tmp_path / "w")
    monkeypatch.setattr(sc, "_client", lambda: object())
    calls = []

    def boom(client, item):
        calls.append(item["video_id"])
        raise sc.NoCredits("Error code: 429 - You have no credits remaining.")
    monkeypatch.setattr(sc, "make_cover", boom)
    items = [{"video_id": v, "template": "luxury", "upload_channel": "luxury"} for v in ("a", "b")]
    out = sc.run(items)
    assert calls == ["a"] and out[0]["error"] == "no_credits"
    assert sc._out_of_credits(Exception("Error code: 429 - You have no credits remaining."))


def test_image_models_skip_shut_down_ones():
    assert sc.IMAGE_MODELS and not any(m in ("gpt-image-1", "gpt-image-1.5", "gpt-image-1-mini")
                                       for m in sc.IMAGE_MODELS)


def test_draw_falls_through_models_and_omits_fidelity_on_new_models(monkeypatch):
    import base64
    calls = []

    class Images:
        def edit(self, **kw):
            calls.append((kw["model"], "input_fidelity" in kw))
            if kw["model"] == "gone":
                raise Exception("Error code: 400 - The model 'gone' does not exist.")
            return type("R", (), {"data": [type("D", (), {"b64_json": base64.b64encode(b"img").decode()})()]})()

    client = type("C", (), {"images": Images()})()
    monkeypatch.setattr(sc, "IMAGE_MODELS", ["gone", "gpt-image-2.6-sunburst"])
    assert sc.draw(client, "luxury", "p") == b"img"
    assert calls == [("gone", False), ("gpt-image-2.6-sunburst", False)]
