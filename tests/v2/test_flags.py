"""
tests/v2/test_flags.py
Feature-flag matrix tests.

Run: python -m pytest tests/v2/test_flags.py -v
"""

import pytest
from v2.flags import DEFAULTS, FLAG_NAMES, FlagError, is_enabled, snapshot


class TestDefaults:
    def test_all_pipeline_flags_default_off(self, monkeypatch):
        for name in DEFAULTS:
            monkeypatch.delenv(name, raising=False)
        for name in FLAG_NAMES:
            if name == "HUMAN_APPROVAL_REQUIRED":
                continue
            assert is_enabled(name) is False, f"{name} must default to False (main untouched)"

    def test_human_approval_defaults_on(self, monkeypatch):
        monkeypatch.delenv("HUMAN_APPROVAL_REQUIRED", raising=False)
        assert is_enabled("HUMAN_APPROVAL_REQUIRED") is True

    def test_two_uploads_per_day_defaults_off(self, monkeypatch):
        """Direct guardrail check: cadence never increases automatically."""
        monkeypatch.delenv("TWO_UPLOADS_PER_DAY", raising=False)
        assert is_enabled("TWO_UPLOADS_PER_DAY") is False

    def test_ai_footage_defaults_off(self, monkeypatch):
        """No assumed paid spend — PIAPI_KEY has never been configured (confirmed)."""
        monkeypatch.delenv("V2_AI_FOOTAGE", raising=False)
        assert is_enabled("V2_AI_FOOTAGE") is False


class TestEnvOverride:
    def test_explicit_true_enables(self, monkeypatch):
        monkeypatch.setenv("V2_TOPIC_ENGINE", "true")
        assert is_enabled("V2_TOPIC_ENGINE") is True

    def test_explicit_false_disables_even_default_true_flag(self, monkeypatch):
        monkeypatch.setenv("HUMAN_APPROVAL_REQUIRED", "false")
        assert is_enabled("HUMAN_APPROVAL_REQUIRED") is False

    def test_various_truthy_spellings(self, monkeypatch):
        for val in ("1", "true", "yes", "on", "TRUE", "On"):
            monkeypatch.setenv("V2_DASHBOARD", val)
            assert is_enabled("V2_DASHBOARD") is True

    def test_various_falsy_spellings(self, monkeypatch):
        for val in ("0", "false", "no", "off"):
            monkeypatch.setenv("V2_DASHBOARD", val)
            assert is_enabled("V2_DASHBOARD") is False


class TestErrorHandling:
    def test_unknown_flag_raises(self):
        with pytest.raises(FlagError):
            is_enabled("V2_MADE_UP_FLAG")

    def test_unparseable_value_raises_rather_than_guessing(self, monkeypatch):
        monkeypatch.setenv("V2_TOPIC_ENGINE", "maybe")
        with pytest.raises(FlagError):
            is_enabled("V2_TOPIC_ENGINE")


class TestSnapshot:
    def test_snapshot_captures_all_flags(self, monkeypatch):
        for name in FLAG_NAMES:
            monkeypatch.delenv(name, raising=False)
        snap = snapshot()
        assert set(snap.values.keys()) == set(FLAG_NAMES)

    def test_snapshot_reflects_env_at_call_time(self, monkeypatch):
        monkeypatch.setenv("V2_QUALITY_GATE", "true")
        snap = snapshot()
        assert snap["V2_QUALITY_GATE"] is True
