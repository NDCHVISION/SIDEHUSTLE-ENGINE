"""
tests/v2/test_providers.py
Provider adapter tests. The OpenAI/ElevenLabs wrapper tests mock the
legacy generate_script/generate_voice modules — no live API keys used or
required, consistent with docs/v2/CURRENT_SYSTEM_MAP.md's confirmed
funded-provider set (this test suite must run identically whether or not
those keys are present in the environment).

Run: python -m pytest tests/v2/test_providers.py -v
"""

import sys
import types
from pathlib import Path
from unittest.mock import patch

import pytest
from v2.providers import (
    ElevenLabsOrGTTSVoiceProvider,
    GTTS_COST,
    OpenAIScriptProvider,
    ScriptPrompt,
    VoiceConfig,
    estimate_elevenlabs_cost,
    estimate_openai_cost,
)


class TestCostEstimation:
    def test_openai_cost_scales_with_tokens(self):
        small = estimate_openai_cost("gpt-4o", input_tokens=100, output_tokens=100)
        large = estimate_openai_cost("gpt-4o", input_tokens=1000, output_tokens=1000)
        assert small < large

    def test_openai_cost_unknown_model_returns_none(self):
        assert estimate_openai_cost("some-future-model", 100, 100) is None

    def test_openai_cost_is_positive_for_known_model(self):
        cost = estimate_openai_cost("gpt-4o", input_tokens=500, output_tokens=200)
        assert cost is not None
        assert cost > 0

    def test_elevenlabs_cost_scales_with_length(self):
        short = estimate_elevenlabs_cost(100)
        long = estimate_elevenlabs_cost(1000)
        assert long == pytest.approx(short * 10)

    def test_gtts_is_genuinely_free(self):
        assert GTTS_COST == 0.0


@pytest.fixture
def fake_generate_script_module():
    """
    Injects a fake `generate_script` module into sys.modules so
    OpenAIScriptProvider's `import generate_script as legacy` resolves to a
    controllable stand-in instead of the real OpenAI-calling module.
    """
    fake = types.ModuleType("generate_script")

    def fake_generate(cfg, hook, topic, affiliates, research_brief=""):
        return {
            "title_a": "Test Title A",
            "title_b": "Test Title B",
            "description": "Test description",
            "script": "This is a test script.",
            "tags": ["test", "finance"],
            "word_count": 6,
        }

    fake.generate_script = fake_generate
    sys.modules["generate_script"] = fake
    yield fake
    del sys.modules["generate_script"]


@pytest.fixture
def failing_generate_script_module():
    fake = types.ModuleType("generate_script")

    def always_fails(cfg, hook, topic, affiliates, research_brief=""):
        raise ConnectionError("simulated API outage")

    fake.generate_script = always_fails
    sys.modules["generate_script"] = fake
    yield fake
    del sys.modules["generate_script"]


class TestOpenAIScriptProviderWrapper:
    def test_successful_generation_returns_logged_result(self, fake_generate_script_module):
        provider = OpenAIScriptProvider()
        prompt = ScriptPrompt(
            channel="finance", topic="compound interest", hook="test hook",
            evidence_summary="test evidence", target_duration_seconds=30,
        )
        result = provider.generate_script(prompt)
        assert result.title_a == "Test Title A"
        assert result.log.succeeded is True
        assert result.log.provider == "openai"
        assert result.log.retry_count == 0
        assert result.log.latency_seconds >= 0

    def test_retries_and_eventually_raises_on_persistent_failure(self, failing_generate_script_module):
        provider = OpenAIScriptProvider(max_retries=2)
        prompt = ScriptPrompt(
            channel="finance", topic="x", hook="x", evidence_summary="x", target_duration_seconds=30,
        )
        with patch("time.sleep"):  # don't actually wait during the test
            with pytest.raises(RuntimeError):
                provider.generate_script(prompt)

    def test_cost_is_attached_to_log(self, fake_generate_script_module):
        provider = OpenAIScriptProvider()
        prompt = ScriptPrompt(
            channel="finance", topic="x", hook="x", evidence_summary="x" * 200, target_duration_seconds=30,
        )
        result = provider.generate_script(prompt)
        assert result.log.cost_usd is not None
        assert result.log.cost_usd >= 0


@pytest.fixture
def fake_generate_voice_module():
    fake = types.ModuleType("generate_voice")

    def fake_synth(script, voice_id, output_path, channel=""):
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        Path(output_path).write_bytes(b"fake audio bytes")
        return output_path

    fake.generate_voice = fake_synth
    sys.modules["generate_voice"] = fake
    yield fake
    del sys.modules["generate_voice"]


class TestVoiceProviderWrapper:
    def test_tracks_provider_used_when_key_and_voice_id_present(self, fake_generate_voice_module, monkeypatch, tmp_path):
        monkeypatch.setenv("ELEVENLABS_API_KEY", "fake-key-for-test")
        provider = ElevenLabsOrGTTSVoiceProvider()
        config = VoiceConfig(channel="finance", voice_id="voice_123", mode="premium")
        result = provider.synthesize("test script", config, str(tmp_path / "out.mp3"))
        assert result.provider_used == "elevenlabs"
        assert result.log.cost_usd is not None
        assert result.log.cost_usd > 0

    def test_falls_back_to_gtts_when_no_api_key(self, fake_generate_voice_module, monkeypatch, tmp_path):
        monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
        provider = ElevenLabsOrGTTSVoiceProvider()
        config = VoiceConfig(channel="finance", voice_id="voice_123", mode="premium")
        result = provider.synthesize("test script", config, str(tmp_path / "out.mp3"))
        assert result.provider_used == "gtts"
        assert result.log.cost_usd == 0.0

    def test_free_mode_always_uses_gtts(self, fake_generate_voice_module, monkeypatch, tmp_path):
        monkeypatch.setenv("ELEVENLABS_API_KEY", "fake-key-for-test")
        provider = ElevenLabsOrGTTSVoiceProvider()
        config = VoiceConfig(channel="finance", voice_id="voice_123", mode="free")
        result = provider.synthesize("test script", config, str(tmp_path / "out.mp3"))
        assert result.provider_used == "gtts"

    def test_output_file_actually_created(self, fake_generate_voice_module, monkeypatch, tmp_path):
        monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
        provider = ElevenLabsOrGTTSVoiceProvider()
        config = VoiceConfig(channel="finance", voice_id=None, mode="free")
        out_path = str(tmp_path / "out.mp3")
        result = provider.synthesize("test script", config, out_path)
        assert Path(result.output_path).exists()
