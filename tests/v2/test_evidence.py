"""
tests/v2/test_evidence.py
Evidence Engine validation tests — real arithmetic checks for Finance,
structural checks for Tech/Luxury, and the anti-fabrication scanner.

Run: python -m pytest tests/v2/test_evidence.py -v
"""

import pytest
from v2.evidence import (
    EvidenceBrief,
    EvidenceItem,
    bank_lending_spread_example,
    check_calculation,
    compound_growth,
    loan_payment,
    percentage_difference,
    remaining_loan_balance,
    rent_vs_buy_breakeven,
    scan_for_overclaims,
    time_to_reach_target,
    total_interest_paid,
    validate_brief,
)


class TestCompoundGrowth:
    def test_known_value_100_month_7pct_20yr(self):
        # $100/month at 7% annual for 20 years -> widely-cited textbook figure ~$52,093
        result = compound_growth(monthly_contribution=100, annual_rate=0.07, years=20)
        assert 51000 < result < 53000

    def test_zero_rate_is_simple_sum(self):
        result = compound_growth(monthly_contribution=100, annual_rate=0.0, years=10)
        assert result == pytest.approx(100 * 12 * 10)

    def test_starting_balance_included(self):
        with_start = compound_growth(monthly_contribution=0, annual_rate=0.05, years=1, starting_balance=1000)
        assert with_start > 1000  # grew due to compounding
        assert with_start == pytest.approx(1000 * (1 + 0.05 / 12) ** 12, rel=1e-6)


class TestLoanPayment:
    def test_known_mortgage_payment(self):
        # $300,000 at 6% for 30 years -> standard mortgage calculator gives ~$1798.65
        payment = loan_payment(300_000, 0.06, 30)
        assert 1790 < payment < 1810

    def test_total_interest_exceeds_zero_for_real_loan(self):
        interest = total_interest_paid(300_000, 0.06, 30)
        assert interest > 300_000  # over 30 years at 6%, interest exceeds principal


class TestPercentageDifference:
    def test_increase(self):
        assert percentage_difference(100, 150) == pytest.approx(50.0)

    def test_decrease(self):
        assert percentage_difference(100, 50) == pytest.approx(-50.0)

    def test_zero_base_raises(self):
        with pytest.raises(ValueError):
            percentage_difference(0, 100)


class TestTimeToReachTarget:
    def test_reaches_target(self):
        years = time_to_reach_target(monthly_contribution=500, annual_rate=0.07, target=100_000)
        assert years is not None
        assert 10 < years < 12

    def test_unreachable_target_returns_none(self):
        years = time_to_reach_target(
            monthly_contribution=1, annual_rate=0.01, target=10_000_000, max_years=5,
        )
        assert years is None


class TestRemainingLoanBalance:
    def test_zero_years_elapsed_is_full_principal(self):
        assert remaining_loan_balance(300_000, 0.06, 30, 0) == 300_000

    def test_full_term_elapsed_is_zero(self):
        assert remaining_loan_balance(300_000, 0.06, 30, 30) == 0.0

    def test_front_loaded_interest_means_slow_early_paydown(self):
        # Amortization front-loads interest — after 1/3 of a 30-year term
        # (10 years), the remaining balance should still be well over 2/3
        # of the original principal (a linear paydown would predict ~2/3
        # exactly; real amortization predicts more still owed than that).
        balance = remaining_loan_balance(300_000, 0.06, 30, 10)
        assert balance > 300_000 * (2 / 3)

    def test_zero_rate_is_linear_paydown(self):
        balance = remaining_loan_balance(120_000, 0.0, 10, 5)
        assert balance == pytest.approx(60_000, rel=1e-6)


