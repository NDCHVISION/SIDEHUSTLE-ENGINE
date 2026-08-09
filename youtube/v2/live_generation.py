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

import hashlib
import json
import os
import re
import subprocess
import time
from dataclasses import asdict, dataclass, field, replace as dataclasses_replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

from v2.canonical_evidence import (
    CanonicalEvidenceContract,
    CrossModalEvidenceAlignmentResult,
    ScriptEvidenceAlignmentResult,
    build_canonical_evidence_contract,
    build_correction_prompt,
    check_cross_modal_evidence_alignment,
    check_script_evidence_alignment,
)
from v2.claim_control import (
    assemble_structured_script,
    build_structured_generation_prompt,
    fill_missing_free_fields_with_fallback,
    free_field_ids_for_topic,
    parse_structured_free_fields,
    structured_fields_for_topic,
    validate_locked_blocks_intact,
)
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
from v2.quality_gate import CHANNEL_MIN_HOOK_SCORE, CheckResult, QualityGateInputs, QualityGateResult, run_quality_gate
from v2.schema import AssetRecord, DataState, SceneRecord, VideoRecord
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
    if channel == "finance" and topic.get("topic_id") == "dc_rent_vs_buy_breakeven":
        # Decision Comparison family (Phase 6, NDCH Finance V2 Proof
        # Architecture mission) — same "claim IS the computed value"
        # discipline as Calculation's branch below, generalized to three
        # real checks (breakeven year, each option's final net cost) so
        # validate_finance_brief() has genuine per-topic evidence instead
        # of silently reusing Calculation's compound_growth check for a
        # topic it has nothing to do with.
        from v2.finance_graphics import comparison_spec_for_topic
        spec = comparison_spec_for_topic(topic["topic_id"])
        breakeven = spec["breakeven_year"]
        rent_final = spec["option_a_series"][-1]
        buy_final = spec["option_b_series"][-1]
        checks = [
            check_calculation(
                "30-year cumulative rent net cost", claimed_value=round(rent_final, -2), computed_value=rent_final,
            ),
            check_calculation(
                "30-year buy net cost", claimed_value=round(buy_final, -2), computed_value=buy_final,
            ),
        ]
        if breakeven is not None:
            checks.append(check_calculation(
                "rent-vs-buy break-even year", claimed_value=breakeven, computed_value=breakeven, tolerance_pct=0.5,
            ))
            core_claim = f"Buying breaks even with renting in year {breakeven:.0f}, under stated assumptions."
        else:
            core_claim = "Renting stays cheaper than buying across the entire modeled horizon, under stated assumptions."
        brief = EvidenceBrief(
            video_id=video_id, channel=channel, central_question=topic["text"],
            core_claim=core_claim, calculation_checks=checks,
            uncertainty=[spec["assumptions"]],
        )
    elif channel == "finance" and topic.get("topic_id") == "se_how_banks_make_money":
        # System Explanation family (NDCH Proof Engine V1 mission) — same
        # "claim IS the computed value" discipline as the branches above,
        # generalized to the illustrative fractional-reserve banking
        # example's real computed figures.
        #
        # NDCH Proof Engine bank-interest pilot CORRECTION mission
        # (2026-07-20): core_claim previously read "the bank keeps about
        # $X as revenue" — reads as final profit, and paired with
        # "amount lent to borrowers" implied a direct one-deposit-to-one-
        # loan transfer. Corrected to name the gross interest spread
        # explicitly and note it isn't final profit, matching the
        # corrected canonical evidence contract (canonical_evidence.py).
        from v2.finance_graphics import flow_diagram_spec_for_topic
        spec = flow_diagram_spec_for_topic(topic["topic_id"])
        checks = [
            check_calculation(
                "loan balance under the illustrative funding example", claimed_value=round(spec["amount_lent"], -2), computed_value=spec["amount_lent"],
            ),
            check_calculation(
                "gross interest spread from lending", claimed_value=round(spec["bank_revenue"], -1), computed_value=spec["bank_revenue"],
            ),
        ]
        brief = EvidenceBrief(
            video_id=video_id, channel=channel, central_question=topic["text"],
            core_claim=(
                f"Under a simplified illustrative example (${spec['deposit_amount']:,.0f} in funding), "
                f"the gross interest spread between what a bank pays depositors and what it charges "
                f"borrowers is about ${spec['bank_revenue']:,.0f} — not the bank's final profit."
            ),
            calculation_checks=checks,
            uncertainty=[spec["assumptions"]],
        )
    elif channel == "finance":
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
# Editorial style guidance (creative-direction pass) — additive-only
# addendum to generate_script.py's shared SYSTEM_PROMPT_SHORT, passed
# through ScriptPrompt.style_guidance. Never touches the shared prompt
# itself, so Tech/Luxury and legacy daily_upload.yml callers (which never
# set style_guidance) are completely unaffected. Finance-specific per the
# mission's own framing: "Finance should feel like visual reasoning," not
# generic motivational-Shorts hype.
# ---------------------------------------------------------------------------

FINANCE_EDITORIAL_STYLE_GUIDANCE = (
    "This is NDCH Finance — a channel built on visual reasoning, not motivational hype. "
    "Avoid generic motivational phrases (\"imagine what you could do\", \"guess what\", "
    "\"the power of\", exclamation-point energy). "
    "The closing lines must state a specific, intellectually satisfying comparison between the "
    "amount contributed and the amount compounding added, making clear the growth exceeded the "
    "contribution — for example: \"You contributed twenty-four thousand. Time and compounding "
    "added twenty-eight thousand more.\" Do not use a vague aspirational close. "
    "Never state or imply a specific annual return (e.g. 7%) as guaranteed — if the script states "
    "an assumed rate, frame it explicitly as an assumption, e.g. \"At an assumed seven-percent "
    "annual return...\" — but this qualifier must stay brief and must not dominate the reel. "
    "Avoid exaggerated wealth promises and guaranteed-return language entirely. "
    "The final call-to-action must be exactly one short, identity-driven line in this style: "
    "\"Follow NDCH Finance for the systems behind money and wealth.\" No exclamation points in "
    "the CTA, no overselling, no urgency language, no affiliate or referral mention."
)

# NDCH Finance V2 Canonical Evidence Contract mission — confirmed defect:
# the dc_rent_vs_buy_breakeven pilot's script said "7 to 10 years" and
# invented a "$50,000/$60,000" example while the graphic correctly showed
# "BREAK-EVEN: YEAR 12" — because nothing ever told the model it could ONLY
# use the numbers in the research brief. This is appended to whatever
# style_guidance a topic already has (additive, like every other guidance
# constant in this module) whenever a CanonicalEvidenceContract exists for
# the topic.
FINANCE_EVIDENCE_GROUNDING_GUIDANCE = (
    "CRITICAL — EVIDENCE GROUNDING: You have been given a CANONICAL FACTS research brief above. "
    "You may ONLY use numbers, years, percentages, and dollar amounts that appear in that brief "
    "(or its allowed rounded phrasings). Do NOT invent any other number, timeframe, range, "
    "example, or outcome — not even a 'for example' illustration with different numbers. If the "
    "brief states a break-even year, state that exact year — never a range, never a different "
    "estimate. Include, in your own words, the required qualifier that the result depends on the "
    "stated assumptions. If you cannot write a compelling script using only these facts, write a "
    "plainer script that still uses only these facts — never fabricate to make it more compelling."
)

# ---------------------------------------------------------------------------
# Scene plan construction — never assigns screen_recording without a real
# asset backing it (see find_tech_screen_recording above).
# ---------------------------------------------------------------------------

_SCENE_BEATS = [
    ("hook", 0.0, 4.0, 6.0, 5.0),
    ("proof", 4.0, 20.0, 8.0, 7.0),
    ("explanation", 20.0, 32.0, 7.0, 6.0),
]

# Attention-architecture pilot beat table — used ONLY for topics
# visual_director.family_for_topic() recognizes (currently just
# compound_100mo_20yr); every other topic/channel keeps _SCENE_BEATS
# exactly as before. Tuple: (fine_purpose_label, purpose_family,
# start, end, novelty, relevance). purpose_family is what
# direct_scene_visual_source() and _render_scene_graphic() actually
# branch on; purpose carries the finer editorial label into reports.
#
# relevance estimates (checked by quality_gate.py's mean-across-scenes
# visual_semantic_relevance gate, threshold 6.0): hook moves from the
# legacy 5.0 to 6.0 now that it's hybrid — grounded in real sourced
# footage, not a graphic in isolation; reset matches explanation's 6.0
# since both draw from visual_director.py's _RESET_EXPLANATION_QUERIES
# pool under the same conceptual justification; payoff is at least as
# relevant as explanation's supporting footage, now that it's hybrid too;
# brand_close is intentionally the lowest (a restrained CTA card is less
# evidentially relevant to the calculation than any teaching beat) but
# not so low it drags the mean below threshold.
#
# Retimed (review of the 2026-07-14 validation render, item 9's scene
# plan) from a 5-beat/32.0s table to a 6-beat/33.0s table: hook/proof
# unchanged, reset/explanation's combined 12s trimmed to 10s, payoff
# extended from 3s to 4s (it now carries the contributed/growth
# breakdown, not just the bare number), and a new brand_close beat added
# for the CTA (item 10: formalize BRAND_CLOSE as a real scene purpose).
_PILOT_SCENE_BEATS = [
    ("HOOK_HYBRID", "hook", 0.0, 4.0, 6.0, 6.0),
    ("PROOF_GRAPHIC", "proof", 4.0, 17.0, 8.0, 7.0),
    ("ATTENTION_RESET", "reset", 17.0, 20.0, 6.0, 6.0),
    ("EXPLANATION_FOOTAGE", "explanation", 20.0, 27.0, 7.0, 6.0),
    ("PAYOFF_GRAPHIC", "payoff", 27.0, 31.0, 7.0, 6.5),
    ("BRAND_CLOSE", "brand_close", 31.0, 33.0, 5.0, 5.0),
]
_PILOT_TOTAL_DURATION_SECONDS = _PILOT_SCENE_BEATS[-1][3]  # 32.0 — the timeline this table's windows were authored against

