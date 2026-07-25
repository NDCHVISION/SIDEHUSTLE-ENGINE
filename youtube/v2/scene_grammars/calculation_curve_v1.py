"""
youtube/v2/scene_grammars/calculation_curve_v1.py

Machine-readable companion to docs/v2/finance_production/
CALCULATION_SECOND_GRAMMAR.md (NDCH Finance exemplar-promotion mission).
Encodes the Calculation family's second scene grammar — Cumulative Curve
+ Threshold/Payoff Marker — as an importable, introspectable structure,
following the same convention as youtube/v2/templates/finance_master_v1.py
and finance_proof_architecture.py.

This is a config/documentation module, not a renderer — the actual
rendering code is youtube/v2/finance_graphics.py's
render_curve_threshold_clip() (kept alongside every other render_*
function for a single source of truth on rendering, per that module's
own convention). This module answers "is this topic eligible, and what
does a valid config look like" — not "how do I draw it."
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


GRAMMAR_ID = "calculation_curve_v1"
GRAMMAR_LABEL = "Cumulative Curve + Threshold/Payoff Marker"
PROOF_FAMILY = "calculation"

# The original, locked Calculation grammar this one sits alongside —
# never replaces. Both remain valid; eligibility rules below decide which
# fits a given topic.
SIBLING_GRAMMAR_ID = "calculation_equation_v1"  # render_counter_clip's stacked-equation shell


@dataclass
class CurveThresholdConfig:
    """One topic's configuration for this grammar — plain data, no
    topic_id branch anywhere in the renderer that consumes this."""

    label: str
    values: list[float]
    time_labels: list[float]
    threshold_index: Optional[int] = None
    threshold_label: str = ""
    prefix: str = "$"
    suffix: str = ""
    decimals: int = 0
    series_direction: str = "unspecified"  # "increasing" | "decreasing" | "unspecified" — documentation only, not enforced by the renderer (which auto-scales from real data either way)

    def validate(self) -> list[str]:
        """Returns a list of problems (empty = valid) — mirrors the same
        checks render_curve_threshold_clip() itself enforces at render
        time, so a topic contract can be validated before spending any
        render cost."""
        problems = []
        if not self.values or not self.time_labels:
            problems.append("values and time_labels must both be non-empty")
        elif len(self.values) != len(self.time_labels):
            problems.append(f"values ({len(self.values)}) and time_labels ({len(self.time_labels)}) must be equal length")
        if self.threshold_index is not None and self.values:
            if not (0 <= self.threshold_index < len(self.values)):
                problems.append(f"threshold_index {self.threshold_index} out of range for {len(self.values)} values")
            if self.threshold_index is not None and not self.threshold_label:
                problems.append("threshold_index is set but threshold_label is empty — a marker with no label is not meaningful")
        return problems


@dataclass
class EligibilityRule:
    description: str
    check: str  # human-readable check description (not executable — a documentation/review aid, matching finance_proof_architecture.py's descriptive-not-executable convention)


ELIGIBILITY_RULES: list[EligibilityRule] = [
    EligibilityRule(
        "Topic's core proof is a value that changes over time or over a sequence of steps",
        "If the topic is a single static ratio/comparison with no meaningful path between two points, prefer the original equation grammar or Decision Comparison instead.",
    ),
    EligibilityRule(
        "A specific, real index in the series is more meaningful than the endpoint alone",
        "If nothing about the topic warrants a marker partway through the series, threshold_index=None is valid, but if EVERY topic assigned to this grammar has no marker, reconsider whether the original grammar would serve as well.",
    ),
    EligibilityRule(
        "The series has at least 2 points",
        "A single value has no path to show — use the original equation grammar's single-value counter mode instead.",
    ),
]


# Topics from the audited universe (youtube/v2/config/finance_topic_universe.json)
# confirmed to fit this grammar without forcing — populated during the
# exemplar-promotion mission's validation phase, not exhaustive of every
# future Calculation topic.
VALIDATED_TOPICS = [
    "calc_mortgage_amortization",
    "calc_emergency_fund_runway",
    "calc_debt_payoff_timeline",
]

# Topics flagged in the module-gap analysis (docs/v2/finance_scale/
# FINANCE_MODULE_GAP_ANALYSIS.md) as likely future fits, not yet validated
# with a real storyboard/preview in this pass.
LIKELY_FUTURE_FITS = [
    "calc_breakeven_savings_target",
    "calc_capital_gains_holding_period",
]

CAPTION_SAFE_ZONE = {
    "chart_horizontal_bounds_fraction": (0.10, 0.90),  # matches render_decision_comparison_clip's chart_rect, itself tuned against captions.py's documented safe-zone assumption
    "chart_vertical_bounds_fraction": (0.22, 0.54),  # chart_top=0.22*height, chart_height=0.32*height
    "label_vertical_position_fraction": 0.06,
    "value_vertical_position_fraction": 0.10,
}

FALLBACK_BEHAVIOR = (
    "threshold_index=None renders the series with no marker at all — never infers or "
    "fakes a milestone that isn't in the real data, matching render_decision_comparison_"
    "clip's existing breakeven_year=None contract."
)

ERROR_STATES = (
    "FinanceGraphicsError raised (never a silent fallback / blank clip) for: "
    "non-positive duration; empty or mismatched-length values/time_labels; "
    "threshold_index outside the valid range for the given values."
)

SEMANTIC_LABELING_RULES = (
    "Series color is Bone White (_COMPARISON_OTHER_COLOR) before the threshold index, "
    "Telemetry Gold (_COMPARISON_WINNER_COLOR) from the threshold index onward — reuses "
    "the existing Finance color language (gold = payoff/positive milestone reached) "
    "rather than inventing a new rule. The current headline value (top of frame) is "
    "always shown in Telemetry Gold regardless of threshold state, matching the "
    "existing grammar's headline-number treatment."
)
