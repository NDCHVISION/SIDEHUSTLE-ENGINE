"""
youtube/v2/evidence.py
Evidence Engine — validates claims before a script is written, per channel.

Finance validation is real, deterministic arithmetic (no LLM call needed to
CHECK a number, only to generate the initial claim). Tech and Luxury
validation are structural (citation/demonstration-requirement checks) since
those claims are about the real world, not computable in isolation.

See docs/v2/EVIDENCE_ENGINE_SPEC.md.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal, Optional

# ---------------------------------------------------------------------------
# Finance: real calculators
# ---------------------------------------------------------------------------

def compound_growth(
    monthly_contribution: float,
    annual_rate: float,
    years: float,
    monthly: bool = True,
    starting_balance: float = 0.0,
) -> float:
    """
    Future value of a recurring contribution plus a starting balance,
    compounded monthly. Standard annuity-due-adjacent future-value formula.
    """
    if annual_rate == 0:
        return starting_balance + monthly_contribution * 12 * years
    periods = int(years * 12) if monthly else int(years)
    rate_per_period = annual_rate / 12 if monthly else annual_rate

    fv_contributions = monthly_contribution * (((1 + rate_per_period) ** periods - 1) / rate_per_period)
    fv_starting = starting_balance * (1 + rate_per_period) ** periods
    return fv_contributions + fv_starting


def loan_payment(principal: float, annual_rate: float, years: float) -> float:
    """Standard fixed-rate amortizing loan monthly payment."""
    n = years * 12
    if annual_rate == 0:
        return principal / n
    r = annual_rate / 12
    return principal * (r * (1 + r) ** n) / ((1 + r) ** n - 1)


def total_interest_paid(principal: float, annual_rate: float, years: float) -> float:
    payment = loan_payment(principal, annual_rate, years)
    return payment * years * 12 - principal


def percentage_difference(a: float, b: float) -> float:
    """How much bigger/smaller b is than a, as a percentage."""
    if a == 0:
        raise ValueError("percentage_difference: base value cannot be zero")
    return ((b - a) / a) * 100


def time_to_reach_target(
    monthly_contribution: float,
    annual_rate: float,
    target: float,
    starting_balance: float = 0.0,
    max_years: float = 100,
) -> Optional[float]:
    """Years needed to reach a target balance, via simulation (simple, robust, testable)."""
    balance = starting_balance
    monthly_rate = annual_rate / 12
    months = 0
    max_months = int(max_years * 12)
    while balance < target and months < max_months:
        balance = balance * (1 + monthly_rate) + monthly_contribution
        months += 1
    if balance < target:
        return None  # never reached within max_years
    return months / 12


@dataclass
class CalculationCheck:
    claim_description: str
    claimed_value: float
    computed_value: float
    tolerance_pct: float
    passed: bool
    difference_pct: float


def check_calculation(
    claim_description: str,
    claimed_value: float,
    computed_value: float,
    tolerance_pct: float = 2.0,
) -> CalculationCheck:
    """
    Compares a script's claimed number against an actually-computed value.
    A script rounds "$52,093.17" to "about $52,000" for readability — the
    tolerance exists for that, not to wave through genuinely wrong numbers.
    """
    if computed_value == 0:
        diff_pct = 0.0 if claimed_value == 0 else float("inf")
    else:
        diff_pct = abs((claimed_value - computed_value) / computed_value) * 100
    return CalculationCheck(
        claim_description=claim_description,
        claimed_value=claimed_value,
        computed_value=computed_value,
        tolerance_pct=tolerance_pct,
        passed=diff_pct <= tolerance_pct,
        difference_pct=round(diff_pct, 3),
    )


# ---------------------------------------------------------------------------
# Anti-fabrication scanner (all channels)
# ---------------------------------------------------------------------------

OVERCLAIM_PATTERNS: dict[str, re.Pattern] = {
    "financial_guarantee": re.compile(
        r"\b(guaranteed?|risk[- ]free|can'?t lose|always works|never fails|"
        r"100% (safe|guaranteed)|will definitely)\b", re.IGNORECASE,
    ),
    "medical_claim": re.compile(
        r"\b(cures?|treats? \w+ disease|medically proven|doctors? hate this)\b", re.IGNORECASE,
    ),
    "legal_claim": re.compile(
        r"\b(legally required|it'?s illegal (not )?to|you (must|have to) by law)\b", re.IGNORECASE,
    ),
    "unsupported_superlative": re.compile(
        r"\b(the (best|only|#1|number one) (way|method|tool|investment) (in the world|ever|period))\b",
        re.IGNORECASE,
    ),
}


@dataclass
class OverclaimFlag:
    category: str
    matched_text: str
    span: tuple[int, int]


def scan_for_overclaims(script_text: str) -> list[OverclaimFlag]:
    """
    Static pre-filter for the guardrail-#: prohibited fabrication categories
    (financial guarantees, medical claims, legal claims, unsupported
    superlatives). Flags for MANDATORY human review even if the rest of the
    Quality Gate would otherwise pass — cheap to run before any generation
    cost is spent downstream.
    """
    flags: list[OverclaimFlag] = []
    for category, pattern in OVERCLAIM_PATTERNS.items():
        for match in pattern.finditer(script_text):
            flags.append(OverclaimFlag(category=category, matched_text=match.group(0), span=match.span()))
    return flags


# ---------------------------------------------------------------------------
# Evidence brief (LLM-generated central question/claim; structure only here)
# ---------------------------------------------------------------------------

SourceQuality = Literal["computed", "verifiable_public_fact", "unverified", "insufficient"]


@dataclass
class EvidenceItem:
    text: str
    source: Optional[str] = None
    source_quality: SourceQuality = "unverified"


@dataclass
class EvidenceBrief:
    video_id: str
    channel: str
    central_question: str
    core_claim: str
    evidence_required: list[str] = field(default_factory=list)
    evidence_found: list[EvidenceItem] = field(default_factory=list)
    calculation_checks: list[CalculationCheck] = field(default_factory=list)
    demonstration_requirements: list[str] = field(default_factory=list)
    uncertainty: list[str] = field(default_factory=list)
    overclaim_flags: list[OverclaimFlag] = field(default_factory=list)
    validation_status: Literal["passed", "revise_required", "refused"] = "revise_required"
    validation_notes: str = ""


def validate_finance_brief(brief: EvidenceBrief) -> EvidenceBrief:
    """A Finance brief passes only if every attached calculation check passed
    and there are no overclaim flags. Any failed calculation refuses the
    video outright — 'must refuse or revise unsupported content' is not
    optional for numeric claims that are objectively checkable."""
    failed = [c for c in brief.calculation_checks if not c.passed]
    if failed:
        brief.validation_status = "refused"
        brief.validation_notes = (
            f"{len(failed)} calculation(s) failed verification: "
            + "; ".join(f"{c.claim_description} claimed {c.claimed_value}, computed {c.computed_value}" for c in failed)
        )
        return brief
    if brief.overclaim_flags:
        brief.validation_status = "revise_required"
        brief.validation_notes = f"{len(brief.overclaim_flags)} overclaim pattern(s) detected — human review required."
        return brief
    if not brief.calculation_checks:
        brief.validation_status = "revise_required"
        brief.validation_notes = "Finance video with zero attached calculation checks — evidence_type=calculation requires at least one."
        return brief
    brief.validation_status = "passed"
    brief.validation_notes = f"{len(brief.calculation_checks)} calculation(s) verified within tolerance."
    return brief


def validate_luxury_brief(brief: EvidenceBrief) -> EvidenceBrief:
    """A Luxury brief passes only if every hard-number claim in evidence_found
    carries a source; purely descriptive/subjective items may stay unverified."""
    unsourced_hard_claims = [
        item for item in brief.evidence_found
        if item.source_quality == "unverified" and re.search(r"\$[\d,]+|\d{4}\b|\d+%", item.text)
    ]
    if unsourced_hard_claims:
        brief.validation_status = "revise_required"
        brief.validation_notes = (
            f"{len(unsourced_hard_claims)} numeric/date claim(s) with no source: "
            + "; ".join(i.text for i in unsourced_hard_claims)
        )
        return brief
    if brief.overclaim_flags:
        brief.validation_status = "revise_required"
        brief.validation_notes = f"{len(brief.overclaim_flags)} overclaim pattern(s) detected — human review required."
        return brief
    brief.validation_status = "passed"
    brief.validation_notes = "All numeric/date claims sourced."
    return brief


def validate_tech_brief(brief: EvidenceBrief) -> EvidenceBrief:
    """A Tech brief passes only if it has at least one concrete demonstration
    requirement — 'claims without demonstrations' is explicitly prohibited."""
    if not brief.demonstration_requirements:
        brief.validation_status = "revise_required"
        brief.validation_notes = "No demonstration_requirements attached — Tech claims require a specific input/output to show."
        return brief
    if brief.overclaim_flags:
        brief.validation_status = "revise_required"
        brief.validation_notes = f"{len(brief.overclaim_flags)} overclaim pattern(s) detected — human review required."
        return brief
    brief.validation_status = "passed"
    brief.validation_notes = f"{len(brief.demonstration_requirements)} demonstration requirement(s) attached."
    return brief


VALIDATORS = {
    "finance": validate_finance_brief,
    "tech": validate_tech_brief,
    "luxury": validate_luxury_brief,
}


def validate_brief(brief: EvidenceBrief) -> EvidenceBrief:
    validator = VALIDATORS.get(brief.channel)
    if validator is None:
        raise ValueError(f"No evidence validator registered for channel={brief.channel!r}")
    return validator(brief)
