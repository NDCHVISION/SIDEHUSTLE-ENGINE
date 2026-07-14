"""
youtube/v2/providers.py
Provider-neutral adapters for script and voice generation, with mandatory
generation logging (provider, model, prompt_version, temperature, retry
count, cost, latency) attached to every call.

These wrap the EXISTING, already-funded generate_script.py and
generate_voice.py rather than replacing them — OpenAI GPT-4o and
ElevenLabs-or-gTTS remain the real implementations (confirmed live,
docs/v2/CURRENT_SYSTEM_MAP.md). This module adds the missing structure
around those calls: a swappable interface and a durable log record.

See docs/v2/V2_SYSTEM_DESIGN.md.
"""

from __future__ import annotations

import random
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional, Protocol


@dataclass
class GenerationLog:
    provider: str
    model: str
    prompt_version: str
    temperature: Optional[float]
    retry_count: int
    latency_seconds: float
    cost_usd: Optional[float]
    succeeded: bool
    error: Optional[str] = None
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class ScriptPrompt:
    channel: str
    topic: str
    hook: str
    evidence_summary: str
    target_duration_seconds: float
    prompt_version: str = "v2.0"
    temperature: float = 0.7
    # Optional additional editorial direction (tone, ending, CTA style)
    # appended to the underlying generate_script.py user prompt — additive,
    # empty by default, so every caller that doesn't set it is unaffected.
    style_guidance: str = ""


@dataclass
class ScriptResult:
    title_a: str
    title_b: str
    description: str
    script: str
    tags: list[str]
    word_count: int
    log: GenerationLog


@dataclass
class VoiceConfig:
    channel: str
    voice_id: Optional[str]
    mode: str = "premium"  # "premium" (ElevenLabs) | "free" (gTTS)


@dataclass
class AudioResult:
    output_path: str
    provider_used: str  # "elevenlabs" | "gtts" — the provider that ACTUALLY produced this
                         # output, confirmed via generate_voice.generate_voice_with_provenance(),
                         # never inferred from config alone (a prior version of this wrapper
                         # inferred provider_used purely from key+voice_id being present, which
                         # was wrong whenever ElevenLabs was attempted but its API call failed —
                         # see docs/v2/LIVE_GENERATION.md's ElevenLabs transparency fix).
    log: GenerationLog
    preferred_provider: str = "elevenlabs"
    attempted_providers: list[str] = field(default_factory=list)
    fallback_reason: Optional[str] = None  # None only when provider_used == preferred_provider


class ScriptProvider(Protocol):
    def generate_script(self, prompt: ScriptPrompt) -> ScriptResult: ...


class VoiceProvider(Protocol):
    def synthesize(self, script: str, config: VoiceConfig, output_path: str) -> AudioResult: ...


# ---------------------------------------------------------------------------
# Cost table — approximate, per-provider. Kept in one place so
# docs/v2/COST_MODEL.md and the dashboard read from a single source.
# Prices are illustrative defaults; update as providers change pricing.
# ---------------------------------------------------------------------------

# USD per 1K tokens (input, output) — GPT-4o pricing tier as of this writing.
OPENAI_COST_PER_1K_TOKENS = {"gpt-4o": (0.005, 0.015)}
# USD per 1K characters — ElevenLabs Turbo tier.
ELEVENLABS_COST_PER_1K_CHARS = 0.10
GTTS_COST = 0.0  # genuinely free


def estimate_openai_cost(model: str, input_tokens: int, output_tokens: int) -> Optional[float]:
    rates = OPENAI_COST_PER_1K_TOKENS.get(model)
    if rates is None:
        return None
    input_rate, output_rate = rates
    return (input_tokens / 1000) * input_rate + (output_tokens / 1000) * output_rate


def estimate_elevenlabs_cost(char_count: int) -> float:
    return (char_count / 1000) * ELEVENLABS_COST_PER_1K_CHARS


def backoff_delay_seconds(attempt: int, base: float = 2.0, jitter_fraction: float = 0.25) -> float:
    """
    Exponential backoff with full jitter. Without jitter (see
    docs/v2/ARCHITECTURE_REVIEW.md finding #9), the 3 parallel channel jobs
    in daily_upload.yml retrying at the exact same wall-clock offsets after
    a shared transient provider outage would hit the provider again in
    near-lockstep — jitter spreads those retries out.
    """
    exact = base ** attempt
    jitter = exact * jitter_fraction
    return exact + random.uniform(-jitter, jitter)


# ---------------------------------------------------------------------------
# OpenAI adapter — wraps the existing generate_script.py
# ---------------------------------------------------------------------------

