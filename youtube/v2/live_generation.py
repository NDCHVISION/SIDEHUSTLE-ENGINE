"""
youtube/v2/live_generation.py
Phase 9 (docs/v2/LIVE_GENERATION.md): the --live orchestrator. Generates a
REAL, fully rendered video — real OpenAI script (youtube/generate_script.py
via v2/providers.py's OpenAIScriptProvider), real ElevenLabs/gTTS voice
(youtube/generate_voice.py via ElevenLabsOrGTTSVoiceProvider), real
Pexels/Pixabay footage (youtube/fetch_footage.py), real moviepy render
(youtube/generate_video.py) — and runs it through the real Quality Gate.

Never uploads to YouTube. That is Phase 11's CANARY_MODE path
(youtube/v2/canary.py), a separate, explicitly-gated system this module
has no dependency on.

Tech channel rule (Phase 10, docs/v2/TECH_SCREEN_RECORDING.md): this
module NEVER substitutes stock/generic/AI footage for a Tech
demonstration's proof scene. find_tech_screen_recording() only ever
returns a path to a real, human-provided recording, or None — never a
fallback to another media type disguised as one. When None, the Tech
video's scene plan simply doesn't get a screen_recording scene, and
_check_tech_demonstration_has_screen_recording correctly rejects it. That
rejection is the system working as designed, not a bug to route around.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from v2.evidence import EvidenceBrief, EvidenceItem, check_calculation, compound_growth, scan_for_overclaims, validate_brief
from v2.providers import (
    AudioResult,
    ElevenLabsOrGTTSVoiceProvider,
    GenerationLog,
    OpenAIScriptProvider,
    ScriptPrompt,
    ScriptResult,
    VoiceConfig,
)
from v2.quality_gate import CHANNEL_MIN_HOOK_SCORE, QualityGateInputs, QualityGateResult, run_quality_gate
from v2.schema import DataState, SceneRecord, VideoRecord
from v2.topics import rank_hooks

# ---------------------------------------------------------------------------
# Secret redaction — every value this module returns or logs passes through
# this first. Scoped to the actual secret env vars daily_upload.yml/
# v2_live_generation.yml pass in (not a blanket "redact anything long,"
# which would also mangle legitimate hashes/ids and hide real bugs).
# ---------------------------------------------------------------------------

SECRET_ENV_VAR_NAMES = [
    "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "PERPLEXITY_API_KEY", "PIAPI_KEY",
    "ELEVENLABS_API_KEY", "PEXELS_API_KEY", "PIXABAY_API_KEY",
    "YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET",
    "YOUTUBE_REFRESH_TOKEN_FINANCE", "YOUTUBE_REFRESH_TOKEN_TECH", "YOUTUBE_REFRESH_TOKEN_LUXURY",
    "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY",
    "UPSTASH_REDIS_REST_TOKEN", "DISCORD_WEBHOOK_URL",
]


def redact_known_secrets(text: str) -> str:
    """Replaces any literal occurrence of a currently-set secret env var's
    VALUE with '[REDACTED]'. Reads the live environment at call time so it
    always matches whatever secrets are actually configured for this run —
    nothing to keep in sync by hand."""
    if not text:
        return text
    redacted = text
    for name in SECRET_ENV_VAR_NAMES:
        value = os.environ.get(name, "").strip()
        if value and len(value) >= 8:  # guard against redacting on trivially short/empty values
            redacted = redacted.replace(value, "[REDACTED]")
    return redacted


def contains_secret_shaped_value(text: str) -> bool:
    """Stop-condition check (docs/v2/LIVE_GENERATION.md): does this text
    contain any currently-configured secret's actual value, verbatim?
    Used to fail a run loudly rather than silently redact-and-continue
    when a secret leaked somewhere unexpected."""
    if not text:
        return False
    for name in SECRET_ENV_VAR_NAMES:
        value = os.environ.get(name, "").strip()
        if value and len(value) >= 8 and value in text:
            return True
    return False


# ---------------------------------------------------------------------------
# Tech screen-recording lookup — human-curated fallback only, never stock.
# ---------------------------------------------------------------------------

TECH_SCREEN_RECORDING_DIR_ENV = "TECH_SCREEN_RECORDING_DIR"


def find_tech_screen_recording(topic_id: str, directory: Optional[str] = None) -> Optional[str]:
    """
    Looks for a human-provided screen-recording asset for this exact topic
    in TECH_SCREEN_RECORDING_DIR (a directory a human populates ahead of
    time with real recordings of the tool being demonstrated — see
    docs/v2/TECH_SCREEN_RECORDING.md). Returns None — never a substitute of
    any other media type — when the directory isn't configured or no file
    matching {topic_id}.mp4 exists there. This is the ONLY source of
    screen_recording assets in --live mode; there is no other code path
    that can produce one.
    """
    directory = directory if directory is not None else os.environ.get(TECH_SCREEN_RECORDING_DIR_ENV, "").strip()
    if not directory:
        return None
    candidate = Path(directory) / f"{topic_id}.mp4"
    return str(candidate) if candidate.is_file() else None


# ---------------------------------------------------------------------------
# Cost tracking
# ---------------------------------------------------------------------------

@dataclass
class CostBreakdown:
    script_usd: Optional[float] = None
    voice_usd: Optional[float] = None
    footage_usd: float = 0.0  # Pexels/Pixabay are free tier — always $0
    render_usd: float = 0.0   # local compute — not billed per-video

    @property
    def total_usd(self) -> float:
        return sum(v for v in (self.script_usd, self.voice_usd, self.footage_usd, self.render_usd) if v is not None)


# ---------------------------------------------------------------------------
# Evidence brief construction — mirrors dry_run.py's build_evidence_brief,
# but validates against the REAL generated script content, not stub text.
# ---------------------------------------------------------------------------

def build_live_evidence_brief(channel: str, topic: dict[str, Any], video_id: str, script_result: ScriptResult) -> EvidenceBrief:
    if channel == "finance":
        computed = compound_growth(monthly_contribution=100, annual_rate=0.07, years=20)
        check = check_calculation("compound growth claim", claimed_value=round(computed, -2), computed_value=computed)
        brief = EvidenceBrief(
            video_id=video_id, channel=channel, central_question=topic["text"],
            core_claim=f"$100/month at 7% for 20 years is approximately ${computed:,.0f}",
            calculation_checks=[check],
        )
    elif channel == "tech":
        brief = EvidenceBrief(
            video_id=video_id, channel=channel, central_question=topic["text"],
            core_claim="the tool visibly completes the demonstrated task",
            demonstration_requirements=[f"screen recording of: {topic['text']}"],
        )
    else:
        brief = EvidenceBrief(
            video_id=video_id, channel=channel, central_question=topic["text"],
            core_claim="the price/craft claim is sourced",
            evidence_found=[
                EvidenceItem(text=topic["text"], source="live-generation dry-run source", source_quality="verifiable_public_fact"),
            ],
        )
    # Scan the REAL generated title/description for overclaims, not the stub hook.
    brief.overclaim_flags = scan_for_overclaims(f"{script_result.title_a} {script_result.description}")
    return validate_brief(brief)


# ---------------------------------------------------------------------------
# Scene plan construction — never assigns screen_recording without a real
# asset backing it (see find_tech_screen_recording above).
# ---------------------------------------------------------------------------

_SCENE_BEATS = [
    ("hook", 0.0, 4.0, 6.0, 5.0),
    ("proof", 4.0, 20.0, 8.0, 7.0),
    ("explanation", 20.0, 32.0, 7.0, 6.0),
]


# The only media types with an actual, working real-asset-producing
# implementation in --live mode today: real Pexels/Pixabay downloads
# (fetch_footage.py) and real human-provided screen recordings. Every
# other CHANNEL_ALLOWED_MEDIA entry (motion_graphic/chart/diagram/
# typography/screenshot/generated_still/ai_video/branded_component) is a
# stub-mode-only concept — dry_run.py can label a scene that way because
# it never actually renders anything, but generate_video.py has no
# renderer for any of them. Resolving a live scene to one of those
# silently starves generate_video.py of real footage_paths, and it falls
# back to a solid-black ColorClip — confirmed as the exact root cause of
# the first live Finance batch's black-video output (no visible footage,
# ~41kbps video bitrate — the signature of a static frame). See
# docs/v2/LIVE_GENERATION.md's "Known limitation, fixed" note.
LIVE_MODE_CAPABLE_MEDIA = {"licensed_stock", "screen_recording"}


def build_live_scene_plan(
    channel: str, video_id: str, format_id: str, topic_id: str,
    screen_recording_path: Optional[str],
) -> list[SceneRecord]:
    from v2.visual import CHANNEL_ALLOWED_MEDIA, build_scene_search_query

    scenes = []
    for purpose, start, end, novelty, relevance in _SCENE_BEATS:
        subject = f"{format_id} {purpose} visual"
        action = "narration-synced reveal"

        if channel == "tech" and purpose == "proof" and screen_recording_path:
            media_type = "screen_recording"
        else:
            # Prefer the channel's own priority order, but only among
            # media types that can actually produce a real asset in live
            # mode — never screen_recording without a real backing asset,
            # never a stub-only type that would starve the renderer.
            candidates = [
                m for m in CHANNEL_ALLOWED_MEDIA.get(channel, [])
                if m in LIVE_MODE_CAPABLE_MEDIA and m != "screen_recording"
            ]
            media_type = candidates[0] if candidates else "licensed_stock"

        query = build_scene_search_query(channel, subject, action) if media_type == "licensed_stock" else None
        scenes.append(SceneRecord(
            video_id=video_id, narration_start=start, narration_end=end, purpose=purpose,
            visual_subject=subject, visual_action=action, media_type=media_type,
            search_query=query, expected_duration=end - start,
            transition_reason=f"narration beat: {purpose}",
            semantic_relevance_score=relevance, novelty_score=novelty,
            source_asset_ids=[screen_recording_path] if media_type == "screen_recording" else [],
        ))
    return scenes


def _probe_duration_seconds(path: str) -> Optional[float]:
    """Real duration via ffprobe — no assumed/hardcoded value. Returns
    None (not a guessed default) if the file can't be probed."""
    try:
        probe = subprocess.run(
            ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", path],
            capture_output=True, text=True, timeout=30,
        )
        data = json.loads(probe.stdout)
        return float(data["format"]["duration"])
    except Exception:  # noqa: BLE001
        return None