class TestRentVsBuyBreakeven:
    def test_produces_a_real_crossover_with_realistic_inputs(self):
        series = rent_vs_buy_breakeven(
            monthly_rent=1900, home_price=350_000, down_payment_pct=0.20,
            mortgage_rate=0.065, loan_term_years=30, closing_cost_pct=0.03,
            annual_ownership_cost_pct=0.02, home_appreciation_rate=0.035,
            rent_growth_rate=0.035, renter_investment_return_rate=0.06, max_years=30,
        )
        assert series.breakeven_year is not None
        assert 0 < series.breakeven_year <= 30
        assert len(series.years) == 30
        assert len(series.rent_cumulative_cost) == len(series.years)
        assert len(series.buy_net_cost) == len(series.years)

    def test_breakeven_year_is_where_buy_first_overtakes_rent(self):
        series = rent_vs_buy_breakeven(
            monthly_rent=1900, home_price=350_000, down_payment_pct=0.20,
            mortgage_rate=0.065, loan_term_years=30, closing_cost_pct=0.03,
            annual_ownership_cost_pct=0.02, home_appreciation_rate=0.035,
            rent_growth_rate=0.035, renter_investment_return_rate=0.06, max_years=30,
        )
        idx = series.years.index(series.breakeven_year)
        assert series.buy_net_cost[idx] <= series.rent_cumulative_cost[idx]
        if idx > 0:
            # The year immediately before breakeven must NOT already have
            # buy ahead — otherwise breakeven_year isn't the FIRST crossing.
            assert series.buy_net_cost[idx - 1] > series.rent_cumulative_cost[idx - 1]

    def test_ignoring_renter_opportunity_cost_would_understate_breakeven(self):
        """
        Real regression guard: an earlier draft of this function didn't
        credit the renter with investing their unspent down payment, which
        made buying's break-even look artificially fast (year 2 instead of
        a realistic double-digit year). Confirms the fix stays in place.
        """
        series = rent_vs_buy_breakeven(
            monthly_rent=1900, home_price=350_000, down_payment_pct=0.20,
            mortgage_rate=0.065, loan_term_years=30, closing_cost_pct=0.03,
            annual_ownership_cost_pct=0.02, home_appreciation_rate=0.035,
            rent_growth_rate=0.035, renter_investment_return_rate=0.06, max_years=30,
        )
        assert series.breakeven_year > 5

    def test_never_crossing_returns_none_not_a_fabricated_year(self):
        # An extreme renter-return assumption relative to a weak home
        # appreciation assumption should mean renting never loses within
        # the horizon — breakeven_year must honestly report None, never a
        # guessed value past max_years.
        series = rent_vs_buy_breakeven(
            monthly_rent=800, home_price=350_000, down_payment_pct=0.20,
            mortgage_rate=0.065, loan_term_years=30, closing_cost_pct=0.03,
            annual_ownership_cost_pct=0.02, home_appreciation_rate=0.01,
            rent_growth_rate=0.01, renter_investment_return_rate=0.10, max_years=15,
        )
        assert series.breakeven_year is None


class TestBankLendingSpreadExample:
    """NDCH Proof Engine V1 mission, System Explanation family pilot
    (se_how_banks_make_money)."""

    def test_default_example_matches_hand_computed_values(self):
        result = bank_lending_spread_example()
        assert result.deposit_amount == 10_000
        assert result.amount_lent == pytest.approx(9_000)
        assert result.interest_paid_to_depositor == pytest.approx(50)
        assert result.interest_earned_on_loan == pytest.approx(540)
        assert result.bank_revenue == pytest.approx(490)
        assert result.spread_pct == pytest.approx(5.5)

    def test_revenue_equals_earned_minus_paid(self):
        """The one real invariant this whole pilot depends on: bank
        revenue must always equal interest earned minus interest paid,
        never independently asserted."""
        result = bank_lending_spread_example(deposit_amount=25_000, reserve_ratio=0.15, deposit_rate=0.01, loan_rate=0.07)
        assert result.bank_revenue == pytest.approx(result.interest_earned_on_loan - result.interest_paid_to_depositor)

    def test_higher_reserve_ratio_lends_less(self):
        low_reserve = bank_lending_spread_example(reserve_ratio=0.05)
        high_reserve = bank_lending_spread_example(reserve_ratio=0.30)
        assert high_reserve.amount_lent < low_reserve.amount_lent

    def test_zero_reserve_ratio_lends_the_full_deposit(self):
        result = bank_lending_spread_example(deposit_amount=1000, reserve_ratio=0.0, deposit_rate=0.0, loan_rate=0.05)
        assert result.amount_lent == pytest.approx(1000)


class TestCheckCalculation:
    def test_within_tolerance_passes(self):
        result = check_calculation("test claim", claimed_value=52000, computed_value=52093, tolerance_pct=2.0)
        assert result.passed is True

    def test_outside_tolerance_fails(self):
        """
        This is the exact bug class the Evidence Engine exists to catch:
        a script claiming a number that doesn't match reality.
        """
        result = check_calculation("test claim", claimed_value=100_000, computed_value=52093, tolerance_pct=2.0)
        assert result.passed is False
        assert result.difference_pct > 50

    def test_exact_match(self):
        result = check_calculation("test claim", claimed_value=1000, computed_value=1000)
        assert result.passed is True
        assert result.difference_pct == 0


