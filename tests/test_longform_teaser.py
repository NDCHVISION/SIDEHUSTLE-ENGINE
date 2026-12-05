"""
tests/test_longform_teaser.py
Teaser Shorts for the long-forms (youtube/longform_teaser.py).

Run: python -m pytest tests/test_longform_teaser.py -v
"""

import json
import re
from datetime import datetime, timezone
from pathlib import Path

import pytest

import daily_guard
import longform_teaser as lt

ROOT = Path(__file__).parent.parent
TEASERS = lt.load_all()
IDS = [t["long_form_video_id"] for t in TEASERS]


def _teaser(**over):
    t = json.loads(json.dumps(TEASERS[0]))
    t.update(over)
    return t


def test_there_is_a_teaser_file_for_every_long_form_teaser():
    assert len(TEASERS) >= 22
    assert len(set(IDS)) == len(IDS)
    for t in TEASERS:
        assert (lt.TEASER_DIR / f"{t['long_form_video_id']}.json").exists()


@pytest.mark.parametrize("teaser", TEASERS, ids=IDS)
def test_every_teaser_passes_validation(teaser):
    assert lt.validate(teaser) == []


@pytest.mark.parametrize("teaser", [t for t in TEASERS if t.get("source")], ids=lambda t: t["long_form_video_id"])
def test_every_figure_in_a_teaser_is_in_its_long_form_script(teaser):
    """Numbers are only ever taken from the long-form itself."""
    src = json.loads((ROOT / teaser["source"]).read_text(encoding="utf-8"))
    text = " ".join(s["text"] for s in src["sections"]).replace("percent", "%")
    script = teaser["script"].replace("percent", "%")
    for fig in re.findall(r"\$?\d[\d,.]*", script):
        fig = fig.rstrip(".,")
        assert fig in text, f"{fig} isn't in {teaser['source']}"


def test_teasers_are_on_the_long_forms_own_channel_and_after_it_goes_public():
    rows = lt.release_rows()
    for t in TEASERS:
        row = rows.get(t["long_form_video_id"])
        if row:  # rows still waiting on their chart entry are checked again at upload
            assert row["channel"] == t["channel"]
            assert lt.longform_ready(t, rows) is None


def test_teasers_dont_share_a_slot_on_one_channel():
    seen = set()
    for t in TEASERS:
        key = (t["channel"], t["publish_at_ct"])
        assert key not in seen, key
        seen.add(key)


def test_publish_time_is_converted_from_central():
    t = _teaser(publish_at_ct="2026-12-04 13:00")
    assert lt.publish_at_utc(t) == "2026-12-04T19:00:00Z"


@pytest.mark.parametrize("field,text,needle", [
    ("script", "Cut the noise and act. " + lt.CLOSING_LINE, "noise"),
    ("script", "Respect the work. " + lt.CLOSING_LINE, "the work"),
    ("description", "Real talk — pay it down.\nFull breakdown: https://youtu.be/x 💪\n\n#NDCHFinance #A #B #C #D", "dash"),
    ("description", "Love this ❤️ 💪\n\n#NDCHFinance #A #B #C #D", "heart"),
    ("script", "New videos every Monday. " + lt.CLOSING_LINE, "how often"),
])
def test_house_copy_rules(field, text, needle):
    assert any(needle in p for p in lt.validate(_teaser(**{field: text})))


def test_teaser_must_point_to_its_long_form_and_open_with_a_short_hook():
    t = TEASERS[0]
    assert any("link the long-form" in p for p in lt.validate(_teaser(description=t["description"].replace(t["long_form_video_id"], "zzz"))))
    assert any("hook card" in p for p in lt.validate(_teaser(on_screen_hook="this hook is far too long for the card here")))
    assert any("pointing to the full video" in p for p in lt.validate(_teaser(script=" ".join(["word"] * 90))))


def test_channel_hashtag_comes_first():
    t = TEASERS[0]
    desc = t["description"].rsplit("\n", 1)[0] + "\n#Shorts " + " ".join(lt.hashtags(t["description"]))
    assert any("first hashtag" in p for p in lt.validate(_teaser(description=desc)))


