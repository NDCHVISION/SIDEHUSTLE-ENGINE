"""Final check before upload: loudness to -14 LUFS, block broken files, warn on a dead opening."""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "youtube"))

import final_qa as qa  # noqa: E402

EBUR = """[Parsed_ebur128_0 @ 0x1] Summary:

  Integrated loudness:
    I:         -14.1 LUFS
    Threshold: -24.4 LUFS

  Loudness range:
    LRA:         3.2 LU

  True peak:
    Peak:       -1.3 dBFS
"""


def test_parse_ebur128_summary():
    assert qa.parse_ebur128_summary(EBUR) == {"integrated_lufs": -14.1, "lra": 3.2, "true_peak": -1.3}


def test_loudnorm_filter_uses_measured_values():
    m = qa.parse_loudnorm_json('junk {\n "input_i" : "-20.5", "input_tp" : "-3.0", "input_lra" : "4.0",'
                               ' "input_thresh" : "-31.0", "output_i": "-14.0", "target_offset" : "0.2",'
                               ' "normalization_type": "dynamic"\n}')
    f = qa.loudnorm_filter(m)
    assert "measured_I=-20.5" in f and "linear=true" in f and "I=-14.0" in f
    assert qa.loudnorm_filter(None).startswith("loudnorm=I=-14.0")


def _m(**kw):
    base = {"has_video": True, "has_audio": True, "width": 1080, "height": 1920, "duration": 30.0,
            "integrated_lufs": -14.0, "true_peak": -1.2, "opening_motion": 3.0, "first_frame_luma": 90.0}
    return {**base, **kw}


def test_good_short_passes():
    assert qa.problems(_m(), "short") == ([], [])


def test_blocking_problems():
    assert qa.problems(_m(has_audio=False), "short")[0] == ["no audio stream"]
    assert "silent" in qa.problems(_m(integrated_lufs=-60.0), "short")[0][0]
    assert "vertical" in qa.problems(_m(width=1920, height=1080), "short")[0][0]
    assert "3:00" in qa.problems(_m(duration=200.0), "short")[0][0]
    long_block = qa.problems(_m(width=1920, height=1080, duration=450.0), "long")[0]
    assert long_block == ["runs 7:30, under the 8:00 needed for mid-roll ads"]


def test_warnings_do_not_block():
    block, warn = qa.problems(_m(first_frame_luma=5.0, opening_motion=0.1, integrated_lufs=-19.0), "short")
    assert block == [] and len(warn) == 3


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")
def test_finish_normalises_in_place_and_keeps_name(tmp_path):
    src = tmp_path / "why-savings-lose-value.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=360x640:d=3:r=30",
                    "-f", "lavfi", "-i", "sine=f=440:d=3", "-shortest", "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", str(src)], check=True)
    out, m, warn = qa.finish(str(src), "short")
    assert out == str(src) and not list(tmp_path.glob("*.lufs.*"))
    assert abs(m["integrated_lufs"] - qa.TARGET_LUFS) <= qa.LUFS_TOLERANCE
    assert m["opening_motion"] > qa.STILL_OPENING


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")
def test_finish_blocks_silent_black_file(tmp_path):
    src = tmp_path / "black.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=black:s=360x640:d=2:r=30",
                    "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", "2", "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", str(src)], check=True)
    with pytest.raises(RuntimeError, match="silent"):
        qa.finish(str(src), "short")


def test_true_peak_over_ceiling_blocks():
    # -0.1 to -0.8 dBTP is what long-forms came out at; all of it is over the -1 ceiling
    for kind in ("short", "long"):
        for tp in (-0.1, -0.5, -0.8):
            m = _m(true_peak=tp)
            if kind == "long":
                m.update(width=1920, height=1080, duration=600.0)
            block, warn = qa.problems(m, kind)
            assert any("true peak" in b for b in block)
    assert qa.problems(_m(true_peak=-1.0), "short") == ([], [])


def test_tp_trim_db():
    assert qa.tp_trim_db(None) == 0.0
    assert qa.tp_trim_db(-1.2) == 0.0
    assert qa.tp_trim_db(-0.5) == round(0.5 + qa.TRIM_HEADROOM_DB, 2)
    assert qa.tp_trim_db(-0.9, 0.8) == round(0.8 + 0.1 + qa.TRIM_HEADROOM_DB, 2)


def test_audio_chain_limits_after_loudnorm():
    chain = qa.audio_chain(None)
    assert chain.startswith("loudnorm=") and "volume=" not in chain
    assert chain.index("aresample=48000") < chain.index("alimiter=") and "level=false" in chain
    assert "volume=-0.80dB" in qa.audio_chain(None, 0.8)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_finish_keeps_spiky_audio_under_the_ceiling(tmp_path):
    # Short loud transients on a quiet bed: the kind of peak the limiter is there for
    src = tmp_path / "hot.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=320x568:rate=30",
                    "-f", "lavfi", "-i",
                    "aevalsrc='0.25*sin(2*PI*220*t)+0.9*sin(2*PI*3000*t)*lt(mod(t,0.5),0.01)':s=44100",
                    "-t", "6", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                    str(src)], check=True)
    final, m, _ = qa.finish(str(src), "short")
    assert m["true_peak"] <= qa.TARGET_TP
    assert not (tmp_path / "hot.orig.mp4").exists()


def test_loudnorm_aims_below_the_ceiling():
    assert qa.LOUDNORM_TP < qa.TARGET_TP
    assert f"TP={qa.LOUDNORM_TP}" in qa.loudnorm_filter(None)


def _fake_finish(monkeypatch, tmp_path, peaks):
    """Run finish() with ffmpeg stubbed: each pass 'measures' the next peak in peaks."""
    src = tmp_path / "v.mp4"
    src.write_bytes(b"render")
    trims, seen = [], iter(peaks)
    monkeypatch.setattr(qa.shutil, "which", lambda _: "/usr/bin/ffmpeg")

    def fake_norm(s, d, trim_db=0.0):
        trims.append(trim_db)
        Path(d).write_bytes(Path(s).read_bytes())
        return d

    monkeypatch.setattr(qa, "normalize_loudness", fake_norm)
    monkeypatch.setattr(qa, "measure", lambda _p: _m(true_peak=next(seen)))
    return src, trims


def test_finish_retries_lower_when_the_peak_is_hot(monkeypatch, tmp_path):
    src, trims = _fake_finish(monkeypatch, tmp_path, [-0.5, -1.4])
    final, m, _ = qa.finish(str(src), "short")
    assert trims == [0.0, round(0.5 + qa.TRIM_HEADROOM_DB, 2)]
    assert m["true_peak"] == -1.4 and m["tp_trim_db"] == trims[-1]
    assert src.read_bytes() == b"render" and not (tmp_path / "v.orig.mp4").exists()


def test_finish_blocks_when_retries_cannot_fix_the_peak(monkeypatch, tmp_path):
    src, trims = _fake_finish(monkeypatch, tmp_path, [-0.5, -0.6, -0.7])
    with pytest.raises(RuntimeError, match="true peak"):
        qa.finish(str(src), "short")
    assert len(trims) == qa.TP_RETRIES + 1
