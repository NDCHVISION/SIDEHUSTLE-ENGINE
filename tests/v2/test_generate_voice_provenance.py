"""
tests/v2/test_generate_voice_provenance.py
Tests for youtube/generate_voice.py's generate_voice_with_provenance() —
the purely-additive function added to give youtube/v2/providers.py real
provider transparency (preferred/attempted/selected/fallback_reason)
instead of inferring provider_used from input presence alone.

generate_voice() itself (what youtube/pipeline.py / production calls) is
untouched — not tested or exercised here, deliberately, since this pass
must not risk changing production voice-generation behavior.

_generate_elevenlabs/_generate_gtts are mocked at the module level so no
real network call (ElevenLabs HTTP API or Google's gTTS endpoint) happens
in this suite.

Run: python -m pytest tests/v2/test_generate_voice_provenance.py -v
"""

import pytest
from unittest.mock import patch

import generate_voice


class TestGenerateVoiceWithProvenance:
    def test_premium_mode_with_key_and_voice_id_succeeds_via_elevenlabs(self, monkeypatch):
        monkeypatch.setenv("ELEVENLABS_API_KEY", "fake-key-for-test")
        with patch.object(generate_voice, "_generate_elevenlabs", return_value="/fake/out.mp3") as mock_el:
            path, provider, reason = generate_voice.generate_voice_with_provenance(
                script="test script", voice_id="voice_123", output_path="/fake/out.mp3",
                channel="finance", mode="premium",
            )
        assert path == "/fake/out.mp3"
        assert provider == "elevenlabs"
        assert reason is None
        mock_el.assert_called_once()

    def test_free_mode_never_attempts_elevenlabs(self, monkeypatch):
        monkeypatch.setenv("ELEVENLABS_API_KEY", "fake-key-for-test")
        with patch.object(generate_voice, "_generate_elevenlabs") as mock_el, \
             patch.object(generate_voice, "_generate_gtts", return_value="/fake/out.mp3") as mock_gtts:
            path, provider, reason = generate_voice.generate_voice_with_provenance(
                script="test script", voice_id="voice_123", output_path="/fake/out.mp3",
                channel="finance", mode="free",
            )
        assert provider == "gtts"
        assert reason == "mode_not_premium"
        mock_el.assert_not_called()
        mock_gtts.assert_called_once()

    def test_missing_api_key_falls_back_without_attempting_elevenlabs(self, monkeypatch):
        monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
        with patch.object(generate_voice, "_generate_elevenlabs") as mock_el, \
             patch.object(generate_voice, "_generate_gtts", return_value="/fake/out.mp3"):
            path, provider, reason = generate_voice.generate_voice_with_provenance(
                script="test script", voice_id="voice_123", output_path="/fake/out.mp3",
                channel="finance", mode="premium",
            )
        assert provider == "gtts"
        assert reason == "missing_api_key"
        mock_el.assert_not_called()

    def test_missing_voice_id_falls_back_without_attempting_elevenlabs(self, monkeypatch):
        monkeypatch.setenv("ELEVENLABS_API_KEY", "fake-key-for-test")
        with patch.object(generate_voice, "_generate_elevenlabs") as mock_el, \
             patch.object(generate_voice, "_generate_gtts", return_value="/fake/out.mp3"):
            path, provider, reason = generate_voice.generate_voice_with_provenance(
                script="test script", voice_id="", output_path="/fake/out.mp3",
                channel="finance", mode="premium",
            )
        assert provider == "gtts"
        assert reason == "missing_voice_id"
        mock_el.assert_not_called()

    def test_elevenlabs_attempted_and_failing_reports_the_real_error(self, monkeypatch):
        """The core fix this function exists for: an ElevenLabs call that
        is genuinely attempted and fails must be reported as such, never
        silently reported as if ElevenLabs succeeded."""
        monkeypatch.setenv("ELEVENLABS_API_KEY", "fake-key-for-test")
        with patch.object(generate_voice, "_generate_elevenlabs", side_effect=RuntimeError("simulated 500")) as mock_el, \
             patch.object(generate_voice, "_generate_gtts", return_value="/fake/out.mp3") as mock_gtts:
            path, provider, reason = generate_voice.generate_voice_with_provenance(
                script="test script", voice_id="voice_123", output_path="/fake/out.mp3",
                channel="finance", mode="premium",
            )
        assert provider == "gtts"
        assert reason == "elevenlabs_call_failed:simulated 500"
        mock_el.assert_called_once()
        mock_gtts.assert_called_once()

    def test_default_mode_is_premium(self, monkeypatch):
        monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
        with patch.object(generate_voice, "_generate_gtts", return_value="/fake/out.mp3"):
            _, provider, reason = generate_voice.generate_voice_with_provenance(
                script="test script", voice_id="voice_123", output_path="/fake/out.mp3",
            )
        assert reason == "missing_api_key"  # proves it evaluated the premium path, not mode_not_premium

    def test_does_not_modify_existing_generate_voice_function(self, monkeypatch):
        """generate_voice() itself (production's entry point) must remain
        unaffected by this addition. Outside premium mode it still uses gTTS
        when ElevenLabs is unavailable."""
        monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
        monkeypatch.setenv("VOICE_MODE", "preview")
        with patch.object(generate_voice, "_generate_gtts", return_value="/fake/out.mp3") as mock_gtts:
            result = generate_voice.generate_voice(
                script="test script", voice_id="voice_123", output_path="/fake/out.mp3", channel="finance",
            )
        assert result == "/fake/out.mp3"
        mock_gtts.assert_called_once()


