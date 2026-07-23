"""
youtube/v2/scene_grammars/decision_comparison_condition_map_v1.py

Machine-readable companion to docs/v2/finance_production/
DECISION_COMPARISON_SECOND_GRAMMAR.md (NDCH Finance exemplar-promotion
mission). Encodes the Decision Comparison family's second scene grammar
— Better-When Condition Map — as an importable, introspectable
structure, following the same convention as calculation_curve_v1.py.

Rendering code lives in youtube/v2/finance_graphics.py's
render_condition_map_clip() — this module answers "is this topic
eligible, and what does a valid config look like."
"""

from __future__ import annotations

from dataclasses import dataclass


GRAMMAR_ID = "decision_comparison_condition_map_v1"
GRAMMAR_LABEL = "Better-When Condition Map"
PROOF_FAMILY = "decision_comparison"

SIBLING_GRAMMAR_ID = "decision_comparison_cumulative_line_v1"  # render_decision_comparison_clip's cumulative-cost-line-plus-breakeven-marker shell


@dataclass
class ConditionMapConfig:
    option_a_label: str
    option_b_label: str
    conditions: list[dict]  # [{"condition": str, "winner": "a"|"b"|"depends"}, ...]
    conclusion: str = ""

    def validate(self) -> list[str]:
        problems = []
        if not self.conditions:
            problems.append("conditions must be non-empty")
        for c in self.conditions:
            if "condition" not in c or "winner" not in c:
                problems.append(f"condition entry missing required keys: {c!r}")
            elif c["winner"] not in ("a", "b", "depends"):
                problems.append(f"invalid winner {c['winner']!r} — must be 'a', 'b', or 'depends'")
        if len(self.conditions) < 2:
            problems.append("fewer than 2 conditions — prefer the original cumulative-line grammar for a single-factor comparison")
        return problems


@dataclass
class EligibilityRule:
    description: str
    check: str


ELIGIBILITY_RULES: list[EligibilityRule] = [
    EligibilityRule(
        "The topic's real answer is conditional, not a clean numeric crossover",
        "If the topic has a genuine, computable breakeven point over time, prefer the original cumulative-line grammar instead — it shows the actual numbers, which this grammar deliberately does not.",
    ),
    EligibilityRule(
        "At least 2 distinct, real conditions exist that change the answer",
        "A single-condition 'comparison' is really just a fact statement — use render_hook_reveal_clip directly instead of this grammar.",
    ),
    EligibilityRule(
        "Neither option should be forced to 'win' every condition",
        "If a real topic's condition_map genuinely has one option winning every single row, reconsider whether Decision Comparison is even the right proof family for it — a topic with no real tradeoff may not need a comparison at all.",
    ),
]

VALIDATED_TOPICS = [
    "dc_15yr_vs_30yr_mortgage",
    "dc_avalanche_vs_snowball",
    "dc_high_deductible_vs_low_deductible",
]

LIKELY_FUTURE_FITS = [
    "dc_credit_union_vs_bank",
    "dc_w2_vs_1099",
    "dc_fixed_vs_variable_rate",
    "dc_roth_vs_traditional",
]

CAPTION_SAFE_ZONE = {
    "rows_vertical_start_fraction": 0.16,
    "row_height_fraction": 0.09,
    "conclusion_box_bottom_bound_fraction": 0.85,  # rows_start + n_conditions*row_height + conclusion box must stay above this to avoid the lower caption safe zone; a topic with more than ~5 conditions needs a smaller row_font or fewer rows
}

FALLBACK_BEHAVIOR = (
    "conclusion='' (empty string) draws no synthesis box at all — never fabricates a "
    "'depends on' summary that wasn't actually supplied, matching every other grammar's "
    "optional-marker convention (threshold_index=None, breakeven_year=None)."
)

ERROR_STATES = (
    "FinanceGraphicsError raised (never a silent fallback) for: non-positive duration; "
    "empty conditions list; a condition missing 'condition' or 'winner' keys; an invalid "
    "winner value outside {'a', 'b', 'depends'}."
)

SEMANTIC_LABELING_RULES = (
    "Winner rows render in Telemetry Gold (matching every other 'favored option' treatment "
    "in the Finance visual identity). 'Depends' rows render in a distinct neutral gray — "
    "never Bone White (which would read as 'no answer given' rather than 'genuinely "
    "conditional') and never a literal red/green pair for either option, per the mission's "
    "explicit anti-bias requirement (verified by a test asserting no red-family pixel "
    "appears in any rendered frame)."
)
