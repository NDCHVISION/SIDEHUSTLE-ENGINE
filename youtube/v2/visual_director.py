"""
youtube/v2/visual_director.py
Phase 9 revision (docs/v2/VISUAL_SOURCING_POLICY.md): the Director —
scene-by-scene visual source selection. Restores free-footage sourcing as
a controlled, ranked option alongside real motion graphics, correcting an
earlier over-correction that forced every scene of a Finance video with a
real graphic template into motion_graphics only, silently dropping free
footage entirely.

Scoped strictly to what actually exists in this codebase today. The
Director selects from exactly two real sources and their combination:
  - "motion_graphics" — youtube/v2/finance_graphics.py's real,
    code-generated counter/label clips.
  - "free_footage"    — the existing Pexels-first, Pixabay-fallback
    pipeline (youtube/fetch_footage.py), unchanged.
  - "hybrid"           — different scenes within one video drawn from
    different sources (the only form of "hybrid" the current renderer
    supports — generate_video.py concatenates whole clips, it does not
    composite multiple sources within a single scene; see
    docs/v2/VISUAL_SOURCING_POLICY.md for that limitation stated plainly).

Deliberately NOT included: any "internal asset library" concept. No
directory, env var, schema field, or lookup path for one exists anywhere
in this module or the codebase — that was explicitly deferred, not
approved, and must be introduced later as its own separate change if and
when such a library actually exists.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

VisualSource = str  # "motion_graphics" | "free_footage" | "hybrid" — no other values

# ---------------------------------------------------------------------------
# Exclusion terms — content this policy explicitly does not want, even if a
# search API technically returns it as "relevant." Applied to search-query
# construction (never issue a query built from these terms) and, where the
# provider gives per-clip tag data, to reactive filtering — see
# fetch_footage.py's search_footage_with_provenance().
# ---------------------------------------------------------------------------

# Compound-growth / general Finance "gradual accumulation" content should
# never reach for market-trading iconography or lifestyle clichés — the
# whole point of the generated counter is to BE the financial content;
# footage exists only for human/temporal context around it.
FINANCE_GROWTH_EXCLUDED_TERMS: list[str] = [
    "trader", "traders", "trading floor", "stock exchange",
    "crypto", "cryptocurrency", "bitcoin", "crypto trading",
    "cash rain", "money rain", "throwing cash", "money falling",
    "stack of cash", "stacks of cash", "money stack", "pile of money", "wad of cash",
    "luxury car", "sports car", "supercar", "luxury lifestyle", "private jet", "mansion",
    "candlestick chart", "stock chart", "stock ticker",
    "motivational", "hustle", "grind", "success mindset",
    "meme", "debtor", "loan shark",
    # Editorial direction (review of the 2026-07-14 validation render,
    # item 4's avoid list): "distressed-debtor acting" and "generic
    # people staring at laptops" read as stock-footage cliché, not
    # genuine temporal/human context.
    "crying", "stressed person", "person staring at laptop", "typing on laptop screen",
    # "prominent logos or branded interfaces" — a real app/brand UI on
    # screen implies an endorsement this pipeline never actually made.
    "logo close up", "app interface screen", "branded screen",
    # TEXT-AGNOSTIC SUPPORTING VISUALS (2026-07-17 final template
    # correction): a confirmed defect — "handwritten ledger notebook"
    # footage surfaced visible Arabic writing, culturally/linguistically
    # specific content NDCH Finance's supporting visuals must never
    # depend on. Defense-in-depth against any candidate whose own
    # metadata signals visible writing, institutional branding, or
    # recognizable media formats, in any language — see
    # docs/v2/finance_templates/FINANCE_MASTER_TEMPLATE_V1.md's
    # "Text-Agnostic Supporting Visuals" rule.
    "handwriting", "handwritten text", "written text", "calligraphy",
    "newspaper", "newspaper headline", "tax form", "brokerage interface",
    "financial influencer", "bank branding",
    # Canonical Evidence Contract mission (Phase 6, text-agnostic visual
    # enforcement) — confirmed defect: a "calendar pages turning close up"
    # query surfaced real footage with visible multi-language day-of-week
    # labels ("Donnerstag / Jeudi / Jueves / Giovedì / Donderdag"), a
    # violation of the Text-Agnostic Supporting Visuals rule the earlier
    # Arabic-writing defect already established. Broadened defense-in-depth
    # beyond that one confirmed case to the general category it belongs to.
    "calendar with visible dates", "day of week labels", "multilingual calendar",
    "labeled calendar", "date labels", "readable calendar text",
    "institution name", "baked-in captions", "subtitle text", "title card",
    "text overlay", "foreign language text", "readable text on screen",
]


@dataclass
class VisualSourceStrategy:
    scene_purpose: str
    primary_source: VisualSource
    secondary_source: Optional[VisualSource]
    fallback_source: Optional[VisualSource]
    search_intent: str
    search_queries: list[str] = field(default_factory=list)
    exclusions: list[str] = field(default_factory=list)
    ranking_criteria: list[str] = field(default_factory=list)
    cache_policy: str = "not cached — fetched fresh per generation; no cross-video reuse tracking implemented yet"
    # ── Attention-architecture fields (additive) — describe whether this
    # scene layers a background under primary_source's content, and the
    # editorial reasoning/constraints for that layering. All optional and
    # inert by default: existing callers/tests that never set these are
    # completely unaffected. primary_source/secondary_source/fallback_source
    # keep their original meaning (what supplies the scene's main content,
    # and what to fall back to if a search comes up empty) — these new
    # fields are an orthogonal axis: whether a SECOND, background layer
    # should be composited underneath that content.
    hybrid_enabled: bool = False
    secondary_visual_mode: Optional[str] = None  # e.g. "ATMOSPHERIC_FOOTAGE"
    conceptual_justification: Optional[str] = None
    background_motion_requirement: Optional[str] = None  # e.g. "SUBTLE_CONTINUOUS"
    protected_text_region: Optional[str] = None  # e.g. "CENTER"
    caption_density: Optional[str] = None  # "LOW" | "MEDIUM" | "HIGH"
    maximum_duration_seconds: Optional[float] = None
    transition_in: Optional[str] = None
    transition_out: Optional[str] = None

    def as_dict(self) -> dict:
        return {
            "scene_purpose": self.scene_purpose,
            "primary_source": self.primary_source,
            "secondary_source": self.secondary_source,
            "fallback_source": self.fallback_source,
            "search_intent": self.search_intent,
            "search_queries": list(self.search_queries),
            "exclusions": list(self.exclusions),
            "ranking_criteria": list(self.ranking_criteria),
            "cache_policy": self.cache_policy,
            "hybrid_enabled": self.hybrid_enabled,
            "secondary_visual_mode": self.secondary_visual_mode,
            "conceptual_justification": self.conceptual_justification,
            "background_motion_requirement": self.background_motion_requirement,
            "protected_text_region": self.protected_text_region,
            "caption_density": self.caption_density,
            "maximum_duration_seconds": self.maximum_duration_seconds,
            "transition_in": self.transition_in,
            "transition_out": self.transition_out,
        }


# ---------------------------------------------------------------------------
# Template families — named structure (beat sequence + default visual
# modes) for a repeatable Finance content system. Only families with real
# evidence/graphic implementations get real topics in topics_implemented;
# every other family is defined structurally but refuses to render (see
# family_for_topic()) rather than fabricate content for a topic that
# doesn't actually have a computed evidence brief behind it — same
# "return None, never fabricate" contract counter_spec_for_topic() uses.
# ---------------------------------------------------------------------------

TEMPLATE_FAMILIES: dict[str, dict] = {
    "TIME_AND_COMPOUNDING": {
        "beat_sequence": ["hook", "proof", "reset", "explanation", "payoff", "brand_close"],
        "default_modes": {
            "hook": "MOTION_GRAPHIC", "proof": "MOTION_GRAPHIC", "reset": "ATMOSPHERIC_FOOTAGE",
            "explanation": "ATMOSPHERIC_FOOTAGE", "payoff": "MOTION_GRAPHIC", "brand_close": "MOTION_GRAPHIC",
        },
        # NDCH Finance exemplar-promotion mission: calc_mortgage_
        # amortization/calc_emergency_fund_runway/calc_debt_payoff_
        # timeline use Calculation's second scene grammar (curve_
        # threshold_spec_for_topic, docs/v2/finance_production/
        # CALCULATION_SECOND_GRAMMAR.md) rather than compound_100mo_20yr's
        # equation-box grammar, but both are the same proof family for
        # is_pilot_topic/beat-table purposes — the grammar choice is a
        # rendering-detail dispatch inside _render_scene_graphic, not a
        # different family.
        "topics_implemented": [
            "compound_100mo_20yr", "calc_mortgage_amortization",
            "calc_emergency_fund_runway", "calc_debt_payoff_timeline",
            # Finance production batch 002 (2026-08-30)
            "calc_car_loan_total_cost", "calc_retirement_savings_timeline",
        ],
    },
    "COST_AND_TRADEOFF": {
        "beat_sequence": ["hook", "proof", "reset", "explanation", "payoff", "brand_close"],
        "default_modes": {
            "hook": "MOTION_GRAPHIC", "proof": "MOTION_GRAPHIC", "reset": "ATMOSPHERIC_FOOTAGE",
            "explanation": "ATMOSPHERIC_FOOTAGE", "payoff": "MOTION_GRAPHIC", "brand_close": "MOTION_GRAPHIC",
        },
        # Decision Comparison family (Phase 6, NDCH Finance V2 Proof
        # Architecture mission) — dc_rent_vs_buy_breakeven is the first
        # real topic in this family, backed by
        # finance_graphics.comparison_spec_for_topic() and
        # evidence.rent_vs_buy_breakeven()'s real computed series. Same
        # beat sequence/default_modes as TIME_AND_COMPOUNDING (reusing the
        # compositor, captions, and color/typography system unchanged) —
        # only the "proof" beat's actual graphic differs, per
        # direct_scene_visual_source()'s has_real_graphic_template gating.
        # NDCH Finance exemplar-promotion mission: dc_15yr_vs_30yr_
        # mortgage/dc_avalanche_vs_snowball/dc_high_deductible_vs_low_
        # deductible use Decision Comparison's second scene grammar
        # (condition_map_spec_for_topic, docs/v2/finance_production/
        # DECISION_COMPARISON_SECOND_GRAMMAR.md) rather than dc_rent_vs_
        # buy_breakeven's cumulative-cost-line grammar — same family for
        # is_pilot_topic/beat-table purposes, same reasoning as above.
        "topics_implemented": [
            "dc_rent_vs_buy_breakeven", "dc_15yr_vs_30yr_mortgage",
            "dc_avalanche_vs_snowball", "dc_high_deductible_vs_low_deductible",
            # Finance production batch 002 (2026-08-30)
            "dc_fixed_vs_variable_rate", "dc_lease_vs_buy_car",
        ],
    },
    "DEBT_AND_INTEREST": {
        "beat_sequence": ["hook", "proof", "reset", "explanation", "payoff", "brand_close"],
        "default_modes": {
            "hook": "MOTION_GRAPHIC", "proof": "MOTION_GRAPHIC", "reset": "ATMOSPHERIC_FOOTAGE",
            "explanation": "ATMOSPHERIC_FOOTAGE", "payoff": "MOTION_GRAPHIC", "brand_close": "MOTION_GRAPHIC",
        },
        "topics_implemented": [],
    },
    "HABIT_AND_AUTOMATION": {
        "beat_sequence": ["hook", "proof", "reset", "explanation", "payoff", "brand_close"],
        "default_modes": {
            "hook": "MOTION_GRAPHIC", "proof": "MOTION_GRAPHIC", "reset": "ATMOSPHERIC_FOOTAGE",
            "explanation": "ATMOSPHERIC_FOOTAGE", "payoff": "MOTION_GRAPHIC", "brand_close": "MOTION_GRAPHIC",
        },
        "topics_implemented": [],
    },
    "RISK_AND_PROTECTION": {
        "beat_sequence": ["hook", "proof", "reset", "explanation", "payoff", "brand_close"],
        "default_modes": {
            "hook": "MOTION_GRAPHIC", "proof": "MOTION_GRAPHIC", "reset": "ATMOSPHERIC_FOOTAGE",
            "explanation": "ATMOSPHERIC_FOOTAGE", "payoff": "MOTION_GRAPHIC", "brand_close": "MOTION_GRAPHIC",
        },
        "topics_implemented": [],
    },
    "SYSTEM_EXPLANATION": {
        "beat_sequence": ["hook", "proof", "reset", "explanation", "payoff", "brand_close"],
        "default_modes": {
            "hook": "MOTION_GRAPHIC", "proof": "MOTION_GRAPHIC", "reset": "ATMOSPHERIC_FOOTAGE",
            "explanation": "ATMOSPHERIC_FOOTAGE", "payoff": "MOTION_GRAPHIC", "brand_close": "MOTION_GRAPHIC",
        },
        # System Explanation family (NDCH Proof Engine V1 mission) —
        # se_how_banks_make_money is the first real topic, backed by
        # finance_graphics.flow_diagram_spec_for_topic() and
        # evidence.bank_lending_spread_example()'s real computed economics.
        # Same beat sequence/default_modes as every other family (reusing
        # the compositor, captions, and color/typography system
        # unchanged) — hook/proof/payoff all reuse render_hook_reveal_clip
        # unchanged, per NDCH_PROOF_ENGINE_V1.md section 3's linear-flow-
        # chain scoping (no new rendering technique required).
        # NDCH Finance exemplar-promotion mission: se_credit_card_payment_
        # flow and se_index_fund_tracking promoted from design-time-only
        # contracts (docs/v2/transformer_validation/) into the live
        # dispatch table — same System Explanation family, same beat
        # sequence, zero new renderer code (both reuse render_hook_
        # reveal_clip exactly like se_how_banks_make_money already does).
        "topics_implemented": [
            "se_how_banks_make_money", "se_credit_card_payment_flow", "se_index_fund_tracking",
            # Finance production batch 002 (2026-08-30)
            "se_how_credit_scores_work", "se_how_insurance_pools_risk", "se_how_inflation_erodes_value",
        ],
        # NDCH Proof Engine bank-interest pilot CORRECTION mission
        # (2026-07-20) — machine-readable form of
        # docs/v2/proof_engine/SYSTEM_EXPLANATION_FAMILY_RULES.md, that
        # doc's human-readable rationale. Not itself enforced by new
        # runtime code (a full automated classifier for "is this a
        # harmless abstraction or a prohibited distortion" is an
        # editorial judgment, not a computable check) — this is the
        # durable, structured record of the rule set every future System
        # Explanation topic (Finance, Tech, or Luxury) must be authored
        # against, kept next to the family's own config rather than only
        # in prose.
        "family_rules": {
            "required_stage_categories": [
                "inputs", "mechanism", "constraints_or_transformation", "outputs", "implication",
            ],
            "simplification_classes": ["harmless_abstraction", "qualified_approximation", "prohibited_distortion"],
            "required_distinctions": [
                "revenue_vs_profit", "correlation_vs_causation", "input_vs_funding",
                "gross_vs_net", "example_vs_guarantee",
            ],
        },
    },
}


def family_for_topic(topic_id: str) -> Optional[str]:
    """Returns the template family a topic belongs to, or None if no
    family has this topic implemented yet — never guesses/defaults a
    topic into a family it has no real content for."""
    for family_name, family in TEMPLATE_FAMILIES.items():
        if topic_id in family["topics_implemented"]:
            return family_name
    return None


# Search queries expressing the wanted concepts for the compound-growth
# reel's footage-eligible scenes. Editorial direction: "visual reasoning,
# not motivational content" — time passing, planning, and long-term
# construction, never scenic/inspirational filler. Never a finance/market
# term; the generated counter already carries all financial content.
#
# Split into THREE distinct pools (review of the 2026-07-14 validation
# render, GitHub Actions run 29385382509): the pilot's original single
# shared pool let a real footage search return the IDENTICAL top result
# for hook and proof (both hybrid, both searching the same query list in
# the same order) — a real, confirmed same-file collision, not just a
# theoretical risk. It also meant "attention reset" often landed back in
# the same calendar/atmospheric visual environment proof just used,
# which isn't a genuine reset. Hook and proof each get their own
# literal-time-passage subject so a real search is far more likely to
# diverge even before the distinct dark_overlay_opacity treatment
# fallback (live_generation.py) ever has to do the work; reset/
# explanation get an entirely different visual category.

# HOOK_HYBRID's atmospheric background — literal calendar/time-passage
# imagery, kept beneath the opening $100/MONTH -> 20 YEARS -> $52,093
# stack per editorial direction (preserve it — it communicates recurring
# action, monthly repetition, passage of time, long-term accumulation).
#
# TEXT-AGNOSTIC VISUAL ENFORCEMENT (Canonical Evidence Contract mission,
# Phase 6): "calendar pages turning close up" is a confirmed, real defect
# — real Pexels footage returned for it showed visible multi-language
# day-of-week labels ("Donnerstag / Jeudi / Jueves / Giovedì / Donderdag"),
# the same defect class as the earlier Arabic-writing notebook footage.
# Removed outright rather than merely relying on the exclusion-term list,
# since the offending content wasn't a tag the query itself surfaced — it
# was baked into the video frame. Replaced with "blank"/"empty"-qualified
# calendar-adjacent queries, matching the same "abstract, no readable
# text" discipline _RESET_EXPLANATION_QUERIES already uses.
# Pool size (2026-07-20 director note, NDCH Proof Engine bank-interest
# pilot correction mission): with count=1 fetches, fetch_footage.py's
# search_footage_with_provenance() almost always resolves to the FIRST
# keyword's top hit — a real, confirmed mechanism, not a hypothesis (see
# fetch_footage.py's own "for kw in search_terms: ... break once count is
# reached" loop). A 3-query pool meant every render of the same scene
# purpose searched the identical query first and got a near-identical
# top result — "looks like literally the last one," per direct
# director feedback watching two consecutive renders. Expanded to ~16-18
# queries per pool AND paired with search_footage_with_provenance()
# shuffling its search-term order per call (fetch_footage.py) — pool size
# alone does nothing at count=1 without that shuffle; the two changes
# only fix the repetition problem together.
_HOOK_ATMOSPHERIC_QUERIES = [
    "blank monthly planner pages flipping",
    "empty calendar grid close up",
    "hourglass sand falling close up",
    "sand timer close up macro",
    "blank desk calendar pages turning",
    "empty appointment book close up",
    "light through window blinds time lapse",
    "morning light sweeping across room",
    "digital clock numbers changing macro",
    "pendulum clock swinging close up",
    "sunrise time lapse through window",
    "shadow lengthening on wall time lapse",
    "blank ledger pages flipping close up",
    "empty grid paper close up macro",
    "raindrops on window glass close up",
    "candle burning down time lapse",
]

# PROOF_GRAPHIC's atmospheric background — same conceptual archetype
# (time passage / structure) as hook's, deliberately different literal
# subjects so the two hybrid scenes are visually distinct at the FILE
# level, not only via a differing overlay treatment.
_PROOF_ATMOSPHERIC_QUERIES = [
    "clock hands moving time lapse",
    "sunlight moving across room time lapse",
    "shadow moving across desk time lapse",
    "geometric grid lines animation abstract",
    "architectural glass facade close up",
    "abstract light trails motion blur",
    "flowing water abstract close up",
    "office building windows grid pattern",
    "concentric circles ripple close up",
    "abstract particle flow animation",
    "city skyline time lapse day",
    "blank whiteboard grid close up",
    "steel structure geometric pattern close up",
    "light beams through glass building",
    "abstract network lines glowing animation",
    "empty office desk overhead minimal",
]

# ATTENTION_RESET / EXPLANATION_FOOTAGE's pool — a genuinely different
# visual environment from hook/proof's calendar/clock motifs (editorial
# direction: an "attention reset" that returns to the same visual
# environment proof just used isn't a real reset). Editorial direction
# (2026-07-17 master-template lock pass): the earlier "hand setting
# phone banking transfer" query reliably surfaced generic phone/card
# stock footage — the reel's confirmed weakest visual element, flagged
# explicitly as "generic smartphone scrolling" to avoid.
#
# TEXT-AGNOSTIC SUPPORTING VISUALS (2026-07-17 final template correction):
# the first replacement — "handwritten ledger notebook close up" /
# "financial planning notebook writing pen" — was itself a real, confirmed
# defect: real footage returned for those queries showed visible Arabic
# writing, culturally/linguistically specific content NDCH Finance's
# supporting visuals must never depend on. Replaced again with queries
# that can only resolve to genuinely text-agnostic imagery — blank
# notebooks, geometric/architectural sketches, minimalist calendars —
# nothing that risks visible writing in any language. See
# docs/v2/finance_templates/FINANCE_MASTER_TEMPLATE_V1.md's
# "Text-Agnostic Supporting Visuals" rule for the full approved/
# prohibited list this pool must stay within.
_RESET_EXPLANATION_QUERIES = [
    "blank notebook planner flat lay",
    "minimalist calendar planning overhead",
    "architectural blueprint drafting close up",
    "geometric sketch drawing close up",
    "organized desk workspace overhead",
    "changing seasons time lapse landscape",
    "time lapse city skyline day to night",
    "blank grid paper notebook overhead",
    "empty filing cabinet drawer close up",
    "abstract building blocks stacking",
    "minimalist office shelf organized",
    "geometric wooden blocks arranged overhead",
    "empty ledger book flat lay",
    "modern office interior wide shot empty",
    "glass building reflection abstract",
    "abstract geometric shapes balanced overhead",
    "clean architectural staircase overhead",
    "minimalist bookshelf organized close up",
    "blank index cards flat lay overhead",
]

_RANKING_CRITERIA_FREE_FOOTAGE = [
    "adds human or temporal context (not decoration)",
    "vertical or crop-safe framing for 9:16 output",
    "not repeated elsewhere in this same video",
    "not generic filler unrelated to the specific claim",
    "no financial-market or lifestyle-cliché imagery",
]


def direct_scene_visual_source(
    channel: str,
    purpose: str,
    topic_id: str,
    has_real_graphic_template: bool,
) -> VisualSourceStrategy:
    """
    The Director: decides, per scene, which real source(s) should supply
    its visual — never forcing every scene in a video to the same source
    type. Scoped to Finance's real counter-graphic topics for the
    source-diversity logic described in docs/v2/VISUAL_SOURCING_POLICY.md;
    every other case (non-Finance channels, Finance topics without a real
    template) keeps the existing free_footage-only behavior, formalized
    into a VisualSourceStrategy for consistent reporting rather than left
    as an implicit default.
    """
    _ATMOSPHERIC_JUSTIFICATION = (
        "cloud motion conveys passage of time/gradual accumulation underneath the "
        "compounding numbers — never itself the evidence, the counter is"
    )

    if channel == "finance" and has_real_graphic_template and purpose == "proof":
        # Attention-architecture pass: the counter remains the explanatory
        # content (primary_source unchanged), but now layers over subtle
        # atmospheric footage rather than a flat background — "graphics
        # teach, footage sustains visual life," per the editorial
        # direction. hybrid_enabled describes this SECOND, background
        # layer; it is orthogonal to primary_source, which still names
        # what supplies the actual taught content.
        return VisualSourceStrategy(
            scene_purpose=purpose,
            primary_source="motion_graphics",
            secondary_source=None,
            fallback_source=None,
            search_intent=(
                "primary content is the generated calculation itself (n/a to search); "
                "search_queries/exclusions below describe the atmospheric BACKGROUND "
                "layer search only, same quality bar as any other free-footage scene"
            ),
            search_queries=list(_PROOF_ATMOSPHERIC_QUERIES),
            exclusions=list(FINANCE_GROWTH_EXCLUDED_TERMS),
            ranking_criteria=["mathematical correctness", "text-safe layout (caption-zone clearance)"],
            cache_policy="atmospheric background cached by visual_archetype, capped at 2 reuses / 30 days — see live_generation.py",
            hybrid_enabled=True,
            secondary_visual_mode="ATMOSPHERIC_FOOTAGE",
            conceptual_justification=_ATMOSPHERIC_JUSTIFICATION,
            background_motion_requirement="SUBTLE_CONTINUOUS",
            protected_text_region="CENTER",
            caption_density="LOW",
            maximum_duration_seconds=13.0,
            transition_in="HARD_CUT",
            transition_out="VISUAL_RESET",
        )

    if channel == "finance" and has_real_graphic_template and purpose == "hook":
        # Editorial direction: generic cloud/time-lapse footage alone does
        # not create curiosity, but a graphic alone is visually dull — the
        # stacking numeric reveal (finance_graphics.py's
        # render_hook_reveal_clip) now layers over the SAME kind of
        # atmospheric footage as proof (distinct file/crop enforced at
        # asset-resolution time in live_generation.py, not here), giving
        # both cognitive tension (the numbers) and visual motion (the
        # footage) from the first frame.
        return VisualSourceStrategy(
            scene_purpose=purpose,
            primary_source="motion_graphics",
            secondary_source=None,
            fallback_source=None,
            search_intent=(
                "primary content is the topic's own headline numbers (n/a to search); "
                "search_queries/exclusions below describe the atmospheric BACKGROUND "
                "layer search only, same quality bar as any other free-footage scene"
            ),
            search_queries=list(_HOOK_ATMOSPHERIC_QUERIES),
            exclusions=list(FINANCE_GROWTH_EXCLUDED_TERMS),
            ranking_criteria=["states the premise's real numbers", "no fabricated/rounded values"],
            cache_policy="atmospheric background cached by visual_archetype, capped at 2 reuses / 30 days — see live_generation.py",
            hybrid_enabled=True,
            secondary_visual_mode="ATMOSPHERIC_FOOTAGE",
            conceptual_justification=_ATMOSPHERIC_JUSTIFICATION,
            background_motion_requirement="SUBTLE_CONTINUOUS",
            protected_text_region="CENTER",
            caption_density="LOW",
            maximum_duration_seconds=4.0,
            transition_in="HARD_CUT",
            transition_out="HARD_CUT",
        )

    if channel == "finance" and has_real_graphic_template and purpose == "reset":
        # Attention reset after the dense proof scene: pure footage, no
        # text at all — the perceptual breath the attention-rhythm rules
        # call for. Shares _RESET_EXPLANATION_QUERIES with explanation (a
        # genuinely different visual category from hook/proof's calendar/
        # clock motifs — editorial direction: an "attention reset" that
        # returns to the same visual environment proof just used isn't a
        # real reset), never itself hybrid. secondary_source=
        # "motion_graphics" (not fallback_source) is deliberate — it's
        # what live_generation.py's main loop actually checks to route
        # through the footage-search-with-graphic-fallback path
        # (search_footage_with_provenance + explicit logged fallback),
        # not the older plain fetch_footage_fn path.
        return VisualSourceStrategy(
            scene_purpose=purpose,
            primary_source="free_footage",
            secondary_source="motion_graphics",
            fallback_source=None,
            search_intent="a brief, text-free visual breath after a dense teaching scene — motion continuity, not new information",
            search_queries=list(_RESET_EXPLANATION_QUERIES),
            exclusions=list(FINANCE_GROWTH_EXCLUDED_TERMS),
            ranking_criteria=list(_RANKING_CRITERIA_FREE_FOOTAGE),
            cache_policy="not cached — fetched fresh per generation; no cross-video reuse tracking implemented yet",
            caption_density="LOW",
            maximum_duration_seconds=3.0,
            transition_in="HARD_CUT",
            transition_out="HARD_CUT",
        )

    if channel == "finance" and has_real_graphic_template and purpose == "payoff":
        # Editorial direction (review of the 2026-07-14 validation
        # render, item 8): a bare number on a vacant black frame reads as
        # visually dead at the reel's culmination. Now hybrid — a
        # darkened continuation of the proof scene's atmospheric footage
        # (same query pool; live_generation.py's distinctness enforcement
        # naturally resolves a different file if proof's is already used
        # elsewhere in this video) under the darkest overlay of any
        # hybrid scene, so the balance stays the single dominant element
        # while the frame is no longer flat/empty.
        return VisualSourceStrategy(
            scene_purpose=purpose,
            primary_source="motion_graphics",
            secondary_source=None,
            fallback_source=None,
            search_intent=(
                "primary content is the final computed value, presented with maximum "
                "hierarchy (n/a to search); search_queries/exclusions below describe "
                "the atmospheric BACKGROUND layer search only"
            ),
            search_queries=list(_PROOF_ATMOSPHERIC_QUERIES),
            exclusions=list(FINANCE_GROWTH_EXCLUDED_TERMS),
            ranking_criteria=["largest/highest-contrast presentation of the final value", "no competing visual elements"],
            cache_policy="atmospheric background cached by visual_archetype, capped at 2 reuses / 30 days — see live_generation.py",
            hybrid_enabled=True,
            secondary_visual_mode="ATMOSPHERIC_FOOTAGE",
            conceptual_justification=(
                "a darkened continuation of the same time-passage footage proof used — "
                "the payoff is the culmination of the same idea, not a new visual, so the "
                "frame is never visually vacant even though the number stays dominant"
            ),
            background_motion_requirement="SUBTLE_CONTINUOUS",
            protected_text_region="CENTER",
            caption_density="LOW",
            maximum_duration_seconds=4.0,
            transition_in="HARD_CUT",
            transition_out=None,
        )

    if channel == "finance" and has_real_graphic_template and purpose == "brand_close":
        # Restrained branded close — item 9's CTA beat. Deliberately not
        # hybrid: a text-only end card, no new footage search, no
        # competing visual right after payoff's culmination — "no
        # overselling, natural continuation of the reel."
        return VisualSourceStrategy(
            scene_purpose=purpose,
            primary_source="motion_graphics",
            secondary_source=None,
            fallback_source=None,
            search_intent="n/a — a restrained, text-only branded close card, no footage search",
            ranking_criteria=["restrained, no overselling", "natural continuation of the reel"],
            cache_policy="not applicable — rendered fresh each time, no real data to cache",
            caption_density="LOW",
            maximum_duration_seconds=2.5,
            transition_in="HARD_CUT",
            transition_out=None,
        )

    if channel == "finance" and has_real_graphic_template and purpose == "explanation" and topic_id == "se_how_banks_make_money":
        # NDCH Proof Engine System Explanation final defect correction
        # mission (2026-07-21): this topic's explanation beat previously
        # fell through to the generic free_footage branch below, which
        # surfaced a real, confirmed defect — a flat-lay of notebooks with
        # visible handwritten text ("WORK WORK WORK," "Sleep!!! Eat Relax
        # SPA Sleep") that both the "blank"/"minimalist" query framing and
        # the non-OCR text-presence heuristic failed to catch. Rather than
        # try to perfectly filter arbitrary third-party stock footage,
        # this eliminates the risk at its root for this specific topic:
        # no footage search happens for this beat at all — a designed
        # graphic (finance_graphics.flow_diagram_explanation_stages_for_topic)
        # carries the cost/loss qualification content instead. Every other
        # topic's explanation beat is untouched (falls through to the
        # generic free_footage branch immediately below, unchanged).
        return VisualSourceStrategy(
            scene_purpose=purpose,
            primary_source="motion_graphics",
            secondary_source=None,
            fallback_source=None,
            search_intent=(
                "n/a — a designed graphic (gross spread minus operating costs and loan "
                "losses) replaces stock footage for this beat, eliminating text-bearing-"
                "footage risk at its root rather than filtering arbitrary third-party clips"
            ),
            ranking_criteria=["no fabricated net-profit number", "no external footage required"],
            cache_policy="not applicable — rendered fresh each time, no real data to cache",
            caption_density="LOW",
        )

    if channel == "finance" and has_real_graphic_template:
        # explanation beat: real free footage for human/temporal context,
        # falling back to reusing the real counter graphic (never a
        # generic/unrelated substitute) if footage search comes up empty
        # or every candidate gets excluded.
        return VisualSourceStrategy(
            scene_purpose=purpose,
            primary_source="free_footage",
            secondary_source="motion_graphics",
            fallback_source=None,
            search_intent=(
                "convey time, repetition, patience, gradual accumulation, or "
                "long-term construction — human/temporal context around the "
                "generated calculation, never a substitute for it"
            ),
            search_queries=list(_RESET_EXPLANATION_QUERIES),
            exclusions=list(FINANCE_GROWTH_EXCLUDED_TERMS),
            ranking_criteria=list(_RANKING_CRITERIA_FREE_FOOTAGE),
            cache_policy="not cached — fetched fresh per generation; no cross-video reuse tracking implemented yet",
            caption_density="MEDIUM",
        )

    # Every other case: unchanged default (matches this pipeline's existing
    # behavior for Tech/Luxury and for Finance topics with no real
    # graphic template yet) — free footage only, no motion-graphics
    # fallback since none exists for this topic.
    return VisualSourceStrategy(
        scene_purpose=purpose,
        primary_source="free_footage",
        secondary_source=None,
        fallback_source=None,
        search_intent=f"visually relevant footage for this {channel} scene's subject",
        ranking_criteria=list(_RANKING_CRITERIA_FREE_FOOTAGE),
    )
