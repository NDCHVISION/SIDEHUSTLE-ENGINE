"""
scripts/seed_approved_asset_pool.py
Production-throughput fix (2026-08-07) — one-time, human-run seed for the
durable approved-asset pool (youtube/v2/asset_qualification.py's
select_from_approved_pool(), backed by youtube/v2/storage.py).

Deliberately NOT run automatically by any workflow or by this change
itself: writing to the shared production Redis instance is an
operational-state mutation, and per this mission's own design law
("do not push operational registry mutations directly to main / without
a visible, deliberate step"), that write belongs to an explicit, human-run
command, not something that happens silently as a side effect of merging
a PR.

The four assets seeded here are the ones this session's real GitHub
Actions dispatches already established as clean via repeated manual
frame review, across multiple real renders, for the Finance channel:
  - pexels:7657367  (organized desk workspace overhead)
  - pexels:7034332  (candle flame close-up)
  - pexels:12742709 (raindrops on window glass)
  - pexels:36628009 (abstract bokeh light trails)
Provenance (page_url, download_url) and file_hash below were captured
from this session's real visual_sourcing_report.json artifacts and a
direct re-download+re-hash of each source_url — not fabricated. Tagged
with the two roles they were actually observed filling across those
real renders (HOOK_HYBRID, EXPLANATION_FOOTAGE); approval_status is
"human_approved" since the repeated manual review is exactly what a
human_approved record means (see AssetRecord.approval_status).

Run once, after this PR is merged and UPSTASH_* secrets are confirmed
reachable from wherever this is run:
    PYTHONPATH=youtube python scripts/seed_approved_asset_pool.py
Safe to re-run — put_asset() overwrites by asset_id, it doesn't duplicate.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "youtube"))

from v2.schema import AssetRecord  # noqa: E402
from v2.storage import get_storage_adapter  # noqa: E402

SEED_ASSETS = [
    dict(
        provider_asset_id="7657367",
        page_url="https://www.pexels.com/video/video-of-workspace-7657367/",
        source_url="https://videos.pexels.com/video-files/7657367/7657367-hd_1080_1920_25fps.mp4",
        file_hash="acd31c31e620690f5dedbae78be453cdcbf91610c097169063b7a25a2cc7f43c",
    ),
    dict(
        provider_asset_id="7034332",
        page_url="https://www.pexels.com/video/close-up-shot-of-a-candle-flame-7034332/",
        source_url="https://videos.pexels.com/video-files/7034332/7034332-hd_1080_1920_25fps.mp4",
        file_hash="a01b82afec815e972b79e93d793d05dd4c3597f14fea8647ebf3f4db5ba6078b",
    ),
    dict(
        provider_asset_id="12742709",
        page_url="https://www.pexels.com/video/close-up-of-raindrops-on-glass-12742709/",
        source_url="https://videos.pexels.com/video-files/12742709/12742709-hd_1080_1920_30fps.mp4",
        file_hash="6ea1682cda5c09d6209d6a802a91da3325110178d79e7fde196d2b7f449d843d",
    ),
    dict(
        provider_asset_id="36628009",
        page_url="https://www.pexels.com/video/abstract-bokeh-lights-at-night-36628009/",
        source_url="https://videos.pexels.com/video-files/36628009/15529019_1080_1920_25fps.mp4",
        file_hash="fae93d45b0ba20c214266432440f0549c172b3336484cac86b2d4cdf76d2925b",
    ),
]

SEED_ROLES = ["HOOK_HYBRID", "EXPLANATION_FOOTAGE"]


def seed(storage=None) -> list[str]:
    storage = storage or get_storage_adapter()
    seeded = []
    for entry in SEED_ASSETS:
        asset_id = f"pexels:{entry['provider_asset_id']}"
        asset = AssetRecord(
            source_provider="pexels",
            local_path_or_storage_key=entry["source_url"],
            file_hash=entry["file_hash"],
            channel="finance",
            visual_archetype="atmospheric_time_passage_clouds",
            asset_id=asset_id,
            source_url=entry["source_url"],
            provider_asset_id=entry["provider_asset_id"],
            roles=list(SEED_ROLES),
            approval_status="human_approved",
        )
        storage.put_asset(asset)
        seeded.append(asset_id)
    return seeded


if __name__ == "__main__":
    ids = seed()
    print(f"Seeded {len(ids)} approved assets: {', '.join(ids)}")
