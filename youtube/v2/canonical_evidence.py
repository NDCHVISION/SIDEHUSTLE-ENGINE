"""
youtube/v2/canonical_evidence.py
Canonical Evidence Contract — the single source of truth every Finance
video's script, captions, graphics, title, and description must agree
with (NDCH Finance V2 Canonical Evidence Contract mission).

Confirmed defect this module exists to prevent: in the dc_rent_vs_buy_breakeven
pilot render, the graphic correctly showed "BREAK-EVEN: YEAR 12" while the
narration said "7 to 10 years" and invented an unrelated "$50,000/$60,000"
example — because the script generator was only ever given a loose topic
description (see live_generation.py's ScriptPrompt.evidence_summary, which
had never been set for ANY Finance topic), leaving the LLM to invent
plausible-sounding numbers wherever the topic text itself didn't already
state them.

Every field here is built directly from evidence.py's real computed values
(via finance_graphics.py's *_spec_for_topic() functions) — never a
paraphrase, never independently re-derived. build_canonical_evidence_contract()
follows the same "return None, never fabricate" contract as
counter_spec_for_topic()/comparison_spec_for_topic().
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional, Union

SCHEMA_VERSION = "1.0"

Number = Union[int, float]


@dataclass
class CanonicalEvidenceContract:
    schema_version: str
    topic_id: str
    channel: str
    proof_family: str
    evidence_type: str
    assumptions: dict[str, Number]
    canonical_values: dict[str, Number]
    computed_results: dict[str, Number]
    exact_claims: list[str]
    allowed_rounded_claims: list[str]
    allowed_language: list[str]
    prohibited_claims: list[str]
    required_qualifiers: list[str]
    uncertainty_notes: list[str] = field(default_factory=list)
    source_references: list[str] = field(default_factory=list)
    calculation_trace: list[str] = field(default_factory=list)
    generated_at: str = ""
    evidence_version: int = 1
    evidence_hash: str = ""  # always set via compute_evidence_hash(), never hand-authored

    def research_brief_text(self) -> str:
        """
        Renders this contract into the exact text passed as
        ScriptPrompt.evidence_summary — generate_script.py's
        `_build_user_prompt()` already labels this section "RESEARCH BRIEF
        (use these facts — they make the script authoritative)"; this is
        what actually populates it with real, computed numbers for the
        first time, for any Finance topic.
        """
        lines = [
            "CANONICAL FACTS — use ONLY the numbers below. "
            "Do not invent any other number, year, percentage, or dollar amount.",
            "",
            "Assumptions (state these naturally somewhere in the script):",
        ]
        for k, v in self.assumptions.items():
            lines.append(f"  - {k}: {v}")
        lines.append("")
        lines.append("Computed results (the ONLY numbers you may cite):")
        for k, v in self.computed_results.items():
            lines.append(f"  - {k}: {v}")
        lines.append("")
        lines.append("Exact claims you may state, in your own words:")
        for c in self.exact_claims:
            lines.append(f"  - {c}")
        if self.allowed_rounded_claims:
            lines.append("")
            lines.append("Allowed rounded phrasings (same meaning, rounder numbers):")
            for c in self.allowed_rounded_claims:
                lines.append(f"  - {c}")
        lines.append("")
        lines.append("You MUST include, in your own words, a qualifier stating:")
        for q in self.required_qualifiers:
            lines.append(f"  - {q}")
        if self.prohibited_claims:
            lines.append("")
            lines.append("You must NEVER say any of the following (or anything with equivalent meaning):")
            for c in self.prohibited_claims:
                lines.append(f"  - {c}")
        return "\n".join(lines)


def compute_evidence_hash(contract: CanonicalEvidenceContract) -> str:
    """
    Deterministic hash over the contract's factual content — excludes
    generated_at (a timestamp, not a fact) and evidence_hash itself (would
    be circular). Lets any downstream consumer (review package, Quality
    Gate) verify the exact evidence version a video was built from,
    without re-running the underlying calculation.
    """
    payload = {
        "schema_version": contract.schema_version,
        "topic_id": contract.topic_id,
        "channel": contract.channel,
        "proof_family": contract.proof_family,
        "evidence_type": contract.evidence_type,
        "assumptions": contract.assumptions,
        "canonical_values": contract.canonical_values,
        "computed_results": contract.computed_results,
        "exact_claims": contract.exact_claims,
        "allowed_rounded_claims": contract.allowed_rounded_claims,
        "prohibited_claims": contract.prohibited_claims,
        "required_qualifiers": contract.required_qualifiers,
        "evidence_version": contract.evidence_version,
    }
    blob = json.dumps(payload, sort_keys=True, default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def build_canonical_evidence_contract(topic_id: str, channel: str = "finance") -> Optional[CanonicalEvidenceContract]:
    """
    Returns the real canonical evidence contract for topics this module
    has one for, or None for anything else — never a fabricated contract
    for a topic without real backing evidence.
    """
    from v2.finance_graphics import (
        comparison_spec_for_topic,
        condition_map_spec_for_topic,
        counter_spec_for_topic,
        curve_threshold_spec_for_topic,
    )

    if topic_id in ("calc_mortgage_amortization", "calc_emergency_fund_runway", "calc_debt_payoff_timeline"):
        # NDCH Finance exemplar-promotion mission — Calculation's second
        # grammar (curve_threshold_spec_for_topic) topics. Real
        # evidence.py math throughout (remaining_loan_balance for the
        # mortgage/debt topics, plain arithmetic for the fund-depletion
        # topic) via the same spec function the renderer itself consumes,
        # never independently re-derived.
        spec = curve_threshold_spec_for_topic(topic_id)
        if spec is None:
            return None
        start_value = spec["values"][0]
        end_value = spec["values"][-1]
        span = spec["time_labels"][-1] - spec["time_labels"][0]

        extra_assumptions_usd: dict[str, float] = {}
        # Keyed on "*_years" specifically so _allowed_year_values() (which
        # matches on the substring "year" in the key name) recognizes it -
        # "span_periods" alone doesn't qualify, and for
        # calc_emergency_fund_runway/calc_debt_payoff_timeline span is in
        # MONTHS, not years, so it must never be exposed under a
        # year-named key. Real GitHub Actions dispatch run (2026-07-25,
        # PR #9) found calc_mortgage_amortization's own exact_claims prose
        # ("over a 30-year term") had no matching structured year value,
        # so a real OpenAI-written script mentioning "year 30" failed
        # evidence alignment even though 30 is the topic's own real,
        # already-used loan_term_years value (see the identical parameter
        # in curve_threshold_spec_for_topic's remaining_loan_balance calls).
        extra_year_assumptions: dict[str, float] = {}
        if topic_id == "calc_mortgage_amortization":
            extra_year_assumptions = {"loan_term_years": 30.0}
            exact_claims = [
                f"A $350,000 mortgage at 6.5% over a 30-year term still has about "
                f"${end_value:,.0f} remaining after {span:.0f} years — amortization front-loads "
                f"interest, so the balance drops slowly at first.",
            ]
            uncertainty_notes = ["Illustrative example: $350,000 principal, 6.5% fixed annual rate, 30-year term."]
        elif topic_id == "calc_emergency_fund_runway":
            extra_assumptions_usd = {"monthly_expense_usd": 3600.0}
            exact_claims = [
                f"An $18,000 emergency fund against $3,600/month in essential expenses provides "
                f"exactly {span:.0f} months of runway.",
            ]
            uncertainty_notes = ["Illustrative example: fixed $3,600/month essential-expense assumption, no income during the period."]
        else:
            extra_year_assumptions = {"loan_term_years": 3.0}
            exact_claims = [
                f"An $8,000 credit-card balance at 22% APR takes the full {span:.0f}-month term "
                f"to reach zero under standard amortizing payments.",
            ]
            uncertainty_notes = ["Illustrative example: $8,000 balance, 22% APR, 3-year amortizing payoff schedule."]

        contract = CanonicalEvidenceContract(
            schema_version=SCHEMA_VERSION, topic_id=topic_id, channel=channel,
            proof_family="calculation", evidence_type="calculation",
            assumptions={"start_value_usd": float(start_value), "span_periods": float(span), **extra_assumptions_usd, **extra_year_assumptions},
            canonical_values={"start_value_usd": float(start_value), "end_value_usd": float(end_value), **extra_assumptions_usd},
            computed_results={"start_value_usd": round(start_value, 2), "end_value_usd": round(end_value, 2), "span_periods": span, **extra_assumptions_usd, **extra_year_assumptions},
            exact_claims=exact_claims,
            allowed_rounded_claims=[f"about ${round(end_value, -2):,.0f}"],
            allowed_language=["under these assumptions", "in this illustrative example"],
            # Real GitHub Actions dispatch (2026-07-25/26, PR #9) found a
            # real false positive: extract_prohibited_claim_hits() does a
            # bare case-insensitive substring match (by design, for exact
            # named phrasings like "bank keeps $490" - see its own
            # docstring), so the bare word "never" here matched the real
            # OpenAI-generated title "Why Your Mortgage Seems
            # Never-Ending" - an ordinary idiom, not an absolute
            # financial claim. Every other topic in this file already
            # avoids bare "always"/"never" for exactly this reason (see
            # dc_15yr_vs_30yr_mortgage's "X is always better than Y" -
            # always embedded in a specific multi-word phrase, never
            # bare). "guaranteed"/"risk-free"/"certain to happen" stay
            # bare since they are not common idiom substrings.
            prohibited_claims=["guaranteed", "risk-free", "certain to happen"],
            required_qualifiers=["results depend on the stated illustrative assumptions"],
            uncertainty_notes=uncertainty_notes,
            source_references=["youtube/v2/evidence.py:remaining_loan_balance"] if topic_id != "calc_emergency_fund_runway" else [],
            calculation_trace=[f"curve_threshold_spec_for_topic({topic_id!r})"],
            generated_at=datetime.now(timezone.utc).isoformat(),
        )
        contract.evidence_hash = compute_evidence_hash(contract)
        return contract

    if topic_id in ("dc_15yr_vs_30yr_mortgage", "dc_avalanche_vs_snowball", "dc_high_deductible_vs_low_deductible"):
        # NDCH Finance exemplar-promotion mission — Decision Comparison's
        # second grammar (condition_map_spec_for_topic) topics. These are
        # deliberately qualitative/conditional claims (per docs/v2/
        # finance_production/DECISION_COMPARISON_SECOND_GRAMMAR.md's own
        # rationale — the whole point of this grammar is topics that
        # don't have a clean numeric crossover) — computed_results is
        # empty by design, not an oversight; exact_claims carries the
        # real editorial conditions instead of a computed number.
        spec = condition_map_spec_for_topic(topic_id)
        if spec is None:
            return None
        # Real GitHub Actions dispatch (2026-08-02) found a real gap: this
        # branch's assumptions/canonical_values/computed_results are all
        # empty by design (see the comment above - these are qualitative,
        # not computed, topics), which means _allowed_dollar_values()
        # recognizes ZERO dollar amounts for these topics. That's correct
        # for topics with no natural illustrative figure, but
        # dc_15yr_vs_30yr_mortgage is directly comparing mortgage TERMS on
        # what is naturally the same loan this whole channel already
        # anchors on ($350,000 - calc_mortgage_amortization,
        # dc_rent_vs_buy_breakeven) - the real OpenAI script reasonably
        # grounded its comparison in that concrete figure, and the
        # contract had no way to recognize it as supported. Reuses the
        # exact, already-established number rather than inventing a new
        # one; the other two condition-map topics (dc_avalanche_vs_snowball,
        # dc_high_deductible_vs_low_deductible) are deliberately left
        # untouched since neither has shown this failure.
        extra_illustrative_usd = {"reference_loan_amount_usd": 350000.0} if topic_id == "dc_15yr_vs_30yr_mortgage" else {}
        contract = CanonicalEvidenceContract(
            schema_version=SCHEMA_VERSION, topic_id=topic_id, channel=channel,
            proof_family="decision_comparison", evidence_type="factual_claim",
            assumptions=dict(extra_illustrative_usd), canonical_values=dict(extra_illustrative_usd), computed_results={},
            exact_claims=[c["condition"] + " -> " + (spec["option_a_label"] if c["winner"] == "a" else spec["option_b_label"] if c["winner"] == "b" else "DEPENDS") for c in spec["conditions"]] + [spec["conclusion"]],
            allowed_rounded_claims=[],
            allowed_language=["depends on", "typically", "generally", "in most cases"],
            prohibited_claims=[
                f"{spec['option_a_label']} is always better than {spec['option_b_label']}",
                f"{spec['option_b_label']} is always better than {spec['option_a_label']}",
                "guaranteed", "risk-free", "certain to happen",
            ],
            required_qualifiers=["the right choice depends on individual circumstances, not a universal answer"],
            uncertainty_notes=["Conditions and winners are editorial judgments about real structural tradeoffs, not computed values."],
            source_references=[],
            calculation_trace=[],
            generated_at=datetime.now(timezone.utc).isoformat(),
        )
        contract.evidence_hash = compute_evidence_hash(contract)
        return contract

    if topic_id == "dc_rent_vs_buy_breakeven":
        spec = comparison_spec_for_topic(topic_id)
        if spec is None:
            return None
        breakeven = spec["breakeven_year"]
        rent_final = spec["option_a_series"][-1]
        buy_final = spec["option_b_series"][-1]

        if breakeven is not None:
            headline_claim = f"Under these assumptions, buying breaks even with renting-and-investing around year {breakeven:.0f}."
            rounded_breakeven_claim = f"breaks even around year {breakeven:.0f}"
        else:
            headline_claim = "Under these assumptions, renting-and-investing stays cheaper than buying across the entire 30-year horizon."
            rounded_breakeven_claim = "never breaks even in this scenario"

        contract = CanonicalEvidenceContract(
            schema_version=SCHEMA_VERSION, topic_id=topic_id, channel=channel,
            proof_family="decision_comparison", evidence_type="calculation",
            assumptions={
                "monthly_rent_usd": 1900, "home_price_usd": 350000, "down_payment_percent": 20,
                "mortgage_rate_percent": 6.5, "loan_term_years": 30, "closing_cost_percent": 3,
                "annual_ownership_cost_percent": 2, "home_appreciation_percent": 3.5,
                "rent_growth_percent": 3.5, "renter_investment_return_percent": 6,
                "modeled_horizon_years": 30,
            },
            canonical_values={"monthly_rent_usd": 1900.0, "home_price_usd": 350000.0},
            computed_results={
                "break_even_year": float(breakeven) if breakeven is not None else -1.0,
                "buy_net_position_usd": round(buy_final, 2),
                "rent_and_invest_net_position_usd": round(rent_final, 2),
            },
            exact_claims=[
                headline_claim,
                f"Over 30 years, the rent-and-invest path costs about ${rent_final:,.0f}.",
                f"Over 30 years, the buy path nets about ${abs(buy_final):,.0f} "
                f"{'in cost' if buy_final >= 0 else 'in net gain'}.",
            ],
            allowed_rounded_claims=[
                rounded_breakeven_claim,
                f"about ${round(rent_final, -3):,.0f}",
                f"about ${round(abs(buy_final), -3):,.0f}",
            ],
            allowed_language=["under these assumptions", "in this scenario", "based on these numbers"],
            prohibited_claims=[
                "buying always wins", "renting is always better", "guaranteed", "risk-free",
                "these returns are guaranteed", "always beats", "never beats", "certain to happen",
            ],
            required_qualifiers=["results depend on the stated assumptions"],
            uncertainty_notes=[spec["assumptions"]],
            source_references=["youtube/v2/evidence.py:rent_vs_buy_breakeven"],
            calculation_trace=[
                "down_payment = home_price * down_payment_pct; loan_principal = home_price - down_payment",
                "monthly_payment = loan_payment(loan_principal, mortgage_rate, loan_term_years)",
                "renter_investment_balance compounds monthly at renter_investment_return_rate, seeded "
                "with the unspent down payment + closing costs, plus any month buy's outflow exceeds rent",
                "net_buy_cost(t) = cumulative cash paid(t) - home_equity(t)",
                "net_rent_cost(t) = cumulative rent paid(t) - renter_investment_balance(t)",
                "breakeven_year = first year net_buy_cost(t) <= net_rent_cost(t)",
            ],
            generated_at=datetime.now(timezone.utc).isoformat(),
        )
        contract.evidence_hash = compute_evidence_hash(contract)
        return contract

    if topic_id == "compound_100mo_20yr":
        spec = counter_spec_for_topic(topic_id)
        if spec is None:
            return None
        contributions = spec["contributions_end_value"]
        growth = spec["end_value"] - contributions

        contract = CanonicalEvidenceContract(
            schema_version=SCHEMA_VERSION, topic_id=topic_id, channel=channel,
            proof_family="calculation", evidence_type="calculation",
            assumptions={"monthly_contribution_usd": 100, "annual_rate_percent": 7, "years": 20},
            canonical_values={"monthly_contribution_usd": 100.0, "annual_rate_percent": 7.0, "years": 20.0},
            computed_results={
                "contributions_usd": round(contributions, 2), "growth_usd": round(growth, 2),
                "final_balance_usd": round(spec["end_value"], 2),
            },
            exact_claims=[
                f"You contributed ${contributions:,.0f}.",
                f"Compounding added ${growth:,.0f}.",
                f"The final balance is ${spec['end_value']:,.0f}.",
            ],
            allowed_rounded_claims=[
                f"about ${round(contributions, -3):,.0f} contributed",
                f"about ${round(growth, -3):,.0f} in growth",
                f"about ${round(spec['end_value'], -3):,.0f} final balance",
            ],
            allowed_language=["under these assumptions", "at this rate"],
            prohibited_claims=["guaranteed", "risk-free", "always", "never fails", "certain to happen"],
            required_qualifiers=["results depend on the stated 7% annual return assumption"],
            uncertainty_notes=["7% annual return is a stated assumption, not a guaranteed market outcome."],
            source_references=["youtube/v2/evidence.py:compound_growth"],
            calculation_trace=[
                "future value of a $100/month contribution compounded monthly at 7%/year for 20 years",
            ],
            generated_at=datetime.now(timezone.utc).isoformat(),
        )
        contract.evidence_hash = compute_evidence_hash(contract)
        return contract

    if topic_id == "se_how_banks_make_money":
        from v2.finance_graphics import flow_diagram_spec_for_topic
        spec = flow_diagram_spec_for_topic(topic_id)
        if spec is None:
            return None

        # NDCH Proof Engine bank-interest pilot CORRECTION mission
        # (2026-07-20): the first version of this contract's exact_claims
        # ("the bank lends $X to borrowers", "the bank keeps the $X spread
        # as revenue") described the traditional one-deposit-to-one-loan
        # multiplier story as if it were a literal description of modern
        # bank lending, and labeled the result as something the bank
        # "keeps" — which reads as final profit. Neither survives real
        # editorial review: deposits are ONE funding source among several,
        # lending happens inside a capital/liquidity/risk/regulatory-
        # constrained system, and the gross interest spread is explicitly
        # NOT the bank's final profit (operating costs, regulation, and
        # loan losses all still apply, none of which this illustrative
        # example computes — so no net-profit number is fabricated here).
        contract = CanonicalEvidenceContract(
            schema_version=SCHEMA_VERSION, topic_id=topic_id, channel=channel,
            proof_family="system_explanation", evidence_type="factual_claim",
            assumptions={
                "deposit_amount_usd": spec["deposit_amount"], "reserve_ratio_percent": 10,
                "deposit_rate_percent": 0.5, "loan_rate_percent": 6,
            },
            canonical_values={"deposit_amount_usd": float(spec["deposit_amount"])},
            computed_results={
                "amount_lent_usd": round(spec["amount_lent"], 2),
                "interest_paid_to_depositor_usd": round(spec["interest_paid_to_depositor"], 2),
                "interest_earned_on_loan_usd": round(spec["interest_earned_on_loan"], 2),
                # Kept for backward compatibility with existing checks that
                # key off "_usd" fields — but gross_interest_spread_usd is
                # now the canonical, correctly-labeled name for this value.
                "bank_revenue_usd": round(spec["bank_revenue"], 2),
                "gross_interest_spread_usd": round(spec["bank_revenue"], 2),
                "spread_percent": spec["spread_pct"],
                "stage_count": spec["stage_count"],
            },
            exact_claims=[
                "Your deposits help fund the bank, but banks do not simply take one person's "
                "deposit and hand it to one borrower — deposits are one source of funding, "
                "combined with other funding and capital, and banks lend under capital, "
                "liquidity, regulatory, and risk constraints.",
                "Banks generally charge borrowers more interest than they pay depositors.",
                f"In this simplified example, ${spec['deposit_amount']:,.0f} at a 0.5% "
                f"depositor rate costs the bank about ${spec['interest_paid_to_depositor']:,.0f} "
                f"in interest, while a ${spec['amount_lent']:,.0f} loan at 6% earns about "
                f"${spec['interest_earned_on_loan']:,.0f} — a gross interest spread of about "
                f"${spec['bank_revenue']:,.0f}.",
                "The gross interest spread is not the bank's final profit — operating costs, "
                "regulation, and loan losses still apply.",
            ],
            allowed_rounded_claims=[
                f"about ${round(spec['amount_lent'], -3):,.0f} lent",
                f"about ${round(spec['bank_revenue'], -1):,.0f} gross interest spread",
            ],
            allowed_language=[
                "under these assumptions", "in this illustrative example", "one source of funding",
                "one major way banks generate revenue", "not the same as final profit",
            ],
            prohibited_claims=[
                "this applies to every bank the same way", "your money is always fully available",
                "guaranteed", "risk-free", "always",
                # The exact distortion this correction mission exists to
                # remove — a bank does not lend one depositor's literal
                # dollars to one borrower.
                "every $10,000 deposit directly becomes a $9,000 loan",
                "the bank takes your exact deposit and lends 90% of it",
                "the bank takes your exact deposit and lends it directly",
                "bank keeps $490", "bank pockets $490", "bank keeps the spread",
                # Deliberately NOT bare "pure profit" — the required
                # qualifier itself correctly says "is not pure profit",
                # and a bare substring match can't tell that negation
                # apart from an affirmative claim. Only the affirmative
                # framings are actually prohibited.
                "is pure profit", "as pure profit", "pure profit for the bank",
                "free money", "guaranteed profit", "the bank makes $490 guaranteed",
                # NDCH Proof Engine System Explanation final defect
                # correction mission (2026-07-21) — named literally in
                # this mission's own prohibited-terms list. Defense in
                # depth alongside extract_direct_transfer_claim_hits()'s
                # structural pattern matching, which catches this whole
                # claim FAMILY (including paraphrases neither list
                # anticipated) rather than only these exact strings.
                "lends out your deposit", "lends 90% of your deposit",
                "takes your money and loans it out",
            ],
            required_qualifiers=[
                "actual rates vary by bank and account type",
                "the spread is not pure profit — banks still absorb operating costs, "
                "regulation, and loan losses",
            ],
            uncertainty_notes=[
                spec["assumptions"],
                "Deposits are one funding source among several (other funding and capital also "
                "fund lending) — not every deposited dollar maps directly to a specific loan.",
                "Gross interest spread is not equivalent to net profit: operating costs, loan "
                "losses, and regulatory/capital requirements all reduce the final amount, and "
                "none of those are computed or claimed by this illustrative example.",
            ],
            source_references=["youtube/v2/evidence.py:bank_lending_spread_example"],
            calculation_trace=[
                "amount_lent = deposit_amount * (1 - reserve_ratio)",
                "interest_paid_to_depositor = deposit_amount * deposit_rate",
                "interest_earned_on_loan = amount_lent * loan_rate",
                "gross_interest_spread = interest_earned_on_loan - interest_paid_to_depositor",
            ],
            generated_at=datetime.now(timezone.utc).isoformat(),
        )
        contract.evidence_hash = compute_evidence_hash(contract)
        return contract

    if topic_id == "se_credit_card_payment_flow":
        # NDCH Finance exemplar-promotion mission — promotes the design-
        # time contract at docs/v2/transformer_validation/
        # se_credit_card_payment_flow/topic_contract.yaml (prohibited_
        # claims/required_qualifiers unchanged from that review) into the
        # live dispatch table. No computed_results: this topic has no
        # illustrative arithmetic (unlike banking's rate-spread example),
        # only qualitative mechanism/timing/fee-allocation facts.
        from v2.finance_graphics import flow_diagram_spec_for_topic
        spec = flow_diagram_spec_for_topic(topic_id)
        if spec is None:
            return None
        contract = CanonicalEvidenceContract(
            schema_version=SCHEMA_VERSION, topic_id=topic_id, channel=channel,
            proof_family="system_explanation", evidence_type="factual_claim",
            assumptions={}, canonical_values={}, computed_results={"stage_count": spec["stage_count"]},
            exact_claims=[
                "A card payment passes through several distinct intermediaries (merchant, "
                "acquiring bank, card network, issuing bank) between authorization and final "
                "settlement — it is not a single instant transfer between the cardholder and "
                "the merchant.",
                "Authorization (the approve/decline decision) is near-instant; settlement "
                "(funds actually reaching the merchant) typically takes 1-3 business days.",
                "The interchange fee is paid by the merchant, not the cardholder directly, "
                "and its exact rate varies by card network, merchant category, and processor "
                "agreement.",
            ],
            allowed_rounded_claims=["about 1-3% interchange fee"],
            allowed_language=["typically", "generally", "in most cases", "varies by"],
            prohibited_claims=[
                "the cardholder is charged the interchange fee directly",
                "payment settles instantly for the merchant",
                "the fee is a fixed, universal rate",
            ],
            required_qualifiers=[
                "rate varies by card network, merchant category, and processor agreement",
                "settlement is not instant even though authorization is",
            ],
            uncertainty_notes=[spec["assumptions"]],
            source_references=["docs/v2/transformer_validation/se_credit_card_payment_flow/evidence_brief.md"],
            calculation_trace=[],
            generated_at=datetime.now(timezone.utc).isoformat(),
        )
        contract.evidence_hash = compute_evidence_hash(contract)
        return contract

    if topic_id == "se_index_fund_tracking":
        # Same promotion rationale as se_credit_card_payment_flow — see
        # docs/v2/transformer_validation/se_index_fund_tracking/
        # topic_contract.yaml for the original design-time review.
        from v2.finance_graphics import flow_diagram_spec_for_topic
        spec = flow_diagram_spec_for_topic(topic_id)
        if spec is None:
            return None
        contract = CanonicalEvidenceContract(
            schema_version=SCHEMA_VERSION, topic_id=topic_id, channel=channel,
            proof_family="system_explanation", evidence_type="factual_claim",
            assumptions={}, canonical_values={}, computed_results={"stage_count": spec["stage_count"]},
            exact_claims=[
                "An index fund does not predict or select winners; it buys the same "
                "constituent companies as its target index, weighted the same way, and "
                "rebalances when the index's own list changes.",
                "Tracking error — a small, non-zero gap between the fund's return and the "
                "index's return — is normal and expected, driven primarily by fund fees and "
                "the timing lag of rebalancing after the index itself changes.",
                "Past tracking performance does not guarantee future results.",
            ],
            allowed_rounded_claims=[],
            allowed_language=["typically", "generally", "in most cases", "small tracking error"],
            prohibited_claims=[
                "the fund guarantees the index's return",
                "the fund always matches the index exactly",
                "tracking error means the fund is mismanaged",
            ],
            required_qualifiers=[
                "tracking error is normal and expected, driven by fees and rebalancing timing",
                "past performance does not guarantee future results",
            ],
            uncertainty_notes=[spec["assumptions"]],
            source_references=["docs/v2/transformer_validation/se_index_fund_tracking/evidence_brief.md"],
            calculation_trace=[],
            generated_at=datetime.now(timezone.utc).isoformat(),
        )
        contract.evidence_hash = compute_evidence_hash(contract)
        return contract

    return None


# ---------------------------------------------------------------------------
# Claim extraction — regex-based, deterministic, no LLM call needed to CHECK
# a claim (only to generate one) — same split as evidence.py's own
# check_calculation() vs. script generation.
# ---------------------------------------------------------------------------

_DOLLAR_RE = re.compile(r"-?\$\s?[\d,]+(?:\.\d+)?")
_PERCENT_RE = re.compile(r"\b\d+(?:\.\d+)?\s?%")
_YEAR_RANGE_RE = re.compile(r"\b(\d+)\s*(?:to|-|–|—)\s*(\d+)\s*years?\b", re.IGNORECASE)
_YEAR_LABEL_RE = re.compile(r"\byear\s+(\d+)\b", re.IGNORECASE)
_YEAR_COUNT_RE = re.compile(r"\b(\d+)\s+years?\b", re.IGNORECASE)
# NDCH Finance exemplar-promotion mission — same real defect, same fix,
# as youtube/v2/evidence.py's OVERCLAIM_PATTERNS["financial_guarantee"]
# (see that fix's comment for the full story): this module has its OWN,
# independent copy of essentially the same bare "guaranteed?" pattern —
# exactly the kind of duplicated, un-migrated blacklist entry the locked-
# claim-control architecture exists to move away from (docs/v2/
# proof_engine/CLAIM_CONTROL_AND_FAST_VALIDATION.md), still flagging a
# REQUIRED "does not guarantee..." qualifier as the overclaim it exists to
# rule out. Same negative-lookbehind fix, applied here too since this
# regex is genuinely separate code, not shared with evidence.py's.
_GUARANTEE_RE = re.compile(
    r"(?<!not )(?<!n't )(?<!never )\b(guaranteed?)\b|"
    r"\b(risk[- ]free|always wins?|never fails?|certain(?:ly)? to happen|"
    r"100%\s?(?:safe|guaranteed)|always beats|never beats|always better|can'?t lose)\b",
    re.IGNORECASE,
)
_QUALIFIER_KEYWORDS = (
    "assum", "depend", "based on these", "under these", "given these", "if these",
    "in this scenario", "this scenario", "these numbers", "these figures",
    # System Explanation family (NDCH Proof Engine V1 mission) — real gap
    # caught by the pilot's own test suite: "actual rates vary by bank and
    # account type" is a genuine, real qualifier, but didn't match any
    # existing keyword, since the original list was tuned to Decision
    # Comparison/Calculation's own phrasing style. A qualifier's exact
    # wording legitimately varies by proof family and topic.
    "vary by", "varies by", "vary depending", "varies depending", "illustrative example",
    # NDCH Proof Engine bank-interest pilot correction mission — the
    # required gross-vs-net qualification ("the spread is not pure
    # profit... operating costs... loan losses...") uses none of the
    # phrasing above, so it would otherwise be invisible to this check.
    "not pure profit", "pure profit", "operating costs", "loan losses",
    # NDCH Finance exemplar-promotion mission — same recurring gap, same
    # fix, on se_index_fund_tracking's promotion: its locked qualifier
    # ("Tracking error... is normal and expected, driven mainly by fees
    # and rebalancing timing. Past tracking performance does not
    # guarantee future results.") matched none of the keywords above,
    # since — as the banking-mission comment already notes — a
    # qualifier's exact wording legitimately varies by topic. Found by
    # actually running a real fast preview through the full pipeline,
    # not by reading the contract text and assuming it would match.
    "is normal and expected", "does not guarantee", "cannot guarantee", "doesn't guarantee",
)


def _clean_number(raw: str) -> float:
    return float(raw.replace("$", "").replace(",", "").replace("%", "").strip())


def extract_dollar_amounts(text: str) -> list[float]:
    return [_clean_number(m) for m in _DOLLAR_RE.findall(text)]


# Spoken-style number words — real, confirmed defect: the first
# dc_rent_vs_buy_breakeven render's fabricated example ("contribute fifty
# thousand over ten years, compounding might add another sixty thousand")
# never used a "$" sign at all, so a purely digit/symbol-based extractor
# (extract_dollar_amounts above) missed it completely. Finance scripts are
# written to be spoken aloud, so round dollar figures are frequently
# spelled out as words, not digits.
_ONES = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
}
_TENS = {
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70,
    "eighty": 80, "ninety": 90,
}
_SCALES = {"hundred": 100, "thousand": 1000, "million": 1_000_000, "billion": 1_000_000_000}
_NUMBER_WORDS = set(_ONES) | set(_TENS) | set(_SCALES) | {"and"}

_WORD_NUMBER_TOKEN_RE = re.compile(
    r"\b(?:" + "|".join(sorted(_NUMBER_WORDS, key=len, reverse=True)) + r")(?:[\s-]+(?:"
    + "|".join(sorted(_NUMBER_WORDS, key=len, reverse=True)) + r"))*\b",
    re.IGNORECASE,
)


def _parse_word_number(phrase: str) -> Optional[float]:
    words = [w for w in re.split(r"[\s-]+", phrase.strip().lower()) if w and w != "and"]
    if not words:
        return None
    total = 0
    current = 0
    matched_any = False
    for w in words:
        if w in _ONES:
            current += _ONES[w]
            matched_any = True
        elif w in _TENS:
            current += _TENS[w]
            matched_any = True
        elif w == "hundred":
            current = (current or 1) * 100
            matched_any = True
        elif w in ("thousand", "million", "billion"):
            current = (current or 1) * _SCALES[w]
            total += current
            current = 0
            matched_any = True
        else:
            return None
    total += current
    return float(total) if matched_any else None


def extract_word_dollar_amounts(text: str) -> list[float]:
    """
    Restricted to phrases containing a scale word (hundred/thousand/
    million/billion) so ordinary prose numbers ("one of the", "six
    scenes") aren't misread as fabricated dollar claims — a lightweight
    heuristic, not a general number-word parser.
    """
    amounts = []
    for m in _WORD_NUMBER_TOKEN_RE.finditer(text):
        phrase = m.group(0)
        if not re.search(r"\b(hundred|thousand|million|billion)\b", phrase, re.IGNORECASE):
            continue
        value = _parse_word_number(phrase)
        if value is not None:
            amounts.append(value)
    return amounts


def extract_percentages(text: str) -> list[float]:
    return [_clean_number(m) for m in _PERCENT_RE.findall(text)]


def extract_year_ranges(text: str) -> list[tuple[int, int]]:
    return [(int(a), int(b)) for a, b in _YEAR_RANGE_RE.findall(text)]


def extract_year_mentions(text: str) -> list[int]:
    """Single-value year mentions ("year 12", "12 years") — excludes
    numbers that are part of an already-extracted range (extract_year_ranges
    handles those separately, since a range is its own distinct claim
    shape, not just two single mentions)."""
    range_spans = {m.span() for m in _YEAR_RANGE_RE.finditer(text)}

    def _in_a_range(pos: int) -> bool:
        return any(start <= pos < end for start, end in range_spans)

    mentions = []
    for m in _YEAR_LABEL_RE.finditer(text):
        if not _in_a_range(m.start()):
            mentions.append(int(m.group(1)))
    for m in _YEAR_COUNT_RE.finditer(text):
        if not _in_a_range(m.start()):
            mentions.append(int(m.group(1)))
    return mentions


def extract_guarantee_language(text: str) -> list[str]:
    return [m.group(0) for m in _GUARANTEE_RE.finditer(text)]


def extract_prohibited_claim_hits(text: str, contract: "CanonicalEvidenceContract") -> list[str]:
    """
    NDCH Proof Engine bank-interest pilot correction mission (2026-07-20)
    — a real gap found in this exact module: contract.prohibited_claims
    was only ever surfaced to the script-writing LLM as an instruction
    (via research_brief_text()) and never independently verified against
    the script that actually came back. extract_guarantee_language()'s
    fixed regex catches generic guarantee language but has no knowledge
    of a given topic's OWN prohibited phrasings (e.g. "bank keeps $490",
    "pure profit"). Case-insensitive substring match — these are meant as
    exact, named phrasings a script must never use, not fuzzy claims.
    """
    lowered = text.lower()
    return [phrase for phrase in contract.prohibited_claims if phrase.lower() in lowered]


# NDCH Proof Engine System Explanation final defect correction mission
# (2026-07-21) — a real defect found in the bank-interest pilot's actual
# generated narration: "When you deposit $10,000, the bank typically
# lends out about $9,000." extract_prohibited_claim_hits() only matches
# exact phrasings enumerated in advance (e.g. "the bank takes your exact
# deposit and lends 90% of it") and could never catch an LLM's own
# paraphrase of the same underlying claim shape. Each pattern below
# targets one STRUCTURAL way of expressing "one depositor's exact funds
# are directly transferred into one loan" — deposit/lend co-occurrence
# with amounts, "becomes a loan," "lends out ... % of ... deposit," "lends
# most of your deposit," "takes ... deposit and loans it out," and "your
# money is lent to another [borrower/customer]." Deliberately regex/
# structural rather than an LLM judge call — this codebase's evidence
# checks are all real, deterministic, offline-testable computations; a
# judge call would add cost, latency, and non-determinism to every single
# script generated, not just this one topic.
_DIRECT_TRANSFER_CLAIM_PATTERNS = [
    # "you deposit $10,000, the bank lends $9,000" (either order, within
    # one sentence-ish window — a specific deposit amount and a specific
    # lend/loan amount both anchored to "deposit"/"lend" verbs nearby).
    re.compile(
        r"deposit[s]?\s+(?:about\s+)?\$?[\d,]+.{0,60}?\b(?:lend|lends|lent|loan|loans)\b",
        re.IGNORECASE | re.DOTALL,
    ),
    re.compile(
        r"\b(?:lend|lends|lent|loan|loans)\b.{0,60}?\$?[\d,]+.{0,40}?\bdeposit",
        re.IGNORECASE | re.DOTALL,
    ),
    # "your $10,000 deposit becomes a $9,000 loan"
    re.compile(r"deposit.{0,20}\bbecomes?\b.{0,20}\bloan", re.IGNORECASE | re.DOTALL),
    # "lends out 90% of what you deposit" / "lends out X% of your deposit"
    re.compile(r"\blend[s]?\s+out\b.{0,40}%.{0,30}\bdeposit", re.IGNORECASE | re.DOTALL),
    # "the bank typically/usually/generally lends (out) most of your deposit"
    re.compile(r"\blend[s]?\b(?:\s+out)?.{0,30}\bmost of\b.{0,20}\bdeposit", re.IGNORECASE | re.DOTALL),
    # "the bank takes your deposit and loans it out" / "...and lends it out"
    re.compile(r"\btakes?\b.{0,30}\bdeposit\b.{0,30}\b(?:loan|lend)s?\s+it\s+out", re.IGNORECASE | re.DOTALL),
    # "your money is (then) lent to another customer/borrower/person"
    re.compile(
        r"\b(?:your|the)\s+money\b.{0,20}\b(?:is|gets)\b.{0,20}\blent\s+to\s+(?:another|a)\s+"
        r"(?:customer|borrower|person)",
        re.IGNORECASE | re.DOTALL,
    ),
    # "the bank lends (out) $9,000 of that/it/this" — an anaphoric
    # backreference to a deposit amount mentioned in an EARLIER sentence.
    # Added after a real confirmed miss: the confirmation render's second
    # generation attempt used exactly this phrasing ("the bank lends out
    # roughly $9,000 of that at a 6% loan rate," referring back to "you
    # deposit $10,000" two sentences earlier) — every prior pattern here
    # requires "deposit" within a bounded character window of the
    # lend/loan verb, so a same-topic reference more than one sentence
    # away slipped through undetected. "out" made optional (NDCH Proof
    # Engine locked-claim-control mission's own 25-variant stress test
    # caught a second real miss: "the bank lends roughly $9,000 of that,"
    # the identical claim shape without the word "out").
    re.compile(
        r"\blend[s]?\b(?:\s+out)?.{0,40}?\$?[\d,]+.{0,20}?\bof\s+(?:that|it|this)\b",
        re.IGNORECASE | re.DOTALL,
    ),
]


def extract_direct_transfer_claim_hits(text: str) -> list[str]:
    """
    Returns the matched substrings for any structural direct-deposit-to-
    loan claim pattern found in `text` — see _DIRECT_TRANSFER_CLAIM_PATTERNS
    above. Deliberately independent of any per-topic contract (this claim
    shape is never acceptable for a System Explanation banking topic,
    regardless of which specific numbers are involved).
    """
    hits = []
    for pattern in _DIRECT_TRANSFER_CLAIM_PATTERNS:
        for m in pattern.finditer(text):
            hits.append(m.group(0))
    return hits


def has_required_qualifier_language(text: str) -> bool:
    lowered = text.lower()
    return any(kw in lowered for kw in _QUALIFIER_KEYWORDS)


@dataclass
class ScriptEvidenceAlignmentResult:
    supported_numbers: list[str] = field(default_factory=list)
    unsupported_numbers: list[str] = field(default_factory=list)
    supported_claims: list[str] = field(default_factory=list)
    unsupported_claims: list[str] = field(default_factory=list)
    missing_required_qualifiers: list[str] = field(default_factory=list)
    rounding_violations: list[str] = field(default_factory=list)
    passed: bool = False
    failure_reasons: list[str] = field(default_factory=list)


def _allowed_dollar_values(contract: CanonicalEvidenceContract) -> list[float]:
    """
    Filtered to keys naming an actual dollar quantity (every contract in
    this module names them with a "_usd" suffix, consistently) — a rate
    like mortgage_rate_percent=6.5 or a duration like loan_term_years=30
    must never be treated as an allowed DOLLAR value just because it's
    numeric, or a fabricated "$30" claim would wrongly read as supported.

    Includes both the signed value and its absolute value — spoken
    narration never says "negative fifty-four thousand dollars"; a signed
    "net cost" of -$54,753 (a net gain) gets narrated as a positive
    magnitude ("nets about $54,753 in gain"), exactly like the contract's
    own exact_claims/allowed_rounded_claims phrase it.
    """
    values = []
    for source in (contract.canonical_values, contract.computed_results, contract.assumptions):
        for k, v in source.items():
            if isinstance(v, (int, float)) and k.lower().endswith("_usd"):
                values.append(float(v))
                if v < 0:
                    values.append(float(-v))
    return values


def _allowed_year_values(contract: CanonicalEvidenceContract) -> list[float]:
    values = []
    for k, v in contract.computed_results.items():
        if "year" in k.lower() and isinstance(v, (int, float)) and v >= 0:
            values.append(float(v))
    for k, v in contract.assumptions.items():
        if "year" in k.lower() and isinstance(v, (int, float)):
            values.append(float(v))
    return values


def _allowed_percent_values(contract: CanonicalEvidenceContract) -> list[float]:
    return [float(v) for k, v in contract.assumptions.items() if "percent" in k.lower() and isinstance(v, (int, float))]


def _is_within_tolerance(value: float, allowed: list[float], abs_tol: float, rel_tol: float) -> bool:
    for a in allowed:
        if abs(value - a) <= max(abs_tol, abs(a) * rel_tol):
            return True
    return False


def _is_exact_match(value: float, allowed: list[float], eps: float = 1e-6) -> bool:
    return any(abs(value - a) <= eps for a in allowed)


def check_script_evidence_alignment(
    script_text: str, contract: CanonicalEvidenceContract,
) -> ScriptEvidenceAlignmentResult:
    """
    Compares every extracted numeric claim in `script_text` against
    `contract`. A number is:
      - supported: exact match to a canonical/computed/assumption value,
        or matches an allowed_rounded_claims value within a tight
        tolerance (2% or $1,000, whichever is larger).
      - a rounding_violation: within a looser tolerance (10%) of an
        allowed value but not an exact or approved-rounded match — a
        "close but not clean" number, the kind an LLM produces when it
        tries to round on its own instead of using the approved phrasing.
      - unsupported: not within even the loose tolerance of anything
        allowed — a fabricated number.

    Year RANGES (e.g. "7 to 10 years") are always unsupported_claims when
    the contract's break_even_year is a specific single value — a range is
    a hedge not present in exact_claims/allowed_rounded_claims, regardless
    of whether the range happens to bracket the real number.
    """
    result = ScriptEvidenceAlignmentResult()

    allowed_dollars = _allowed_dollar_values(contract)
    allowed_years = _allowed_year_values(contract)
    allowed_percents = _allowed_percent_values(contract)

    all_dollar_amounts = extract_dollar_amounts(script_text) + extract_word_dollar_amounts(script_text)
    for amount in all_dollar_amounts:
        label = f"${amount:,.0f}"
        if _is_exact_match(amount, allowed_dollars) or _is_within_tolerance(amount, allowed_dollars, abs_tol=1000, rel_tol=0.02):
            result.supported_numbers.append(label)
        elif _is_within_tolerance(amount, allowed_dollars, abs_tol=0, rel_tol=0.10):
            result.rounding_violations.append(label)
        else:
            result.unsupported_numbers.append(label)

    for pct in extract_percentages(script_text):
        label = f"{pct}%"
        if _is_exact_match(pct, allowed_percents) or _is_within_tolerance(pct, allowed_percents, abs_tol=0.25, rel_tol=0.05):
            result.supported_numbers.append(label)
        else:
            result.unsupported_numbers.append(label)

    year_ranges = extract_year_ranges(script_text)
    for lo, hi in year_ranges:
        result.unsupported_claims.append(
            f"year range '{lo} to {hi} years' — ranges are not permitted when the canonical "
            f"answer is a specific value (break_even_year={contract.computed_results.get('break_even_year')})"
        )

    for year in extract_year_mentions(script_text):
        label = f"year {year}"
        if _is_exact_match(float(year), allowed_years):
            result.supported_numbers.append(label)
        else:
            result.unsupported_numbers.append(label)

    guarantee_hits = extract_guarantee_language(script_text)
    for hit in guarantee_hits:
        result.unsupported_claims.append(f"guarantee/absolute language: {hit!r}")

    prohibited_hits = extract_prohibited_claim_hits(script_text, contract)
    for hit in prohibited_hits:
        result.unsupported_claims.append(f"prohibited claim from the evidence contract: {hit!r}")

    direct_transfer_hits = extract_direct_transfer_claim_hits(script_text)
    for hit in direct_transfer_hits:
        result.unsupported_claims.append(f"direct deposit-to-loan transfer claim: {hit!r}")

    if not has_required_qualifier_language(script_text):
        result.missing_required_qualifiers.extend(contract.required_qualifiers)

    result.failure_reasons = []
    if result.unsupported_numbers:
        result.failure_reasons.append(f"{len(result.unsupported_numbers)} unsupported number(s): {result.unsupported_numbers}")
    if result.unsupported_claims:
        result.failure_reasons.append(f"{len(result.unsupported_claims)} unsupported claim(s): {result.unsupported_claims}")
    if result.rounding_violations:
        result.failure_reasons.append(f"{len(result.rounding_violations)} rounding violation(s): {result.rounding_violations}")
    if result.missing_required_qualifiers:
        result.failure_reasons.append(f"missing required qualifier(s): {result.missing_required_qualifiers}")

    result.passed = not result.failure_reasons
    return result


def build_correction_prompt(alignment: ScriptEvidenceAlignmentResult, contract: CanonicalEvidenceContract) -> str:
    """
    Renders a specific, actionable correction addendum for a regeneration
    attempt after a failed alignment check — named exactly, not a vague
    "try again," so the model can see precisely what it got wrong.
    """
    lines = ["CORRECTION REQUIRED — your previous script had these specific problems:"]
    for reason in alignment.failure_reasons:
        lines.append(f"  - {reason}")
    lines.append("")
    lines.append("Rewrite the script using ONLY the canonical facts below. Do not repeat any of the problems above.")
    lines.append(contract.research_brief_text())
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Cross-modal consistency — script, captions, graphics, title, and
# description must all agree with the contract AND with each other. The
# confirmed pilot defect was exactly a script-vs-graphics disagreement
# (narration said "7 to 10 years," the graphic correctly said "year 12")
# that no single-modality check would have caught on its own.
# ---------------------------------------------------------------------------

def check_graphics_match_contract(
    contract: CanonicalEvidenceContract,
    canonical_financial_spec: Optional[dict] = None,
    canonical_decision_comparison_spec: Optional[dict] = None,
    canonical_system_explanation_spec: Optional[dict] = None,
) -> tuple[bool, list[str]]:
    """
    Asserts the ACTUAL rendered graphic's canonical spec (built directly
    from evidence.py at render time — see live_generation.py's
    canonical_financial_spec/canonical_decision_comparison_spec/
    canonical_system_explanation_spec, already threaded into the Quality
    Gate) matches this contract's computed_results exactly. All three are
    already derived from the same evidence.py functions, so this is a
    safety net against future drift between the graphic-rendering path
    and the contract-building path, not a re-derivation of either.
    """
    reasons: list[str] = []
    if canonical_decision_comparison_spec is not None:
        expected_breakeven = contract.computed_results.get("break_even_year")
        actual_breakeven = canonical_decision_comparison_spec.get("breakeven_year")
        if expected_breakeven is not None and expected_breakeven >= 0:
            if actual_breakeven is None or abs(actual_breakeven - expected_breakeven) > 0.5:
                reasons.append(f"graphic breakeven_year={actual_breakeven} != contract break_even_year={expected_breakeven}")
        elif actual_breakeven is not None:
            reasons.append(f"graphic asserts breakeven_year={actual_breakeven} but contract has no break-even")

    if canonical_financial_spec is not None:
        expected_balance = contract.computed_results.get("final_balance_usd")
        actual_balance = canonical_financial_spec.get("balance")
        if expected_balance is not None and actual_balance is not None and abs(expected_balance - actual_balance) > 1.0:
            reasons.append(f"graphic balance={actual_balance} != contract final_balance_usd={expected_balance}")

    if canonical_system_explanation_spec is not None:
        expected_stage_count = contract.computed_results.get("stage_count")
        actual_stage_count = canonical_system_explanation_spec.get("asserted_stage_count")
        if expected_stage_count is not None and actual_stage_count is not None and expected_stage_count != actual_stage_count:
            reasons.append(f"graphic asserts {actual_stage_count} stage(s) != contract stage_count={expected_stage_count}")

    return (not reasons, reasons)


@dataclass
class CrossModalEvidenceAlignmentResult:
    script_vs_contract: bool = False
    captions_vs_contract: bool = False
    graphics_vs_contract: bool = False
    title_vs_contract: bool = False
    description_vs_contract: bool = False
    script_vs_graphics: bool = False
    captions_vs_graphics: bool = False
    passed: bool = False
    failure_reasons: list[str] = field(default_factory=list)


def check_cross_modal_evidence_alignment(
    contract: CanonicalEvidenceContract,
    script_text: str,
    captions_text: str,
    title_text: str,
    description_text: str,
    canonical_financial_spec: Optional[dict] = None,
    canonical_decision_comparison_spec: Optional[dict] = None,
    canonical_system_explanation_spec: Optional[dict] = None,
) -> CrossModalEvidenceAlignmentResult:
    """
    Title/description are held to a lighter bar than script/captions: no
    fabricated numbers and no unsupported claims, but they are not
    required to restate the required qualifier or every allowed claim —
    a 60-character title has no room for a full assumptions disclosure.
    """
    result = CrossModalEvidenceAlignmentResult()
    reasons: list[str] = []

    script_alignment = check_script_evidence_alignment(script_text, contract)
    result.script_vs_contract = script_alignment.passed
    if not script_alignment.passed:
        reasons.append(f"script_vs_contract failed: {script_alignment.failure_reasons}")

    captions_alignment = check_script_evidence_alignment(captions_text, contract)
    result.captions_vs_contract = captions_alignment.passed
    if not captions_alignment.passed:
        reasons.append(f"captions_vs_contract failed: {captions_alignment.failure_reasons}")

    title_alignment = check_script_evidence_alignment(title_text, contract)
    result.title_vs_contract = not title_alignment.unsupported_numbers and not title_alignment.unsupported_claims
    if not result.title_vs_contract:
        reasons.append(
            f"title_vs_contract failed: unsupported_numbers={title_alignment.unsupported_numbers}, "
            f"unsupported_claims={title_alignment.unsupported_claims}"
        )

    description_alignment = check_script_evidence_alignment(description_text, contract)
    result.description_vs_contract = not description_alignment.unsupported_numbers and not description_alignment.unsupported_claims
    if not result.description_vs_contract:
        reasons.append(
            f"description_vs_contract failed: unsupported_numbers={description_alignment.unsupported_numbers}, "
            f"unsupported_claims={description_alignment.unsupported_claims}"
        )

    graphics_ok, graphics_reasons = check_graphics_match_contract(
        contract, canonical_financial_spec, canonical_decision_comparison_spec,
        canonical_system_explanation_spec,
    )
    result.graphics_vs_contract = graphics_ok
    reasons.extend(f"graphics_vs_contract failed: {r}" for r in graphics_reasons)

    result.script_vs_graphics = result.script_vs_contract and result.graphics_vs_contract
    result.captions_vs_graphics = result.captions_vs_contract and result.graphics_vs_contract

    result.failure_reasons = reasons
    result.passed = not reasons
    return result
