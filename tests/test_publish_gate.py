"""
tests/test_publish_gate.py
Per-channel publishing cadence (channels/<channel>.yaml → publishing:).

Run: python -m pytest tests/test_publish_gate.py -v
"""

from datetime import datetime, timezone
from unittest.mock import patch

import pipeline

MON = datetime(2026, 10, 12, 14, 0, tzinfo=timezone.utc)
TUE = datetime(2026, 10, 13, 14, 0, tzinfo=timezone.utc)


def _cfg(publishing):
    return patch.object(pipeline, "_load_channel_config", return_value={"publishing": publishing})


def test_paused_channel_never_publishes(monkeypatch):
    monkeypatch.delenv("FORCE_PUBLISH", raising=False)
    with _cfg({"paused": True}):
        allowed, why = pipeline.publish_gate("tech", MON)
    assert not allowed and "paused" in why


def test_days_list_limits_publishing(monkeypatch):
    monkeypatch.delenv("FORCE_PUBLISH", raising=False)
    with _cfg({"days": ["mon", "wed", "fri"]}):
        assert pipeline.publish_gate("finance", MON)[0] is True
        assert pipeline.publish_gate("finance", TUE)[0] is False


def test_day_names_are_forgiving(monkeypatch):
    monkeypatch.delenv("FORCE_PUBLISH", raising=False)
    with _cfg({"days": ["Monday", "WED"]}):
        assert pipeline.publish_gate("finance", MON)[0] is True


def test_no_publishing_block_means_daily(monkeypatch):
    monkeypatch.delenv("FORCE_PUBLISH", raising=False)
    with patch.object(pipeline, "_load_channel_config", return_value={}):
        assert pipeline.publish_gate("luxury", TUE)[0] is True


def test_force_publish_overrides_pause(monkeypatch):
    monkeypatch.setenv("FORCE_PUBLISH", "1")
    with _cfg({"paused": True}):
        assert pipeline.publish_gate("tech", MON)[0] is True


def test_unreadable_config_fails_open(monkeypatch):
    monkeypatch.delenv("FORCE_PUBLISH", raising=False)
    with patch.object(pipeline, "_load_channel_config", side_effect=OSError("missing")):
        assert pipeline.publish_gate("luxury", MON)[0] is True


def test_shipped_channel_configs(monkeypatch):
    """The committed YAMLs: tech paused, finance Mon/Wed/Fri, luxury daily."""
    monkeypatch.delenv("FORCE_PUBLISH", raising=False)
    assert pipeline.publish_gate("tech", MON)[0] is False
    assert pipeline.publish_gate("finance", MON)[0] is True
    assert pipeline.publish_gate("finance", TUE)[0] is False
    assert pipeline.publish_gate("luxury", TUE)[0] is True
