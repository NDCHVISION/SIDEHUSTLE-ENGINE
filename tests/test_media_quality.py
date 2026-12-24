"""
tests/test_media_quality.py
Word-synced captions, shot pacing, voice timestamps, and a real smoke render
of generate_video() with synthetic footage + voice.

Run: python -m pytest tests/test_media_quality.py -v
"""

import base64
import json
import shutil
import subprocess
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

import generate_voice
import media_quality as mq


def _alignment(text: str, per_char: float = 0.05):
    chars = list(text)
    starts = [i * per_char for i in range(len(chars))]
    ends = [s + per_char for s in starts]
    return {"characters": chars, "character_start_times_seconds": starts, "character_end_times_seconds": ends}


class TestWordTimings:
    def test_collapses_characters_into_words(self):
        words = mq.word_timings_from_alignment(_alignment("Save more. Spend less"))
        assert [w["word"] for w in words] == ["Save", "more.", "Spend", "less"]
        assert words[0]["start"] == 0.0
        assert words[1]["start"] > words[0]["end"] - 1e-9

    @pytest.mark.parametrize("bad", [None, {}, {"characters": ["a"]}, {
        "characters": ["a", "b"], "character_start_times_seconds": [0], "character_end_times_seconds": [0.1, 0.2]}])
    def test_malformed_alignment_returns_empty(self, bad):
        assert mq.word_timings_from_alignment(bad) == []

    def test_sidecar_round_trip(self, tmp_path):
        voice = str(tmp_path / "v.mp3")
        words = [{"word": "Hi", "start": 0.0, "end": 0.2}]
        mq.write_words_sidecar(voice, words)
        assert mq.read_words_sidecar(voice) == words
        assert mq.read_words_sidecar(str(tmp_path / "missing.mp3")) == []


class TestCaptionChunks:
    def test_two_to_three_words_and_breaks_on_punctuation(self):
        words = mq.word_timings_from_alignment(_alignment("Most people never check this. It costs them thousands"))
        chunks = mq.caption_chunks(words)
        texts = [" ".join(w["word"] for w in c["words"]) for c in chunks]
        assert all(len(c["words"]) <= 3 for c in chunks)
        assert any(t.endswith("this.") for t in texts)
        assert " ".join(texts) == "Most people never check this. It costs them thousands"

    def test_chunks_are_contiguous(self):
        words = [{"word": w, "start": i * 0.5, "end": i * 0.5 + 0.3} for i, w in enumerate("a b c d e f".split())]
        chunks = mq.caption_chunks(words)
        for a, b in zip(chunks, chunks[1:]):
            assert a["end"] >= b["start"]


class TestPlanShots:
    def test_covers_total_with_short_rotating_shots(self):
        shots = mq.plan_shots([10.0, 8.0, 12.0], total=40.0, shot_len=2.2)
        assert abs(sum(s["end"] - s["start"] for s in shots) - 40.0) < 0.01
        assert all(s["end"] - s["start"] <= 2.2 + 1e-6 for s in shots)
        assert all(a["clip"] != b["clip"] for a, b in zip(shots, shots[1:]))

    def test_follows_clip_order_without_cycling_back(self):
        durs = [6.0] * 8
        shots = mq.plan_shots(durs, total=40.0, shot_len=2.2)
        firsts = {}
        for n, s in enumerate(shots):
            firsts.setdefault(s["clip"], n)
        assert [c for c, _ in sorted(firsts.items(), key=lambda kv: kv[1])] == list(range(8))
        # the opening clips never return in the last quarter of the video
        assert all(s["clip"] >= 6 for s in shots[-4:])
        assert all(a["clip"] != b["clip"] for a, b in zip(shots, shots[1:]))

    def test_odd_clip_count_uses_every_clip(self):
        shots = mq.plan_shots([5.0] * 5, total=30.0, shot_len=2.2)
        assert {s["clip"] for s in shots} == set(range(5))
        assert all(a["clip"] != b["clip"] for a, b in zip(shots, shots[1:]))

    def test_short_clips_wrap_instead_of_overrunning(self):
        shots = mq.plan_shots([3.0], total=10.0, shot_len=2.2)
        assert all(0 <= s["start"] < s["end"] <= 3.0 for s in shots)

    def test_unusable_input(self):
        assert mq.plan_shots([], 10) == []
        assert mq.plan_shots([0.1], 10) == []


