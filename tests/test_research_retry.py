import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).parent.parent / "youtube"))
import research  # noqa: E402


def _resp(code, body=None):
    r = MagicMock(status_code=code, headers={})
    r.json.return_value = body or {}
    r.raise_for_status.side_effect = None if code == 200 else Exception(f"{code}")
    return r


def test_retries_after_rate_limit(monkeypatch):
    monkeypatch.setenv("PERPLEXITY_API_KEY", "k")
    ok = _resp(200, {"choices": [{"message": {"content": "brief"}}]})
    with patch.object(research.requests, "post", side_effect=[_resp(429), ok]) as post, \
         patch.object(research.time, "sleep") as sleep:
        assert research.research_topic("t", "finance") == "brief"
    assert post.call_count == 2 and sleep.called


def test_retries_server_error_and_timeout(monkeypatch):
    monkeypatch.setenv("PERPLEXITY_API_KEY", "k")
    ok = _resp(200, {"choices": [{"message": {"content": "brief"}}]})
    with patch.object(research.requests, "post",
                      side_effect=[research.requests.Timeout(), _resp(503), ok]) as post, \
         patch.object(research.time, "sleep"):
        assert research.research_topic("t", "tech") == "brief"
    assert post.call_count == 3


def test_long_depth_uses_long_prompt_and_appends_sources(monkeypatch):
    monkeypatch.setenv("PERPLEXITY_API_KEY", "k")
    ok = _resp(200, {"choices": [{"message": {"content": "FACTS: x"}}], "citations": ["https://a.example"]})
    with patch.object(research.requests, "post", return_value=ok) as post:
        brief = research.research_topic("t", "finance", depth="long")
    body = post.call_args.kwargs["json"]
    assert body["max_tokens"] == 1800 and "8–10 minute" in body["messages"][0]["content"]
    assert "SOURCES:" in brief and "https://a.example" in brief


def test_gives_up_on_auth_error_without_retry(monkeypatch):
    monkeypatch.setenv("PERPLEXITY_API_KEY", "k")
    with patch.object(research.requests, "post", return_value=_resp(401)) as post, \
         patch.object(research.time, "sleep"):
        assert research.research_topic("t", "luxury") == ""
    assert post.call_count == 1
