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
