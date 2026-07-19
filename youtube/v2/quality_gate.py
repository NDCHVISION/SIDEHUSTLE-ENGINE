"""
youtube/v2/quality_gate.py
Deterministic rules engine over the outputs of the Topic, Evidence, Scene,
and Visual engines. A video does not reach upload_status="approved"
automatically unless every "reject"-severity check passes.

Hardened per docs/v2/ARCHITECTURE_REVIEW.md's Phase 4 pass with three new
checks, all additive (new inputs default to None/safe values so existing
callers are unaffected): title quality/truncation, duplicate openings
against the channel's recent catalog history (not just within-video
scenes), and non-empty captions.

See docs/v2/QUALITY_GATE_SPEC.md.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Literal, Optional

from v2.evidence import EvidenceBrief, OverclaimFlag
from v2.schema import SceneRecord
from v2.visual import CHANNEL_ALLOWED_MEDIA

if TYPE_CHECKING:
    # Type-only — youtube/v2/compositor.py pulls in moviepy/numpy, and
    # quality_gate.py must stay importable anywhere it always has been
    # (dry_run.py, tests that never touch the compositor) without forcing
    # that dependency on every caller. Safe because `from __future__ import
    # annotations` above already makes every annotation in this file a
    # deferred string — this import only runs for static type checkers.
    from v2.compositor import SceneFulfillmentResult

Severity = Literal["reject", "warn"]

# Title-quality: clickbait/spam patterns that shouldn't appear regardless
# of channel.
_BANNED_TITLE_PATTERNS = re.compile(
    r"\b(SHOCKING|YOU WON'?T BELIEVE|CLICK HERE|MUST WATCH|GONE WRONG)\b|\!\!\!+|\?\?\?+",
    re.IGNORECASE,
)

# YouTube's real title limit (confirmed in youtube/ab_test.py:85:
# `snippet["title"] = new_title[:100]` — a naive character-slice with no
# word-boundary awareness, the actual historical bug pattern this check
# targets). A title sitting exactly at this limit AND ending mid-word
# (no whitespace/punctuation at the cut point) is very likely a truncated
# title, not an intentionally title-cased 100-character sentence.
_YOUTUBE_TITLE_LIMIT = 100
_ENDS_MID_WORD = re.compile(r"[a-zA-Z0-9]$")  # last character is alphanumeric, not punctuation/whitespace


@dataclass
class CheckResult:
    name: str
    severity: Severity
    passed: bool
    message: str


@dataclass
class QualityGateResult:
    video_id: str
    passed: bool
    requires_human_review: bool
    failed_checks: list[CheckResult] = field(default_factory=list)
    warned_checks: list[CheckResult] = field(default_factory=list)
    passed_checks: list[CheckResult] = field(default_factory=list)


# Per-channel minimum meaningful scene count, from docs/v2/CHANNEL_STRATEGIES.md
CHANNEL_MIN_SCENES = {"finance": 3, "tech": 3, "luxury": 3}

DEFAULT_SEMANTIC_RELEVANCE_THRESHOLD = 6.0
DEFAULT_NOVELTY_THRESHOLD = 5.0
DEFAULT_TOPIC_SCORE_THRESHOLD = 6.0

# Hook-score gate (docs/v2/CODE_DOCUMENT_PARITY_REPORT.md — youtube/v2/topics.py's
# score_hook()/rank_hooks() computed a score but nothing gated on it; a hook
# scoring 4.0 could reach dry_run_results.json with no rejection or review
# flag). Per-channel minimum, configurable — "the configurable channel
# minimum" the mission asks for, not a single global constant.
CHANNEL_MIN_HOOK_SCORE = {"finance": 6.0, "tech": 6.0, "luxury": 6.0}
HOOK_SCORE_REJECT_BELOW = 3.0  # very weak hooks are rejected outright, not just reviewed

# Real-render visual variance gate (docs/v2/LIVE_GENERATION.md's "Known
# limitation, found and fixed" and its follow-up recalibration note).
#
# IMPORTANT, confirmed empirically — this check has WEAK discriminative
# power once captions are involved, and is a secondary sanity floor, not
# the primary defense against the original bug. Four real, measured data
# points:
#   - Pure black, zero captions/text at all:              0.000 (true floor)
#   - Confirmed-bad first-batch render (black + captions): 0.044
#   - Real counter graphic alone, no captions:              0.042
#   - Real counter graphic + captions composited:           0.052
# Captions alone contribute most of the measured signal in both the
# confirmed-bad case and legitimate real content, because
# generate_video.py burns caption text over the background either way —
# a threshold cannot sit between 0.044 and 0.042/0.052 to separate
# "black" from "real content" once captions are present. The check is
# set low enough to only catch a render with LITERALLY zero visual
# change (no captions either — e.g. caption generation also silently
# failed) — scene_asset_files_valid (youtube/v2/quality_gate.py) is the
# real, ground-truth defense against the original bug: it checks whether
# real asset files actually exist, not pixel statistics.
VISUAL_VARIANCE_REJECT_BELOW = 0.01


@dataclass
class QualityGateInputs:
    video_id: str
    channel: str
    topic_score: float
    evidence_brief: EvidenceBrief
    scenes: list[SceneRecord]
    format_id: str
    media_types_used: list[str]
    exact_duplicate_found: bool
    near_duplicate_count: int
    cta_type: str
    affiliate_keyword_matched: Optional[bool]  # None if cta_type != "affiliate"
    audio_file_exists: bool
    audio_duration_seconds: float
    duration_seconds: float
    target_duration_range: tuple[float, float]
    output_file_valid: bool
    title_length: int
    description_length: int
    tag_count: int
    scene_asset_files_valid: bool
    near_duplicate_warn_threshold: int = 2

    # ── Hardening additions (docs/v2/ARCHITECTURE_REVIEW.md Phase 4) ────
    # All optional/default-safe — existing callers that don't set these
    # are unaffected; the corresponding check reports "n/a" and passes.
    title: Optional[str] = None
    opening_frame_near_duplicate: bool = False
    opening_frame_duplicate_source: Optional[str] = None  # which recent video_id it matched, for the reasoning message
    captions_text: Optional[str] = None  # None = not supplied (n/a, matches the `title` field's pattern); "" or whitespace = supplied-but-empty (reject)
    hook_score: Optional[float] = None  # None = not supplied (n/a); see CHANNEL_MIN_HOOK_SCORE / HOOK_SCORE_REJECT_BELOW

    # ── Live-generation hardening (docs/v2/LIVE_GENERATION.md's "Known
    # limitation, found and fixed") ── None = not supplied (n/a, matches
    # every other optional field's pattern) — dry_run.py's stub mode has
    # no rendered file to measure. A real float means youtube/v2/
    # live_generation.py actually measured the rendered output's visual
    # motion (see measure_visual_variance()) rather than trusting the
    # scene plan's own PLANNED novelty/relevance scores, which is what
    # let a solid-black render pass every other visual check.
    measured_visual_variance: Optional[float] = None

    # ── Scene-aware compositor hardening (youtube/v2/compositor.py) ──
    # Direct answer to the confirmed defect: every visual check above
    # validates either the scene PLAN or an aggregate whole-video variance
    # score, neither of which can tell whether a SPECIFIC required scene's
    # asset actually appears in the SPECIFIC window it was assigned. None
    # (not supplied) is n/a, matching every other optional field's pattern
    # — callers that don't run the compositor's fulfillment analysis (e.g.
    # dry_run.py, or live_generation.py's legacy render_fn path) are
    # unaffected.
    scene_fulfillment_results: Optional[list[SceneFulfillmentResult]] = None

    # ── Master-template lock hardening (2026-07-17 pass) ── None = not
    # supplied (n/a, matches every other optional field's pattern) —
    # callers that don't build a scene-aware compositor caption report or
    # a canonical financial spec (Tech/Luxury/non-pilot Finance topics)
    # are unaffected.
    caption_chunks: Optional[list[dict[str, Any]]] = None  # each: {"text": str, "start": float, "end": float}
    canonical_financial_spec: Optional[dict[str, float]] = None  # {"contributions": x, "growth": y, "balance": z}

    # ── Decision Comparison family hardening (Phase 6, NDCH Finance V2
    # Proof Architecture mission) ── None = not supplied (n/a, matches
    # every other optional field's pattern) — Calculation and non-pilot
    # topics don't build this spec.
    canonical_decision_comparison_spec: Optional[dict[str, Any]] = None
    # {"option_a_final": float, "option_b_final": float, "asserted_winner": "a"|"b",
    #  "breakeven_year": Optional[float], "asserted_breakeven_year": Optional[float]}

    # ── System Explanation family hardening (NDCH Proof Engine V1
    # mission) ── None = not supplied (n/a, matches every other optional
    # field's pattern) — Calculation/Decision Comparison/non-pilot topics
    # don't build this spec.
    canonical_system_explanation_spec: Optional[dict[str, Any]] = None
    # {"stage_count": int, "asserted_stage_count": int}

    # ── Canonical Evidence Contract mission additions ── None = not
    # supplied (n/a, matches every other optional field's pattern).
    # canonical_evidence_contract_present is explicitly True/False (never
    # left None) for every finance-channel call in live_generation.py —
    # once a channel starts reporting ground truth here, the gate holds it
    # to that truth for every future topic, not just the ones already built.
    canonical_evidence_contract_present: Optional[bool] = None
    script_evidence_alignment: Optional[dict[str, Any]] = None
    # {"supported_numbers", "unsupported_numbers", "supported_claims",
    #  "unsupported_claims", "missing_required_qualifiers",
    #  "rounding_violations", "passed", "failure_reasons"}
    cross_modal_alignment_result: Optional[dict[str, Any]] = None
    # {"script_vs_contract", "captions_vs_contract", "graphics_vs_contract",
    #  "title_vs_contract", "description_vs_contract", "script_vs_graphics",
    #  "captions_vs_graphics", "passed", "failure_reasons"}

    # Text-agnostic visual enforcement (Canonical Evidence Contract
    # mission, Phase 6) — one entry per licensed_stock scene:
    # {"scene_id": str, "confidence": float, "requires_human_review": bool}.
    # None = not supplied (n/a, matches every other optional field's
    # pattern) — non-finance channels/callers that don't run the
    # visual_text_screening heuristic are unaffected.
    footage_text_presence_estimates: Optional[list[dict[str, Any]]] = None


def _check_topic_score(inputs: QualityGateInputs) -> CheckResult:
    passed = inputs.topic_score >= DEFAULT_TOPIC_SCORE_THRESHOLD
    return CheckResult(
        "topic_passed_scoring", "reject", passed,
        f"topic_score={inputs.topic_score} (threshold {DEFAULT_TOPIC_SCORE_THRESHOLD})",
    )


def _check_evidence_sufficient(inputs: QualityGateInputs) -> CheckResult:
    passed = inputs.evidence_brief.validation_status == "passed"
    return CheckResult(
        "evidence_sufficient", "reject", passed,
        f"evidence validation_status={inputs.evidence_brief.validation_status}: {inputs.evidence_brief.validation_notes}",
    )


def _check_no_overclaims(inputs: QualityGateInputs) -> CheckResult:
    flags: list[OverclaimFlag] = inputs.evidence_brief.overclaim_flags
    passed = len(flags) == 0
    return CheckResult(
        "no_unsupported_claims", "reject", passed,
        f"{len(flags)} overclaim flag(s)" if flags else "no overclaim patterns detected",
    )


def _check_semantic_relevance(inputs: QualityGateInputs) -> CheckResult:
    scored = [s.semantic_relevance_score for s in inputs.scenes if s.semantic_relevance_score is not None]
    if not scored:
        return CheckResult("visual_semantic_relevance", "reject", False, "no scenes have a semantic_relevance_score")
    mean_score = sum(scored) / len(scored)
    passed = mean_score >= DEFAULT_SEMANTIC_RELEVANCE_THRESHOLD
    return CheckResult(
        "visual_semantic_relevance", "reject", passed,
        f"mean semantic_relevance_score={mean_score:.2f} (threshold {DEFAULT_SEMANTIC_RELEVANCE_THRESHOLD})",
    )


def _check_novelty(inputs: QualityGateInputs) -> CheckResult:
    scored = [s.novelty_score for s in inputs.scenes if s.novelty_score is not None]
    if not scored:
        return CheckResult("visual_novelty", "warn", False, "no scenes have a novelty_score")
    mean_score = sum(scored) / len(scored)
    passed = mean_score >= DEFAULT_NOVELTY_THRESHOLD
    return CheckResult(
        "visual_novelty", "warn", passed,
        f"mean novelty_score={mean_score:.2f} (threshold {DEFAULT_NOVELTY_THRESHOLD})",
    )


def _check_duplicates(inputs: QualityGateInputs) -> CheckResult:
    if inputs.exact_duplicate_found:
        return CheckResult("duplicate_threshold", "reject", False, "exact duplicate asset detected")
    passed = inputs.near_duplicate_count <= inputs.near_duplicate_warn_threshold
    return CheckResult(
        "duplicate_threshold", "warn", passed,
        f"{inputs.near_duplicate_count} near-duplicate asset(s) (threshold {inputs.near_duplicate_warn_threshold})",
    )


def _check_min_scenes(inputs: QualityGateInputs) -> CheckResult:
    minimum = CHANNEL_MIN_SCENES.get(inputs.channel, 3)
    passed = len(inputs.scenes) >= minimum
    return CheckResult(
        "minimum_scene_changes", "reject", passed,
        f"{len(inputs.scenes)} scene(s) (minimum {minimum} for channel={inputs.channel!r})",
    )


def _check_no_static_video(inputs: QualityGateInputs) -> CheckResult:
    """
    Direct fix for the audit's confirmed finding: a zero-view video with
    zero measurable visual change across its full 43.7s runtime
    (docs/audits/VISUAL_REPETITION_REPORT.md). Requires that at least one
    pair of scenes has a meaningfully different novelty_score, as a proxy
    for actual visual movement between scenes.
    """
    if len(inputs.scenes) < 2:
        return CheckResult("no_accidental_static_video", "reject", False, "fewer than 2 scenes — cannot confirm visual movement")
    scores = [s.novelty_score for s in inputs.scenes if s.novelty_score is not None]
    if len(scores) < 2:
        return CheckResult("no_accidental_static_video", "reject", False, "insufficient novelty_score data across scenes")
    spread = max(scores) - min(scores)
    passed = spread > 0.5  # some meaningful difference between at least two scenes
    return CheckResult(
        "no_accidental_static_video", "reject", passed,
        f"novelty_score spread across scenes={spread:.2f}",
    )


def _check_affiliate_match(inputs: QualityGateInputs) -> CheckResult:
    if inputs.cta_type != "affiliate":
        return CheckResult("no_forced_affiliate_mismatch", "reject", True, "cta_type is not affiliate — n/a")
    passed = bool(inputs.affiliate_keyword_matched)
    return CheckResult(
        "no_forced_affiliate_mismatch", "reject", passed,
        "affiliate topic-keyword match confirmed" if passed else "affiliate CTA present with no topic-keyword match",
    )


def _check_channel_identity(inputs: QualityGateInputs) -> CheckResult:
    allowed = CHANNEL_ALLOWED_MEDIA.get(inputs.channel, [])
    mismatched = [m for m in inputs.media_types_used if m not in allowed]
    passed = len(mismatched) == 0
    return CheckResult(
        "channel_identity_match", "reject", passed,
        f"media types outside channel strategy: {mismatched}" if mismatched else "all media types match channel strategy",
    )


def _check_audio(inputs: QualityGateInputs) -> CheckResult:
    passed = inputs.audio_file_exists and inputs.audio_duration_seconds > 0
    return CheckResult("audio_present_and_intelligible", "reject", passed, f"audio_duration={inputs.audio_duration_seconds}s")


def _check_duration(inputs: QualityGateInputs) -> CheckResult:
    lo, hi = inputs.target_duration_range
    passed = lo <= inputs.duration_seconds <= hi
    return CheckResult(
        "duration_valid", "warn", passed,
        f"duration={inputs.duration_seconds}s (target range {lo}-{hi}s)",
    )


def _check_scene_assets_valid(inputs: QualityGateInputs) -> CheckResult:
    return CheckResult(
        "no_blank_or_corrupted_clips", "reject", inputs.scene_asset_files_valid,
        "all scene assets valid" if inputs.scene_asset_files_valid else "one or more scene assets missing/corrupted",
    )


def _check_output_file(inputs: QualityGateInputs) -> CheckResult:
    return CheckResult("output_file_valid", "reject", inputs.output_file_valid, "output file check")


def _check_upload_metadata(inputs: QualityGateInputs) -> CheckResult:
    # YouTube limits: title 100 chars, description 5000 chars, tags reasonable count
    passed = inputs.title_length <= 100 and inputs.description_length <= 5000 and inputs.tag_count <= 30
    return CheckResult(
        "upload_metadata_valid", "reject", passed,
        f"title_length={inputs.title_length}, description_length={inputs.description_length}, tag_count={inputs.tag_count}",
    )


def _check_title_quality(inputs: QualityGateInputs) -> CheckResult:
    """
    Rejects banned clickbait patterns and likely mid-word truncation.
    n/a (passes) when `title` text isn't supplied — backward compatible
    with callers that only ever tracked title_length.
    """
    if inputs.title is None:
        return CheckResult("title_quality", "reject", True, "title text not supplied — n/a")

    banned_match = _BANNED_TITLE_PATTERNS.search(inputs.title)
    if banned_match:
        return CheckResult(
            "title_quality", "reject", False,
            f"banned clickbait pattern matched: {banned_match.group(0)!r}",
        )

    likely_truncated = (
        len(inputs.title) >= _YOUTUBE_TITLE_LIMIT
        and bool(_ENDS_MID_WORD.search(inputs.title))
    )
    if likely_truncated:
        return CheckResult(
            "title_quality", "reject", False,
            f"title is {len(inputs.title)} chars (>= {_YOUTUBE_TITLE_LIMIT} limit) and ends mid-word "
            f"({inputs.title[-15:]!r}) — likely a naive character-slice truncation, not a complete title.",
        )

    return CheckResult("title_quality", "reject", True, f"title ({len(inputs.title)} chars) looks complete")


def _check_no_duplicate_opening_in_catalog(inputs: QualityGateInputs) -> CheckResult:
    """
    Distinct from _check_no_static_video (which checks WITHIN this video's
    own scenes) and _check_duplicates (which checks this video's assets
    against the asset registry generically) — this specifically targets
    the confirmed "$50k hotel room" repetition pattern (9x reuse of a
    near-identical opening across separate videos, docs/audits/
    VISUAL_REPETITION_REPORT.md) by requiring the opening frame's
    duplicate-check against the channel's recent catalog history to be
    computed upstream (Visual Engine) and passed in explicitly.
    """
    if inputs.opening_frame_near_duplicate:
        source = f" (matches {inputs.opening_frame_duplicate_source})" if inputs.opening_frame_duplicate_source else ""
        return CheckResult(
            "no_duplicate_opening_in_catalog", "reject", False,
            f"opening frame is a near-duplicate of a recent upload on this channel{source}",
        )
    return CheckResult("no_duplicate_opening_in_catalog", "reject", True, "opening frame is not a recent-catalog near-duplicate")


def _check_captions_non_empty(inputs: QualityGateInputs) -> CheckResult:
    """
    None (not supplied) is treated as n/a, mirroring `title`'s pattern —
    this is what keeps the check backward compatible with callers that
    predate it. A caller that DOES track captions signals an empty result
    with "" or whitespace, which is what actually gets rejected.
    """
    if inputs.captions_text is None:
        return CheckResult("captions_non_empty", "reject", True, "captions text not supplied — n/a")
    if not inputs.captions_text.strip():
        return CheckResult("captions_non_empty", "reject", False, "captions were generated but are empty/whitespace-only")
    return CheckResult("captions_non_empty", "reject", True, f"captions present ({len(inputs.captions_text)} chars)")


def _check_hook_score(inputs: QualityGateInputs) -> CheckResult:
    """
    Direct fix for the confirmed defect: score_hook()/rank_hooks()
    (youtube/v2/topics.py) computed a score that was reported in
    dry_run_results.json but never gated on anywhere. Three-tier
    behavior: below HOOK_SCORE_REJECT_BELOW -> reject outright; between
    that and the channel's minimum -> borderline, warn (human review);
    at/above the channel's minimum -> clean pass.
    """
    if inputs.hook_score is None:
        return CheckResult("hook_score_threshold", "reject", True, "hook_score not supplied — n/a")

    minimum = CHANNEL_MIN_HOOK_SCORE.get(inputs.channel, 6.0)

    if inputs.hook_score < HOOK_SCORE_REJECT_BELOW:
        return CheckResult(
            "hook_score_threshold", "reject", False,
            f"hook_score={inputs.hook_score:.1f} is below the reject threshold "
            f"({HOOK_SCORE_REJECT_BELOW}) — very weak hook, rejected outright.",
        )

    if inputs.hook_score < minimum:
        return CheckResult(
            "hook_score_threshold", "warn", False,
            f"hook_score={inputs.hook_score:.1f} is below channel={inputs.channel!r}'s minimum "
            f"({minimum}) but above the reject threshold — borderline, routing to human review.",
        )

    return CheckResult(
        "hook_score_threshold", "reject", True,
        f"hook_score={inputs.hook_score:.1f} meets channel={inputs.channel!r}'s minimum ({minimum}).",
    )


def _check_live_render_has_real_visual_variance(inputs: QualityGateInputs) -> CheckResult:
    """
    Direct fix for a confirmed defect: the first live Finance batch's
    Quality Gate reported visual_semantic_relevance/visual_novelty/
    no_accidental_static_video/no_blank_or_corrupted_clips as all passing
    for a video that actually rendered as a solid black frame — because
    every one of those checks validates the scene PLAN's hardcoded
    novelty/relevance scores, never the rendered output itself. This
    check is the one that actually looks at the real file, via
    youtube/v2/live_generation.py's measure_visual_variance(). n/a
    (passes) when no measurement was supplied — dry_run.py's stub mode
    has no rendered file to measure at all.
    """
    if inputs.measured_visual_variance is None:
        return CheckResult(
            "live_render_has_real_visual_variance", "reject", True,
            "no rendered-frame measurement supplied — n/a (stub/dry-run mode)",
        )
    passed = inputs.measured_visual_variance >= VISUAL_VARIANCE_REJECT_BELOW
    return CheckResult(
        "live_render_has_real_visual_variance", "reject", passed,
        f"measured max scene-change score={inputs.measured_visual_variance:.4f} "
        f"(reject threshold {VISUAL_VARIANCE_REJECT_BELOW}) — "
        + ("real visual motion detected in the rendered output" if passed
           else "rendered output appears static/near-blank (e.g. a black-frame fallback) "
                "despite passing every other visual check"),
    )


def _check_tech_demonstration_has_screen_recording(inputs: QualityGateInputs) -> CheckResult:
    """
    Phase 10 (docs/v2/TECH_SCREEN_RECORDING.md): a Tech video's whole claim
    is "watch this tool actually do the thing." Stock footage of a person
    typing, a generic UI screenshot, or an AI-generated "someone using a
    laptop" clip proves nothing about the specific tool being covered — it
    is not evidence, no matter how relevant the Visual Engine's semantic
    score says it looks. n/a for non-tech channels and for tech videos not
    making a demonstration claim — presence of `demonstration_requirements`
    on the evidence brief is the demonstration signal (set by whatever
    builds the brief; see dry_run.py's build_evidence_brief for the
    stub-mode example) — EvidenceBrief has no separate `evidence_type`
    attribute to check instead.
    """
    if inputs.channel != "tech" or not inputs.evidence_brief.demonstration_requirements:
        return CheckResult(
            "tech_demonstration_has_screen_recording", "reject", True,
            "not a Tech demonstration video — n/a",
        )
    has_recording = any(s.media_type == "screen_recording" for s in inputs.scenes)
    if has_recording:
        return CheckResult(
            "tech_demonstration_has_screen_recording", "reject", True,
            "at least one scene uses a real screen recording",
        )
    return CheckResult(
        "tech_demonstration_has_screen_recording", "reject", False,
        "Tech demonstration video has no screen_recording scene — stock/generic/AI footage "
        "cannot substitute for actually showing the tool being used; see "
        "docs/v2/TECH_SCREEN_RECORDING.md's human-curated-fallback path.",
    )


def _check_scene_fulfillment(inputs: QualityGateInputs) -> CheckResult:
    """
    Direct fix for the confirmed defect: a video whose required proof
    scene was silently trimmed out of the final render still passed
    _check_live_render_has_real_visual_variance, because that check only
    measures aggregate frame-to-frame change across the WHOLE video — an
    unrelated stock clip playing somewhere else supplies plenty of
    variance. This check looks at each individual scene's own fulfillment
    result (youtube/v2/compositor.py's analyze_scene_fulfillment(), which
    samples the actual rendered output inside that scene's own window and
    compares it against the asset assigned to it) and rejects if any
    REQUIRED scene did not pass — generic variance from a different scene
    cannot satisfy this.
    """
    if inputs.scene_fulfillment_results is None:
        return CheckResult(
            "scene_fulfillment", "reject", True,
            "no scene-fulfillment analysis supplied — n/a (legacy render path or stub/dry-run mode)",
        )
    failures = [r for r in inputs.scene_fulfillment_results if not r.passed]
    if not failures:
        return CheckResult(
            "scene_fulfillment", "reject", True,
            f"all {len(inputs.scene_fulfillment_results)} scene(s) confirmed present in the rendered output",
        )
    details = "; ".join(f"{r.scene_id} ({r.purpose}): {r.failure_reason}" for r in failures)
    return CheckResult(
        "scene_fulfillment", "reject", False,
        f"{len(failures)} required scene(s) not confirmed in the rendered output: {details}",
    )


def _check_background_asset_repetition(inputs: QualityGateInputs) -> CheckResult:
    """
    Editorial direction (item 10, review of the 2026-07-14 validation
    render): warn when a single visual asset dominates the reel — the
    same file used as the background (or primary asset) for more scenes
    than the asset-cache's own documented same-file fallback tolerates
    (constraint A: hook/proof/payoff may share one file, with a visibly
    different overlay treatment, only when no distinct candidate exists).
    Three or more scenes resolving to the literal same file is a real
    signal an "attention reset" never actually reset anything — it's
    structural, read straight from the scene plan's own recorded asset
    paths, not a substitute for actually watching the render.
    """
    asset_uses: dict[str, list[str]] = {}
    for scene in inputs.scenes:
        if scene.background_asset_id:
            asset_uses.setdefault(scene.background_asset_id, []).append(scene.purpose)
        if scene.source_asset_ids:
            asset_uses.setdefault(scene.source_asset_ids[0], []).append(scene.purpose)

    dominant = {asset: purposes for asset, purposes in asset_uses.items() if len(purposes) > 2}
    if not dominant:
        return CheckResult(
            "background_asset_repetition", "warn", True,
            "no single visual asset appears in more than 2 scenes",
        )
    details = "; ".join(f"{purposes} share one asset" for purposes in dominant.values())
    return CheckResult(
        "background_asset_repetition", "warn", False,
        f"one or more assets dominate the reel: {details}",
    )


def _check_proof_scene_shows_relationship(inputs: QualityGateInputs) -> CheckResult:
    """
    Editorial direction (item 10): warn if a scene tagged 'proof' (the
    beat responsible for teaching the calculation) isn't actually backed
    by a real generated graphic — a proof scene that silently fell back
    to plain footage would show no computed numbers at all, failing the
    one job this beat exists to do.

    Scoped strictly to purpose_family == "proof" (not the bare `purpose`
    string) — purpose_family is only ever set for pilot-topic scenes
    (visual_director.family_for_topic() gating already guarantees a real
    graphic template exists there), so this never fires for Tech/Luxury/
    non-pilot Finance topics, where a "proof" scene legitimately IS plain
    footage by design and always has been — that's not a regression to
    flag, and treating it as one would make this check noise, not signal.
    n/a (passes) for topics/channels with no pilot proof beat at all.
    """
    proof_scenes = [s for s in inputs.scenes if s.purpose_family == "proof"]
    if not proof_scenes:
        return CheckResult("proof_scene_shows_relationship", "warn", True, "no proof-purpose scene in this plan — n/a")
    non_graphic = [s for s in proof_scenes if s.media_type != "motion_graphic"]
    if not non_graphic:
        return CheckResult(
            "proof_scene_shows_relationship", "warn", True,
            f"all {len(proof_scenes)} proof scene(s) are real generated graphics",
        )
    media_types = [s.media_type for s in non_graphic]
    return CheckResult(
        "proof_scene_shows_relationship", "warn", False,
        f"{len(non_graphic)} proof scene(s) are not a generated graphic (media_type={media_types}) "
        "— the calculation may not actually be taught on screen",
    )


# ---------------------------------------------------------------------------
# Master-template lock hardening (2026-07-17 pass) — the minimum checks
# needed to enforce the locked template's own rules, not a new QA
# subsystem: each one reads structural data already produced elsewhere
# (compositor.py's caption_layout_report, finance_graphics.py's canonical
# spec) rather than re-analyzing rendered video. All four are "warn"
# severity except the numerical-integrity one, which is "reject" — a
# contradictory financial figure is the one defect this whole pass exists
# to prevent, not a style note.
# ---------------------------------------------------------------------------

_BRAND_CARD_SUBTEXT = "the systems behind money and wealth"


def _check_captions_stop_before_brand_card(inputs: QualityGateInputs) -> CheckResult:
    """Editorial direction (2026-07-17 master-template lock pass): "captions
    must end before the final brand card begins." n/a (passes) when no
    caption_chunks were supplied (non-compositor callers) or no brand_close
    scene exists in this plan."""
    if inputs.caption_chunks is None:
        return CheckResult("captions_stop_before_brand_card", "warn", True, "no caption_chunks supplied — n/a")
    brand_close = next((s for s in inputs.scenes if s.purpose_family == "brand_close"), None)
    if brand_close is None:
        return CheckResult("captions_stop_before_brand_card", "warn", True, "no brand_close scene in this plan — n/a")
    epsilon = 0.05
    overlapping = [c for c in inputs.caption_chunks if c["end"] > brand_close.narration_start + epsilon]
    if not overlapping:
        return CheckResult(
            "captions_stop_before_brand_card", "warn", True,
            f"no caption extends past brand_close's start ({brand_close.narration_start}s)",
        )
    return CheckResult(
        "captions_stop_before_brand_card", "warn", False,
        f"{len(overlapping)} caption chunk(s) run into the brand card's window (starts {brand_close.narration_start}s)",
    )


def _check_no_duplicated_end_card_messaging(inputs: QualityGateInputs) -> CheckResult:
    """Editorial direction (2026-07-17 master-template lock pass): "do not
    repeat the same phrase in captions and branded text." Independent of
    _check_captions_stop_before_brand_card (a temporal-overlap check) —
    this is a content check: no caption chunk overlapping brand_close's
    window may literally contain the brand card's own subtext, a
    different failure mode than a boundary/timing bug. n/a (passes) when
    no caption_chunks were supplied or no brand_close scene exists."""
    if inputs.caption_chunks is None:
        return CheckResult("no_duplicated_end_card_messaging", "warn", True, "no caption_chunks supplied — n/a")
    brand_close = next((s for s in inputs.scenes if s.purpose_family == "brand_close"), None)
    if brand_close is None:
        return CheckResult("no_duplicated_end_card_messaging", "warn", True, "no brand_close scene in this plan — n/a")
    duplicated = [
        c for c in inputs.caption_chunks
        if c["end"] > brand_close.narration_start and _BRAND_CARD_SUBTEXT in c["text"].lower()
    ]
    if not duplicated:
        return CheckResult(
            "no_duplicated_end_card_messaging", "warn", True,
            "no caption overlapping the brand card repeats its own subtext",
        )
    return CheckResult(
        "no_duplicated_end_card_messaging", "warn", False,
        f"{len(duplicated)} caption chunk(s) overlapping the brand card literally repeat its subtext",
    )


def _check_no_orphaned_caption_fragments(inputs: QualityGateInputs) -> CheckResult:
    """Editorial direction (2026-07-17 master-template lock pass): "avoid
    orphaned prepositions or auxiliaries... avoid one- or two-word
    fragments unless intentional." captions.py's own MIN_WORDS_PER_CHUNK
    merge already enforces this at generation time — this is a
    defense-in-depth check at the quality-gate level, catching any future
    regression in that logic rather than trusting it silently. n/a
    (passes) when no caption_chunks were supplied."""
    if inputs.caption_chunks is None:
        return CheckResult("no_orphaned_caption_fragments", "warn", True, "no caption_chunks supplied — n/a")
    orphans = [c["text"] for c in inputs.caption_chunks if len(c["text"].split()) < 2]
    if not orphans:
        return CheckResult("no_orphaned_caption_fragments", "warn", True, "every caption chunk has at least 2 words")
    return CheckResult(
        "no_orphaned_caption_fragments", "warn", False,
        f"{len(orphans)} caption chunk(s) are single-word orphans: {orphans}",
    )


def _check_final_equation_matches_canonical_source(inputs: QualityGateInputs) -> CheckResult:
    """Editorial direction (2026-07-17 master-template lock pass), direct
    answer to a real, user-confirmed bug: "every displayed number must be
    generated from that calculation... intermediate values must never
    contradict final values." This is the one defect priority the whole
    pass exists to prevent, so unlike the other three "warn" additions
    above, this is "reject" severity. n/a (passes) when no
    canonical_financial_spec was supplied (non-finance / non-pilot
    topics have no such spec to check)."""
    spec = inputs.canonical_financial_spec
    if spec is None:
        return CheckResult("final_equation_matches_canonical_source", "reject", True, "no canonical_financial_spec supplied — n/a")
    contributions, growth, balance = spec["contributions"], spec["growth"], spec["balance"]
    passed = abs((contributions + growth) - balance) < 0.01
    return CheckResult(
        "final_equation_matches_canonical_source", "reject", passed,
        f"contributions ({contributions}) + growth ({growth}) = {contributions + growth}, "
        f"canonical balance = {balance}",
    )


# ---------------------------------------------------------------------------
# Decision Comparison family hardening (Phase 6, NDCH Finance V2 Proof
# Architecture mission) — the same numerical-integrity discipline
# _check_final_equation_matches_canonical_source already enforces for
# Calculation, generalized to Decision Comparison's own two claims: which
# option wins, and where (if anywhere) the break-even point falls. Both
# "reject" severity, matching the equation check's precedent — a wrong
# winner or a fabricated crossover is the exact defect class this whole
# family-specific hardening pass exists to prevent, not a style note.
# ---------------------------------------------------------------------------

def _check_comparison_winner_matches_canonical_source(inputs: QualityGateInputs) -> CheckResult:
    """The video's asserted winner (whichever option the script/graphics
    claim is cheaper) must match the option with the actually lower final
    net cost in the canonical computed series. n/a (passes) when no
    canonical_decision_comparison_spec was supplied (non-Decision-
    Comparison topics)."""
    spec = inputs.canonical_decision_comparison_spec
    if spec is None:
        return CheckResult(
            "comparison_winner_matches_canonical_source", "reject", True,
            "no canonical_decision_comparison_spec supplied — n/a",
        )
    computed_winner = "a" if spec["option_a_final"] <= spec["option_b_final"] else "b"
    passed = computed_winner == spec["asserted_winner"]
    return CheckResult(
        "comparison_winner_matches_canonical_source", "reject", passed,
        f"computed winner={computed_winner} (option_a_final={spec['option_a_final']}, "
        f"option_b_final={spec['option_b_final']}), asserted winner={spec['asserted_winner']}",
    )


def _check_breakeven_marker_matches_canonical_source(inputs: QualityGateInputs) -> CheckResult:
    """A Break-Even Marker (or an on-screen/scripted breakeven-year claim)
    must match the canonically computed crossover year — never a
    hand-picked or rounded-differently number. n/a (passes) when no
    canonical spec is supplied. A topic whose series genuinely never
    crosses within the modeled horizon (computed=None) is only consistent
    if nothing was asserted either — 'renting wins the whole way' is a
    valid, real answer, not a missing check."""
    spec = inputs.canonical_decision_comparison_spec
    if spec is None:
        return CheckResult(
            "breakeven_marker_matches_canonical_source", "reject", True,
            "no canonical_decision_comparison_spec supplied — n/a",
        )
    computed = spec.get("breakeven_year")
    asserted = spec.get("asserted_breakeven_year")

    if computed is None and asserted is None:
        return CheckResult(
            "breakeven_marker_matches_canonical_source", "reject", True,
            "no break-even crossover exists in the canonical series and none was asserted — consistent",
        )
    if computed is None and asserted is not None:
        return CheckResult(
            "breakeven_marker_matches_canonical_source", "reject", False,
            f"asserted a break-even year ({asserted}) but the canonical series never crosses within the modeled horizon",
        )
    if computed is not None and asserted is None:
        return CheckResult(
            "breakeven_marker_matches_canonical_source", "reject", False,
            f"canonical series crosses at year {computed} but no break-even was asserted on screen",
        )
    passed = abs(computed - asserted) < 0.5
    return CheckResult(
        "breakeven_marker_matches_canonical_source", "reject", passed,
        f"canonical breakeven_year={computed}, asserted breakeven_year={asserted}",
    )


def _check_flow_chain_stage_count_matches_canonical_source(inputs: QualityGateInputs) -> CheckResult:
    """
    System Explanation family (NDCH Proof Engine V1 mission) — the number
    of stages actually rendered in the Flow Diagram must equal the number
    of real, cited stages in the canonical contract. No invented
    intermediate steps, no dropped stages. n/a (passes) when no
    canonical_system_explanation_spec was supplied (non-System-Explanation
    topics)."""
    spec = inputs.canonical_system_explanation_spec
    if spec is None:
        return CheckResult(
            "flow_chain_stage_count_matches_canonical_source", "reject", True,
            "no canonical_system_explanation_spec supplied — n/a",
        )
    expected = spec.get("stage_count")
    actual = spec.get("asserted_stage_count")
    passed = expected == actual
    return CheckResult(
        "flow_chain_stage_count_matches_canonical_source", "reject", passed,
        f"canonical stage_count={expected}, asserted stage_count={actual}",
    )


# ---------------------------------------------------------------------------
# Canonical Evidence Contract mission hardening — the structural
# enforcement Phase 5 explicitly asks for: "A Finance video must not
# proceed to voice or render if the script fails evidence alignment. A
# rendered video must not receive approved or publishable status if any
# cross-modal contradiction exists." All 7 checks below are reject
# severity, per that explicit "blocking checks" framing — none of these
# are style notes. n/a (passes) whenever the corresponding input wasn't
# supplied, matching every other optional field's pattern in this file;
# see live_generation.py for how canonical_evidence_contract_present is
# the one field of this group that's always explicitly True/False (never
# left as None) for every finance-channel call, so the gate holds finance
# to this standard going forward, not just for topics already built.
# ---------------------------------------------------------------------------

def _check_canonical_evidence_contract_present(inputs: QualityGateInputs) -> CheckResult:
    if inputs.canonical_evidence_contract_present is None:
        return CheckResult("canonical_evidence_contract_present", "reject", True, "not evaluated for this channel — n/a")
    if inputs.canonical_evidence_contract_present:
        return CheckResult("canonical_evidence_contract_present", "reject", True, "a canonical evidence contract was built for this topic")
    return CheckResult(
        "canonical_evidence_contract_present", "reject", False,
        "no canonical evidence contract exists for this topic — script generation has no grounded facts to use",
    )


def _check_script_evidence_alignment_passed(inputs: QualityGateInputs) -> CheckResult:
    if inputs.script_evidence_alignment is None:
        return CheckResult("script_evidence_alignment_passed", "reject", True, "no script_evidence_alignment supplied — n/a")
    passed = bool(inputs.script_evidence_alignment.get("passed"))
    reasons = inputs.script_evidence_alignment.get("failure_reasons", [])
    return CheckResult(
        "script_evidence_alignment_passed", "reject", passed,
        "script matches the canonical evidence contract" if passed else f"script evidence alignment failed: {reasons}",
    )


def _check_cross_modal_numerical_consistency(inputs: QualityGateInputs) -> CheckResult:
    if inputs.cross_modal_alignment_result is None:
        return CheckResult("cross_modal_numerical_consistency", "reject", True, "no cross_modal_alignment_result supplied — n/a")
    passed = bool(inputs.cross_modal_alignment_result.get("passed"))
    reasons = inputs.cross_modal_alignment_result.get("failure_reasons", [])
    return CheckResult(
        "cross_modal_numerical_consistency", "reject", passed,
        "script, captions, graphics, title, and description all agree" if passed else f"cross-modal contradiction(s): {reasons}",
    )


def _check_required_assumption_qualifier_present(inputs: QualityGateInputs) -> CheckResult:
    if inputs.script_evidence_alignment is None:
        return CheckResult("required_assumption_qualifier_present", "reject", True, "no script_evidence_alignment supplied — n/a")
    missing = inputs.script_evidence_alignment.get("missing_required_qualifiers", [])
    if not missing:
        return CheckResult("required_assumption_qualifier_present", "reject", True, "required qualifier language is present")
    return CheckResult(
        "required_assumption_qualifier_present", "reject", False,
        f"script is missing required qualifier(s): {missing}",
    )


def _check_no_unsupported_financial_claims(inputs: QualityGateInputs) -> CheckResult:
    if inputs.script_evidence_alignment is None:
        return CheckResult("no_unsupported_financial_claims", "reject", True, "no script_evidence_alignment supplied — n/a")
    unsupported_numbers = inputs.script_evidence_alignment.get("unsupported_numbers", [])
    unsupported_claims = inputs.script_evidence_alignment.get("unsupported_claims", [])
    if not unsupported_numbers and not unsupported_claims:
        return CheckResult("no_unsupported_financial_claims", "reject", True, "no unsupported numbers or claims detected")
    return CheckResult(
        "no_unsupported_financial_claims", "reject", False,
        f"unsupported_numbers={unsupported_numbers}, unsupported_claims={unsupported_claims}",
    )


def _check_no_unapproved_rounding(inputs: QualityGateInputs) -> CheckResult:
    if inputs.script_evidence_alignment is None:
        return CheckResult("no_unapproved_rounding", "reject", True, "no script_evidence_alignment supplied — n/a")
    violations = inputs.script_evidence_alignment.get("rounding_violations", [])
    if not violations:
        return CheckResult("no_unapproved_rounding", "reject", True, "no unapproved-rounding numbers detected")
    return CheckResult(
        "no_unapproved_rounding", "reject", False,
        f"{len(violations)} number(s) rounded outside the approved rounded phrasings: {violations}",
    )


def _check_no_conflicting_break_even_result(inputs: QualityGateInputs) -> CheckResult:
    """
    Direct answer to the confirmed pilot defect: the graphic said
    "BREAK-EVEN: YEAR 12" while the narration said "7 to 10 years" — a
    conflict cross_modal_numerical_consistency also catches in aggregate,
    but this check names the specific script-vs-graphics /
    captions-vs-graphics agreement explicitly, so a failure here always
    points straight at a break-even-style narration/graphic mismatch
    rather than requiring someone to dig through the general failure list.
    """
    if inputs.cross_modal_alignment_result is None:
        return CheckResult("no_conflicting_break_even_result", "reject", True, "no cross_modal_alignment_result supplied — n/a")
    script_ok = bool(inputs.cross_modal_alignment_result.get("script_vs_graphics"))
    captions_ok = bool(inputs.cross_modal_alignment_result.get("captions_vs_graphics"))
    if script_ok and captions_ok:
        return CheckResult("no_conflicting_break_even_result", "reject", True, "script and captions agree with the rendered graphic")
    return CheckResult(
        "no_conflicting_break_even_result", "reject", False,
        f"script_vs_graphics={script_ok}, captions_vs_graphics={captions_ok} — narration and graphic disagree",
    )


_TEXT_PRESENCE_REJECT_THRESHOLD = 0.70  # strong enough evidence of visible text to reject outright
_TEXT_PRESENCE_REVIEW_THRESHOLD = 0.35  # matches visual_text_screening.DEFAULT_REVIEW_THRESHOLD


def _check_footage_text_agnostic_visual(inputs: QualityGateInputs) -> CheckResult:
    """
    Text-agnostic visual enforcement (Canonical Evidence Contract mission,
    Phase 6). Three-tier, same pattern as _check_hook_score: strong
    evidence of visible text -> reject outright; moderate evidence ->
    warn (routes to human review, per the mission's explicit "if
    confidence is low, require human review"); no meaningful evidence ->
    clean pass. n/a (passes) when no estimates were supplied.
    """
    if inputs.footage_text_presence_estimates is None:
        return CheckResult("footage_text_agnostic_visual", "reject", True, "no footage_text_presence_estimates supplied — n/a")

    strong = [e for e in inputs.footage_text_presence_estimates if e.get("confidence", 0.0) >= _TEXT_PRESENCE_REJECT_THRESHOLD]
    if strong:
        return CheckResult(
            "footage_text_agnostic_visual", "reject", False,
            f"{len(strong)} scene(s) show strong evidence of visible text/branding in supporting "
            f"footage: {[s['scene_id'] for s in strong]}",
        )

    borderline = [e for e in inputs.footage_text_presence_estimates if e.get("confidence", 0.0) >= _TEXT_PRESENCE_REVIEW_THRESHOLD]
    if borderline:
        return CheckResult(
            "footage_text_agnostic_visual", "warn", False,
            f"{len(borderline)} scene(s) show possible visible text in supporting footage — "
            f"routed to human review: {[b['scene_id'] for b in borderline]}",
        )

    return CheckResult(
        "footage_text_agnostic_visual", "reject", True,
        f"no scene shows meaningful evidence of visible text ({len(inputs.footage_text_presence_estimates)} scene(s) checked)",
    )


ALL_CHECKS = [
    _check_topic_score,
    _check_evidence_sufficient,
    _check_no_overclaims,
    _check_semantic_relevance,
    _check_novelty,
    _check_duplicates,
    _check_min_scenes,
    _check_no_static_video,
    _check_no_duplicate_opening_in_catalog,
    _check_affiliate_match,
    _check_channel_identity,
    _check_audio,
    _check_duration,
    _check_scene_assets_valid,
    _check_output_file,
    _check_upload_metadata,
    _check_title_quality,
    _check_captions_non_empty,
    _check_hook_score,
    _check_tech_demonstration_has_screen_recording,
    _check_live_render_has_real_visual_variance,
    _check_scene_fulfillment,
    _check_background_asset_repetition,
    _check_proof_scene_shows_relationship,
    _check_captions_stop_before_brand_card,
    _check_no_duplicated_end_card_messaging,
    _check_no_orphaned_caption_fragments,
    _check_final_equation_matches_canonical_source,
    _check_comparison_winner_matches_canonical_source,
    _check_breakeven_marker_matches_canonical_source,
    _check_flow_chain_stage_count_matches_canonical_source,
    _check_canonical_evidence_contract_present,
    _check_script_evidence_alignment_passed,
    _check_cross_modal_numerical_consistency,
    _check_required_assumption_qualifier_present,
    _check_no_unsupported_financial_claims,
    _check_no_unapproved_rounding,
    _check_no_conflicting_break_even_result,
    _check_footage_text_agnostic_visual,
]


def run_quality_gate(inputs: QualityGateInputs) -> QualityGateResult:
    failed: list[CheckResult] = []
    warned: list[CheckResult] = []
    passed_list: list[CheckResult] = []

    for check_fn in ALL_CHECKS:
        result = check_fn(inputs)
        if result.passed:
            passed_list.append(result)
        elif result.severity == "reject":
            failed.append(result)
        else:  # warn severity, failed
            warned.append(result)

    overall_passed = len(failed) == 0
    requires_review = len(warned) > 0 or not overall_passed

    return QualityGateResult(
        video_id=inputs.video_id,
        passed=overall_passed,
        requires_human_review=requires_review,
        failed_checks=failed,
        warned_checks=warned,
        passed_checks=passed_list,
    )