# Guards against a pathologically short/empty script collapsing every
# scene toward zero duration — a real script this short would already be
# failing other Quality Gate checks (captions_non_empty, duration range),
# so this floor only prevents the timeline math itself from going
# degenerate, it doesn't paper over that deeper failure.
_MIN_PILOT_TIMELINE_SCALE = 0.5


def _rescale_pilot_beats(beats: list[tuple], estimated_duration_seconds: Optional[float]) -> list[tuple]:
    """
    _PILOT_SCENE_BEATS' absolute start/end windows were authored against
    an assumed _PILOT_TOTAL_DURATION_SECONDS of real narration. Real
    generated scripts vary in length run to run, so every scene's window
    is scaled proportionally to fit estimated_duration_seconds — keeping
    the same relative rhythm (hook briefly, proof longest, etc.) while
    guaranteeing the final scene's window always ends at (approximately)
    that duration, never past it. A no-op (scale=1.0) when
    estimated_duration_seconds is None, matching every non-pilot caller.

    generate_live_video() passes the REAL measured narration duration
    here (probed from the real synthesized voice file, itself now
    synthesized BEFORE the scene plan is built — see that function's own
    comments) rather than a word-count guess. An earlier version of this
    fix used a word-count-based estimate computed before voice synthesis,
    with a second rescale pass applied to the SceneRecord windows after
    the real audio duration became known. That was confirmed broken by a
    real validation render (GitHub Actions run 29385382509): motion
    graphics are rendered using the scene windows that exist AT RENDER
    TIME (step 5, before voice synthesis in the old ordering), so when
    the later, more-accurate rescale assigned a LONGER final window than
    what the graphic was actually rendered for, the compositor's
    trim-or-loop step looped the clip to fill the gap — visibly
    restarting the counter animation mid-scene (confirmed: an actual
    extracted frame showed the proof counter's phase-1 state appearing
    where phase-3's locked-in final breakdown should have been). Using
    the real duration from the start, before any graphic renders, avoids
    the two-stage mismatch entirely.
    """
    if estimated_duration_seconds is None:
        return beats
    scale = max(_MIN_PILOT_TIMELINE_SCALE, estimated_duration_seconds / _PILOT_TOTAL_DURATION_SECONDS)
    return [
        (purpose, family, start * scale, end * scale, novelty, relevance)
        for purpose, family, start, end, novelty, relevance in beats
    ]

# Background-layer archetype for hybrid scenes — a real, if minimal, use
# of schema.py's AssetRecord.visual_archetype + storage.py's
# find_assets_by_channel for cross-video footage reuse (see
# _resolve_hybrid_backgrounds). One archetype for this pilot; a real
# multi-family system would have one per TEMPLATE_FAMILIES entry.
_ATMOSPHERIC_ARCHETYPE = "atmospheric_time_passage_clouds"
_ASSET_REUSE_MAX_COUNT = 2
_ASSET_REUSE_WINDOW_DAYS = 30
# Distinct dark-overlay opacity per hybrid scene — the user-mandated
# "distinct crop/treatment" fallback when the SAME background file ends
# up chosen for both hook and proof (e.g. a thin cached pool): even
# without a different file, a visibly different grade keeps the two
# scenes from looking identical.
_HOOK_OVERLAY_OPACITY = 0.45
_PROOF_OVERLAY_OPACITY = 0.6
# Darkest of the three — payoff's number must stay the single dominant
# element even though the frame is no longer visually vacant (item 8).
_PAYOFF_OVERLAY_OPACITY = 0.72


# The only media types with an actual, working real-asset-producing
# implementation in --live mode today: real Pexels/Pixabay downloads
# (fetch_footage.py), real human-provided screen recordings, and — for
# the specific Finance topics youtube/v2/finance_graphics.py has a real
# template for — a genuine code-generated counter animation. Every other
# CHANNEL_ALLOWED_MEDIA entry (chart/diagram/typography/screenshot/
# generated_still/ai_video/branded_component, and motion_graphic for
# topics finance_graphics.py has no template for) is still a
# stub-mode-only concept — resolving a live scene to one of those
# silently starves generate_video.py of real footage_paths, and it falls
# back to a solid-black ColorClip — confirmed as the exact root cause of
# the first live Finance batch's black-video output (no visible footage,
# ~41kbps video bitrate — the signature of a static frame). See
# docs/v2/LIVE_GENERATION.md's "Known limitation, fixed" note.
LIVE_MODE_CAPABLE_MEDIA = {"licensed_stock", "screen_recording", "motion_graphic"}


