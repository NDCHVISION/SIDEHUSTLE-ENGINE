import sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "youtube"))

import rotation  # noqa: E402

CFG = {"enabled": True, "start_date": "2026-11-22", "days": 15, "order": ["finance", "tech", "luxury"]}
START = date(2026, 11, 22)


def test_each_niche_hits_each_channel_equally():
    pairs = Counter(
        (n, rotation.upload_channel_for(n, START + timedelta(days=d), CFG))
        for d in range(15) for n in CFG["order"]
    )
    assert len(pairs) == 9
    assert set(pairs.values()) == {5}


def test_every_day_each_channel_gets_exactly_one_short():
    for d in range(15):
        targets = [rotation.upload_channel_for(n, START + timedelta(days=d), CFG) for n in CFG["order"]]
        assert sorted(targets) == sorted(CFG["order"])


@pytest.mark.parametrize("today", [START - timedelta(days=1), START + timedelta(days=15)])
def test_outside_window_posts_home(today):
    for n in CFG["order"]:
        assert rotation.upload_channel_for(n, today, CFG) == n


@pytest.mark.parametrize("cfg", [{}, {**CFG, "enabled": False}, {**CFG, "start_date": "bad"}, {**CFG, "order": ["finance", "finance", "tech"]}])
def test_bad_or_disabled_config_posts_home(cfg):
    assert rotation.upload_channel_for("luxury", START + timedelta(days=2), cfg) == "luxury"


def test_wrong_token_blocks_before_generation(monkeypatch):
    import pipeline
    with patch.object(pipeline, "upload_channel_for", return_value="luxury"), \
         patch.object(pipeline, "token_channel", return_value=("UCx", "NDCH Tech")):
        with pytest.raises(RuntimeError, match="NDCH Luxury"):
            pipeline._resolve_upload_channel("luxury")


def test_matching_or_uncheckable_token_passes(monkeypatch):
    import pipeline
    with patch.object(pipeline, "upload_channel_for", return_value="tech"), \
         patch.object(pipeline, "token_channel", return_value=("UCt", "NDCH Tech")):
        assert pipeline._resolve_upload_channel("luxury") == ("tech", {"youtube_channel_id": "UCt", "youtube_channel_title": "NDCH Tech"})
    with patch.object(pipeline, "upload_channel_for", return_value="finance"), \
         patch.object(pipeline, "token_channel", return_value=None):
        assert pipeline._resolve_upload_channel("finance") == ("finance", {})


def test_rotation_day_follows_central_time(monkeypatch):
    from datetime import datetime as real_dt, timezone as tz
    from zoneinfo import ZoneInfo

    class FakeDT(real_dt):
        @classmethod
        def now(cls, zone=None):
            t = real_dt(2026, 11, 24, 1, 0, tzinfo=tz.utc)  # 7 pm Nov 23 in Chicago
            return t.astimezone(zone) if zone else t

    monkeypatch.setattr(rotation, "datetime", FakeDT)
    assert rotation.local_today().isoformat() == "2026-11-23"
