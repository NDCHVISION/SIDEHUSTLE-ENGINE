"""bandwidth/health_check.py: skip on GitHub-hosted runners, alert elsewhere."""

import pytest

from bandwidth import health_check


def test_skips_on_github_hosted_runner(monkeypatch):
    monkeypatch.setenv("RUNNER_ENVIRONMENT", "github-hosted")
    called = {"docker": False, "alert": False}
    monkeypatch.setattr(health_check, "get_running_containers", lambda: called.__setitem__("docker", True) or [])
    monkeypatch.setattr(health_check, "send_discord_alert", lambda s: called.__setitem__("alert", True))
    with pytest.raises(SystemExit) as exc:
        health_check.main()
    assert exc.value.code == 0
    assert called == {"docker": False, "alert": False}


def test_still_alerts_on_self_hosted_when_down(monkeypatch):
    monkeypatch.setenv("RUNNER_ENVIRONMENT", "self-hosted")
    monkeypatch.setattr(health_check, "get_running_containers", lambda: ["honeygain"])
    alerts = []
    monkeypatch.setattr(health_check, "send_discord_alert", alerts.append)
    with pytest.raises(SystemExit) as exc:
        health_check.main()
    assert exc.value.code == 1
    assert "earnapp" in alerts[0] and "honeygain" not in alerts[0]


def test_passes_on_self_hosted_when_all_up(monkeypatch):
    monkeypatch.delenv("RUNNER_ENVIRONMENT", raising=False)
    monkeypatch.setattr(health_check, "get_running_containers", lambda: list(health_check.EXPECTED_CONTAINERS))
    with pytest.raises(SystemExit) as exc:
        health_check.main()
    assert exc.value.code == 0
