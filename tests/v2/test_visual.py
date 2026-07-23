"""
tests/v2/test_visual.py
Visual Engine tests: media mixer priority, per-scene search queries, and
real perceptual-hash duplicate detection (uses Pillow to generate actual
test images — not mocked pixel data).

Run: python -m pytest tests/v2/test_visual.py -v
"""

import tempfile
from pathlib import Path

import pytest
from v2.schema import AssetRecord
from v2.visual import (
    DEFAULT_NEAR_DUPLICATE_THRESHOLD,
    VisualEngineError,
    build_scene_search_query,
    check_for_duplicate,
    file_hash,
    hamming_distance,
    perceptual_hash,
    perceptual_hash_from_image,
    select_media_type,
)

PIL = pytest.importorskip("PIL", reason="Pillow required for perceptual hash tests (already a project dependency)")
from PIL import Image  # noqa: E402


# ---------------------------------------------------------------------------
# Media mixer
# ---------------------------------------------------------------------------

class TestMediaMixer:
    def test_finance_defaults_to_code_generated(self):
        media = select_media_type("finance", "proof")
        assert media in ("motion_graphic", "chart", "diagram")

    def test_tech_defaults_to_screen_recording(self):
        media = select_media_type("tech", "proof")
        assert media == "screen_recording"

    def test_luxury_defaults_to_stock_not_ai_video(self):
        """
        AI video is allowed for Luxury but must never be selected by default
        — PIAPI_KEY has never been configured in production (confirmed,
        docs/v2/CURRENT_SYSTEM_MAP.md), so the default must not assume it.
        """
        media = select_media_type("luxury", "proof")
        assert media != "ai_video"
        assert media == "licensed_stock"

    def test_ai_video_only_selected_when_explicitly_enabled(self):
        media = select_media_type(
            "luxury", "proof", preferred="ai_video", ai_footage_enabled=False,
        )
        assert media != "ai_video"  # falls through even when preferred, since flag is off

        media_enabled = select_media_type(
            "luxury", "proof", preferred="ai_video", ai_footage_enabled=True,
        )
        assert media_enabled == "ai_video"

    def test_generated_still_requires_confirmed_capability(self):
        media = select_media_type(
            "luxury", "proof", preferred="generated_still", image_generation_configured=False,
        )
        assert media != "generated_still"

        media_configured = select_media_type(
            "luxury", "proof", preferred="generated_still", image_generation_configured=True,
        )
        assert media_configured == "generated_still"

    def test_unknown_channel_raises(self):
        with pytest.raises(VisualEngineError):
            select_media_type("nvs_series", "proof")

    def test_tech_never_resolves_to_generic_ai_video(self):
        """Tech's allowed list has no ai_video entry at all — not just gated, absent."""
        media = select_media_type("tech", "proof", preferred="ai_video", ai_footage_enabled=True)
        assert media != "ai_video"


# ---------------------------------------------------------------------------
# Per-scene search query
# ---------------------------------------------------------------------------

class TestSceneSearchQuery:
    def test_builds_specific_query_from_scene_not_whole_script(self):
        query = build_scene_search_query(
            "luxury", visual_subject="$50,000 hotel room", visual_action="marble bathroom reveal",
        )
        assert "hotel room" in query
        assert "marble bathroom" in query

    def test_different_scenes_produce_different_queries(self):
        """
        The direct fix to fetch_footage.py's single whole-script search —
        two scenes in the same video must be able to search differently.
        """
        hook_query = build_scene_search_query("luxury", "$50,000 hotel room", "exterior establishing shot")
        proof_query = build_scene_search_query("luxury", "hotel concierge desk", "personal service")
        assert hook_query != proof_query

    def test_respects_max_length(self):
        query = build_scene_search_query(
            "tech", visual_subject="a very long description of a software interface " * 3,
            visual_action="doing something", max_length=50,
        )
        assert len(query) <= 50

    def test_niche_suffix_applied_per_channel(self):
        finance_q = build_scene_search_query("finance", "compound interest chart", "numbers rising")
        tech_q = build_scene_search_query("tech", "compound interest chart", "numbers rising")
        assert finance_q != tech_q


# ---------------------------------------------------------------------------
# Perceptual hashing — real images, not mocked pixel arrays
# ---------------------------------------------------------------------------