class OpenAIScriptProvider:
    """
    Wraps youtube/generate_script.py's existing generate_script() function
    (OpenAI GPT-4o, already funded and live) with retry/latency/cost logging.
    Does not reimplement the OpenAI call — that stays in generate_script.py.
    """

    def __init__(self, model: str = "gpt-4o", max_retries: int = 3):
        self.model = model
        self.max_retries = max_retries

    def generate_script(self, prompt: ScriptPrompt) -> ScriptResult:
        import generate_script as legacy  # existing, already-funded implementation

        start = time.monotonic()
        retry_count = 0
        error: Optional[str] = None
        result_data = None

        cfg = {"niche": prompt.channel, "channel_name": prompt.channel}
        for attempt in range(self.max_retries):
            try:
                result_data = legacy.generate_script(
                    cfg, prompt.hook, prompt.topic, affiliates=[], research_brief=prompt.evidence_summary,
                    style_guidance=prompt.style_guidance,
                )
                error = None
                break
            except Exception as exc:  # noqa: BLE001
                retry_count = attempt + 1
                error = str(exc)
                if attempt < self.max_retries - 1:
                    time.sleep(backoff_delay_seconds(attempt))

        latency = time.monotonic() - start
        succeeded = result_data is not None

        # Rough token estimate for cost purposes (4 chars/token heuristic) —
        # real usage should come from the API response's usage field when
        # generate_script.py is extended to return it; this is a documented
        # approximation, not claimed as exact.
        approx_input_tokens = len(prompt.evidence_summary + prompt.hook + prompt.topic) // 4
        approx_output_tokens = (result_data.get("word_count", 0) * 1.3) if result_data else 0
        cost = estimate_openai_cost(self.model, int(approx_input_tokens), int(approx_output_tokens))

        log = GenerationLog(
            provider="openai", model=self.model, prompt_version=prompt.prompt_version,
            temperature=prompt.temperature, retry_count=retry_count, latency_seconds=latency,
            cost_usd=cost, succeeded=succeeded, error=error,
        )

        if not succeeded:
            raise RuntimeError(f"OpenAIScriptProvider failed after {self.max_retries} attempts: {error}")

        return ScriptResult(
            title_a=result_data.get("title_a", ""),
            title_b=result_data.get("title_b", ""),
            description=result_data.get("description", ""),
            script=result_data.get("script", ""),
            tags=result_data.get("tags", []),
            word_count=result_data.get("word_count", 0),
            log=log,
        )


# ---------------------------------------------------------------------------
# Voice adapter — wraps the existing generate_voice.py
# ---------------------------------------------------------------------------

class ElevenLabsOrGTTSVoiceProvider:
    """
    Wraps youtube/generate_voice.py's generate_voice_with_provenance()
    (ElevenLabs primary, gTTS fallback — both already implemented and
    funded). provider_used reflects what genuinely happened, not what was
    merely eligible to happen — a prior version of this wrapper inferred
    provider_used purely from key+voice_id being present, which silently
    misreported "elevenlabs" whenever ElevenLabs was attempted but its API
    call actually failed (generate_voice()'s original fallback swallows
    that exception internally). generate_voice_with_provenance() reports
    the real outcome instead.
    """

    def synthesize(self, script: str, config: VoiceConfig, output_path: str) -> AudioResult:
        import generate_voice as legacy  # existing, already-funded implementation

        start = time.monotonic()
        result_path, provider_used, fallback_reason = legacy.generate_voice_with_provenance(
            script=script,
            voice_id=config.voice_id or "",
            output_path=output_path,
            channel=config.channel,
            mode=config.mode,
        )
        latency = time.monotonic() - start

        cost = estimate_elevenlabs_cost(len(script)) if provider_used == "elevenlabs" else GTTS_COST

        if fallback_reason is None:
            attempted_providers = ["elevenlabs"]
        elif fallback_reason.startswith("elevenlabs_call_failed"):
            attempted_providers = ["elevenlabs", "gtts"]
        else:  # mode_not_premium, missing_api_key, missing_voice_id — elevenlabs never attempted
            attempted_providers = ["gtts"]

        log = GenerationLog(
            provider=provider_used, model="eleven_turbo_v2_5" if provider_used == "elevenlabs" else "gtts",
            prompt_version="n/a", temperature=None, retry_count=0,
            latency_seconds=latency, cost_usd=cost, succeeded=True,
        )
        return AudioResult(
            output_path=result_path, provider_used=provider_used, log=log,
            preferred_provider="elevenlabs", attempted_providers=attempted_providers,
            fallback_reason=fallback_reason,
        )
