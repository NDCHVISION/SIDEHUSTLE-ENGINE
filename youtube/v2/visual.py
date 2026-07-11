"""
youtube/v2/visual.py
Visual Engine V2 — free-tier-first media mixer, per-scene search queries,
and real perceptual-hash duplicate detection.

Default posture (confirmed, not assumed — see docs/v2/CURRENT_SYSTEM_MAP.md
section 1): PIAPI_KEY has never been configured in production. Every video
in the audited catalog used Pexels/Pixabay stock. This module treats that
as the real default, not a fallback, and keeps AI video generation fully
optional behind a feature flag.

See docs/v2/VISUAL_ENGINE_SPEC.md.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Literal, Optional

MediaType = Literal[
    "motion_graphic", "chart", "diagram", "generated_still", "ai_video",
    "licensed_stock", "screen_recording", "screenshot", "typography", "branded_component",
]

# Priority order — first option that satisfies a scene's requirements wins.
# Position 0 = free/code-generated, position 4 = paid, off by default.
MIXER_PRIORITY: list[MediaType] = [
    "motion_graphic",     # code-generated, zero marginal cost
    "chart",
    "diagram",
    "typography",
    "branded_component",
    "screen_recording",   # zero marginal cost beyond compute
    "licensed_stock",     # Pexels/Pixabay — free, already funded, already the real pipeline
    "generated_still",    # only if an image-generation capability is actually configured
    "ai_video",           # PiAPI/Kling — paid, gated behind V2_AI_FOOTAGE, off by default
]

# Channel defaults: which media types a scene is even ALLOWED to resolve to,
# in priority order. No channel shares a media strategy with another
# (mirrors the no-shared-scoring-model rule in youtube/v2/topics.py).
CHANNEL_ALLOWED_MEDIA: dict[str, list[MediaType]] = {
    "finance": ["motion_graphic", "chart", "diagram", "typography", "screenshot", "licensed_stock"],
    "tech": ["screen_recording", "screenshot", "diagram", "typography", "licensed_stock"],
    "luxury": ["licensed_stock", "generated_still", "typography", "ai_video"],
}

# Media types that require live network/API access to resolve. Everything
# else can be produced offline with only Pillow/FFmpeg (both already
# dependencies) — genuinely $0 marginal cost per asset.
NETWORK_DEPENDENT_MEDIA: set[MediaType] = {"licensed_stock", "generated_still", "ai_video"}


class VisualEngineError(Exception):
    pass


def select_media_type(
    channel: str,
    scene_purpose: str,
    preferred: Optional[MediaType] = None,
    ai_footage_enabled: bool = False,
    image_generation_configured: bool = False,
) -> MediaType:
    """
    Choose a media_type for a scene, respecting channel defaults and the
    free-tier-first priority order. Never returns ai_video unless the
    caller explicitly says the feature flag is on; never returns
    generated_still unless the caller confirms image generation is actually
    configured (no assuming budget that hasn't been confirmed).
    """
    allowed = CHANNEL_ALLOWED_MEDIA.get(channel)
    if allowed is None:
        raise VisualEngineError(f"No media strategy registered for channel={channel!r}")

    # Walk candidates in the channel's OWN declared order (CHANNEL_ALLOWED_MEDIA
    # already encodes each channel's free-tier-first, identity-appropriate
    # priority — e.g. Tech lists screen_recording first, Finance lists
    # motion_graphic first). MIXER_PRIORITY is reference documentation for
    # the general free-to-paid cost ordering, not a re-sort key here — a
    # global re-sort would rank Finance's "diagram" ahead of Tech's
    # "screen_recording" for every channel, which contradicts each
    # channel's own visual identity.
    # `preferred` is a hint tried first, not an exclusive constraint — if
    # it's gated off (e.g. ai_video requested but the flag is disabled),
    # fall through to the rest of the channel's allowed list rather than
    # erroring, since something else on the list may still work.
    if preferred and preferred in allowed:
        candidates = [preferred] + [c for c in allowed if c != preferred]
    else:
        candidates = list(allowed)

    for media_type in candidates:
        if media_type == "ai_video" and not ai_footage_enabled:
            continue
        if media_type == "generated_still" and not image_generation_configured:
            continue
        return media_type

    raise VisualEngineError(
        f"No usable media_type resolved for channel={channel!r}, purpose={scene_purpose!r} "
        f"(ai_footage_enabled={ai_footage_enabled}, image_generation_configured={image_generation_configured}). "
        "Per reliability rules, the caller should hold the upload rather than degrade further."
    )


# ---------------------------------------------------------------------------
# Per-scene search query construction — the direct fix to fetch_footage.py's
# whole-script keyword blob (confirmed single-search-for-everything pattern).
# ---------------------------------------------------------------------------

NICHE_SUFFIX: dict[str, str] = {
    "finance": "clean minimal financial graphic",
    "tech": "modern software interface",
    "luxury": "high end luxury detail",
}


def build_scene_search_query(
    channel: str,
    visual_subject: str,
    visual_action: str,
    max_length: int = 80,
) -> str:
    """
    Builds ONE search query per scene from that scene's specific subject and
    action — not the whole video's keyword blob. E.g. a Luxury hook scene
    about a $50,000 hotel room searches "50000 hotel room marble bathroom
    interior high end luxury detail", not a generic "luxury lifestyle
    wealthy" blend used for the entire video.
    """
    subject = visual_subject.strip()
    action = visual_action.strip()
    suffix = NICHE_SUFFIX.get(channel, "")

    parts = [p for p in (subject, action, suffix) if p]
    query = " ".join(parts)
    if len(query) > max_length:
        query = query[:max_length].rsplit(" ", 1)[0]
    return query


# ---------------------------------------------------------------------------
# Duplicate detection — exact hash + real perceptual hash (Pillow, no new dep)
# ---------------------------------------------------------------------------

def file_hash(path: str) -> str:
    """SHA-256 of a file's contents — exact-duplicate detection."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def perceptual_hash_from_image(image) -> str:
    """
    dHash (difference hash) on a PIL Image. Real, working perceptual hash —
    not a placeholder. Resize to (hash_size+1) x hash_size, grayscale,
    compare each pixel to its right neighbor; robust to minor recompression/
    resizing differences the way exact file hashing is not.
    """
    hash_size = 8
    resized = image.convert("L").resize((hash_size + 1, hash_size))
    pixels = list(resized.getdata())  # noqa: deprecated in Pillow 14 (2027-10); fine for now

    bits = []
    for row in range(hash_size):
        row_start = row * (hash_size + 1)
        for col in range(hash_size):
            left = pixels[row_start + col]
            right = pixels[row_start + col + 1]
            bits.append("1" if left > right else "0")

    bitstring = "".join(bits)
    return f"{int(bitstring, 2):016x}"


def perceptual_hash(image_path: str) -> str:
    """dHash of an image file on disk. Requires Pillow (already a dependency)."""
    from PIL import Image

    with Image.open(image_path) as img:
        return perceptual_hash_from_image(img)


def hamming_distance(hash_a: str, hash_b: str) -> int:
    """
    Bit-difference count between two hex perceptual hashes. Validates both
    hashes are the same length before comparing — previously (see
    docs/v2/ARCHITECTURE_REVIEW.md finding #5) two different-length hashes
    would silently "succeed" via Python's arbitrary-precision integer XOR,
    producing a numerically computable but semantically meaningless
    result instead of a clear error (relevant if a second hash algorithm
    or a corrupted stored hash is ever introduced).
    """
    if len(hash_a) != len(hash_b):
        raise VisualEngineError(
            f"hamming_distance: hash length mismatch ({len(hash_a)} vs {len(hash_b)} hex chars) "
            f"— hashes must come from the same algorithm to be comparable."
        )
    int_a = int(hash_a, 16)
    int_b = int(hash_b, 16)
    return bin(int_a ^ int_b).count("1")


DEFAULT_NEAR_DUPLICATE_THRESHOLD = 5  # out of 64 bits


@dataclass
class DuplicateCheckResult:
    is_duplicate: bool
    is_near_duplicate: bool
    matched_asset_id: Optional[str] = None
    hamming_distance_value: Optional[int] = None
    reason: str = ""


def check_for_duplicate(
    candidate_file_hash: str,
    candidate_perceptual_hash: str,
    existing_assets: list,  # list[AssetRecord] — typed loosely to avoid circular import
    near_duplicate_threshold: int = DEFAULT_NEAR_DUPLICATE_THRESHOLD,
) -> DuplicateCheckResult:
    """
    Checks a candidate asset against a channel's existing asset history.
    Exact match (same file_hash) always wins over near-duplicate. Rejects
    by composition similarity, not by category — the caller is responsible
    for only passing in existing_assets from the same or related
    visual_archetype if category-scoping is desired; this function itself
    makes no category assumptions.
    """
    for existing in existing_assets:
        if existing.file_hash == candidate_file_hash:
            return DuplicateCheckResult(
                is_duplicate=True, is_near_duplicate=True, matched_asset_id=existing.asset_id,
                hamming_distance_value=0, reason="Exact file hash match.",
            )

    best_match = None
    best_distance = None
    for existing in existing_assets:
        for phash in existing.perceptual_hashes:
            try:
                distance = hamming_distance(candidate_perceptual_hash, phash)
            except (ValueError, VisualEngineError):
                # Malformed hex or a length mismatch (e.g. a stored hash from
                # a since-changed algorithm) — skip that one comparison
                # rather than crashing the whole duplicate check.
                continue
            if best_distance is None or distance < best_distance:
                best_distance = distance
                best_match = existing

    if best_distance is not None and best_distance <= near_duplicate_threshold:
        return DuplicateCheckResult(
            is_duplicate=False, is_near_duplicate=True,
            matched_asset_id=best_match.asset_id, hamming_distance_value=best_distance,
            reason=f"Near-duplicate: hamming distance {best_distance} <= threshold {near_duplicate_threshold}.",
        )

    return DuplicateCheckResult(
        is_duplicate=False, is_near_duplicate=False,
        hamming_distance_value=best_distance,
        reason="No duplicate or near-duplicate found.",
    )