def test_a_teaser_can_never_go_public_before_its_long_form():
    t = _teaser(long_form_public_ct="2026-12-04 13:00", publish_at_ct="2026-12-04 13:30")
    assert any("before" in p for p in lt.validate(t))
    rows = {t["long_form_video_id"]: {"channel": t["channel"], "title": "x", "status": "scheduled", "when": "2026-12-05 10:00"}}
    assert "after this teaser" in lt.longform_ready(_teaser(publish_at_ct="2026-12-04 13:00"), rows)
    assert lt.longform_ready(_teaser(publish_at_ct="2026-12-06 13:00"), rows) is None
    assert "isn't public" in lt.longform_ready(_teaser(), {})


GOOD_QA = {"duration": 38.0, "integrated_lufs": -14.0, "true_peak": -1.4,
           "codec": {"codec_name": "h264", "width": 1080, "height": 1920}}


def test_teaser_holds_check_length_loudness_peak_and_format():
    assert lt.teaser_holds(GOOD_QA) == []
    assert lt.teaser_holds({**GOOD_QA, "duration": 52.0})
    assert lt.teaser_holds({**GOOD_QA, "integrated_lufs": -16.5})
    assert lt.teaser_holds({**GOOD_QA, "true_peak": -0.6})
    assert lt.teaser_holds({**GOOD_QA, "codec": {"codec_name": "hevc", "width": 1080, "height": 1920}})
    assert lt.teaser_holds({**GOOD_QA, "codec": {"codec_name": "h264", "width": 720, "height": 1280}})


def test_upload_refuses_held_renders_past_times_and_unready_long_forms():
    t = _teaser(publish_at_ct="2026-12-06 13:00")
    rows = {t["long_form_video_id"]: {"channel": t["channel"], "title": "x", "status": "public", "when": "2026-12-02 19:03"}}
    report = {"long_form_video_id": t["long_form_video_id"], "holds": []}
    now = datetime(2026, 12, 3, 21, 0, tzinfo=timezone.utc)
    assert lt.upload_blockers(t, report, GOOD_QA, now, rows) == []
    assert lt.upload_blockers(t, {**report, "holds": ["black for 1 s"]}, GOOD_QA, now, rows)
    assert lt.upload_blockers(t, {**report, "long_form_video_id": "other"}, GOOD_QA, now, rows)
    late = datetime(2026, 12, 6, 19, 0, tzinfo=timezone.utc)
    assert any("past" in b for b in lt.upload_blockers(t, report, GOOD_QA, late, rows))
    assert lt.upload_blockers(t, report, GOOD_QA, now, {})
    assert lt.upload_blockers(t, report, {**GOOD_QA, "true_peak": -0.2}, now, rows)


def test_every_teaser_file_name_describes_the_video():
    from yt_metadata import filename_problem
    for t in TEASERS:
        name = lt.video_filename(t)
        assert t["long_form_video_id"] not in name and len(name.split("-")) >= 3, name
        assert filename_problem(name, t["title"]) is None, name
    assert lt.video_filename(_teaser(title="What a Private Jet Flight Really Costs")) == \
        "what-a-private-jet-flight-really-costs.mp4"


def test_upload_refuses_a_file_named_by_id_or_placeholder():
    t = _teaser(publish_at_ct="2026-12-06 13:00")
    rows = {t["long_form_video_id"]: {"channel": t["channel"], "title": "x", "status": "public", "when": "2026-12-02 19:03"}}
    report = {"long_form_video_id": t["long_form_video_id"], "holds": []}
    now = datetime(2026, 12, 3, 21, 0, tzinfo=timezone.utc)
    ok = lt.upload_blockers(t, report, GOOD_QA, now, rows, video_name=lt.video_filename(t))
    assert ok == []
    for bad in (f"{t['long_form_video_id']}.mp4", "final.mp4", "finance_20261205_130000.mp4"):
        assert any("file name" in b for b in lt.upload_blockers(t, report, GOOD_QA, now, rows, video_name=bad)), bad


def test_upload_renames_an_id_named_render_before_it_goes_out(tmp_path, monkeypatch):
    import sys
    import types
    t = _teaser(publish_at_ct="2026-12-06 13:00")
    vid = t["long_form_video_id"]
    (tmp_path / f"{vid}.mp4").write_bytes(b"x")
    (tmp_path / f"{vid}.qc.json").write_text(json.dumps({"long_form_video_id": vid, "holds": []}))
    sent = {}
    monkeypatch.setitem(sys.modules, "final_qa", types.SimpleNamespace(measure=lambda p: dict(GOOD_QA)))
    monkeypatch.setitem(sys.modules, "upload_youtube", types.SimpleNamespace(
        upload_video=lambda **kw: sent.update(kw) or "SHORT123456"))
    monkeypatch.setattr(lt, "_video_codec", lambda p: GOOD_QA["codec"])
    monkeypatch.setattr(lt, "upload_blockers", lambda *a, **k: [])
    monkeypatch.setattr(lt, "PIPELINE_LOG", tmp_path / "log.jsonl")
    lt.upload(t, tmp_path, now=datetime(2026, 12, 3, 21, 0, tzinfo=timezone.utc))
    assert Path(sent["video_path"]).name == lt.video_filename(t)
    assert not (tmp_path / f"{vid}.mp4").exists()