def make_test_image(color: tuple[int, int, int], size=(64, 64), pattern: str = "solid") -> Image.Image:
    """
    pattern="solid": uniform color.
    pattern="gradient": smooth left-to-right brightening from `color`.
    pattern="checkerboard": alternating light/dark blocks — deliberately
        chosen for the "very different" test cases because dHash encodes
        the *direction* of adjacent-pixel change, and two different
        monotonic gradients can alias to the same hash even when the
        images look nothing alike. A checkerboard has many local direction
        reversals a smooth gradient/solid image doesn't, so it reliably
        produces a distinguishable hash against both.
    """
    img = Image.new("RGB", size, color)
    pixels = img.load()
    if pattern == "gradient":
        for x in range(size[0]):
            for y in range(size[1]):
                pixels[x, y] = (min(255, color[0] + x), min(255, color[1] + y), color[2])
    elif pattern == "checkerboard":
        block = max(1, size[0] // 8)
        for x in range(size[0]):
            for y in range(size[1]):
                on = ((x // block) + (y // block)) % 2 == 0
                pixels[x, y] = color if on else (255 - color[0], 255 - color[1], 255 - color[2])
    return img


class TestPerceptualHash:
    def test_identical_images_produce_identical_hash(self):
        img1 = make_test_image((100, 150, 200), pattern="gradient")
        img2 = make_test_image((100, 150, 200), pattern="gradient")
        assert perceptual_hash_from_image(img1) == perceptual_hash_from_image(img2)

    def test_hash_is_64_bit_hex(self):
        img = make_test_image((100, 150, 200), pattern="gradient")
        h = perceptual_hash_from_image(img)
        assert len(h) == 16  # 64 bits = 16 hex chars
        int(h, 16)  # must parse as hex

    def test_very_different_images_have_large_hamming_distance(self):
        img1 = make_test_image((20, 20, 20), pattern="checkerboard")
        img2 = make_test_image((255, 255, 255), pattern="solid")
        h1 = perceptual_hash_from_image(img1)
        h2 = perceptual_hash_from_image(img2)
        distance = hamming_distance(h1, h2)
        assert distance > DEFAULT_NEAR_DUPLICATE_THRESHOLD

    def test_slightly_modified_image_has_small_hamming_distance(self):
        """
        Simulates re-encoding/minor-crop robustness — the whole point of
        perceptual (vs exact) hashing.
        """
        base = make_test_image((100, 150, 200), size=(200, 200), pattern="gradient")
        # Slightly resize (simulates a re-encode) — should still be near-identical perceptually
        slightly_resized = base.resize((196, 196)).resize((200, 200))
        h1 = perceptual_hash_from_image(base)
        h2 = perceptual_hash_from_image(slightly_resized)
        distance = hamming_distance(h1, h2)
        assert distance <= DEFAULT_NEAR_DUPLICATE_THRESHOLD

    def test_perceptual_hash_from_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.png"
            make_test_image((50, 60, 70), pattern="gradient").save(path)
            h = perceptual_hash(str(path))
            assert len(h) == 16


class TestFileHash:
    def test_identical_content_same_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            p1 = Path(tmp) / "a.bin"
            p2 = Path(tmp) / "b.bin"
            p1.write_bytes(b"identical content")
            p2.write_bytes(b"identical content")
            assert file_hash(str(p1)) == file_hash(str(p2))

    def test_different_content_different_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            p1 = Path(tmp) / "a.bin"
            p2 = Path(tmp) / "b.bin"
            p1.write_bytes(b"content A")
            p2.write_bytes(b"content B")
            assert file_hash(str(p1)) != file_hash(str(p2))


# ---------------------------------------------------------------------------
# Duplicate checking against asset history
# ---------------------------------------------------------------------------

def make_asset(file_hash_val: str, phashes: list[str], asset_id: str = "ast_x") -> AssetRecord:
    return AssetRecord(
        source_provider="pexels", local_path_or_storage_key="x.mp4",
        file_hash=file_hash_val, channel="luxury", visual_archetype="hotel_room_interior",
        asset_id=asset_id, perceptual_hashes=phashes,
    )


class TestDuplicateCheck:
    def test_exact_hash_match_detected(self):
        existing = [make_asset("abc123", ["0000000000000000"], asset_id="ast_1")]
        result = check_for_duplicate("abc123", "ffffffffffffffff", existing)
        assert result.is_duplicate is True
        assert result.matched_asset_id == "ast_1"

    def test_near_duplicate_detected_via_perceptual_hash(self):
        img1 = make_test_image((100, 150, 200), pattern="gradient")
        img2 = make_test_image((100, 150, 200), pattern="gradient")  # identical -> distance 0
        h1 = perceptual_hash_from_image(img1)
        h2 = perceptual_hash_from_image(img2)

        existing = [make_asset("different_file_hash", [h1], asset_id="ast_2")]
        result = check_for_duplicate("new_file_hash", h2, existing)
        assert result.is_near_duplicate is True
        assert result.is_duplicate is False
        assert result.hamming_distance_value == 0

    def test_dissimilar_asset_not_flagged(self):
        img1 = make_test_image((20, 20, 20), pattern="checkerboard")
        img2 = make_test_image((255, 255, 255), pattern="solid")
        h1 = perceptual_hash_from_image(img1)
        h2 = perceptual_hash_from_image(img2)

        existing = [make_asset("hash_a", [h1], asset_id="ast_3")]
        result = check_for_duplicate("hash_b", h2, existing)
        assert result.is_near_duplicate is False
        assert result.is_duplicate is False

    def test_empty_history_never_flags(self):
        result = check_for_duplicate("any_hash", "ffffffffffffffff", [])
        assert result.is_duplicate is False
        assert result.is_near_duplicate is False

    def test_same_category_different_composition_not_flagged(self):
        """
        Mission requirement: 'do not reject merely because two videos
        contain the same category of object.' Two different-looking hotel
        rooms (different perceptual hash, same visual_archetype) must not
        be flagged as duplicates.
        """
        img_room_a = make_test_image((80, 60, 40), pattern="checkerboard")   # warm-toned room
        img_room_b = make_test_image((40, 80, 120), pattern="solid")        # cool-toned, different composition
        h_a = perceptual_hash_from_image(img_room_a)
        h_b = perceptual_hash_from_image(img_room_b)

        existing = [make_asset("hash_room_a", [h_a], asset_id="ast_room_a")]
        result = check_for_duplicate("hash_room_b", h_b, existing)
        assert result.is_near_duplicate is False
