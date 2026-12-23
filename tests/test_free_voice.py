"""youtube/free_voice.py: spoken form, caption timings, one voice per long video."""
import json
import shutil
import sys
import types
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "youtube"))
import free_voice as fv  # noqa: E402
import longform as lf  # noqa: E402


@pytest.mark.parametrize("written, said", [
    ("A $50,000 suite.", "A 50000 dollar suite."),
    ("They paid $50,000 for it.", "They paid 50000 dollars for it."),
    ("The $500 is gone.", "The 500 dollars is gone."),
    ("It cost $1,200.50.", "It cost 1200 dollars and 50 cents."),
    ("$1 or $0.40", "1 dollar or 40 cents"),
    ("A $2.5 million yacht costs $2.5 million.", "A 2.5 million dollar yacht costs 2.5 million dollars."),
    ("$20M+ and $100/month", "20 million dollars or more and 100 dollars a month"),
    ("Tip $2-$5.", "Tip 2 to 5 dollars."),
    ("Your 401(k), a W-2.", "Your four oh one kay, a W two."),
    ("FDIC-insured CDs and an APR", "F D I C insured C D's and an eh P R"),
    ("In 1987, 1,500 adults by 2026.", "In 19 87, 1,500 adults by 20 26."),
    ("At 7:30 or 6:00 PM", "At 7 30 or 6 PM"),
    ("Your PIN is not NASA.", "Your PIN is not NASA."),
])
def test_spoken_form(written, said):
    tokens = written.split()
    spoken = fv.spoken_words(tokens)
    assert len(spoken) == len(tokens) and " ".join(spoken) == said


def test_no_dollar_sign_survives_any_saved_script():
    root = Path(fv.__file__).parent
    for p in root.glob("handmade_longform/*/*.json"):
        text = " ".join(s["text"] for s in json.loads(p.read_text())["sections"])
        assert "$" not in " ".join(fv.spoken_words(text.split())), p.name


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_timings_cover_every_written_word_in_order(tmp_path, monkeypatch):
    np = pytest.importorskip("numpy")
    engine = types.SimpleNamespace(
        create=lambda text, **k: (np.zeros(24000 * 2, dtype="float32") + 0.1, 24000),
        tokenizer=types.SimpleNamespace(phonemize=lambda s, lang: s))
    monkeypatch.setattr(fv, "_get_engine", lambda: engine)
    script = "Pay $50,000 now. Your 401(k) can wait, for a year."
    out = fv.generate_free_voice(script, str(tmp_path / "v.mp3"), "finance")
    words = json.loads(Path(out + ".words.json").read_text())
    assert [w["word"] for w in words] == script.split()  # captions show the written form
    assert all(a["end"] <= b["start"] + 0.002 for a, b in zip(words, words[1:]))
    assert words[3]["start"] == pytest.approx(2.22, abs=0.02) and words[-1]["end"] == pytest.approx(4.22, abs=0.02)


def test_words_after_a_comma_start_after_the_pause():
    np = pytest.importorskip("numpy")
    tone = np.full(24000, 0.3, dtype="float32")
    audio = np.concatenate([np.zeros(4800), tone, np.zeros(9600), tone]).astype("float32")  # talk 0.2-1.2, 1.6-2.6
    engine = types.SimpleNamespace(tokenizer=types.SimpleNamespace(phonemize=lambda s, lang: s))
    starts = fv._word_starts(audio, 24000, ["aaaa", "bbbb,", "cccc", "dddd."], engine)
    assert starts == pytest.approx([0.2, 0.7, 1.6, 2.1, 2.6], abs=0.02)


def test_bad_download_is_refused(tmp_path, monkeypatch):
    monkeypatch.setenv("KOKORO_DIR", str(tmp_path))
    for name in fv.MODEL_FILES:
        (tmp_path / name).write_bytes(b"not the model")

    def offline(*a, **k):
        raise fv.requests.ConnectionError("offline")

    monkeypatch.setattr(fv.requests, "get", offline)
    with pytest.raises(RuntimeError, match="checksum"):
        fv._fetch_model()


def test_long_video_never_mixes_voices(monkeypatch):
    import generate_voice as gv
    made = {"/w/s00_voice.mp3": "elevenlabs", "/w/s01_voice.mp3": "kokoro"}
    monkeypatch.setattr(gv, "_PROVIDERS", made)

    def voice(text, vid, out, channel=""):
        made[out] = "kokoro"
        return out

    monkeypatch.setattr(gv, "generate_voice", voice)
    out = lf.one_voice(list(made), [{"text": "a"}, {"text": "b"}], "v", "luxury")
    assert out == ["/w/s00_voice_free.mp3", "/w/s01_voice.mp3"]
    assert {gv.voice_provider(v) for v in out} == {"kokoro"}
