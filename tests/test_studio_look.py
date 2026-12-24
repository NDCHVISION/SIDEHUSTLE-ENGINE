"""The NDCH look: openings, numbers, cuts, objects, music and covers."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "youtube"))

import covers  # noqa: E402
import heroes  # noqa: E402
import sound  # noqa: E402
import studio_render as sr  # noqa: E402


def words(text, step=0.35):
    return [{"word": w, "start": i * step, "end": (i + 1) * step - 0.02} for i, w in enumerate(text.split())]


def test_every_rule_points_at_a_built_object():
    missing = {n for _, n in heroes.RULES} | set(heroes.DEFAULT.values())
    assert missing <= heroes.available(), sorted(missing - heroes.available())


@pytest.mark.parametrize("channel,text,want", [
    ("finance", "Your deductible is not a fee", "umbrella"),
    ("finance", "Rent went up $150 a month", "house"),
    ("tech", "They read your texts at dinner", "phone_text"),
    ("tech", "SIM swap: lock your number", "sim"),
    ("luxury", "Why the wealthiest wear the plainest watch", "watch"),
    ("luxury", "How the wealthy tip hotel staff", "bell"),
])
def test_object_fits_the_subject(channel, text, want):
    assert heroes.pick(channel, text) == want


def test_numbers_pick_money_and_percent_not_years_or_plan_names():
    got = sr.number_moments(words("In 2026 your 401(k) match of 50 percent on $60,000 is worth $1,800 or 2 million cents"), 0, gap=0)
    assert [sr.number_text(m, 1) for m in got] == ["50%", "$60,000", "$1,800", "2 MILLION"]


def test_cuts_are_in_order_and_never_flash():
    w = words("One two three four. Five six seven eight, nine ten. Eleven twelve thirteen fourteen fifteen. " * 3)
    cuts = sr.plan_cuts(w, 2.0, 16.0, 2.3, 7)
    ends = cuts[1:] + [16.0]
    assert cuts == sorted(cuts) and min(b - a for a, b in zip(cuts, ends)) > 0.8


def test_music_beds_are_different_and_loop():
    beds = {c: sound.music_bed(c, 1) for c in ("finance", "tech", "luxury")}
    assert len({len(b) for b in beds.values()}) == 3
    for b in beds.values():
        assert np.isfinite(b).all() and 0.05 < np.abs(b).max() <= 1.0


@pytest.mark.parametrize("variant", ["A", "B", "C"])
def test_covers_render_without_a_photo(variant, tmp_path):
    from PIL import Image
    out = covers.render_cover(None, "Your $70,000 is $52,000", variant, "finance", "card", str(tmp_path / "c.jpg"))
    im = Image.open(out)
    assert im.size == (1280, 720) and Path(out).stat().st_size < 2_000_000


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")
@pytest.mark.parametrize("hero", ["card", None])
def test_short_opens_on_the_headline_and_moves(hero, tmp_path):
    clips = []
    for i, src in enumerate(("testsrc2", "mandelbrot", "testsrc")):
        p = tmp_path / f"{i}.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"{src}=s=640x360:r=30", "-t", "4",
                        "-pix_fmt", "yuv420p", str(p)], check=True)
        clips.append(str(p))
    voice = tmp_path / "v.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=200:d=8", str(voice)], check=True)
    out = str(tmp_path / "o.mp4")
    info = sr.render(clips, words("They took $400 from you. " * 4), str(voice), out, "finance", hook="They took $400", hero=hero,
                     encode_preset="ultrafast")
    assert info["opening"] == ("object" if hero else "footage")
    probe = json.loads(subprocess.run(["ffprobe", "-v", "quiet", "-print_format", "json", "-show_streams", out],
                                      capture_output=True, text=True, check=True).stdout)["streams"]
    v = next(s for s in probe if s["codec_type"] == "video")
    assert (v["width"], v["height"]) == (1080, 1920) and any(s["codec_type"] == "audio" for s in probe)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", out, "-frames:v", "12", "-vf", "scale=108:192", "-f", "rawvideo",
                          "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
    f = np.frombuffer(raw, np.uint8).reshape(-1, 192, 108).astype(int)
    assert (f[0] > 200).sum() > 150, "the headline must be readable in the very first frame"
    assert np.abs(f[8] - f[0]).mean() > 1.0, "the opening must move"


def test_opening_report_waits_for_enough_shorts():
    import opening_report as r
    few = [{"channel": "tech", "opening": o, "views_7d": 100} for o in ("object", "footage")]
    assert "too early" in r.report(few)
    many = [{"channel": "tech", "opening": o, "views_7d": v} for o, v in (("object", 300), ("footage", 100)) for _ in range(8)]
    assert "object leads" in r.report(many)


def test_a_lone_short_word_joins_the_caption_before_it():
    chunks = [{"start": 0, "end": 1, "words": [{"word": "matching"}, {"word": "with"}]}, {"start": 1, "end": 1.2, "words": [{"word": "it."}]}]
    out = sr._no_orphans(chunks, 23)
    assert len(out) == 1 and out[0]["end"] == 1.2


def test_each_channel_keeps_its_own_family_of_objects():
    assert heroes.pick("tech", "What a hotel charges your wallet") in heroes.TECH
    assert heroes.pick("luxury", "Why the rich leave their phone at home") not in heroes.TECH


def test_opening_test_is_independent_of_the_finance_structure_test():
    from collections import Counter
    from datetime import date, timedelta
    from generate_script import short_script_structure
    cfg = {"script_structure": "open_loop", "script_structure_alternate": True}
    days = [date(2026, 12, 24) + timedelta(n) for n in range(40)]
    pairs = Counter((heroes.object_day(d), short_script_structure(cfg, d)) for d in days)
    assert len(pairs) == 4 and set(pairs.values()) == {10}


def test_glow_fades_out_before_its_edge():
    g = sr._glow(heroes.at_angle(heroes.frames("phone_photos", 700), -9), 1.0)
    assert max(g[0].max(), g[-1].max(), g[:, 0].max(), g[:, -1].max()) < 1 < g.max()
