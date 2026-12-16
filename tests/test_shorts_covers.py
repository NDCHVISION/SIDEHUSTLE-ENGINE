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
        {"video_id": "bad1", "status": "below_bar", "bar_version": sc.BAR_VERSION},
        {"video_id": "bad1", "status": "below_bar", "bar_version": sc.BAR_VERSION},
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


def test_build_prompt_is_art_only_no_text():
    p = sc.build_prompt("tech", {"line1": "CHECK THE", "line2": "REPAIR SCORE", "hero": "a phone"}, "logo area busy")
    assert "CHECK THE" not in p and "REPAIR SCORE" not in p       # the headline is set in code
    assert "NO TEXT AT ALL" in p and "a phone" in p and "cyan glow" in p and "logo area busy" in p
    assert "bold modern sans" not in p


def test_rounds_under_the_old_fixed_bar_dont_count():
    rows = [_row("given_up_dec3")]
    log = [{"video_id": "given_up_dec3", "status": "below_bar", "score": 8.0}] * 2
    assert [o["video_id"] for o in sc.select_pending(rows, log, start="2026-11-30T12:00:00Z")] == ["given_up_dec3"]


def test_bar_is_the_reference_on_the_judges_scale():
    assert sc.bar_for(9.0) == 8.5          # 9 vs a 9 reference passes; whole-number grading
    assert sc.bar_for(10.0) == 8.8         # capped at the owner's 9.3 bar, minus tolerance
    assert sc.bar_for(6.0) == sc.PASS_FLOOR
    assert sc.passes({"score": 9, "ref_score": 9, "spelled_ok": True})
    assert not sc.passes({"score": 8, "ref_score": 9, "spelled_ok": True})
    assert not sc.passes({"score": 10, "ref_score": 9, "spelled_ok": False})


def test_headline_is_drawn_in_the_top_band():
    import io
    from PIL import Image
    art = Image.new("RGB", (1024, 1536), (5, 5, 8))
    buf = io.BytesIO(); art.save(buf, "JPEG")
    for tmpl in sc.CHANNELS:
        im = sc.compose(buf.getvalue(), tmpl, {"line1": "SAME DAY", "line2": "OR 3 DAYS?"}).convert("L")
        band = im.crop((sc.HEAD_X, sc.HEAD_TOP, 1000, sc.HEAD_TOP + 380))
        assert band.getextrema()[1] > 150                     # bright type is there
        assert im.crop((0, 1500, 1080, 1920)).getextrema()[1] < 40   # bottom stays clear


def test_long_headline_fits_the_width():
    f = sc._fit("UNBELIEVABLY LONG HEADLINE", "Anton-Regular.ttf", 168, None)
    x0, _, x1, _ = f.getbbox("UNBELIEVABLY LONG HEADLINE")
    assert x1 - x0 <= sc.HEAD_MAX_W


def test_make_cover_refines_best_and_stops_on_pass(monkeypatch):
    import io
    from PIL import Image
    buf = io.BytesIO(); Image.new("RGB", (1024, 1536)).save(buf, "PNG"); art = buf.getvalue()
    monkeypatch.setattr(sc, "cover_words", lambda *a: {"line1": "A", "line2": "B", "hero": "h"})
    bases, prompts = [], []
    monkeypatch.setattr(sc, "draw", lambda c, t, p, base=None: (bases.append(base), prompts.append(p), art)[2])
    scores = iter([{"score": 7, "ref_score": 9, "spelled_ok": True, "issues": "dull", "improved_prompt": "brighter hero"},
                   {"score": 9, "ref_score": 9, "spelled_ok": True, "issues": "", "improved_prompt": ""}])
    monkeypatch.setattr(sc, "score", lambda *a: next(scores))
    monkeypatch.setattr(sc, "PENDING_DIR", sc.ROOT / "temp" / "test_pending")
    monkeypatch.setattr(sc, "PREVIEW_DIR", sc.ROOT / "temp" / "test_preview")
    row = sc.make_cover(None, {"video_id": "v", "template": "tech", "upload_channel": "tech",
                               "title": "t", "hook": "", "topic": ""})
    assert row["images"] == 2 and row["score"] == 9 and row["bar_version"] == sc.BAR_VERSION
    assert bases[0] is None and bases[1] is not None          # 2nd try refines the 1st
    assert "brighter hero" in prompts[1]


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


def test_hero_has_text_flags_writing_on_the_hero():
    import shorts_covers as sc
    assert sc.hero_has_text("cardboard parcel folded into a mousetrap with a $1.99 price sticker")
    assert sc.hero_has_text("glass bottle with a neck tag that reads 'Still, no ice'")
    assert sc.hero_has_text("a gold paycheck with cutouts labeled TAX and BILLS")
    assert not sc.hero_has_text("a cardboard parcel folded into a spring-loaded mousetrap")


def test_channel_examples_have_text_free_heroes():
    import shorts_covers as sc
    for examples in sc.EXAMPLES.values():
        for *_, hero in examples:
            assert not sc.hero_has_text(hero), hero


import pytest


@pytest.fixture(autouse=True)
def _no_saved_calibration(tmp_path, monkeypatch):
    # Tests use the fixed bar unless they set a calibration themselves.
    monkeypatch.setattr(sc, "CALIBRATION_FILE", tmp_path / "calibration.json")


def test_calibration_passes_the_typical_live_cover():
    # The new judge scores live covers ~0.7 under the reference.
    pairs = [(8.6, 9.3), (8.5, 9.2), (8.7, 9.4), (8.4, 9.2), (8.6, 9.3), (8.3, 9.2)]
    cal = sc.calibration_from(pairs)
    assert cal["tolerance"] == 0.7
    assert cal["floor"] == 8.4
    assert sc.bar_for(9.3, cal) == pytest.approx(8.6)


def test_calibration_is_clamped():
    loose = sc.calibration_from([(7.0, 9.5)] * 4)
    assert loose["tolerance"] == sc.CAL_TOLERANCE_MAX and loose["floor"] == sc.CAL_FLOOR_MIN
    tight = sc.calibration_from([(9.4, 9.3)] * 4)
    assert tight["tolerance"] == sc.PASS_TOLERANCE and tight["floor"] == sc.PASS_FLOOR


def test_saved_calibration_only_applies_to_its_judge(monkeypatch):
    import json
    sc.CALIBRATION_FILE.write_text(json.dumps({"judge": sc._judge_key(), "tolerance": 0.8, "floor": 8.2}))
    assert sc.bar_for(9.3) == pytest.approx(8.5)
    monkeypatch.setattr(sc, "JUDGE_MODELS", ["some-other-judge"])
    assert sc.load_calibration() is None
    assert sc.bar_for(9.3) == pytest.approx(8.8)