def test_upload_needs_the_confirm_word(capsys):
    assert lt.main(["upload", "--ids", IDS[0], "--from-dir", "nowhere"]) == 2
    assert "--confirm PUBLISH" in capsys.readouterr().out


def test_log_row_feeds_catalog_covers_and_repeat_check():
    import channel_catalog
    import shorts_covers
    t = TEASERS[0]
    row = lt.log_row(t, "SHORT123456", {"footage": [{"id": "pexels:1"}], "qa": {}}, "2026-12-04T19:00:00Z")
    assert row["kind"] == "longform_teaser" and row["status"] == "success"
    assert channel_catalog.published_before(t["channel"], t["topic"], "", rows=[row])
    assert shorts_covers.template_for(row) == t["channel"]


def test_a_teaser_upload_does_not_use_up_the_days_daily_short():
    teaser_row = json.dumps({"timestamp": "2026-12-04T19:05:00+00:00", "channel": "finance",
                             "status": "success", "kind": "longform_teaser"})
    daily_row = json.dumps({"timestamp": "2026-12-04T15:00:00+00:00", "channel": "tech", "status": "success"})
    done = daily_guard.posted_today([teaser_row, daily_row], datetime(2026, 12, 4).date())
    assert done == {"tech"}


@pytest.mark.skipif(not __import__("shutil").which("ffmpeg"), reason="needs ffmpeg")
def test_render_wires_voice_footage_video_loudness_and_gate(tmp_path, monkeypatch):
    """render() with the media steps faked: the real final_qa and polish gate run on the output."""
    import subprocess
    import sys
    import types

    t = TEASERS[0]

    def fake_video(footage_paths, voice_path, script, channel_config, output_path, hook_text="", music_path=None, **kw):
        assert hook_text == t["on_screen_hook"] and len(footage_paths) >= 4
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                        "-f", "lavfi", "-i", "testsrc2=size=1080x1920:rate=30:duration=36",
                        "-f", "lavfi", "-i", "sine=frequency=330:duration=36",
                        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18", "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-shortest", output_path], check=True)
        return output_path

    fakes = {
        "generate_voice": types.SimpleNamespace(generate_voice=lambda script, vid, out, channel="": out),
        "fetch_footage": types.SimpleNamespace(
            extract_keywords=lambda *a, **k: ["money"],
            fetch_footage=lambda kw, count=8, priority_queries=None, exclude_ids=None, records_out=None, **k:
                (records_out.extend({"id": f"pexels:{i}"} for i in range(6)) or [f"c{i}.mp4" for i in range(6)])),
        "generate_video": types.SimpleNamespace(generate_video=fake_video),
        "media_quality": types.SimpleNamespace(generate_music_bed=lambda ch, out: None),
    }
    for name, mod in fakes.items():
        monkeypatch.setitem(sys.modules, name, mod)
    monkeypatch.setattr(lt, "ROOT", tmp_path)
    monkeypatch.setattr(lt, "_recent_clip_ids", lambda ch: set())

    report = lt.render(t, tmp_path / "out")
    vid = t["long_form_video_id"]
    out = tmp_path / "out"
    assert sorted(p.name for p in out.iterdir()) == sorted(
        [lt.video_filename(t), f"{vid}.qc.json", f"{vid}.sheet.jpg", f"{vid}.first.jpg"])
    assert report["file"] == lt.video_filename(t) != f"{vid}.mp4"
    assert report["holds"] == [], report["holds"]
    assert -15 <= report["qa"]["integrated_lufs"] <= -13 and report["qa"]["true_peak"] <= -1.0
    assert report["footage"] and json.loads((out / f"{vid}.qc.json").read_text())["words"] == len(t["script"].split())