class TestVoiceTimestamps:
    def test_with_timestamps_writes_audio_and_sidecar(self, tmp_path, monkeypatch):
        monkeypatch.setenv("ELEVENLABS_API_KEY", "k")
        resp = MagicMock()
        resp.json.return_value = {"audio_base64": base64.b64encode(b"ID3fake").decode(),
                                  "alignment": _alignment("Hello there")}
        with patch.object(generate_voice.requests, "post", return_value=resp) as post:
            out = generate_voice._generate_elevenlabs("Hello there", "voice", str(tmp_path / "v.mp3"), "finance")
        assert post.call_args.args[0].endswith("/with-timestamps")
        assert post.call_args.kwargs["json"]["model_id"] == "eleven_multilingual_v2"
        assert Path(out).read_bytes() == b"ID3fake"
        assert [w["word"] for w in mq.read_words_sidecar(out)] == ["Hello", "there"]

    def test_falls_back_to_plain_endpoint(self, tmp_path, monkeypatch):
        monkeypatch.setenv("ELEVENLABS_API_KEY", "k")
        plain = MagicMock(content=b"ID3plain")
        with patch.object(generate_voice.requests, "post", side_effect=[RuntimeError("ts down"), plain]):
            out = generate_voice._generate_elevenlabs("Hi", "voice", str(tmp_path / "v.mp3"), "tech")
        assert Path(out).read_bytes() == b"ID3plain"
        assert mq.read_words_sidecar(out) == []


class TestMusicBed:
    def test_no_key_returns_none(self, monkeypatch, tmp_path):
        monkeypatch.setenv("MUSIC_SOURCE", "elevenlabs")
        monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
        assert mq.generate_music_bed("finance", str(tmp_path / "m.mp3")) is None

    def test_free_by_default_and_never_calls_the_paid_api(self, monkeypatch, tmp_path):
        monkeypatch.delenv("MUSIC_SOURCE", raising=False)
        monkeypatch.setenv("ELEVENLABS_API_KEY", "k")
        with patch.object(mq.requests, "post", side_effect=AssertionError("paid call")):
            out = mq.generate_music_bed("tech", str(tmp_path / "m.mp3"))
        assert out and (tmp_path / "m.mp3").stat().st_size > 50_000

    def test_api_failure_is_non_fatal(self, monkeypatch, tmp_path):
        monkeypatch.setenv("MUSIC_SOURCE", "elevenlabs")
        monkeypatch.setenv("ELEVENLABS_API_KEY", "k")
        with patch.object(mq.requests, "post", side_effect=RuntimeError("down")):
            assert mq.generate_music_bed("luxury", str(tmp_path / "m.mp3")) is None


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")
def test_smoke_render_with_synced_captions_hook_card_and_music(tmp_path):
    """End-to-end: synthetic clips + voice + word sidecar + music → a real MP4."""
    import generate_video

    def make_clip(name, color, secs):
        path = tmp_path / name
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                        f"color=c={color}:s=640x360:d={secs}", "-r", "30", str(path)], check=True)
        return str(path)

    clips = [make_clip("a.mp4", "red", 5), make_clip("b.mp4", "blue", 4)]
    voice = tmp_path / "voice.mp3"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=f=220:d=6", str(voice)], check=True)
    music = tmp_path / "music.mp3"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=f=110:d=3", str(music)], check=True)
    script = "Most people never check this. It quietly costs them thousands every single year"
    mq.write_words_sidecar(str(voice), mq.word_timings_from_alignment(_alignment(script, 0.07)))

    out = generate_video.generate_video(
        footage_paths=clips, voice_path=str(voice), script=script, channel_config={},
        output_path=str(tmp_path / "out.mp4"), hook_text="The account you forgot to check #Shorts",
        music_path=str(music),
    )
    probe = subprocess.run(["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", out],
                           capture_output=True, text=True, check=True)
    info = json.loads(probe.stdout)
    video = next(s for s in info["streams"] if s["codec_type"] == "video")
    assert (video["width"], video["height"]) == (1080, 1920)
    assert any(s["codec_type"] == "audio" for s in info["streams"])
    assert float(info["format"]["duration"]) >= 5.9  # full voice kept, no 0.3 s trim