class TestPremiumFallsBackToFreeVoice:
    """Owner's decision, Dec 23, 2026: with ElevenLabs out, use the free voice, never gTTS."""

    @pytest.fixture(autouse=True)
    def fresh(self, monkeypatch):
        monkeypatch.setattr(generate_voice, "_eleven_down", "")
        monkeypatch.setattr(generate_voice, "_PROVIDERS", {})
        monkeypatch.setenv("ELEVENLABS_API_KEY", "k")
        monkeypatch.setenv("VOICE_MODE", "premium")

    @pytest.fixture
    def free(self):
        import free_voice
        with patch.object(free_voice, "generate_free_voice", side_effect=lambda s, out, ch="": out) as m, \
             patch.object(generate_voice, "_generate_gtts") as gtts:
            yield m
            gtts.assert_not_called()

    def test_elevenlabs_is_still_first(self, free):
        with patch.object(generate_voice, "_generate_elevenlabs", return_value="/f/a.mp3"):
            assert generate_voice.generate_voice("s", "v", "/f/a.mp3", "finance") == "/f/a.mp3"
        free.assert_not_called()
        assert generate_voice.voice_provider("/f/a.mp3") == "elevenlabs" and not generate_voice.fallback_reason()

    def test_failure_uses_free_voice_and_stays_on_it(self, free):
        with patch.object(generate_voice, "_generate_elevenlabs", side_effect=Exception("401")) as eleven:
            generate_voice.generate_voice("s", "v", "/f/a.mp3", "finance")
            generate_voice.generate_voice("s", "v", "/f/b.mp3", "finance")
        assert eleven.call_count == 1 and free.call_count == 2
        assert generate_voice.voice_provider("/f/b.mp3") == "kokoro" and "401" in generate_voice.fallback_reason()

    def test_missing_key_or_voice_id_uses_free_voice(self, free, monkeypatch):
        generate_voice.generate_voice("s", "", "/f/a.mp3", "luxury")
        assert "voice id" in generate_voice.fallback_reason()

    def test_free_mode_never_calls_elevenlabs(self, free, monkeypatch):
        monkeypatch.setenv("VOICE_MODE", "free")
        with patch.object(generate_voice, "_generate_elevenlabs") as eleven:
            generate_voice.generate_voice("s", "v", "/f/a.mp3", "tech")
        eleven.assert_not_called()

    def test_both_voices_down_raises_instead_of_gtts(self):
        import free_voice
        with patch.object(generate_voice, "_generate_elevenlabs", side_effect=Exception("401")), \
             patch.object(free_voice, "generate_free_voice", side_effect=RuntimeError("no model")), \
             patch.object(generate_voice, "_generate_gtts") as gtts:
            with pytest.raises(RuntimeError, match="401.*no model"):
                generate_voice.generate_voice("s", "v", "/f/a.mp3", "finance")
        gtts.assert_not_called()
