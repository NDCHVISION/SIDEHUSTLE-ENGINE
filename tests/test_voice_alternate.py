"""Tech voice test: free voice every other day, balanced against the opening test."""
import sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "youtube"))

import generate_voice as gv  # noqa: E402
import heroes  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DAYS = [date(2026, 12, 28) + timedelta(days=i) for i in range(20)]


def _cfg(ch):
    return yaml.safe_load((ROOT / f"youtube/channels/{ch}.yaml").read_text(encoding="utf-8"))


def test_only_tech_alternates_and_each_voice_gets_both_openings():
    pairs = Counter((gv.planned_voice(_cfg("tech"), d), heroes.object_day(d)) for d in DAYS)
    assert len(pairs) == 4 and set(pairs.values()) == {5}
    for ch in ("finance", "luxury"):
        assert {gv.planned_voice(_cfg(ch), d) for d in DAYS} == {"elevenlabs"}


@pytest.fixture
def voices(monkeypatch):
    monkeypatch.setenv("VOICE_MODE", "premium")
    monkeypatch.setenv("ELEVENLABS_API_KEY", "k")
    monkeypatch.setattr(gv, "_eleven_down", "")
    monkeypatch.setattr(gv, "_PROVIDERS", {})
    monkeypatch.setattr(gv, "_generate_elevenlabs", lambda s, v, o, c: o)
    import free_voice
    monkeypatch.setattr(free_voice, "generate_free_voice", lambda s, o, c: o)
    return free_voice


def test_free_day_spends_no_credits_and_reports_no_outage(voices, monkeypatch):
    monkeypatch.setattr(gv, "_generate_elevenlabs", lambda *a: pytest.fail("spent credits"))
    assert gv.voice_provider(gv.generate_voice("hi", "v", "a.mp3", "tech", prefer_free=True)) == "kokoro"
    assert gv.fallback_reason() == ""


def test_paid_day_uses_elevenlabs(voices):
    assert gv.voice_provider(gv.generate_voice("hi", "v", "a.mp3", "tech")) == "elevenlabs"


def test_free_voice_failure_still_publishes_with_elevenlabs(voices, monkeypatch):
    def broken(*a):
        raise OSError("model missing")
    monkeypatch.setattr(voices, "generate_free_voice", broken)
    assert gv.voice_provider(gv.generate_voice("hi", "v", "a.mp3", "tech", prefer_free=True)) == "elevenlabs"
