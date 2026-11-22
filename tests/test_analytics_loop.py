import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).parent.parent / "youtube"))

import analytics_loop  # noqa: E402


def test_queries_only_valid_metrics_and_parses_rows(tmp_path, monkeypatch):
    monkeypatch.setattr(analytics_loop, "ANALYTICS_DIR", tmp_path)
    yt, an = MagicMock(), MagicMock()
    yt.channels().list().execute.return_value = {"items": [{"id": "UC1"}]}
    yt.videos().list().execute.return_value = {"items": [{"id": "v1", "snippet": {"title": "Why Rolex Watches Hold Value"}}]}
    an.reports().query().execute.return_value = {"rows": [["v1", 500, 30.0, 85.5]]}
    with patch.object(analytics_loop, "_get_credentials", return_value=object()), \
         patch.object(analytics_loop, "build", side_effect=[yt, an]), \
         patch.dict(sys.modules, {"kv_sync": MagicMock()}):
        summary = analytics_loop.get_analytics_summary("luxury")
    metrics = an.reports().query.call_args.kwargs["metrics"]
    assert "clickThroughRate" not in metrics
    assert metrics == "views,averageViewDuration,averageViewPercentage"
    assert summary["avg_view_percentage"] == 85.5
    assert summary["avg_view_duration"] == 30.0
    assert summary["top_video_titles"] == ["Why Rolex Watches Hold Value"]
