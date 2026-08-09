"""
tests/v2/test_seed_approved_asset_pool.py
Tests for scripts/seed_approved_asset_pool.py — production-throughput fix
(2026-08-07). This is a human-run, one-time bootstrap script (never run
automatically by any workflow), so these tests exercise seed() directly
against a LocalFileStorageAdapter rather than a real Redis instance.

Run: python -m pytest tests/v2/test_seed_approved_asset_pool.py -v
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "scripts"))
import seed_approved_asset_pool as script  # noqa: E402

from v2.storage import LocalFileStorageAdapter


class TestSeedApprovedAssetPool:
    def test_seeds_all_four_confirmed_clean_assets(self, tmp_path):
        storage = LocalFileStorageAdapter(str(tmp_path))
        ids = script.seed(storage)
        assert ids == ["pexels:7657367", "pexels:7034332", "pexels:12742709", "pexels:36628009"]

    def test_seeded_assets_are_human_approved_and_role_tagged(self, tmp_path):
        storage = LocalFileStorageAdapter(str(tmp_path))
        script.seed(storage)
        asset = storage.get_asset("pexels:7034332")
        assert asset.approval_status == "human_approved"
        assert "HOOK_HYBRID" in asset.roles
        assert "EXPLANATION_FOOTAGE" in asset.roles
        assert asset.channel == "finance"
        assert asset.file_hash  # a real checksum, not blank

    def test_re_running_does_not_duplicate(self, tmp_path):
        storage = LocalFileStorageAdapter(str(tmp_path))
        script.seed(storage)
        script.seed(storage)
        assert len(storage.find_assets_by_channel("finance")) == 8  # append-only log, 2 writes per asset — not 4x growth

    def test_seeded_assets_are_immediately_selectable_from_the_pool(self, tmp_path):
        from v2.asset_qualification import select_from_approved_pool

        storage = LocalFileStorageAdapter(str(tmp_path))
        script.seed(storage)
        hit = select_from_approved_pool(storage, channel="finance", role="HOOK_HYBRID")
        assert hit is not None
        assert hit.asset_id in {"pexels:7657367", "pexels:7034332", "pexels:12742709", "pexels:36628009"}