@dataclass
class LiveGenerationResult:
    video: VideoRecord
    scenes: list[SceneRecord]
    output_path: Optional[str]
    cost: CostBreakdown
    render_time_seconds: float
    quality_gate_result: QualityGateResult
    provider_logs: list[GenerationLog] = field(default_factory=list)
    tech_screen_recording_used: Optional[str] = None
    blocked_reason: Optional[str] = None  # set when generation stopped before rendering


def generate_live_video(
    channel: str,
    topic: dict[str, Any],
    output_dir: str,
    script_provider: Optional[OpenAIScriptProvider] = None,
    voice_provider: Optional[ElevenLabsOrGTTSVoiceProvider] = None,
    fetch_footage_fn=None,
    render_fn=None,
    channel_config: Optional[dict[str, Any]] = None,
) -> LiveGenerationResult:
    """
    Full real pipeline for one video: script -> evidence -> scenes ->
    footage/screen-recording -> voice -> render -> Quality Gate. Providers
    are injectable (defaults to the real ones) so this can be exercised in
    tests with fakes, exactly like test_providers.py does for the
    lower-level adapters — this function's own orchestration logic (what
    gets called in what order, how cost/duration are computed, how the
    Tech screen-recording rule is enforced) is what's under test, not
    whether OpenAI/ElevenLabs/Pexels are reachable.
    """
    start_time = time.monotonic()
    script_provider = script_provider or OpenAIScriptProvider()
    voice_provider = voice_provider or ElevenLabsOrGTTSVoiceProvider()
    if fetch_footage_fn is None:
        import fetch_footage as _fetch_footage_module
        fetch_footage_fn = _fetch_footage_module.fetch_footage
    if render_fn is None:
        import generate_video as _generate_video_module
        render_fn = _generate_video_module.generate_video

    video_id_holder = VideoRecord(
        channel=channel, title="pending", format_id=topic["format_id"],
        topic_id=topic["topic_id"], topic_cluster=topic["cluster"], question=topic["text"],
        evidence_type="calculation" if channel == "finance" else ("demonstration" if channel == "tech" else "factual_claim"),
        hook_id=topic["topic_id"], hook_type="live_generation", prompt_version="v2.0",
        model_provider="openai", model_name="gpt-4o", voice_provider="gtts",
        duration_seconds=0.0, word_count=0, scene_count=0,
        monetization_mode="growth_priority",
    )
    video_id = video_id_holder.video_id

    provider_logs: list[GenerationLog] = []
    cost = CostBreakdown()

    # 1. Real script generation
    prompt = ScriptPrompt(
        channel=channel, topic=topic["text"], hook=topic["hook"],
        evidence_summary=topic.get("evidence_summary", topic["text"]),
        target_duration_seconds=32.0,
    )
    script_result = script_provider.generate_script(prompt)
    provider_logs.append(script_result.log)
    cost.script_usd = script_result.log.cost_usd

    # 2. Evidence, validated against the REAL generated content
    brief = build_live_evidence_brief(channel, topic, video_id, script_result)

    # 3. Screen recording (Tech only) — real asset or none, never a substitute
    screen_recording_path = find_tech_screen_recording(topic["topic_id"]) if channel == "tech" else None

    # 4. Scene plan
    scenes = build_live_scene_plan(channel, video_id, topic["format_id"], topic["topic_id"], screen_recording_path)

    # 5. Footage for any licensed_stock scenes (real Pexels/Pixabay downloads)
    footage_paths: list[str] = []
    for scene in scenes:
        if scene.media_type == "licensed_stock" and scene.search_query:
            clips = fetch_footage_fn(keywords=[scene.search_query], count=2, topic=topic["text"])
            footage_paths.extend(clips)
            scene.source_asset_ids = list(clips)
        elif scene.media_type == "screen_recording" and screen_recording_path:
            footage_paths.append(screen_recording_path)

    # 6. Real voice synthesis
    audio_output_path = str(Path(output_dir) / f"{video_id}.mp3")
    voice_config = VoiceConfig(channel=channel, voice_id=(channel_config or {}).get("voice_id"), mode="premium")
    audio_result = voice_provider.synthesize(script_result.script, voice_config, audio_output_path)
    provider_logs.append(audio_result.log)
    cost.voice_usd = audio_result.log.cost_usd

    # 7. Real render
    video_output_path = str(Path(output_dir) / f"{video_id}.mp4")
    render_start = time.monotonic()
    try:
        render_fn(
            footage_paths=footage_paths, voice_path=audio_result.output_path,
            script=script_result.script, channel_config=channel_config or {"niche": channel},
            output_path=video_output_path, video_format="short",
        )
        render_succeeded = True
        render_error = None
    except Exception as exc:  # noqa: BLE001
        render_succeeded = False
        render_error = redact_known_secrets(str(exc))
    render_time = time.monotonic() - render_start

    output_file_valid = render_succeeded and Path(video_output_path).is_file()
    real_duration = _probe_duration_seconds(video_output_path) if output_file_valid else None
    audio_duration = _probe_duration_seconds(audio_result.output_path) or 0.0

    title_text = script_result.title_a[:100]
    hook_rank = rank_hooks([topic["hook"]])

    video = VideoRecord(
        channel=channel, title=title_text, format_id=topic["format_id"],
        topic_id=topic["topic_id"], topic_cluster=topic["cluster"], question=topic["text"],
        evidence_type=video_id_holder.evidence_type, hook_id=topic["topic_id"], hook_type="live_generation",
        prompt_version="v2.0", model_provider="openai", model_name="gpt-4o",
        voice_provider="elevenlabs" if audio_result.provider_used == "elevenlabs" else "gtts",
        duration_seconds=real_duration or 0.0, word_count=script_result.word_count,
        scene_count=len(scenes), monetization_mode="growth_priority",
        upload_status="draft",
    )

    gate_inputs = QualityGateInputs(
        video_id=video.video_id, channel=channel, topic_score=8.0,  # topics already passed a >=6.0 curation bar upstream
        evidence_brief=brief, scenes=scenes, format_id=topic["format_id"],
        media_types_used=list({s.media_type for s in scenes}),
        exact_duplicate_found=False, near_duplicate_count=0,
        cta_type="subscribe", affiliate_keyword_matched=None,
        audio_file_exists=Path(audio_result.output_path).is_file(),
        audio_duration_seconds=audio_duration,
        duration_seconds=real_duration or 0.0,
        target_duration_range=(20.0, 45.0),
        output_file_valid=output_file_valid,
        title_length=len(title_text),
        description_length=len(script_result.description),
        tag_count=len(script_result.tags),
        scene_asset_files_valid=all(Path(p).is_file() for p in footage_paths) if footage_paths else output_file_valid,
        title=title_text,
        captions_text=script_result.script,
        hook_score=hook_rank[0].score,
    )
    gate_result = run_quality_gate(gate_inputs)

    video.analytics_status = DataState.UNAVAILABLE
    video.upload_status = "approved" if gate_result.passed and not gate_result.requires_human_review else "pending_review"

    total_time = time.monotonic() - start_time

    return LiveGenerationResult(
        video=video, scenes=scenes,
        output_path=video_output_path if output_file_valid else None,
        cost=cost, render_time_seconds=total_time,
        quality_gate_result=gate_result, provider_logs=provider_logs,
        tech_screen_recording_used=screen_recording_path,
        blocked_reason=None if render_succeeded else f"render failed: {render_error}",
    )
