"""
youtube/v2/templates/finance_master_v1.py

Machine-readable companion to docs/v2/finance_templates/FINANCE_MASTER_TEMPLATE_V1.md
(2026-07-17 master-template lock pass). Encodes the same locked NDCH
Finance visual grammar as importable, introspectable Python structures —
"do not bury the template only in prose."

This is a config module, not a new rendering system: it documents values
and rules that already exist in finance_graphics.py, visual_director.py,
captions.py, and quality_gate.py, so future Finance topics/tooling can
import a single source of truth instead of re-reading prose or
re-deriving magic numbers. It does not implement rendering for any
content mode beyond CALCULATION (the only one with a real template as of
this lock — see ContentMode docstrings).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


CHANNEL_PROMISE = "the systems behind money and wealth"

# The exact, locked CTA — must never narrow the channel to calculations,
# must never mention investing specifically (editorial direction,
# 2026-07-16/17 passes).
LOCKED_CTA = "Follow NDCH Finance for the systems behind money and wealth."

BRAND_CARD_TITLE = "NDCH FINANCE"
BRAND_CARD_SUBTEXT = "THE SYSTEMS BEHIND\nMONEY AND WEALTH"


# ---------------------------------------------------------------------------
# Color system — mirrors the literal RGB tuples finance_graphics.py's
# _render_equation_frame / render_brand_close_clip actually draw. Kept as
# named constants here (rather than only inline literals in the renderer)
# so future content-mode implementations have one source of truth to
# import instead of re-guessing values from prose.
# ---------------------------------------------------------------------------

VOID_BLACK = (10, 12, 18)
BONE_WHITE = (220, 222, 232)
TELEMETRY_GOLD_NORMAL = (230, 190, 110)
TELEMETRY_GOLD_EMPHASIZED = (255, 225, 140)
TELEMETRY_GOLD_CROSSOVER = (255, 250, 210)
# Crimson is reserved for risk/loss/warning/debt-pressure/danger/negative
# cash flow ONLY — never generic decoration. No content mode built yet
# (CALCULATION) has needed it; a real value will be added when Risk &
# Protection (mode F) gets its first real implementation, not guessed now.
CRIMSON_RESERVED_NOT_YET_ASSIGNED = None


# ---------------------------------------------------------------------------
# Scene rhythm
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class SceneBeat:
    name: str
    job: str
    required: bool


DEFAULT_SCENE_RHYTHM: tuple[SceneBeat, ...] = (
    SceneBeat("hook", "State the tension/question/contradiction in 1-2 seconds, muted-watchable.", required=True),
    SceneBeat("mechanism", "What's really going on beneath the premise.", required=False),
    SceneBeat("proof", "Teach the actual relationship — graphics-first, never decorated-after.", required=True),
    SceneBeat("attention_reset", "A real visual and cognitive breath before the payoff.", required=False),
    SceneBeat("explanation", "What the evidence means for the viewer.", required=False),
    SceneBeat("payoff", "The argument's conclusion, restated with maximum hierarchy.", required=True),
    SceneBeat("brand_close", "Restrained, standalone identity card. No caption underneath.", required=True),
)


# ---------------------------------------------------------------------------
# Content modes — §7 of the master template doc. Only CALCULATION has a
# real, tested implementation (compound_100mo_20yr) as of this lock;
# the other five are documented/encoded here so future work inherits a
# consistent shape, not implemented now (this pass's own stop condition).
# ---------------------------------------------------------------------------

class ProofType(str, Enum):
    CALCULATION = "calculation"           # counter/equation reveal
    CHART_COMPARISON = "chart_comparison"  # comparison bars
    TIMELINE = "timeline"
    FLOW_DIAGRAM = "flow_diagram"
    SYSTEM_MAP = "system_map"
    SCREEN_DEMONSTRATION = "screen_demonstration"
    HISTORICAL_EVIDENCE = "historical_evidence"
    RECEIPT_COST_BREAKDOWN = "receipt_cost_breakdown"
    SCENARIO_SIMULATION = "scenario_simulation"


@dataclass(frozen=True)
class ContentMode:
    key: str
    label: str
    example_topics: tuple[str, ...]
    typical_proof_type: ProofType
    implemented: bool


CONTENT_MODES: dict[str, ContentMode] = {
    "calculation": ContentMode(
        key="calculation", label="A. Calculation",
        example_topics=("compound interest", "debt payoff", "mortgage cost", "tax comparisons", "investment scenarios"),
        typical_proof_type=ProofType.CALCULATION, implemented=True,
    ),
    "system_explanation": ContentMode(
        key="system_explanation", label="B. System Explanation",
        example_topics=("banking", "credit", "inflation", "insurance", "market structure", "business ownership", "taxation", "asset classes"),
        typical_proof_type=ProofType.FLOW_DIAGRAM, implemented=False,
    ),
    "decision_comparison": ContentMode(
        key="decision_comparison", label="C. Decision Comparison",
        example_topics=("rent vs buy", "lease vs own", "debt vs investing", "salary vs equity", "cash vs financing"),
        typical_proof_type=ProofType.CHART_COMPARISON, implemented=False,
    ),
    "behavioral_finance": ContentMode(
        key="behavioral_finance", label="D. Behavioral Finance",
        example_topics=("loss aversion", "lifestyle inflation", "sunk-cost fallacy", "status spending", "risk tolerance"),
        typical_proof_type=ProofType.SCENARIO_SIMULATION, implemented=False,
    ),
    "ownership_and_wealth": ContentMode(
        key="ownership_and_wealth", label="E. Ownership and Wealth",
        example_topics=("equity", "cash flow", "business ownership", "intellectual property", "asset accumulation", "leverage"),
        typical_proof_type=ProofType.TIMELINE, implemented=False,
    ),
    "risk_and_protection": ContentMode(
        key="risk_and_protection", label="F. Risk and Protection",
        example_topics=("insurance", "emergency funds", "diversification", "fraud", "scams", "legal and financial exposure"),
        typical_proof_type=ProofType.SCENARIO_SIMULATION, implemented=False,
    ),
}


# ---------------------------------------------------------------------------
# Caption rules — values here MUST match captions.py's own constants;
# duplicated as plain ints (not imported) to keep this config import-free
# of the rendering modules, but tests/v2/test_finance_master_v1.py
# cross-checks them against the real values so they can never silently
# drift apart.
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class CaptionRules:
    max_words_per_chunk: int
    min_words_per_chunk: int
    lower_zone_max_words_per_chunk: int
    lower_zone_font_scale: float
    stop_before_brand_card: bool = True


CAPTION_RULES = CaptionRules(
    max_words_per_chunk=6,
    min_words_per_chunk=2,
    lower_zone_max_words_per_chunk=4,
    lower_zone_font_scale=0.8,
    stop_before_brand_card=True,
)


# ---------------------------------------------------------------------------
# Cooldown rules — §10 of the master template doc.
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class CooldownRule:
    item: str
    rule: str


COOLDOWN_RULES: tuple[CooldownRule, ...] = (
    CooldownRule("background_footage_asset", "Max 2 reuses within 30 days (AssetRecord.record_reuse)."),
    CooldownRule("same_file_across_scenes", "Max 2 scenes may share one file as a documented fallback; 3+ warns (background_asset_repetition)."),
    CooldownRule("opening_composition", "Do not reuse the identical hook family for the same topic cluster back-to-back."),
    CooldownRule("graphic_template", "Reuse across DIFFERENT topics within a content mode is expected; reuse of the exact same numbers/topic is not."),
    CooldownRule("payoff_composition", "Do not reuse the identical stacked-reveal wording pattern for two consecutive uploads."),
    CooldownRule("metaphor", "Rotate visual metaphors for time passage (calendar, clock, sunlight, shadow) rather than defaulting to one."),
)


# ---------------------------------------------------------------------------
# Prohibited patterns — §12 of the master template doc.
# ---------------------------------------------------------------------------

PROHIBITED_PATTERNS: tuple[str, ...] = (
    "Fabricated or placeholder financial numbers",
    "A displayed total inconsistent with its own contributed + growth components, at any frame",
    "Generic phone-scrolling / banking-app / meme-finance / cash-stack / luxury-lifestyle footage standing in for evidence",
    "Supporting footage with visible writing in any language, newspaper headlines, tax forms, brokerage interfaces, or institution branding",
    "Captions repeating on-screen graphic text simultaneously, or running into the brand card",
    "A return presented as guaranteed",
    "Affiliate or referral language of any kind",
    "Crimson used as generic decoration rather than risk/loss/warning signaling",
    "Forcing a non-Calculation content mode into a calculator-style counter animation",
)


# ---------------------------------------------------------------------------
# Text-agnostic supporting visuals — §5.1 of the master template doc.
# A real, confirmed defect (not hypothetical): a text-agnostic-sounding
# English query still surfaced footage with visible Arabic writing.
# Supporting visuals must communicate concepts, never literal/linguistic
# information, regardless of the viewer's language, country, culture, or
# financial-literacy level.
# ---------------------------------------------------------------------------

TEXT_AGNOSTIC_APPROVED_EXAMPLES: tuple[str, ...] = (
    "blank notebooks", "minimalist planners", "geometric sketches", "contribution timelines",
    "financial diagrams without language", "calendar planning", "clocks", "hourglasses",
    "architectural drafting", "elegant desk layouts", "account-growth graphics",
    "timeline animations", "organizational systems", "restrained economic imagery",
)

TEXT_AGNOSTIC_PROHIBITED_EXAMPLES: tuple[str, ...] = (
    "visible Arabic writing", "visible English writing", "visible Mandarin writing",
    "newspaper headlines", "tax forms", "brokerage interfaces", "CNBC-style graphics",
    "stock tickers", "recognizable apps", "visible institution names", "bank branding",
    "financial influencers", "baked-in informational text",
    "culturally specific writing systems unless explicitly required by the topic",
)


# ---------------------------------------------------------------------------
# Quality-gate checks this template locks in — see quality_gate.py for
# the actual implementations; this is a documentation/introspection
# mirror, not a second copy of the logic.
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class QualityGateCheckRef:
    name: str
    severity: str
    catches: str


LOCKED_QUALITY_GATE_CHECKS: tuple[QualityGateCheckRef, ...] = (
    QualityGateCheckRef("captions_stop_before_brand_card", "warn", "A caption chunk running into the brand card's window"),
    QualityGateCheckRef("no_duplicated_end_card_messaging", "warn", "A caption overlapping the brand card literally repeating its subtext"),
    QualityGateCheckRef("no_orphaned_caption_fragments", "warn", "Any single-word caption chunk"),
    QualityGateCheckRef("final_equation_matches_canonical_source", "reject", "Contributions + growth != balance"),
    QualityGateCheckRef("background_asset_repetition", "warn", "A single asset dominating 3+ scenes"),
    QualityGateCheckRef("proof_scene_shows_relationship", "warn", "A pilot-topic proof scene not backed by a real graphic"),
)


# ---------------------------------------------------------------------------
# Proof-scene phase spec (calculation mode's locked reference pattern —
# §4 of the master template doc). Mirrors finance_graphics.py's
# render_counter_clip phase_boundaries semantics; not a second
# implementation, a named description of the same four phases.
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ProofPhase:
    name: str
    description: str


CALCULATION_PROOF_PHASES: tuple[ProofPhase, ...] = (
    ProofPhase("A", "Contributions accumulate — one number, alone."),
    ProofPhase("B", "Growth begins separating — contributions hold settled, growth counts up emphasized, labeled 'SO FAR'."),
    ProofPhase("C", "Growth overtakes total contributions — a real crossover moment, marked with a distinct brighter tone."),
    ProofPhase("D", "Final equation locks into place — contributed + growth + FINAL BALANCE, held 1.5-2s+ minimum."),
)

MINIMUM_FINAL_EQUATION_HOLD_SECONDS = 1.5
