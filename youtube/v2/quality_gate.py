"""
youtube/v2/quality_gate.py
Deterministic rules engine over the outputs of the Topic, Evidence, Scene,
and Visual engines. A video does not reach upload_status="approved"
automatically unless every "reject"-severity check passes.

See docs/v2/QUALITY_GATE_SPEC.md.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal, Optional

from v2.evidence import EvidenceBrief, OverclaimFlag
from v2.schema import SceneRecord
from v2.visual import CHANNEL_ALLOWED_MEDIA

Severity = Literal["reject", "warn"]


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


ALL_CHECKS = [
    _check_topic_score,
    _check_evidence_sufficient,
    _check_no_overclaims,
    _check_semantic_relevance,
    _check_novelty,
    _check_duplicates,
    _check_min_scenes,
    _check_no_static_video,
    _check_affiliate_match,
    _check_channel_identity,
    _check_audio,
    _check_duration,
    _check_scene_assets_valid,
    _check_output_file,
    _check_upload_metadata,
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
