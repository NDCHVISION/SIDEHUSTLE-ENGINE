"""
youtube/v2/topics.py
Topic & Format Engine — scoring and cooldowns.

Direct replacement for pipeline.py's _select_topic(), which is a bare
random.choice() across three tiers with zero history/dedup check
(confirmed root cause of the "$50k hotel room" x9 and "AI tax prep" x4-5
repetition findings in docs/audits/REPOSITORY_CAUSAL_TRACEBACK.md Item 3).

This module implements the scoring and cooldown machinery, which is
deterministic and fully testable without a live LLM. Candidate *generation*
(coming up with new topic ideas) still requires an LLM call and is left as
a pluggable TopicGenerator protocol — see docs/v2/V2_SYSTEM_DESIGN.md.

topic_text_similarity() (added in the hardening pass, see
docs/v2/ARCHITECTURE_REVIEW.md finding #3) is the free, deterministic
baseline for TopicCandidate.recent_topic_similarity — previously that
field had to be hand-supplied by the caller with nothing in the codebase
actually computing it. An embedding-based similarity is a documented
future upgrade once a provider is chosen; this baseline requires no new
dependency and no API call.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Protocol

from v2.storage import StorageAdapter

DEFAULT_MIN_SCORE = 6.0
DEFAULT_COOLDOWN_DAYS = 21


@dataclass
class TopicCandidate:
    channel: str
    topic_id: str
    topic_cluster: str
    text: str
    evidence_type: str  # "calculation" | "demonstration" | "factual_claim"
    # Per-dimension scores, 0-10. Missing dimensions default to a neutral 5.0
    # rather than 0 — an unscored dimension should not silently tank a
    # candidate's total the way a missing multiplier would.
    channel_fit: float = 5.0
    specificity: float = 5.0
    curiosity: float = 5.0
    educational_value: float = 5.0
    evidence_availability: float = 5.0
    demonstrability: float = 5.0
    visual_potential: float = 5.0
    novelty: float = 5.0
    saturation_risk: float = 5.0  # higher = MORE saturated = worse; inverted in scoring
    monetization_fit: float = 5.0
    historical_performance: float = 5.0
    recent_topic_similarity: float = 0.0  # 0 = totally novel, 10 = identical to something recent
    audience_relevance: float = 5.0


# Weight profile per channel — no shared model across channels (guardrail #14).
# These are starting weights; tune per-channel based on real experiment
# results (docs/v2/ANALYTICS_AND_EXPERIMENTATION.md), never copied wholesale
# from one channel to another.
DEFAULT_WEIGHTS: dict[str, dict[str, float]] = {
    "finance": {
        "channel_fit": 1.5, "specificity": 1.5, "evidence_availability": 1.5,
        "demonstrability": 1.0, "curiosity": 1.0, "educational_value": 1.2,
        "visual_potential": 1.0, "novelty": 0.8, "monetization_fit": 0.8,
        "historical_performance": 1.0, "audience_relevance": 1.0,
    },
    "tech": {
        "channel_fit": 1.5, "demonstrability": 1.8, "specificity": 1.3,
        "evidence_availability": 1.3, "curiosity": 1.2, "educational_value": 1.0,
        "visual_potential": 1.2, "novelty": 1.0, "monetization_fit": 0.6,
        "historical_performance": 1.0, "audience_relevance": 1.0,
    },
    "luxury": {
        # Luxury already works — weights favor preserving what's proven
        # (historical_performance weighted higher than the other two channels)
        # rather than chasing novelty for its own sake.
        "channel_fit": 1.3, "specificity": 1.2, "visual_potential": 1.5,
        "curiosity": 1.3, "evidence_availability": 1.0, "novelty": 0.9,
        "historical_performance": 1.4, "monetization_fit": 0.5,
        "audience_relevance": 1.0, "educational_value": 0.6,
    },
}


def score_candidate(candidate: TopicCandidate, weights: dict[str, float] | None = None) -> float:
    """
    Weighted-average score across dimensions, 0-10 scale.
    saturation_risk and recent_topic_similarity are penalties: higher values
    subtract from the score rather than adding to it.
    """
    w = weights or DEFAULT_WEIGHTS.get(candidate.channel, {})

    positive_dims = [
        "channel_fit", "specificity", "curiosity", "educational_value",
        "evidence_availability", "demonstrability", "visual_potential",
        "novelty", "monetization_fit", "historical_performance", "audience_relevance",
    ]

    total_weight = 0.0
    weighted_sum = 0.0
    for dim in positive_dims:
        value = getattr(candidate, dim)
        weight = w.get(dim, 1.0)
        weighted_sum += value * weight
        total_weight += weight

    base_score = weighted_sum / total_weight if total_weight else 0.0

    # Penalties, applied after the positive-dimension average
    saturation_penalty = (candidate.saturation_risk / 10.0) * 2.0   # up to -2.0
    similarity_penalty = (candidate.recent_topic_similarity / 10.0) * 3.0  # up to -3.0

    final = base_score - saturation_penalty - similarity_penalty
    return max(0.0, min(10.0, final))


def passes_threshold(candidate: TopicCandidate, min_score: float = DEFAULT_MIN_SCORE) -> bool:
    return score_candidate(candidate) >= min_score


class TopicGenerator(Protocol):
    """Produces raw candidate ideas. Implementations call an LLM; not implemented here."""

    def generate_candidates(self, channel: str, count: int) -> list[TopicCandidate]: ...


@dataclass
class CooldownResult:
    allowed: bool
    reason: str
    recent_matches: list[str] = field(default_factory=list)


def check_topic_cooldown(
    storage: StorageAdapter,
    candidate: TopicCandidate,
    cooldown_days: int = DEFAULT_COOLDOWN_DAYS,
) -> CooldownResult:
    """
    Checks whether this exact topic_id or its topic_cluster has been used
    too recently. Never a permanent ban (guardrail: "do not permanently ban
    a successful topic") — once cooldown_days has elapsed, reuse is allowed.
    """
    recent_in_cluster = storage.get_recent_topics(candidate.channel, candidate.topic_cluster, cooldown_days)

    if candidate.topic_id in recent_in_cluster:
        return CooldownResult(
            allowed=False,
            reason=f"Exact topic '{candidate.topic_id}' used within the last {cooldown_days} days.",
            recent_matches=[candidate.topic_id],
        )

    if recent_in_cluster:
        # Cluster was used recently but this exact topic wasn't — allowed,
        # but only if the candidate's recent_topic_similarity score (set by
        # the caller after comparing against the specific past topics) is
        # low enough to indicate a materially different angle.
        if candidate.recent_topic_similarity >= 7.0:
            return CooldownResult(
                allowed=False,
                reason=(
                    f"Topic cluster '{candidate.topic_cluster}' used {len(recent_in_cluster)}x "
                    f"in the last {cooldown_days} days, and this candidate scores "
                    f"{candidate.recent_topic_similarity}/10 similarity to recent entries "
                    "— not materially different enough to bypass the cluster cooldown."
                ),
                recent_matches=recent_in_cluster,
            )

    return CooldownResult(allowed=True, reason="No blocking cooldown.", recent_matches=recent_in_cluster)


def check_hook_cooldown(storage: StorageAdapter, channel: str, hook_id: str, cooldown_days: int = 14) -> CooldownResult:
    recent = storage.get_recent_hooks(channel, cooldown_days)
    if hook_id in recent:
        return CooldownResult(
            allowed=False,
            reason=f"Hook '{hook_id}' used within the last {cooldown_days} days.",
            recent_matches=[hook_id],
        )
    return CooldownResult(allowed=True, reason="No blocking cooldown.", recent_matches=recent)


# ---------------------------------------------------------------------------
# Topic-text similarity — the free, deterministic baseline for
# recent_topic_similarity (ARCHITECTURE_REVIEW.md finding #3).
# ---------------------------------------------------------------------------

_SIMILARITY_STOP_WORDS = {
    "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for", "of",
    "with", "by", "is", "are", "was", "were", "how", "why", "what", "this",
    "that", "it", "its", "your", "you", "from", "about",
}


def _keyword_set(text: str) -> set[str]:
    words = re.findall(r"\b[a-z0-9]{3,}\b", text.lower())
    return {w for w in words if w not in _SIMILARITY_STOP_WORDS}


def topic_text_similarity(text_a: str, text_b: str) -> float:
    """
    Jaccard similarity over normalized keyword sets, scaled to 0-10 to
    match TopicCandidate.recent_topic_similarity's existing scale.

    Deliberately simple and dependency-free: no embedding model, no API
    call, no new cost. This is a baseline, not a ceiling — swapping in an
    embedding-based similarity later means changing the implementation of
    this one function, not any of its callers, since the 0-10 contract
    stays the same.
    """
    set_a = _keyword_set(text_a)
    set_b = _keyword_set(text_b)
    if not set_a and not set_b:
        return 0.0
    if not set_a or not set_b:
        return 0.0
    intersection = set_a & set_b
    union = set_a | set_b
    jaccard = len(intersection) / len(union)
    return round(jaccard * 10, 2)


def similarity_to_recent(candidate_text: str, recent_texts: list[str]) -> float:
    """
    Max similarity of a candidate against a list of recent topic texts —
    what check_topic_cooldown() actually needs: 'is this too close to
    *any* recent entry,' not an average.
    """
    if not recent_texts:
        return 0.0
    return max(topic_text_similarity(candidate_text, other) for other in recent_texts)


# ---------------------------------------------------------------------------
# Hook scoring (cheap heuristic pre-filter, per docs/v2/V2_SYSTEM_DESIGN.md)
# ---------------------------------------------------------------------------

VAGUE_PHRASES = (
    "millionaires think", "rich people know", "mindset shift", "wealthy think differently",
    "secret to success", "game changer", "life changing", "you won't believe",
)

_NUMBER_RE = re.compile(r"\$[\d,]+|\d+%|\d+x\b|\d+[,\.]?\d*\s*(years?|months?|days?|dollars?)")


@dataclass
class HookScore:
    hook_text: str
    has_specific_number: bool
    vague_phrase_count: int
    length_chars: int
    score: float


def score_hook(hook_text: str) -> HookScore:
    """
    Cheap, deterministic pre-filter before any LLM-based scoring. Directly
    penalizes the vague "millionaires think differently" style language the
    audit found dominating low-differentiation Finance/Tech scripts, and
    rewards a concrete number in the hook (matches the audit's observed
    pattern: hooks with a specific implied statistic outperformed generic
    rhetorical questions in the small sample reviewed).
    """
    has_number = bool(_NUMBER_RE.search(hook_text))
    vague_count = sum(1 for phrase in VAGUE_PHRASES if phrase in hook_text.lower())
    length = len(hook_text)

    score = 5.0
    score += 2.5 if has_number else -1.0
    score -= vague_count * 1.5
    if length > 120:
        score -= 1.0  # too long for a 1-4s hook window
    if length < 15:
        score -= 1.0  # too short to establish tension

    return HookScore(
        hook_text=hook_text,
        has_specific_number=has_number,
        vague_phrase_count=vague_count,
        length_chars=length,
        score=max(0.0, min(10.0, score)),
    )


def rank_hooks(candidates: list[str]) -> list[HookScore]:
    return sorted((score_hook(h) for h in candidates), key=lambda hs: hs.score, reverse=True)
