"""
tests/test_polish_gate.py
The polish gate: a video that isn't on point is held (private, unscheduled).

Run: python -m pytest tests/test_polish_gate.py -v
"""

import polish_gate as pg

GOOD_QA = {"width": 1080, "height": 1920, "duration": 31.5, "black": [], "freeze": []}
GOOD_CTX = {"word_count": 88, "clip_count": 6, "footage_source": "ai", "topic_fallback": False}


def test_a_polished_short_passes():
    holds, notes = pg.assess(GOOD_QA, [], GOOD_CTX)
    assert holds == [] and notes == []


def test_final_check_warnings_hold():
    holds, _ = pg.assess(GOOD_QA, ["first frame is black (mean luma 4)"], GOOD_CTX)
    assert holds == ["final check: first frame is black (mean luma 4)"]


def test_low_resolution_holds():
    holds, _ = pg.assess({**GOOD_QA, "width": 720, "height": 1280}, [], GOOD_CTX)
    assert any("720x1280" in h for h in holds)


def test_length_outside_the_window_holds():
    assert pg.assess({**GOOD_QA, "duration": 9.0}, [], GOOD_CTX)[0]
    assert pg.assess({**GOOD_QA, "duration": 75.0}, [], GOOD_CTX)[0]


def test_black_stretch_mid_video_holds_but_not_at_frame_zero():
    assert pg.assess({**GOOD_QA, "black": [(12.0, 0.8)]}, [], GOOD_CTX)[0]
    assert pg.assess({**GOOD_QA, "black": [(0.0, 0.8)]}, [], GOOD_CTX)[0] == []


def test_frozen_picture_holds():
    holds, _ = pg.assess({**GOOD_QA, "freeze": [(20.0, 2.5)]}, [], GOOD_CTX)
    assert any("frozen" in h for h in holds)


def test_script_length_and_clip_count_hold():
    assert pg.assess(GOOD_QA, [], {**GOOD_CTX, "word_count": 40})[0]
    assert pg.assess(GOOD_QA, [], {**GOOD_CTX, "word_count": 150})[0]
    assert pg.assess(GOOD_QA, [], {**GOOD_CTX, "clip_count": 2})[0]


def test_stock_footage_and_topic_fallback_are_notes_not_holds():
    holds, notes = pg.assess(GOOD_QA, [], {**GOOD_CTX, "footage_source": "stock", "topic_fallback": True})
    assert holds == []
    assert len(notes) == 2


def test_warn_mode_is_opt_in(monkeypatch):
    monkeypatch.delenv("POLISH_GATE", raising=False)
    assert pg.enforced()
    monkeypatch.setenv("POLISH_GATE", "warn")
    assert not pg.enforced()


def test_parsers_read_ffmpeg_output():
    err = ("[blackdetect @ 0x1] black_start:12.04 black_end:12.88 black_duration:0.84\n"
           "[freezedetect @ 0x2] lavfi.freezedetect.freeze_start: 20.5\n"
           "[freezedetect @ 0x2] lavfi.freezedetect.freeze_duration: 2.4\n"
           "[freezedetect @ 0x2] lavfi.freezedetect.freeze_end: 22.9\n")
    assert pg.parse_blackdetect(err) == [(12.04, 0.84)]
    assert pg.parse_freezedetect(err) == [(20.5, 2.4)]


def test_a_repeat_on_the_same_channel_holds():
    holds, _ = pg.assess(GOOD_QA, [], {**GOOD_CTX, "repeat_of": ["2026-12-01 wOUzLhLqrss (topic)"]})
    assert holds and "already published" in holds[0]