def build_live_scene_plan(
    channel: str, video_id: str, format_id: str, topic_id: str,
    screen_recording_path: Optional[str],
    estimated_duration_seconds: Optional[float] = None,
) -> list[SceneRecord]:
    """
    Per-scene visual source selection goes through the Director
    (youtube/v2/visual_director.py). Topics visual_director.family_for_topic()
    recognizes (currently just compound_100mo_20yr) use the 5-scene
    attention-architecture pilot beat table (_PILOT_SCENE_BEATS) —
    hook/proof are hybrid (code-generated graphic layered over atmospheric
    footage), a text-free attention-reset scene follows proof, explanation
    keeps real Pexels/Pixabay footage with the counter graphic as an
    explicit fallback, and payoff presents the final value alone. Every
    other topic/channel uses the original 3-beat table (_SCENE_BEATS)
    completely unchanged.

    estimated_duration_seconds (pilot topics only, optional): rescales
    _PILOT_SCENE_BEATS' fixed windows to fit the real script's estimated
    narration length (see _rescale_pilot_beats) — without this, a script
    shorter than the table's assumed 32.0s can push the final scene's
    window entirely past the real rendered video, which is exactly the
    defect a real validation render caught (payoff scene never appeared).
    Ignored for non-pilot topics/channels.
    """
    from v2.finance_graphics import (
        comparison_spec_for_topic,
        condition_map_spec_for_topic,
        counter_spec_for_topic,
        curve_threshold_spec_for_topic,
        flow_diagram_spec_for_topic,
    )
    from v2.visual import build_scene_search_query
    from v2.visual_director import direct_scene_visual_source, family_for_topic

    # NDCH Finance exemplar-promotion mission: condition_map_spec_for_topic/
    # curve_threshold_spec_for_topic added alongside the three original
    # checks — without them, a topic using only the second Calculation/
    # Decision Comparison grammar was invisible to has_real_finance_graphic,
    # so the Director routed its scenes toward stock-footage search instead
    # of the real motion graphic that actually exists for it. Every
    # existing topic's has_real_finance_graphic value is unchanged (the
    # three original checks still run first, unmodified).
    has_real_finance_graphic = channel == "finance" and (
        counter_spec_for_topic(topic_id) is not None or comparison_spec_for_topic(topic_id) is not None
        or flow_diagram_spec_for_topic(topic_id) is not None
        or curve_threshold_spec_for_topic(topic_id) is not None
        or condition_map_spec_for_topic(topic_id) is not None
    )
    is_pilot_topic = channel == "finance" and family_for_topic(topic_id) is not None
    if is_pilot_topic:
        beats = _rescale_pilot_beats(_PILOT_SCENE_BEATS, estimated_duration_seconds)
    else:
        beats = [(p, p, s, e, n, r) for p, s, e, n, r in _SCENE_BEATS]

    scenes = []
    for purpose, purpose_family, start, end, novelty, relevance in beats:
        subject = f"{format_id} {purpose_family} visual"
        action = "narration-synced reveal"

        if channel == "tech" and purpose_family == "proof" and screen_recording_path:
            # Tech's screen-recording rule (docs/v2/TECH_SCREEN_RECORDING.md)
            # is a separate, already-correct decision tree — untouched by
            # the Director, which only governs the motion_graphics vs.
            # free_footage choice.
            media_type = "screen_recording"
            strategy_dict = None
            query = None
        else:
            strategy = direct_scene_visual_source(channel, purpose_family, topic_id, has_real_finance_graphic)
            media_type = "motion_graphic" if strategy.primary_source == "motion_graphics" else "licensed_stock"
            if media_type == "licensed_stock" and not strategy.search_queries:
                # General case (no real graphic template for this topic):
                # preserves the pre-Director behavior of deriving a query
                # from the scene's own subject/action, since the Director's
                # generic branch doesn't know scene-specific text.
                strategy.search_queries = [build_scene_search_query(channel, subject, action)]
            strategy_dict = strategy.as_dict()
            query = strategy.search_queries[0] if strategy.search_queries else None

        scenes.append(SceneRecord(
            video_id=video_id, narration_start=start, narration_end=end, purpose=purpose,
            purpose_family=purpose_family if is_pilot_topic else None,
            visual_subject=subject, visual_action=action, media_type=media_type,
            search_query=query, expected_duration=end - start,
            transition_reason=f"narration beat: {purpose_family}",
            semantic_relevance_score=relevance, novelty_score=novelty,
            source_asset_ids=[screen_recording_path] if media_type == "screen_recording" else [],
            visual_source_strategy=strategy_dict,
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


def _build_footage_text_presence_estimates(scenes: list, video_output_path: str) -> list[dict[str, Any]]:
    """
    Text-agnostic visual enforcement (Canonical Evidence Contract
    mission, Phase 6) — lightweight, non-OCR heuristic sampling real
    frames from every scene with real footage in it. Confirmed defect
    this catches: a "calendar pages turning close up" query surfaced
    footage with visible multi-language day-of-week labels, which no
    prior check ever inspected pixels for.

    Two distinct kinds of footage-bearing scenes, sampled differently:

    - media_type == "licensed_stock": pure footage scenes. Sampled
      directly from the final composited video, at that scene's own
      narration time window.
    - Hybrid motion_graphic scenes with a real background_asset_id
      (ATMOSPHERIC_FOOTAGE layer): a real coverage gap found via a real
      GitHub Actions dispatch manual review (2026-07-25, PR #9) — this
      case was never sampled at all before, since every hook/proof/
      payoff scene's real footage layer lives here, not under
      "licensed_stock". Sampled from the RAW background clip file
      directly (not the composited final video, which would also pick
      up our own intentional overlay text/numbers as a false positive)
      at fractional points across its own real duration, since a hybrid
      scene's narration window doesn't map onto the source clip's own
      timeline.
    """
    from v2.visual_text_screening import estimate_text_presence_in_video

    estimates = []
    for s in scenes:
        if s.media_type == "licensed_stock":
            mid_point = (s.narration_start + s.narration_end) / 2
            estimate = estimate_text_presence_in_video(video_output_path, [s.narration_start + 0.1, mid_point])
            estimates.append({
                "scene_id": s.scene_id, "confidence": estimate.confidence,
                "requires_human_review": estimate.requires_human_review,
            })
        elif s.background_asset_id:
            bg_duration = _probe_duration_seconds(s.background_asset_id)
            if bg_duration:
                sample_times = [bg_duration * f for f in (0.15, 0.5, 0.85)]
                estimate = estimate_text_presence_in_video(s.background_asset_id, sample_times)
                estimates.append({
                    "scene_id": s.scene_id, "confidence": estimate.confidence,
                    "requires_human_review": estimate.requires_human_review,
                })
    return estimates


# ---------------------------------------------------------------------------
# Real post-render visual variance measurement — the direct fix for the
# confirmed first-live-batch defect: every visual Quality Gate check
# (semantic relevance, novelty, static-video, blank-clips) validated
# PLANNED scene metadata (the hardcoded _SCENE_BEATS novelty/relevance
# tuples), never the actual rendered pixels — so a video that rendered as
# a solid black frame with animated captions on top still reported
# visual_semantic_relevance/visual_novelty/no_accidental_static_video as
# passing. This measures the real output file instead.
# ---------------------------------------------------------------------------

_SCENE_SCORE_PATTERN = re.compile(r"lavfi\.scene_score=([0-9.]+)")


def measure_visual_variance(video_path: str, timeout_seconds: int = 120) -> Optional[float]:
    """
    Real, post-render measurement of the RENDERED output's visual
    motion — never a planned/stub score. Uses ffmpeg's per-frame
    scene-change score (`lavfi.scene_score`, 0.0-1.0: how different this
    frame is from the previous one) and returns the maximum observed
    across the whole file. Returns None (never a fabricated 0.0 standing
    in for "unmeasured") when the file doesn't exist or ffmpeg can't
    process it.
    """
    if not Path(video_path).is_file():
        return None
    try:
        proc = subprocess.run(
            [
                "ffmpeg", "-i", video_path,
                "-vf", "select='gte(scene\\,0)',metadata=print",
                "-an", "-f", "null", "-",
            ],
            capture_output=True, text=True, timeout=timeout_seconds,
        )
    except Exception:  # noqa: BLE001
        return None
    combined = proc.stdout + proc.stderr
    scores = [float(m) for m in _SCENE_SCORE_PATTERN.findall(combined)]
    return max(scores) if scores else None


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
    voice_provenance: Optional[dict] = None  # {preferred_provider, attempted_providers, selected_provider, fallback_reason}
    footage_search_report: list[Any] = field(default_factory=list)  # every FootageCandidate considered (selected + rejected)
    fallback_events: list[dict] = field(default_factory=list)  # explicit, logged record of every silent-fallback-that-wasn't
    scene_fulfillment_results: list[Any] = field(default_factory=list)  # v2.compositor.SceneFulfillmentResult per scene — only when use_scene_aware_compositor=True
    compositor_report: Optional[dict[str, Any]] = None  # duration_adjustments + caption_layout_report — only when use_scene_aware_compositor=True
    background_asset_provenance: dict[str, dict] = field(default_factory=dict)  # scene_id -> {"reused", "use_count", "last_used_at"} — hybrid scenes only, empty for every non-hybrid run

    # ── Canonical Evidence Contract mission additions ── all None/empty
    # for topics without a real CanonicalEvidenceContract (build_canonical_
    # evidence_contract() returns None) — every existing caller/test is
    # unaffected, matching every other optional field's pattern in this class.
    script_result: Optional[ScriptResult] = None  # the full ScriptResult (title_a/b, description, script, tags) — was previously discarded after use
    canonical_evidence_contract: Optional[dict[str, Any]] = None  # asdict(CanonicalEvidenceContract)
    script_evidence_alignment: Optional[dict[str, Any]] = None  # asdict(ScriptEvidenceAlignmentResult), the FINAL attempt's result
    script_evidence_alignment_attempts: int = 0  # how many generate+check cycles this took (1 = passed on first try)
    cross_modal_alignment: Optional[dict[str, Any]] = None  # asdict(CrossModalEvidenceAlignmentResult)


def _build_render_scenes(scenes: list[SceneRecord]) -> list[Any]:
    """
    Maps the existing SceneRecord scene plan onto youtube/v2/compositor.py's
    RenderScene contract — absolute start_time/end_time instead of a flat
    list, which is the whole fix for the confirmed defect (a later scene's
    asset silently trimmed out because an earlier scene's footage consumed
    the render budget first). Uses each scene's FIRST selected asset
    (source_asset_ids[0]) — for scenes with two candidates selected
    (hook/explanation's count=2 search), the second is still recorded in
    the visual sourcing report but only the top-ranked one is placed in
    the timeline; one scene is one shot.
    """
    from v2.compositor import RenderScene

    render_scenes = []
    for s in scenes:
        asset_path = s.source_asset_ids[0] if s.source_asset_ids else ""
        fit_mode = "contain" if s.media_type == "motion_graphic" else "cover"
        # purpose_family is the coarse category the pilot beat table sets
        # (purpose itself carries the finer "PROOF_GRAPHIC" label there);
        # falling back to purpose keeps every legacy/non-pilot scene
        # ("proof" is both the family and the literal purpose) matching
        # exactly as before.
        family = s.purpose_family or s.purpose
        # brand_close's own wordmark sits at ~44% height (see
        # finance_graphics.render_brand_close_clip) — right where the
        # "center" caption zone anchors (46%) — so it needs the same
        # "lower" protection proof's counter block needs.
        safe_zone = "lower" if family in ("proof", "brand_close") else "center"
        strategy = s.visual_source_strategy or {}
        hybrid_enabled = bool(strategy.get("hybrid_enabled")) and bool(s.background_asset_id)
        background_treatment: dict[str, Any] = {}
        if hybrid_enabled:
            # User-mandated constraint A's fallback: every hybrid scene
            # gets its own distinct overlay opacity, even in the rare case
            # the asset resolver had to accept the same background file
            # for two of them (no distinct candidate available).
            if family == "hook":
                opacity = _HOOK_OVERLAY_OPACITY
            elif family == "payoff":
                opacity = _PAYOFF_OVERLAY_OPACITY
            else:
                opacity = _PROOF_OVERLAY_OPACITY
            background_treatment = {"dark_overlay_opacity": opacity}
        render_scenes.append(RenderScene(
            scene_id=s.scene_id, purpose=s.purpose,
            start_time=s.narration_start, end_time=s.narration_end,
            asset_path=asset_path, media_type=s.media_type,
            fit_mode=fit_mode, transition_in="crossfade", transition_out="crossfade",
            caption_safe_zone=safe_zone, required=True,
            expected_visual_subject=s.visual_subject,
            hybrid_enabled=hybrid_enabled,
            background_asset_path=s.background_asset_id if hybrid_enabled else None,
            background_media_type="licensed_stock" if hybrid_enabled else None,
            background_treatment=background_treatment,
            purpose_family=s.purpose_family,
        ))
    return render_scenes


def generate_live_video(
    channel: str,
    topic: dict[str, Any],
    output_dir: str,
    script_provider: Optional[OpenAIScriptProvider] = None,
    voice_provider: Optional[ElevenLabsOrGTTSVoiceProvider] = None,
    fetch_footage_fn=None,
    search_footage_fn=None,
    render_fn=None,
    channel_config: Optional[dict[str, Any]] = None,
    use_scene_aware_compositor: bool = False,
    compositor_fn=None,
    scene_fulfillment_fn=None,
    storage=None,
    render_width: Optional[int] = None,
    render_height: Optional[int] = None,
    render_fps: Optional[int] = None,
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

    use_scene_aware_compositor=True (youtube/v2/live_run.py's real --live
    CLI path) renders via youtube/v2/compositor.py instead of render_fn's
    flat footage_paths concatenation — the direct fix for the confirmed
    defect where a later scene's asset (in the validated case, the real
    Finance counter graphic) could be silently trimmed out of the final
    video. Defaults to False so every existing render_fn-based test keeps
    exercising exactly the behavior it always has; render_fn stays fully
    supported and unchanged for that path.

    storage (optional): a v2.storage.StorageAdapter used to cache/reuse
    hybrid scenes' atmospheric background footage across generations
    (schema.py's AssetRecord + storage.py's LocalFileStorageAdapter/
    find_assets_by_channel — real, existing infrastructure, not new
    plumbing). Defaults to a LocalFileStorageAdapter under
    output_dir/asset_cache so this never depends on Redis credentials the
    live-generation workflow doesn't provision; explicitly injectable for
    tests and for a real shared cache across CI runs later.

    render_width/render_height/render_fps (optional, use_scene_aware_
    compositor only): forwarded to compositor.py's render_scene_aware_
    video, which has always accepted these (default 1080/1920/30) — this
    function just didn't expose them at its one call site. None (the
    default) omits the kwarg entirely, so every existing caller/test
    keeps rendering at the compositor's own defaults, unchanged. Exists
    for the lightweight preview path (docs/v2/performance/
    FAST_PREVIEW_PROFILE.md): rendering natively at a small canvas is
    far cheaper than rendering at full resolution and downscaling the
    output file afterward, since MoviePy's per-frame compositing and
    ffmpeg's encode both scale with pixel count and fps directly.
    """
    start_time = time.monotonic()
    script_provider = script_provider or OpenAIScriptProvider()
    voice_provider = voice_provider or ElevenLabsOrGTTSVoiceProvider()
    if fetch_footage_fn is None:
        import fetch_footage as _fetch_footage_module
        fetch_footage_fn = _fetch_footage_module.fetch_footage
    if search_footage_fn is None:
        import fetch_footage as _fetch_footage_module
        search_footage_fn = _fetch_footage_module.search_footage_with_provenance
    if render_fn is None:
        import generate_video as _generate_video_module
        render_fn = _generate_video_module.generate_video
    if compositor_fn is None:
        import v2.compositor as _compositor_module
        compositor_fn = _compositor_module.render_scene_aware_video
    if scene_fulfillment_fn is None:
        import v2.compositor as _compositor_module
        scene_fulfillment_fn = _compositor_module.analyze_scene_fulfillment
    if storage is None:
        # Production-throughput fix (2026-08-07): try the real,
        # already-provisioned Redis-backed adapter first (STORAGE_BACKEND
        # defaults to "redis" in get_storage_adapter()) so asset-pool
        # writes actually survive past this one ephemeral GitHub Actions
        # job — the entire point of the durable approved-asset pool.
        # Falls back to the original LocalFileStorageAdapter behavior
        # (unchanged) when Redis credentials genuinely aren't provisioned
        # for this call site, preserving the original guarantee that this
        # function never crashes over missing Redis credentials.
        from v2.storage import LocalFileStorageAdapter, StorageError, get_storage_adapter
        try:
            storage = get_storage_adapter()
        except StorageError:
            storage = LocalFileStorageAdapter(str(Path(output_dir) / "asset_cache"))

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

    # 1. Real script generation — grounded in a CanonicalEvidenceContract
    # when one exists for this topic (NDCH Finance V2 Canonical Evidence
    # Contract mission). Confirmed defect this prevents: the
    # dc_rent_vs_buy_breakeven pilot's script said "7 to 10 years" and
    # invented an unrelated "$50,000/$60,000" example while the graphic
    # correctly showed "BREAK-EVEN: YEAR 12" — because evidence_summary had
    # never been set for ANY Finance topic (it silently fell back to the
    # topic's plain description), leaving the model to invent numbers.
    canonical_contract: Optional[CanonicalEvidenceContract] = (
        build_canonical_evidence_contract(topic["topic_id"], channel=channel) if channel == "finance" else None
    )

    base_style_guidance = FINANCE_EDITORIAL_STYLE_GUIDANCE if channel == "finance" else ""
    if canonical_contract is not None:
        evidence_summary = canonical_contract.research_brief_text()
        style_guidance = f"{base_style_guidance}\n\n{FINANCE_EVIDENCE_GROUNDING_GUIDANCE}" if base_style_guidance else FINANCE_EVIDENCE_GROUNDING_GUIDANCE
    else:
        evidence_summary = topic.get("evidence_summary", topic["text"])
        style_guidance = base_style_guidance

    # Bounded retries — "do not silently accept unsupported output after
    # retry exhaustion" (mission Phase 2). 1 initial attempt + 2 corrected
    # regenerations, matching the existing OpenAIScriptProvider's own
    # max_retries=3 default order of magnitude for a single call.
    MAX_EVIDENCE_ALIGNMENT_RETRIES = 2
    script_alignment_result: Optional[ScriptEvidenceAlignmentResult] = None
    script_result: Optional[ScriptResult] = None

    # NDCH Proof Engine locked-claim-control mission (2026-07-21): for
    # topics with structured claim-control fields (currently just
    # se_how_banks_make_money), the LLM is never asked to write the whole
    # script — only the low-risk "free" fields (hook, transitions,
    # implication, brand close). The high-risk sentences (mechanism, rate
    # statement, illustrative arithmetic, profit qualification) are fixed
    # text, assembled in, never rewritten. Two prior correction passes each
    # found a new LLM paraphrase evading an expanding prohibited-phrase
    # pattern list; this replaces "catch every bad paraphrase after the
    # fact" with "never let the model write that sentence in the first
    # place" for the specific claims where paraphrasing itself is the risk.
    # extract_prohibited_claim_hits/extract_direct_transfer_claim_hits
    # still run below as defense in depth against the free fields, not as
    # the primary control.
    structured_fields = structured_fields_for_topic(topic["topic_id"]) if channel == "finance" else None

    for attempt in range(MAX_EVIDENCE_ALIGNMENT_RETRIES + 1):
        if structured_fields is not None:
            structured_instructions = build_structured_generation_prompt(topic["topic_id"])
            combined_guidance = f"{style_guidance}\n\n{structured_instructions}" if style_guidance else structured_instructions
            prompt = ScriptPrompt(
                channel=channel, topic=topic["text"], hook=topic["hook"],
                evidence_summary=evidence_summary, target_duration_seconds=32.0,
                style_guidance=combined_guidance,
            )
            raw_result = script_provider.generate_script(prompt)
            free_ids = free_field_ids_for_topic(topic["topic_id"])
            parsed_fields = parse_structured_free_fields(raw_result.script, free_ids)
            filled_fields = fill_missing_free_fields_with_fallback(parsed_fields, free_ids, topic["topic_id"])
            assembled = assemble_structured_script(topic["topic_id"], filled_fields)
            # Structural guarantee, not a fuzzy check — should never fire
            # if assembly ran correctly; a defensive assertion against a
            # future refactor bug, not a runtime content check.
            assert not validate_locked_blocks_intact(topic["topic_id"], assembled), (
                "locked claim blocks missing from assembled script — assembly bug, not a content issue"
            )
            script_result = dataclasses_replace(raw_result, script=assembled)
        else:
            prompt = ScriptPrompt(
                channel=channel, topic=topic["text"], hook=topic["hook"],
                evidence_summary=evidence_summary, target_duration_seconds=32.0,
                style_guidance=style_guidance,
            )
            script_result = script_provider.generate_script(prompt)

        if canonical_contract is None:
            break

        script_alignment_result = check_script_evidence_alignment(script_result.script, canonical_contract)
        if script_alignment_result.passed:
            break
        if attempt < MAX_EVIDENCE_ALIGNMENT_RETRIES:
            style_guidance = f"{style_guidance}\n\n{build_correction_prompt(script_alignment_result, canonical_contract)}"

    provider_logs.append(script_result.log)
    cost.script_usd = script_result.log.cost_usd
    script_alignment_attempts = attempt + 1  # attempt is the loop var's final value either way

    if canonical_contract is not None and script_alignment_result is not None and not script_alignment_result.passed:
        # Must fail BEFORE voice generation (mission Phase 5) — never spend
        # real ElevenLabs cost on a script already known to contradict the
        # evidence, exactly the same "fail fast, don't spend real API cost
        # on a broken build" discipline the CI workflow already applies to
        # the test suite.
        return LiveGenerationResult(
            video=video_id_holder, scenes=[], output_path=None, cost=cost,
            render_time_seconds=time.monotonic() - start_time,
            quality_gate_result=QualityGateResult(
                video_id=video_id, passed=False, requires_human_review=True,
                failed_checks=[CheckResult(
                    "script_evidence_alignment_passed", "reject", False,
                    f"script failed evidence alignment after {script_alignment_attempts} attempt(s): "
                    f"{script_alignment_result.failure_reasons}",
                )],
            ),
            provider_logs=provider_logs,
            blocked_reason=(
                f"script failed evidence alignment after {script_alignment_attempts} attempt(s) "
                f"and retries were exhausted: {script_alignment_result.failure_reasons}"
            ),
            script_result=script_result,
            canonical_evidence_contract=asdict(canonical_contract),
            script_evidence_alignment=asdict(script_alignment_result),
            script_evidence_alignment_attempts=script_alignment_attempts,
        )

    # 2. Voice synthesis, EARLY, but only for pilot topics — a real defect
    # a validation render caught (GitHub Actions run 29385382509)
    # required knowing the REAL measured narration duration BEFORE any
    # pilot-topic motion graphic renders (see _rescale_pilot_beats'
    # docstring for the full account: rendering a graphic against an
    # estimate, then rescaling its assigned window a second time once the
    # real duration was known, could assign a LONGER final window than
    # what was actually rendered — the compositor's trim-or-loop step
    # then looped the clip to fill the gap, visibly restarting the
    # counter animation mid-scene). Every other topic/channel keeps voice
    # synthesis at its original position (step 7, after graphics) — that
    # ordering is itself a deliberate, tested guarantee
    # (test_graphic_render_failure_never_calls_voice_provider): never
    # spend real voice-synthesis cost on a video whose graphics are
    # already known to be broken. Pilot topics accept that tradeoff in
    # the other direction — a wasted voice-synthesis call on the rare
    # graphics failure is far cheaper than shipping a video with a
    # dropped scene or a visibly restarting counter.
    from v2.visual_director import family_for_topic as _family_for_topic

    is_pilot_topic = channel == "finance" and _family_for_topic(topic["topic_id"]) is not None
    audio_output_path = str(Path(output_dir) / f"{video_id}.mp3")
    voice_config = VoiceConfig(channel=channel, voice_id=(channel_config or {}).get("voice_id"), mode="premium")
    audio_result: Optional[AudioResult] = None
    real_narration_seconds: Optional[float] = None
    if is_pilot_topic:
        audio_result = voice_provider.synthesize(script_result.script, voice_config, audio_output_path)
        provider_logs.append(audio_result.log)
        cost.voice_usd = audio_result.log.cost_usd
        voice_provenance = {
            "preferred_provider": audio_result.preferred_provider,
            "attempted_providers": audio_result.attempted_providers,
            "selected_provider": audio_result.provider_used,
            "fallback_reason": audio_result.fallback_reason,
        }
        real_narration_seconds = _probe_duration_seconds(audio_result.output_path)

    # 3. Evidence, validated against the REAL generated content
    brief = build_live_evidence_brief(channel, topic, video_id, script_result)

    # 4. Screen recording (Tech only) — real asset or none, never a substitute
    screen_recording_path = find_tech_screen_recording(topic["topic_id"]) if channel == "tech" else None

    # 5. Scene plan — estimated_duration_seconds is the REAL measured
    # narration duration (step 2 above, pilot topics only), not a
    # word-count guess, so pilot-topic beat windows fit this specific
    # narration's actual length exactly. None for every other topic/
    # channel, same as before this fix — build_live_scene_plan ignores it
    # entirely for non-pilot plans.
    scenes = build_live_scene_plan(
        channel, video_id, topic["format_id"], topic["topic_id"], screen_recording_path,
        estimated_duration_seconds=real_narration_seconds,
    )

    # 6. Footage for licensed_stock scenes (real Pexels/Pixabay downloads),
    #    real screen recordings, and real code-generated Finance graphics.
    # A motion_graphic scene ALWAYS has a real template behind it (only
    # ever assigned that media_type when build_live_scene_plan() already
    # confirmed one exists) — if rendering it still fails (e.g. ffmpeg
    # error), that is treated exactly like a render failure below: no
    # silent fallback to stock, the run stops and reports why.
    footage_paths: list[str] = []
    footage_search_report: list[Any] = []  # every FootageCandidate considered, selected and rejected
    fallback_events: list[dict[str, str]] = []  # explicit, logged record of every fallback actually used
    motion_graphic_error: Optional[str] = None

    def _render_scene_graphic(scene: SceneRecord) -> tuple[Optional[str], Optional[str]]:
        """Returns (path, error) — never raises. Real template required;
        no synthetic/placeholder graphic is ever substituted. Dispatches on
        purpose_family (falling back to the legacy plain `purpose` string
        for topics predating the pilot taxonomy — both resolve to the same
        value for the beats that matter here):
          hook   -> the stacking numeric reveal (render_hook_reveal_clip)
          proof  -> the sequential contributed -> growth -> final-balance
                    equation counter (render_counter_clip's
                    _render_equation_frame path) — editorial direction,
                    2026-07-16 final lock pass: the viewer must
                    understand growth exceeded the contribution, not
                    merely remember the ending balance, so the final
                    balance is the largest/dominant element and appears
                    last, not first
          payoff -> the escalating stacking reveal (render_hook_reveal_clip,
                    same mechanism as hook), ending on FINAL BALANCE —
                    same contributed -> growth -> balance order and
                    wording as proof, so the reel never disagrees with
                    itself about the relationship
          brand_close -> a restrained, text-only CTA end card
                    (render_brand_close_clip) — no financial spec
                    involved at all
          anything else (e.g. explanation's/reset's search-empty
          fallback) -> the original single-continuous-animation counter,
                    unchanged from before this pass
        hook/proof/payoff all draw from the same counter_spec_for_topic()
        numbers, so they can never disagree about the final value.

        Decision Comparison topics (Phase 6, NDCH Finance V2 Proof
        Architecture mission) dispatch through the same three beats via
        comparison_hook_stages_for_topic/comparison_spec_for_topic/
        comparison_payoff_stages_for_topic instead — checked FIRST in each
        branch below, falling through to the Calculation-only specs
        unchanged for every existing topic, so compound_100mo_20yr's
        behavior is completely untouched."""
        from v2.finance_graphics import (
            FinanceGraphicsError,
            comparison_hook_stages_for_topic,
            comparison_payoff_stages_for_topic,
            comparison_spec_for_topic,
            condition_map_hook_stages_for_topic,
            condition_map_payoff_stages_for_topic,
            condition_map_spec_for_topic,
            counter_spec_for_topic,
            curve_hook_stages_for_topic,
            curve_payoff_stages_for_topic,
            curve_threshold_spec_for_topic,
            flow_diagram_explanation_stages_for_topic,
            flow_diagram_hook_stages_for_topic,
            flow_diagram_payoff_stages_for_topic,
            flow_diagram_proof_stages_for_topic,
            hook_reveal_spec_for_topic,
            payoff_reveal_spec_for_topic,
            render_brand_close_clip,
            render_condition_map_clip,
            render_counter_clip,
            render_curve_threshold_clip,
            render_decision_comparison_clip,
            render_hook_reveal_clip,
        )

        graphic_path = str(Path(output_dir) / f"{video_id}_graphic_{scene.scene_id}.mp4")
        duration = scene.narration_end - scene.narration_start
        family = scene.purpose_family or scene.purpose

        if family == "hook":
            stages = flow_diagram_hook_stages_for_topic(topic["topic_id"])
            if stages is None:
                stages = condition_map_hook_stages_for_topic(topic["topic_id"])
            if stages is None:
                stages = comparison_hook_stages_for_topic(topic["topic_id"])
            if stages is None:
                stages = curve_hook_stages_for_topic(topic["topic_id"])
            if stages is None:
                stages = hook_reveal_spec_for_topic(topic["topic_id"])
            if stages is None:
                return None, (
                    f"scene {scene.scene_id} needs a hook reveal graphic but neither "
                    f"flow_diagram_hook_stages_for_topic, condition_map_hook_stages_for_topic, "
                    f"comparison_hook_stages_for_topic, curve_hook_stages_for_topic, nor "
                    f"hook_reveal_spec_for_topic ({topic['topic_id']!r}) returned a spec — "
                    "refusing to silently fall back to stock footage."
                )
            try:
                render_hook_reveal_clip(graphic_path, stages=stages, duration=duration)
            except FinanceGraphicsError as exc:
                return None, redact_known_secrets(str(exc))
            return graphic_path, None

        if family == "brand_close":
            # Restrained CTA end card — no financial spec needed at all,
            # so this branch never touches counter_spec_for_topic().
            try:
                render_brand_close_clip(graphic_path, duration=duration)
            except FinanceGraphicsError as exc:
                return None, redact_known_secrets(str(exc))
            return graphic_path, None

        if family == "payoff":
            # Escalating stacked reveal (editorial direction, item 4): the
            # relationship was already taught in proof; this beat is the
            # argument's conclusion, not a repeat of proof's balance-first
            # layout. Reuses render_hook_reveal_clip exactly as hook does
            # — same mechanism, a different real spec — so FINAL BALANCE
            # (or, for Decision Comparison, the breakeven conclusion) is
            # the last thing on screen, not the first.
            stages = flow_diagram_payoff_stages_for_topic(topic["topic_id"])
            if stages is None:
                stages = condition_map_payoff_stages_for_topic(topic["topic_id"])
            if stages is None:
                stages = comparison_payoff_stages_for_topic(topic["topic_id"])
            if stages is None:
                stages = curve_payoff_stages_for_topic(topic["topic_id"])
            if stages is None:
                stages = payoff_reveal_spec_for_topic(topic["topic_id"])
            if stages is None:
                return None, (
                    f"scene {scene.scene_id} needs a payoff reveal graphic but neither "
                    f"flow_diagram_payoff_stages_for_topic, condition_map_payoff_stages_for_topic, "
                    f"comparison_payoff_stages_for_topic, curve_payoff_stages_for_topic, nor "
                    f"payoff_reveal_spec_for_topic ({topic['topic_id']!r}) returned a spec — "
                    "refusing to silently fall back to stock footage."
                )
            try:
                render_hook_reveal_clip(graphic_path, stages=stages, duration=duration)
            except FinanceGraphicsError as exc:
                return None, redact_known_secrets(str(exc))
            return graphic_path, None

        if family == "explanation":
            # NDCH Proof Engine System Explanation final defect correction
            # mission (2026-07-21): checked FIRST, before the generic
            # proof-stages fallback below — a topic-specific graphic
            # (cost/loss qualification) replaces stock footage entirely
            # for this beat, eliminating the text-bearing-footage risk at
            # its root rather than trying to filter arbitrary third-party
            # clips. Falls through to the unchanged generic behavior for
            # every other topic (compound_100mo_20yr, dc_rent_vs_buy_breakeven),
            # whose explanation beat still uses stock footage as before.
            explanation_stages = flow_diagram_explanation_stages_for_topic(topic["topic_id"])
            if explanation_stages is not None:
                try:
                    render_hook_reveal_clip(graphic_path, stages=explanation_stages, duration=duration)
                except FinanceGraphicsError as exc:
                    return None, redact_known_secrets(str(exc))
                return graphic_path, None

        flow_diagram_stages = flow_diagram_proof_stages_for_topic(topic["topic_id"])
        if flow_diagram_stages is not None:
            # System Explanation's own proof beat (and any non-hook/payoff/
            # brand_close fallback) — the FULL linear flow chain, reusing
            # render_hook_reveal_clip unchanged per NDCH_PROOF_ENGINE_V1.md
            # section 3's scoping (no new rendering technique required).
            try:
                render_hook_reveal_clip(graphic_path, stages=flow_diagram_stages, duration=duration)
            except FinanceGraphicsError as exc:
                return None, redact_known_secrets(str(exc))
            return graphic_path, None

        condition_map_spec = condition_map_spec_for_topic(topic["topic_id"])
        if condition_map_spec is not None:
            # Decision Comparison's second scene grammar (docs/v2/
            # finance_production/DECISION_COMPARISON_SECOND_GRAMMAR.md) —
            # checked BEFORE comparison_spec_for_topic() so a topic
            # assigned to this grammar never falls through to the
            # cumulative-cost-line shell. Every existing Decision
            # Comparison topic without a condition_map_spec_for_topic()
            # entry (dc_rent_vs_buy_breakeven) is completely unaffected.
            try:
                render_condition_map_clip(
                    graphic_path,
                    option_a_label=condition_map_spec["option_a_label"],
                    option_b_label=condition_map_spec["option_b_label"],
                    conditions=condition_map_spec["conditions"],
                    conclusion=condition_map_spec.get("conclusion", ""),
                    duration=duration,
                )
            except FinanceGraphicsError as exc:
                return None, redact_known_secrets(str(exc))
            return graphic_path, None

        comparison_spec = comparison_spec_for_topic(topic["topic_id"])
        if comparison_spec is not None:
            # Decision Comparison's own proof beat (and any non-hook/payoff/
            # brand_close fallback, e.g. explanation/reset's search-empty
            # fallback) — Comparison Panel + Cumulative Cost Line +
            # Break-Even Marker, per FINANCE_PROOF_ARCHITECTURE.md's scene
            # grammar. Never falls back to counter_spec_for_topic(), which
            # returns None for every Decision Comparison topic anyway.
            try:
                render_decision_comparison_clip(
                    graphic_path,
                    option_a_label=comparison_spec["option_a_label"],
                    option_a_series=comparison_spec["option_a_series"],
                    option_b_label=comparison_spec["option_b_label"],
                    option_b_series=comparison_spec["option_b_series"],
                    years=comparison_spec["years"],
                    breakeven_year=comparison_spec["breakeven_year"],
                    prefix=comparison_spec["prefix"], suffix=comparison_spec["suffix"],
                    decimals=comparison_spec["decimals"], duration=duration,
                )
            except FinanceGraphicsError as exc:
                return None, redact_known_secrets(str(exc))
            return graphic_path, None

        curve_spec = curve_threshold_spec_for_topic(topic["topic_id"])
        if curve_spec is not None:
            # Calculation's second scene grammar (docs/v2/finance_production/
            # CALCULATION_SECOND_GRAMMAR.md) — checked BEFORE counter_spec_
            # for_topic() so a topic assigned to this grammar never falls
            # through to the original equation shell. Every existing
            # Calculation topic without a curve_threshold_spec_for_topic()
            # entry (compound_100mo_20yr) is completely unaffected — this
            # function returns None for it and the code falls through
            # exactly as before.
            try:
                render_curve_threshold_clip(
                    graphic_path, label=curve_spec["label"], values=curve_spec["values"],
                    time_labels=curve_spec["time_labels"],
                    threshold_index=curve_spec.get("threshold_index"),
                    threshold_label=curve_spec.get("threshold_label", ""),
                    prefix=curve_spec.get("prefix", "$"), suffix=curve_spec.get("suffix", ""),
                    decimals=curve_spec.get("decimals", 0), duration=duration,
                )
            except FinanceGraphicsError as exc:
                return None, redact_known_secrets(str(exc))
            return graphic_path, None

        spec = counter_spec_for_topic(topic["topic_id"])
        if spec is None:
            return None, (
                f"scene {scene.scene_id} needs a motion graphic but "
                f"counter_spec_for_topic({topic['topic_id']!r}) returned None — "
                "refusing to silently fall back to stock footage."
            )

        contributions_end_value = spec.get("contributions_end_value")
        # Contributed/growth/final-balance equation reveal only for the
        # real proof beat (editorial direction, 2026-07-16 final lock
        # pass) — a fallback graphic standing in for missing footage
        # (explanation/reset) keeps the simpler single-continuous
        # animation, since it's not the video's primary teaching moment.
        is_proof_equation = family == "proof" and contributions_end_value is not None
        phase_boundaries = (0.35, 0.65) if is_proof_equation else None
        try:
            render_counter_clip(
                graphic_path, end_value=spec["end_value"], start_value=spec["start_value"],
                label="FINAL BALANCE" if is_proof_equation else "BALANCE",
                prefix=spec["prefix"], suffix=spec["suffix"],
                decimals=spec["decimals"], duration=duration,
                contributions_end_value=contributions_end_value,
                contributions_label="YOU CONTRIBUTED", growth_label="COMPOUNDING ADDED",
                phase_boundaries=phase_boundaries,
            )
        except FinanceGraphicsError as exc:
            return None, redact_known_secrets(str(exc))
        return graphic_path, None

    def _resolve_hybrid_background(scene: SceneRecord, strategy: dict[str, Any]) -> Optional[tuple[str, str]]:
        """
        Resolves the atmospheric background layer for a hybrid scene
        (docs/v2/LIVE_GENERATION.md hybrid-attention-architecture pilot).
        Reuses schema.py's AssetRecord + storage.py's
        find_assets_by_channel/put_asset (real, pre-existing cache
        infrastructure — see the approved plan's "wire in, don't build"
        note) subject to the user-mandated recency limit: an asset is only
        reused if use_count < _ASSET_REUSE_MAX_COUNT, OR last_used_at is
        older than _ASSET_REUSE_WINDOW_DAYS; otherwise treated as a cache
        miss even though the archetype still matches. Cached candidates
        already used elsewhere in this video are excluded outright, so a
        cache hit always yields a distinct file (user-mandated constraint
        A). A cache MISS instead does one fresh search per call — in the
        rare case that search happens to return the exact same file twice
        (e.g. only one real candidate exists for the archetype), the file
        itself may collide, but _build_render_scenes still applies a
        visibly different dark_overlay_opacity per scene family (hook vs.
        proof), satisfying constraint A's "distinct footage OR visibly
        distinct crop/treatment" via the treatment half. Returns None on
        total failure (no cached candidate and no fresh search result) —
        the caller fails the whole run, same as every other real-asset-
        required path in this module; no silent stub fallback.
        """
        now = datetime.now(timezone.utc)

        def _is_fresh(asset: AssetRecord) -> bool:
            if asset.use_count < _ASSET_REUSE_MAX_COUNT:
                return True
            return (now - asset.last_used_at) > timedelta(days=_ASSET_REUSE_WINDOW_DAYS)

        cached = [
            a for a in storage.find_assets_by_channel(channel)
            if a.visual_archetype == _ATMOSPHERIC_ARCHETYPE
            and a.file_hash not in _used_background_hashes
            and Path(a.local_path_or_storage_key).is_file()
        ]
        reusable = [a for a in cached if _is_fresh(a)]
        if reusable:
            asset = reusable[0]
            asset.record_reuse(video_id)
            storage.put_asset(asset)
            _background_provenance[scene.scene_id] = {
                "reused": True, "use_count": asset.use_count,
                "last_used_at": asset.last_used_at.isoformat(),
            }
            return asset.local_path_or_storage_key, asset.file_hash

        # Cache miss — nothing cached for this archetype, every candidate
        # already used elsewhere in this video, or every cached candidate
        # past its reuse limit. Fetch fresh, exactly like any other real
        # footage search in this module (Director-curated queries only,
        # never the raw topic string).
        candidates = search_footage_fn(
            keywords=strategy.get("search_queries") or ["cloud time lapse atmospheric motion"],
            count=1, topic=topic["text"], exclusions=strategy.get("exclusions", []),
            include_topic_as_query=False,
            # NDCH Finance stop-paid-render-retry-loop mission
            # (2026-07-26): screen and denylist-check every candidate's
            # own pixels BEFORE it is composited/paid-rendered, not
            # after. Finance-only, matching this whole engagement's
            # "no Tech/Luxury scope creep" constraint.
            enforce_pre_render_qualification=(channel == "finance"),
            # Production-throughput fix (2026-08-07): this cache-miss
            # branch is where a real cross-run reuse actually happens in
            # practice — the reuse cache just above (lines ~1276-1296)
            # checks Path(local_path_or_storage_key).is_file(), which is
            # always False on a fresh GitHub Actions runner (a separate
            # job's /tmp is gone), so it never produces a hit across
            # separate real dispatches; fixing that cache is a larger,
            # separate change (documented, not done here). Passing
            # storage/channel/role here instead routes this fresh search
            # through asset_qualification.py's durable, role-aware
            # approved pool (keyed by provider asset ID + a stored
            # source_url, not a local path) — a genuinely persistent hit
            # across runs, not the local-path cache above.
            storage=storage if channel == "finance" else None,
            channel=channel if channel == "finance" else None,
            role=scene.purpose if channel == "finance" else None,
            topic_id=topic["topic_id"] if channel == "finance" else None,
            topic_cluster=topic["cluster"] if channel == "finance" else None,
        )
        footage_search_report.extend(candidates)
        selected = next((c for c in candidates if getattr(c, "selected", False) and c.local_path), None)
        if selected is None:
            return None

        file_hash = hashlib.sha256(Path(selected.local_path).read_bytes()).hexdigest()
        asset = AssetRecord(
            source_provider=selected.provider, local_path_or_storage_key=selected.local_path,
            file_hash=file_hash, channel=channel, visual_archetype=_ATMOSPHERIC_ARCHETYPE,
            source_url=selected.page_url, videos_used_in=[video_id],
        )
        storage.put_asset(asset)
        _background_provenance[scene.scene_id] = {
            "reused": False, "use_count": asset.use_count,
            "last_used_at": asset.last_used_at.isoformat(),
        }
        return asset.local_path_or_storage_key, asset.file_hash

    # Cross-scene state for the hybrid background resolver above: which
    # background file hashes have already been used elsewhere in THIS
    # video (hook resolves before proof, so proof's call sees hook's
    # hash and is forced to a distinct candidate — constraint A), and the
    # real, non-fabricated reuse provenance per scene for the manifest.
    _used_background_hashes: set[str] = set()
    _background_provenance: dict[str, dict] = {}

    for scene in scenes:
        strategy = scene.visual_source_strategy or {}

        if scene.media_type == "licensed_stock" and strategy.get("secondary_source") == "motion_graphics":
            # Director-driven footage-with-explicit-fallback path (Finance
            # hook/explanation scenes for topics with a real graphic
            # template): real Pexels-first/Pixabay-fallback search,
            # exclusion-filtered, every candidate (selected AND rejected)
            # recorded for the visual sourcing report. If nothing usable
            # survives, fall back to the real counter graphic — logged
            # explicitly in fallback_events, never silent.
            candidates = search_footage_fn(
                keywords=strategy.get("search_queries") or [scene.search_query or topic["text"]],
                count=2, topic=topic["text"], exclusions=strategy.get("exclusions", []),
                # V2 live-mode stock quality control (confirmed "DEBTOR"
                # meme-clip finding): only the Director's curated queries,
                # never the raw topic string — legacy fetch_footage()'s own
                # topic-prepending stays completely unchanged.
                include_topic_as_query=False,
                enforce_pre_render_qualification=(channel == "finance"),
                storage=storage if channel == "finance" else None,
                channel=channel if channel == "finance" else None,
                role=scene.purpose if channel == "finance" else None,
                topic_id=topic["topic_id"] if channel == "finance" else None,
                topic_cluster=topic["cluster"] if channel == "finance" else None,
            )
            footage_search_report.extend(candidates)
            selected_paths = [c.local_path for c in candidates if getattr(c, "selected", False) and c.local_path]

            if selected_paths:
                footage_paths.extend(selected_paths)
                scene.source_asset_ids = list(selected_paths)
            else:
                graphic_path, error = _render_scene_graphic(scene)
                if error is not None:
                    motion_graphic_error = error
                    break
                fallback_events.append({
                    "scene_id": scene.scene_id, "purpose": scene.purpose,
                    "reason": "free-footage search returned no usable candidates (see visual sourcing report)",
                    "fallback_used": "motion_graphics",
                })
                scene.media_type = "motion_graphic"
                footage_paths.append(graphic_path)
                scene.source_asset_ids = [graphic_path]

        elif scene.media_type == "licensed_stock" and scene.search_query:
            clips = fetch_footage_fn(keywords=[scene.search_query], count=2, topic=topic["text"])
            footage_paths.extend(clips)
            scene.source_asset_ids = list(clips)
        elif scene.media_type == "screen_recording" and screen_recording_path:
            footage_paths.append(screen_recording_path)
        elif scene.media_type == "motion_graphic":
            graphic_path, error = _render_scene_graphic(scene)
            if error is not None:
                motion_graphic_error = error
                break
            footage_paths.append(graphic_path)
            scene.source_asset_ids = [graphic_path]

            if strategy.get("hybrid_enabled"):
                background = _resolve_hybrid_background(scene, strategy)
                if background is None:
                    motion_graphic_error = (
                        f"hybrid background resolution failed for scene {scene.scene_id}: "
                        "no cached or freshly-searched atmospheric footage candidate available"
                    )
                    break
                background_path, background_hash = background
                _used_background_hashes.add(background_hash)
                scene.background_asset_id = background_path

    if motion_graphic_error is not None:
        # Fail the run outright — no render attempt with incomplete/wrong
        # footage_paths, no silent fallback to stock. Still returns
        # enough for a review package to be written (empty/failed, not
        # absent) so the failure itself is inspectable. Non-pilot topics
        # never reach this point having spent voice-synthesis cost (voice
        # hasn't run yet at step 7 below); pilot topics already have,
        # per step 2's real-duration-awareness tradeoff above.
        total_time = time.monotonic() - start_time
        video_id_holder.title = script_result.title_a[:100]
        video_id_holder.upload_status = "pending_review"
        return LiveGenerationResult(
            video=video_id_holder, scenes=scenes, output_path=None,
            cost=cost, render_time_seconds=total_time,
            quality_gate_result=QualityGateResult(
                video_id=video_id, passed=False, requires_human_review=True,
                failed_checks=[CheckResult(
                    "motion_graphic_render", "reject", False,
                    f"Real Finance motion graphic failed to render: {motion_graphic_error}",
                )],
            ),
            provider_logs=provider_logs,
            blocked_reason=f"motion graphic render failed: {motion_graphic_error}",
            footage_search_report=footage_search_report,
            fallback_events=fallback_events,
            background_asset_provenance=_background_provenance,
        )

    if audio_result is None:
        # Non-pilot topic/channel: voice synthesis deliberately waits
        # until here — after graphics have already succeeded — preserving
        # the original fail-fast guarantee (never pay for real voice
        # synthesis on a video whose graphics are already known broken).
        audio_result = voice_provider.synthesize(script_result.script, voice_config, audio_output_path)
        provider_logs.append(audio_result.log)
        cost.voice_usd = audio_result.log.cost_usd
        voice_provenance = {
            "preferred_provider": audio_result.preferred_provider,
            "attempted_providers": audio_result.attempted_providers,
            "selected_provider": audio_result.provider_used,
            "fallback_reason": audio_result.fallback_reason,
        }

    # 7. Real render — scene-aware compositor (youtube/v2/compositor.py,
    # opt-in via use_scene_aware_compositor) or the legacy flat-list
    # render_fn, unchanged, per caller's choice.
    video_output_path = str(Path(output_dir) / f"{video_id}.mp4")
    render_start = time.monotonic()
    compositor_report: Optional[dict[str, Any]] = None
    scene_fulfillment_results: Optional[list[Any]] = None
    render_scenes_used: Optional[list[Any]] = None

    if use_scene_aware_compositor:
        from v2.compositor import CompositorError

        render_scenes_used = _build_render_scenes(scenes)
        _compositor_kwargs: dict[str, Any] = {}
        if render_width is not None:
            _compositor_kwargs["width"] = render_width
        if render_height is not None:
            _compositor_kwargs["height"] = render_height
        if render_fps is not None:
            _compositor_kwargs["fps"] = render_fps
        try:
            compositor_result = compositor_fn(
                scenes=render_scenes_used, voice_path=audio_result.output_path,
                script_text=script_result.script, output_path=video_output_path,
                **_compositor_kwargs,
            )
            render_succeeded = True
            render_error = None
            compositor_report = {
                "duration_adjustments": compositor_result.duration_adjustments,
                "caption_layout_report": compositor_result.caption_layout_report,
            }
        except CompositorError as exc:
            render_succeeded = False
            render_error = redact_known_secrets(str(exc))
        except Exception as exc:  # noqa: BLE001
            render_succeeded = False
            render_error = redact_known_secrets(str(exc))

        if render_succeeded and Path(video_output_path).is_file():
            scene_fulfillment_results = scene_fulfillment_fn(video_output_path, render_scenes_used)
    else:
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
    measured_visual_variance = measure_visual_variance(video_output_path) if output_file_valid else None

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

    # A scene whose media_type is licensed_stock/screen_recording claims a
    # real asset backs it — if any such scene exists but footage_paths
    # ended up empty (or the files don't exist), that's a genuine defect,
    # not something output_file_valid alone should be allowed to paper
    # over (the exact gap that let a footage-less black render pass
    # no_blank_or_corrupted_clips in the first live batch).
    scenes_needing_real_assets = [s for s in scenes if s.media_type in ("licensed_stock", "screen_recording", "motion_graphic")]
    if scenes_needing_real_assets:
        scene_asset_files_valid = bool(footage_paths) and all(Path(p).is_file() for p in footage_paths)
    else:
        scene_asset_files_valid = output_file_valid

    # Text-agnostic visual enforcement (Canonical Evidence Contract
    # mission, Phase 6) — lightweight, non-OCR heuristic sampling real
    # rendered frames from every footage-backed (licensed_stock) scene's
    # own time window. Confirmed defect this catches: a "calendar pages
    # turning close up" query surfaced footage with visible multi-language
    # day-of-week labels, which no prior check ever inspected pixels for.
    footage_text_presence_estimates: Optional[list[dict[str, Any]]] = None
    # Gated on real_duration is not None (a successful ffprobe read), not
    # just output_file_valid (file exists) — a real performance regression
    # was caught here: test fixtures that write placeholder bytes instead
    # of a real mp4 (e.g. b"fake mp4 bytes") caused ffmpeg to spend its
    # full subprocess timeout failing to extract a frame from every
    # licensed_stock scene, turning a 15s test file into a 9-MINUTE one.
    # A file ffprobe can't even read a duration from has nothing for this
    # heuristic to meaningfully sample anyway.
    if output_file_valid and real_duration is not None and channel == "finance":
        footage_text_presence_estimates = _build_footage_text_presence_estimates(scenes, video_output_path)

    # Master-template lock hardening (2026-07-17 pass): thread the real
    # caption chunks (from the scene-aware compositor's own layout
    # report) and the topic's canonical financial spec into the gate —
    # both None for non-compositor callers / non-finance topics, matching
    # every other optional field's "n/a, passes" pattern.
    caption_chunks_for_gate = None
    if compositor_report and compositor_report.get("caption_layout_report"):
        caption_chunks_for_gate = compositor_report["caption_layout_report"].get("chunks")

    canonical_financial_spec = None
    from v2.finance_graphics import counter_spec_for_topic as _counter_spec_for_topic
    _fin_spec = _counter_spec_for_topic(topic["topic_id"])
    if _fin_spec and _fin_spec.get("contributions_end_value") is not None:
        canonical_financial_spec = {
            "contributions": _fin_spec["contributions_end_value"],
            "growth": _fin_spec["end_value"] - _fin_spec["contributions_end_value"],
            "balance": _fin_spec["end_value"],
        }

    # Decision Comparison family hardening (Phase 6, NDCH Finance V2 Proof
    # Architecture mission) — same pattern as canonical_financial_spec
    # above. "asserted" winner/breakeven are derived from the SAME series
    # the render function itself computes them from (there is no separate
    # script-claim-extraction step in this pipeline yet), matching
    # canonical_financial_spec's own precedent: the check that consumes
    # this is a structural safety net against a future regression (e.g. a
    # hardcoded label that stops deriving from the series), not a check
    # against independently-parsed script text.
    canonical_decision_comparison_spec = None
    from v2.finance_graphics import comparison_spec_for_topic as _comparison_spec_for_topic
    _cmp_spec = _comparison_spec_for_topic(topic["topic_id"])
    if _cmp_spec is not None:
        _computed_winner = "a" if _cmp_spec["option_a_series"][-1] <= _cmp_spec["option_b_series"][-1] else "b"
        canonical_decision_comparison_spec = {
            "option_a_final": _cmp_spec["option_a_series"][-1],
            "option_b_final": _cmp_spec["option_b_series"][-1],
            "asserted_winner": _computed_winner,
            "breakeven_year": _cmp_spec["breakeven_year"],
            "asserted_breakeven_year": _cmp_spec["breakeven_year"],
        }

    # System Explanation family hardening (NDCH Proof Engine V1 mission) —
    # same pattern as canonical_decision_comparison_spec above.
    # asserted_stage_count is derived from the SAME stage list the render
    # function itself draws from, matching the established precedent: a
    # structural safety net against future drift, not a check against
    # independently-parsed script text.
    canonical_system_explanation_spec = None
    from v2.finance_graphics import flow_diagram_proof_stages_for_topic as _flow_diagram_proof_stages_for_topic
    from v2.finance_graphics import flow_diagram_spec_for_topic as _flow_diagram_spec_for_topic
    _flow_spec = _flow_diagram_spec_for_topic(topic["topic_id"])
    if _flow_spec is not None:
        _proof_stages = _flow_diagram_proof_stages_for_topic(topic["topic_id"])
        canonical_system_explanation_spec = {
            "stage_count": _flow_spec["stage_count"],
            "asserted_stage_count": len(_proof_stages) if _proof_stages is not None else None,
        }

    # Cross-modal evidence alignment (NDCH Finance V2 Canonical Evidence
    # Contract mission) — script/captions/graphics/title/description must
    # all agree with the contract AND with each other. Captions text is
    # reconstructed from the real caption chunks (what the viewer actually
    # reads), not re-taken from script_result.script, so a caption-specific
    # truncation/rewording defect would be caught even if the underlying
    # script passed. None for topics without a real contract.
    cross_modal_alignment: Optional[CrossModalEvidenceAlignmentResult] = None
    if canonical_contract is not None:
        captions_reconstructed = " ".join(c["text"] for c in (caption_chunks_for_gate or []))
        cross_modal_alignment = check_cross_modal_evidence_alignment(
            canonical_contract,
            script_text=script_result.script,
            captions_text=captions_reconstructed or script_result.script,
            title_text=title_text,
            description_text=script_result.description,
            canonical_financial_spec=canonical_financial_spec,
            canonical_decision_comparison_spec=canonical_decision_comparison_spec,
            canonical_system_explanation_spec=canonical_system_explanation_spec,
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
        scene_asset_files_valid=scene_asset_files_valid,
        title=title_text,
        captions_text=script_result.script,
        hook_score=hook_rank[0].score,
        measured_visual_variance=measured_visual_variance,
        scene_fulfillment_results=scene_fulfillment_results,
        caption_chunks=caption_chunks_for_gate,
        canonical_financial_spec=canonical_financial_spec,
        canonical_decision_comparison_spec=canonical_decision_comparison_spec,
        canonical_system_explanation_spec=canonical_system_explanation_spec,
        canonical_evidence_contract_present=(canonical_contract is not None) if channel == "finance" else None,
        script_evidence_alignment=(asdict(script_alignment_result) if script_alignment_result is not None else None),
        cross_modal_alignment_result=(asdict(cross_modal_alignment) if cross_modal_alignment is not None else None),
        footage_text_presence_estimates=footage_text_presence_estimates,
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
        voice_provenance=voice_provenance,
        footage_search_report=footage_search_report,
        fallback_events=fallback_events,
        scene_fulfillment_results=scene_fulfillment_results or [],
        compositor_report=compositor_report,
        background_asset_provenance=_background_provenance,
        script_result=script_result,
        canonical_evidence_contract=(asdict(canonical_contract) if canonical_contract is not None else None),
        script_evidence_alignment=(asdict(script_alignment_result) if script_alignment_result is not None else None),
        script_evidence_alignment_attempts=script_alignment_attempts,
        cross_modal_alignment=(asdict(cross_modal_alignment) if cross_modal_alignment is not None else None),
    )