class TestOverclaimScanner:
    def test_flags_financial_guarantee(self):
        flags = scan_for_overclaims("This strategy is guaranteed to make you rich.")
        assert any(f.category == "financial_guarantee" for f in flags)

    def test_flags_medical_claim(self):
        flags = scan_for_overclaims("This supplement cures anxiety completely.")
        assert any(f.category == "medical_claim" for f in flags)

    def test_flags_unsupported_superlative(self):
        flags = scan_for_overclaims("This is the best investment in the world ever.")
        assert any(f.category == "unsupported_superlative" for f in flags)

    def test_clean_script_has_no_flags(self):
        flags = scan_for_overclaims(
            "A $100 monthly investment at 7% annual growth becomes about $52,000 after 20 years."
        )
        assert flags == []

    def test_finds_multiple_flags(self):
        flags = scan_for_overclaims(
            "This is guaranteed to work and it's the best method ever."
        )
        assert len(flags) >= 2

    def test_negated_guarantee_is_not_flagged(self):
        """Regression test for a real defect found by actually running a
        real fast preview (NDCH Finance exemplar-promotion mission): the
        bare 'guaranteed?' pattern flagged REQUIRED, correct qualifiers
        ('does not guarantee...') as if they were the financial-guarantee
        overclaim they exist to rule out — the same 'bare substring can't
        distinguish negation from affirmation' defect class already fixed
        once for canonical_evidence.py's 'pure profit' prohibited-claim
        entry, here in the shared, cross-topic overclaim scanner."""
        safe_sentences = [
            "An index fund does not guarantee it will match its index exactly.",
            "Past performance does not guarantee future results.",
            "This strategy cannot guarantee a positive outcome.",
            "The fund doesn't guarantee anything.",
            "We never guarantee specific returns.",
        ]
        for sentence in safe_sentences:
            flags = scan_for_overclaims(sentence)
            assert flags == [], f"negated guarantee incorrectly flagged: {sentence!r} -> {flags}"

    def test_affirmative_guarantee_still_flagged_after_negation_fix(self):
        """The negation fix must not weaken the real detector — an
        actual, unqualified guarantee claim still needs to be caught."""
        bad_sentences = [
            "This investment is guaranteed to double your money.",
            "A guaranteed 10% return every year.",
        ]
        for sentence in bad_sentences:
            flags = scan_for_overclaims(sentence)
            assert any(f.category == "financial_guarantee" for f in flags), f"real overclaim not caught: {sentence!r}"


class TestFinanceValidation:
    def make_brief(self, checks, overclaims=None):
        return EvidenceBrief(
            video_id="vid_1", channel="finance",
            central_question="q", core_claim="c",
            calculation_checks=checks,
            overclaim_flags=overclaims or [],
        )

    def test_passes_when_all_calculations_verified(self):
        check = check_calculation("compound interest", claimed_value=52000, computed_value=52093)
        brief = self.make_brief([check])
        result = validate_brief(brief)
        assert result.validation_status == "passed"

    def test_refused_when_calculation_fails(self):
        check = check_calculation("compound interest", claimed_value=500_000, computed_value=52093)
        brief = self.make_brief([check])
        result = validate_brief(brief)
        assert result.validation_status == "refused"
        assert "500000" in result.validation_notes or "500,000" in result.validation_notes or "500000.0" in result.validation_notes

    def test_revise_required_with_zero_calculation_checks(self):
        brief = self.make_brief([])
        result = validate_brief(brief)
        assert result.validation_status == "revise_required"

    def test_revise_required_on_overclaim_even_if_math_is_correct(self):
        check = check_calculation("compound interest", claimed_value=52000, computed_value=52093)
        flags = scan_for_overclaims("This is guaranteed to make you rich.")
        brief = self.make_brief([check], overclaims=flags)
        result = validate_brief(brief)
        assert result.validation_status == "revise_required"


class TestLuxuryValidation:
    def test_passes_with_sourced_hard_claims(self):
        brief = EvidenceBrief(
            video_id="vid_2", channel="luxury", central_question="q", core_claim="c",
            evidence_found=[
                EvidenceItem(text="Retail price is $52,000", source="manufacturer listing", source_quality="verifiable_public_fact"),
                EvidenceItem(text="Hand-finished over 40 hours", source_quality="unverified"),  # descriptive, no hard number
            ],
        )
        result = validate_brief(brief)
        assert result.validation_status == "passed"

    def test_revise_required_for_unsourced_price_claim(self):
        brief = EvidenceBrief(
            video_id="vid_3", channel="luxury", central_question="q", core_claim="c",
            evidence_found=[
                EvidenceItem(text="Retail price is $52,000", source=None, source_quality="unverified"),
            ],
        )
        result = validate_brief(brief)
        assert result.validation_status == "revise_required"
        assert "52,000" in result.validation_notes or "$52,000" in result.validation_notes


class TestTechValidation:
    def test_requires_at_least_one_demonstration(self):
        brief = EvidenceBrief(
            video_id="vid_4", channel="tech", central_question="q", core_claim="c",
            demonstration_requirements=[],
        )
        result = validate_brief(brief)
        assert result.validation_status == "revise_required"

    def test_passes_with_demonstration_attached(self):
        brief = EvidenceBrief(
            video_id="vid_5", channel="tech", central_question="q", core_claim="c",
            demonstration_requirements=["Paste a real PDF, show the tool output a working course outline"],
        )
        result = validate_brief(brief)
        assert result.validation_status == "passed"


class TestUnknownChannel:
    def test_raises_for_unregistered_channel(self):
        brief = EvidenceBrief(video_id="vid_6", channel="nvs_series", central_question="q", core_claim="c")
        with pytest.raises(ValueError):
            validate_brief(brief)