def test_scripts_read_long_enough_in_the_channel_voice():
    # Measured on the first renders: the finance voice read 87 words in 24.3 s.
    t = _teaser(channel="finance", script="Short line. " * 30 + lt.CLOSING_LINE)
    assert any("reads in about" in p for p in lt.validate(t))
    for teaser in TEASERS:
        assert lt.EST_SECONDS[0] <= lt.estimated_seconds(teaser) <= lt.EST_SECONDS[1], teaser["long_form_video_id"]


@pytest.mark.parametrize("page_url,reason", [
    ("https://www.pexels.com/video/fighter-jets-in-blue-sky-12954782/", "off-topic (fighter)"),
    ("https://www.pexels.com/video/guy-listening-to-music-while-sitting-in-an-airplane-6700090/", "shows a person"),
    ("https://www.pexels.com/video/phrase-online-shopping-and-cart-miniature-6214213/", "not on this teaser's subject"),
    ("https://www.pexels.com/video/private-jets-and-shuttle-bus-on-airport-tarmac-35168475/", "off-topic (bus)"),
    ("https://www.pexels.com/video/ryanair-jet-taking-off-from-runway-34298565/", "off-topic (ryanair)"),
    ("https://www.pexels.com/video/private-jet-on-tarmac-at-sunset-30058553/", None),
    ("https://pixabay.com/videos/private-jet-airport-runway-12345/", None),
])
def test_footage_filter_keeps_clips_on_topic_and_without_faces(page_url, reason):
    jet = next(t for t in TEASERS if t["long_form_video_id"] == "MhBrhAjHpXg")
    assert lt.footage_filter(jet)({"page_url": page_url}) == reason


def test_footage_filter_drops_people_on_every_teaser():
    for t in TEASERS:
        check = lt.footage_filter(t)
        assert check({"page_url": "https://www.pexels.com/video/close-up-of-eye-with-phone-reflection-36507913/"})
        assert check({"page_url": "https://www.pexels.com/video/a-woman-flipping-book-pages-6476763/"})


def test_fetch_footage_honours_the_accept_check(monkeypatch, tmp_path):
    import fetch_footage as ff
    pool = [{"id": f"pexels:{i}", "url": f"https://x/{i}.mp4", "page_url": f"https://www.pexels.com/video/{slug}-{i}/",
             "source": "pexels", "query": "q"} for i, slug in enumerate(["private-jet", "fighter-jets", "business-jet", "man-smiling"])]
    monkeypatch.setattr(ff, "_search_pexels", lambda *a, **k: list(pool))
    monkeypatch.setattr(ff, "_download_clip", lambda url, dest: str(dest))
    monkeypatch.setattr(ff, "FOOTAGE_DIR", tmp_path)
    monkeypatch.setattr(ff, "load_blocklist", lambda *a: (set(), []))
    recs = []
    jet = next(t for t in TEASERS if t["long_form_video_id"] == "MhBrhAjHpXg")
    ff.fetch_footage([], count=4, priority_queries=["private jet"], records_out=recs, accept=lt.footage_filter(jet))
    assert [r["id"] for r in recs] == ["pexels:0", "pexels:2"]


@pytest.mark.parametrize("page_url,reason", [
    ("https://www.pexels.com/video/cartier-love-bracelet-watch-18215628/", "off-topic (cartier)"),
    ("https://www.pexels.com/video/shopping-bags-on-a-spotlight-6650919/", "off-topic (spotlight)"),
    ("https://www.pexels.com/video/close-up-video-of-a-cutting-leather-6654033/", "off-topic (cutting)"),
    ("https://www.pexels.com/video/red-sports-car-on-highway-at-twilight-39371057/", None),
    ("https://www.pexels.com/video/a-video-of-an-orange-handbag-8798149/", None),
])
def test_bag_teaser_footage_skips_jewelry_still_openers_and_hands(page_url, reason):
    bag = next(t for t in TEASERS if t["long_form_video_id"] == "gxc8Ukp4vxo")
    assert lt.footage_filter(bag)({"page_url": page_url}) == reason


def test_fair_hand_clips_turned_down_on_review_stay_out_of_rerenders():
    by_id = {t["long_form_video_id"]: t for t in TEASERS}
    passkeys = lt.skipped_clip_ids(by_id["ykdxkBcVod8"])
    assert {"pexels:4841217", "pexels:6278834", "pexels:40123799"} <= passkeys
    assert "pexels:6787129" in lt.skipped_clip_ids(by_id["gxc8Ukp4vxo"])
    assert lt.skipped_clip_ids({}) == set()
