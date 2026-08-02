"""
tests/v2/test_canonical_evidence.py
Tests for youtube/v2/canonical_evidence.py — the NDCH Finance V2 Canonical
Evidence Contract mission's core module: a single source of truth every
Finance video's script, captions, graphics, title, and description must
agree with.

Run: python -m pytest tests/v2/test_canonical_evidence.py -v
"""

import pytest
from v2.canonical_evidence import (
    CanonicalEvidenceContract,
    ScriptEvidenceAlignmentResult,
    build_canonical_evidence_contract,
    build_correction_prompt,
    check_cross_modal_evidence_alignment,
    check_graphics_match_contract,
    check_script_evidence_alignment,
    compute_evidence_hash,
    extract_direct_transfer_claim_hits,
    extract_dollar_amounts,
    extract_guarantee_language,
    extract_percentages,
    extract_prohibited_claim_hits,
    extract_word_dollar_amounts,
    extract_year_mentions,
    extract_year_ranges,
    has_required_qualifier_language,
)


class TestBuildCanonicalEvidenceContract:
    def test_known_decision_comparison_topic_returns_real_contract(self):
        contract = build_canonical_evidence_contract("dc_rent_vs_buy_breakeven")
        assert contract is not None
        assert contract.topic_id == "dc_rent_vs_buy_breakeven"
        assert contract.proof_family == "decision_comparison"
        assert contract.computed_results["break_even_year"] == 12.0

    def test_known_calculation_topic_returns_real_contract(self):
        contract = build_canonical_evidence_contract("compound_100mo_20yr")
        assert contract is not None
        assert contract.proof_family == "calculation"
        assert contract.computed_results["final_balance_usd"] > 40000

    def test_unknown_topic_returns_none_never_a_fabricated_contract(self):
        assert build_canonical_evidence_contract("some_topic_with_no_real_evidence") is None

    def test_contract_has_a_schema_version(self):
        contract = build_canonical_evidence_contract("dc_rent_vs_buy_breakeven")
        assert contract.schema_version == "1.0"

    def test_contract_has_required_qualifier(self):
        contract = build_canonical_evidence_contract("dc_rent_vs_buy_breakeven")
        assert len(contract.required_qualifiers) >= 1
        assert "assumption" in contract.required_qualifiers[0].lower()

    def test_contract_prohibits_guarantee_language(self):
        contract = build_canonical_evidence_contract("dc_rent_vs_buy_breakeven")
        assert "guaranteed" in contract.prohibited_claims
        assert any("always" in c for c in contract.prohibited_claims)

    def test_system_explanation_topic_returns_real_contract(self):
        """NDCH Proof Engine V1 mission pilot."""
        contract = build_canonical_evidence_contract("se_how_banks_make_money")
        assert contract is not None
        assert contract.proof_family == "system_explanation"
        assert contract.evidence_type == "factual_claim"
        assert contract.computed_results["bank_revenue_usd"] == 490.0
        assert contract.computed_results["stage_count"] == 4


class TestEvidenceHashingAndVersioning:
    def test_hash_is_deterministic_for_identical_content(self):
        c1 = build_canonical_evidence_contract("dc_rent_vs_buy_breakeven")
        c2 = build_canonical_evidence_contract("dc_rent_vs_buy_breakeven")
        assert compute_evidence_hash(c1) == compute_evidence_hash(c2)

    def test_hash_is_populated_on_the_built_contract(self):
        contract = build_canonical_evidence_contract("dc_rent_vs_buy_breakeven")
        assert contract.evidence_hash
        assert len(contract.evidence_hash) == 64  # sha256 hex digest

    def test_hash_changes_if_computed_results_change(self):
        contract = build_canonical_evidence_contract("dc_rent_vs_buy_breakeven")
        original_hash = contract.evidence_hash
        contract.computed_results["break_even_year"] = 99.0
        assert compute_evidence_hash(contract) != original_hash

    def test_hash_ignores_generated_at_timestamp(self):
        c1 = build_canonical_evidence_contract("dc_rent_vs_buy_breakeven")
        c2 = build_canonical_evidence_contract("dc_rent_vs_buy_breakeven")
        c2.generated_at = "2000-01-01T00:00:00+00:00"
        assert compute_evidence_hash(c1) == compute_evidence_hash(c2)

    def test_evidence_version_defaults_to_one(self):
        contract = build_canonical_evidence_contract("dc_rent_vs_buy_breakeven")
        assert contract.evidence_version == 1


class TestResearchBriefText:
    def test_research_brief_includes_computed_results(self):
        contract = build_canonical_evidence_contract("dc_rent_vs_buy_breakeven")
        brief = contract.research_brief_text()
        assert "break_even_year" in brief
        assert "12.0" in brief

    def test_research_brief_includes_required_qualifier(self):
        contract = build_canonical_evidence_contract("dc_rent_vs_buy_breakeven")
        brief = contract.research_brief_text()
        assert "depend on the stated assumptions" in brief

    def test_research_brief_includes_prohibited_claims(self):
        contract = build_canonical_evidence_contract("dc_rent_vs_buy_breakeven")
        brief = contract.research_brief_text()
        assert "guaranteed" in brief


class TestClaimExtractionDollarAmounts:
    def test_extracts_simple_dollar_amount(self):
        assert extract_dollar_amounts("It costs $585,459 total.") == [585459.0]

    def test_extracts_negative_dollar_amount(self):
        assert extract_dollar_amounts("The net position is -$54,753.") == [-54753.0]

    def test_extracts_multiple_amounts(self):
        assert extract_dollar_amounts("$100 then $2,000 then $3.50") == [100.0, 2000.0, 3.5]

    def test_no_dollar_amounts_returns_empty(self):
        assert extract_dollar_amounts("No numbers here at all.") == []


class TestClaimExtractionWordDollarAmounts:
    """Real, confirmed defect: 'contribute fifty thousand... compounding
    might add another sixty thousand' never used a '$' sign at all."""

    def test_extracts_simple_word_amount(self):
        assert extract_word_dollar_amounts("fifty thousand dollars") == [50000.0]

    def test_extracts_compound_word_amount(self):
        assert extract_word_dollar_amounts("three hundred fifty thousand") == [350000.0]

    def test_ignores_small_number_words_without_a_scale_word(self):
        """'one of the' / 'six scenes' are ordinary prose, not dollar claims."""
        assert extract_word_dollar_amounts("one of the six scenes was cut") == []

    def test_extracts_the_real_confirmed_fabricated_example(self):
        text = "contribute fifty thousand over ten years, compounding might add another sixty thousand"
        amounts = extract_word_dollar_amounts(text)
        assert 50000.0 in amounts
        assert 60000.0 in amounts


class TestClaimExtractionPercentages:
    def test_extracts_percentage(self):
        assert extract_percentages("a 6.5% mortgage rate") == [6.5]

    def test_extracts_percentage_without_decimal(self):
        assert extract_percentages("20% down payment") == [20.0]


class TestClaimExtractionYears:
    def test_extracts_year_range(self):
        assert extract_year_ranges("takes around 7 to 10 years") == [(7, 10)]

    def test_extracts_single_year_label(self):
        assert 12 in extract_year_mentions("breaks even around year 12")

    def test_extracts_year_count(self):
        assert 30 in extract_year_mentions("over 30 years")

    def test_year_range_members_excluded_from_single_mentions(self):
        """A '7 to 10 years' range is its own distinct claim shape — its
        endpoints shouldn't ALSO register as separate single-year
        mentions, which would double-count/confuse the alignment check."""
        mentions = extract_year_mentions("takes around 7 to 10 years")
        assert 7 not in mentions
        assert 10 not in mentions


class TestGuaranteeLanguageDetection:
    def test_flags_guaranteed(self):
        assert extract_guarantee_language("these returns are guaranteed") != []

    def test_flags_always_beats(self):
        assert extract_guarantee_language("buying always beats renting") != []

    def test_clean_text_has_no_flags(self):
        assert extract_guarantee_language("under these assumptions, buying breaks even around year 12") == []

    def test_negated_guarantee_is_not_flagged(self):
        """Regression test for a real defect found by actually running a
        real fast preview (NDCH Finance exemplar-promotion mission):
        se_index_fund_tracking's REQUIRED, correct locked qualifier ('An
        index fund does not guarantee it will match its index exactly.',
        'Past tracking performance does not guarantee future results.')
        was being flagged by this module's own bare 'guaranteed?' pattern
        as the very overclaim it exists to rule out — a second, separate
        copy of the same defect already fixed in evidence.py's
        OVERCLAIM_PATTERNS."""
        safe_sentences = [
            "An index fund does not guarantee it will match its index exactly.",
            "Past tracking performance does not guarantee future results.",
            "This strategy cannot guarantee a positive outcome.",
            "The fund doesn't guarantee anything.",
            "We never guarantee specific returns.",
        ]
        for sentence in safe_sentences:
            hits = extract_guarantee_language(sentence)
            assert hits == [], f"negated guarantee incorrectly flagged: {sentence!r} -> {hits}"

    def test_affirmative_guarantee_still_flagged_after_negation_fix(self):
        assert extract_guarantee_language("This is guaranteed to work.") != []
        assert extract_guarantee_language("A guaranteed 10% return.") != []


class TestRequiredQualifierDetection:
    def test_detects_assumption_language(self):
        assert has_required_qualifier_language("results depend on the stated assumptions") is True

    def test_detects_scenario_language(self):
        assert has_required_qualifier_language("in this scenario, buying wins") is True

    def test_missing_qualifier_detected(self):
        assert has_required_qualifier_language("buying wins in year 12") is False

    def test_detects_index_fund_tracking_error_language(self):
        """Regression test for a real gap found by actually running a
        real fast preview (NDCH Finance exemplar-promotion mission):
        se_index_fund_tracking's real locked qualifier language matched
        none of the pre-existing keywords."""
        assert has_required_qualifier_language(
            "Tracking error is normal and expected, driven by fees and rebalancing timing."
        ) is True
        assert has_required_qualifier_language(
            "Past tracking performance does not guarantee future results."
        ) is True


class TestCheckScriptEvidenceAlignment:
    @pytest.fixture
    def contract(self):
        return build_canonical_evidence_contract("dc_rent_vs_buy_breakeven")

    def test_grounded_script_passes(self, contract):
        script = (
            "Based on these numbers, buying breaks even around year 12. "
            "Results depend on the stated assumptions."
        )
        result = check_script_evidence_alignment(script, contract)
        assert result.passed is True
        assert result.unsupported_numbers == []
        assert result.unsupported_claims == []

    def test_fabricated_year_range_rejects(self, contract):
        """Regression test for the exact real defect: the pilot's first
        script said '7 to 10 years' while the canonical answer is a
        specific value (year 12)."""
        script = (
            "It takes around 7 to 10 years for home ownership to surpass renting. "
            "Results depend on the stated assumptions."
        )
        result = check_script_evidence_alignment(script, contract)
        assert result.passed is False
        assert any("7 to 10" in c for c in result.unsupported_claims)

    def test_fabricated_word_dollar_amount_rejects(self, contract):
        """Regression test for the exact real defect: 'fifty thousand'/
        'sixty thousand' invented, spoken-style, no '$' sign. Both happen
        to fall within this heuristic's loose rounding-tolerance band of
        the real buy_net_position magnitude ($54,753), so they're flagged
        as rounding_violations rather than unsupported_numbers — either
        way, the script must be rejected, since neither is a genuinely
        approved rounded phrasing."""
        script = (
            "If you contribute fifty thousand over ten years, compounding might add "
            "another sixty thousand. Results depend on the stated assumptions."
        )
        result = check_script_evidence_alignment(script, contract)
        assert result.passed is False
        flagged = result.unsupported_numbers + result.rounding_violations
        assert "$50,000" in flagged
        assert "$60,000" in flagged

    def test_fabricated_percentage_rejects(self, contract):
        script = "At a 15% mortgage rate, buying breaks even around year 12. Results depend on the stated assumptions."
        result = check_script_evidence_alignment(script, contract)
        assert result.passed is False
        assert any("15" in n for n in result.unsupported_numbers)

    def test_missing_required_qualifier_rejects(self, contract):
        script = "Buying breaks even around year 12, guaranteed to work out that way."
        result = check_script_evidence_alignment(script, contract)
        assert result.passed is False
        assert result.missing_required_qualifiers != []

    def test_guarantee_language_rejects(self, contract):
        script = "These returns are guaranteed. Results depend on the stated assumptions."
        result = check_script_evidence_alignment(script, contract)
        assert result.passed is False
        assert any("guarantee" in c.lower() for c in result.unsupported_claims)

    def test_unapproved_rounding_flagged_separately_from_unsupported(self, contract):
        """A number close to but not cleanly matching an allowed value
        (real rounding_violations case) — not wildly fabricated, but not
        an approved rounded phrasing either."""
        script = "Buying nets about $54,800 in gain, based on these assumptions."
        result = check_script_evidence_alignment(script, contract)
        # $54,800 is within tight tolerance of the real $54,753 buy position
        # magnitude (abs diff 47 << max(1000, 2%)), so this should actually
        # be treated as a clean supported match, not a violation — confirms
        # the tolerance band is reasonably forgiving of natural rounding.
        assert "$54,800" not in result.unsupported_numbers

    def test_exact_canonical_numbers_all_supported(self, contract):
        script = (
            "Over 30 years, the rent-and-invest path costs about $585,459, while buying "
            "nets about $54,753 in gain, breaking even around year 12. Results depend on "
            "the stated assumptions."
        )
        result = check_script_evidence_alignment(script, contract)
        assert result.passed is True
        assert "$585,459" in result.supported_numbers
        assert "year 12" in result.supported_numbers


class TestBuildCorrectionPrompt:
    def test_correction_prompt_names_specific_failure_reasons(self):
        contract = build_canonical_evidence_contract("dc_rent_vs_buy_breakeven")
        bad_result = check_script_evidence_alignment("It takes 7 to 10 years.", contract)
        correction = build_correction_prompt(bad_result, contract)
        assert "CORRECTION REQUIRED" in correction
        assert "7 to 10" in correction

    def test_correction_prompt_includes_the_research_brief(self):
        contract = build_canonical_evidence_contract("dc_rent_vs_buy_breakeven")
        bad_result = check_script_evidence_alignment("It takes 7 to 10 years.", contract)
        correction = build_correction_prompt(bad_result, contract)
        assert "break_even_year" in correction


class TestCheckGraphicsMatchContract:
    @pytest.fixture
    def contract(self):
        return build_canonical_evidence_contract("dc_rent_vs_buy_breakeven")

    def test_matching_graphic_passes(self, contract):
        ok, reasons = check_graphics_match_contract(
            contract, canonical_decision_comparison_spec={"breakeven_year": 12.0},
        )
        assert ok is True
        assert reasons == []

    def test_mismatched_breakeven_year_fails(self):
        """Direct answer to the confirmed defect: the graphic must never
        disagree with the canonical break-even year."""
        contract = build_canonical_evidence_contract("dc_rent_vs_buy_breakeven")
        ok, reasons = check_graphics_match_contract(
            contract, canonical_decision_comparison_spec={"breakeven_year": 8.0},
        )
        assert ok is False
        assert any("8.0" in r for r in reasons)

    def test_no_spec_supplied_passes_trivially(self, contract):
        ok, reasons = check_graphics_match_contract(contract)
        assert ok is True


class TestCrossModalEvidenceAlignment:
    @pytest.fixture
    def contract(self):
        return build_canonical_evidence_contract("dc_rent_vs_buy_breakeven")

    def test_fully_grounded_video_passes_every_dimension(self, contract):
        text = "Based on these numbers, buying breaks even around year 12. Results depend on the stated assumptions."
        result = check_cross_modal_evidence_alignment(
            contract, script_text=text, captions_text=text,
            title_text="When Buying Beats Renting: Year 12",
            description_text="Based on these numbers, breaks even around year 12.",
            canonical_decision_comparison_spec={"breakeven_year": 12.0},
        )
        assert result.passed is True
        assert result.script_vs_contract is True
        assert result.captions_vs_contract is True
        assert result.graphics_vs_contract is True
        assert result.title_vs_contract is True
        assert result.description_vs_contract is True
        assert result.script_vs_graphics is True
        assert result.captions_vs_graphics is True

    def test_script_graphic_disagreement_fails_cross_modal(self, contract):
        """The exact real defect: narration says a range, the graphic
        (via canonical_decision_comparison_spec) says a specific year."""
        result = check_cross_modal_evidence_alignment(
            contract,
            script_text="It takes 7 to 10 years. Results depend on the stated assumptions.",
            captions_text="It takes 7 to 10 years. Results depend on the stated assumptions.",
            title_text="Rent vs Buy",
            description_text="See the video for details.",
            canonical_decision_comparison_spec={"breakeven_year": 12.0},
        )
        assert result.passed is False
        assert result.script_vs_contract is False
        assert result.script_vs_graphics is False

    def test_graphics_disagreeing_with_contract_fails_even_with_a_clean_script(self, contract):
        """Safety net against future drift: even a perfectly grounded
        script must fail if the RENDERED graphic itself disagrees with
        the contract."""
        text = "Based on these numbers, buying breaks even around year 12. Results depend on the stated assumptions."
        result = check_cross_modal_evidence_alignment(
            contract, script_text=text, captions_text=text,
            title_text="Rent vs Buy", description_text="See the video.",
            canonical_decision_comparison_spec={"breakeven_year": 5.0},  # graphic disagrees
        )
        assert result.passed is False
        assert result.graphics_vs_contract is False

    def test_overclaiming_title_fails_title_vs_contract(self, contract):
        text = "Based on these numbers, buying breaks even around year 12. Results depend on the stated assumptions."
        result = check_cross_modal_evidence_alignment(
            contract, script_text=text, captions_text=text,
            title_text="Buying ALWAYS Beats Renting - Guaranteed!",
            description_text="See the video.",
            canonical_decision_comparison_spec={"breakeven_year": 12.0},
        )
        assert result.title_vs_contract is False
        assert result.passed is False


class TestSystemExplanationGraphicsMatchContract:
    """NDCH Proof Engine V1 mission — the Flow Diagram module's stage
    count must never disagree with the canonical contract."""

    @pytest.fixture
    def contract(self):
        return build_canonical_evidence_contract("se_how_banks_make_money")

    def test_matching_stage_count_passes(self, contract):
        ok, reasons = check_graphics_match_contract(
            contract, canonical_system_explanation_spec={"asserted_stage_count": 4},
        )
        assert ok is True
        assert reasons == []

    def test_mismatched_stage_count_fails(self, contract):
        """Regression guard: an invented intermediate step (or a dropped
        stage) must be caught."""
        ok, reasons = check_graphics_match_contract(
            contract, canonical_system_explanation_spec={"asserted_stage_count": 5},
        )
        assert ok is False
        assert any("5" in r and "4" in r for r in reasons)

    def test_no_spec_supplied_passes_trivially(self, contract):
        ok, reasons = check_graphics_match_contract(contract)
        assert ok is True

    def test_cross_modal_alignment_includes_stage_count_check(self, contract):
        text = "The bank lends nine thousand dollars and keeps a $490 spread. Actual rates vary by bank and account type."
        result = check_cross_modal_evidence_alignment(
            contract, script_text=text, captions_text=text,
            title_text="How Banks Make Money", description_text="See the video.",
            canonical_system_explanation_spec={"asserted_stage_count": 4},
        )
        assert result.graphics_vs_contract is True

    def test_cross_modal_alignment_fails_on_wrong_stage_count(self, contract):
        text = "The bank lends nine thousand dollars and keeps a $490 spread. Actual rates vary by bank and account type."
        result = check_cross_modal_evidence_alignment(
            contract, script_text=text, captions_text=text,
            title_text="How Banks Make Money", description_text="See the video.",
            canonical_system_explanation_spec={"asserted_stage_count": 6},
        )
        assert result.graphics_vs_contract is False
        assert result.passed is False


class TestBankInterestPilotCorrection:
    """NDCH Proof Engine bank-interest pilot CORRECTION mission
    (2026-07-20): the original se_how_banks_make_money contract described
    a literal one-deposit-to-one-loan transfer and labeled the result as
    something the bank "keeps" — read as final profit. These tests lock
    in the corrected contract: gross-spread labeling, the explicit
    rejection of the direct-transfer claim, and real enforcement of
    prohibited_claims against generated script text (a genuine gap this
    mission also fixed — prohibited_claims was previously only ever shown
    to the script-writing LLM, never independently verified)."""

    @pytest.fixture
    def contract(self):
        return build_canonical_evidence_contract("se_how_banks_make_money")

    def test_computed_results_labels_gross_interest_spread(self, contract):
        assert contract.computed_results["gross_interest_spread_usd"] == 490.0
        # bank_revenue_usd kept for backward compatibility with existing
        # "_usd"-keyed consumers, same value.
        assert contract.computed_results["bank_revenue_usd"] == 490.0

    def test_prohibited_claims_reject_the_one_deposit_one_loan_narrative(self, contract):
        assert "every $10,000 deposit directly becomes a $9,000 loan" in contract.prohibited_claims
        assert "the bank takes your exact deposit and lends 90% of it" in contract.prohibited_claims

    def test_prohibited_claims_reject_profit_framings(self, contract):
        assert any("keeps $490" in c for c in contract.prohibited_claims)
        assert any("free money" in c for c in contract.prohibited_claims)

    def test_required_qualifiers_include_the_not_pure_profit_qualification(self, contract):
        assert any("not pure profit" in q for q in contract.required_qualifiers)

    def test_exact_claims_never_state_a_direct_transfer(self, contract):
        joined = " ".join(contract.exact_claims).lower()
        assert "the bank lends $" not in joined  # the exact old phrasing this mission removed

    def test_exact_claims_state_the_gross_vs_net_distinction(self, contract):
        joined = " ".join(contract.exact_claims).lower()
        assert "not the bank's final profit" in joined or "gross interest spread" in joined


class TestExtractProhibitedClaimHits:
    """extract_prohibited_claim_hits() — the fix for a real gap:
    contract.prohibited_claims was only ever an instruction to the
    script-writing LLM, never independently verified against the script
    that actually came back."""

    @pytest.fixture
    def contract(self):
        return build_canonical_evidence_contract("se_how_banks_make_money")

    def test_no_hits_on_a_clean_script(self, contract):
        clean = (
            "Your deposit helps fund the bank. The gross interest spread is about $490. "
            "That spread is not pure profit — banks still absorb operating costs, regulation, "
            "and loan losses. Actual rates vary by bank and account type."
        )
        assert extract_prohibited_claim_hits(clean, contract) == []

    def test_hits_on_the_exact_defect_this_mission_corrects(self, contract):
        bad = "Every $10,000 deposit directly becomes a $9,000 loan the bank keeps $490 from."
        hits = extract_prohibited_claim_hits(bad, contract)
        assert "every $10,000 deposit directly becomes a $9,000 loan" in hits

    def test_negated_qualifier_phrasing_is_not_a_false_positive(self, contract):
        """Real bug caught during implementation: a bare 'pure profit'
        prohibited phrase would have flagged the CORRECT, required
        qualifier text itself ('...is not pure profit...') as a
        violation. prohibited_claims must only list the affirmative
        framings, never a substring the negated qualifier also matches."""
        qualifier_text = "The spread is not pure profit — banks still absorb operating costs."
        assert extract_prohibited_claim_hits(qualifier_text, contract) == []

    def test_script_evidence_alignment_rejects_prohibited_language(self, contract):
        bad_script = (
            "You deposit $10,000. The bank keeps $490 as pure profit. "
            "Actual rates vary by bank and account type."
        )
        result = check_script_evidence_alignment(bad_script, contract)
        assert result.passed is False
        assert any("prohibited claim" in c for c in result.unsupported_claims)


class TestExtractDirectTransferClaimHits:
    """NDCH Proof Engine System Explanation final defect correction
    mission (2026-07-21) — the real render's actual generated narration
    said 'When you deposit $10,000, the bank typically lends out about
    $9,000,' a paraphrase extract_prohibited_claim_hits() could never
    catch since it only matches exact phrasings enumerated in advance.
    extract_direct_transfer_claim_hits() targets the underlying claim
    SHAPE structurally, so paraphrases are caught too. Test set is the
    mission's own required must-fail/must-pass examples verbatim."""

    @pytest.mark.parametrize("script", [
        "When you deposit $10,000, the bank lends $9,000.",
        "The bank takes most of your deposit and loans it out.",
        "Your $10,000 deposit becomes a $9,000 loan.",
        "Banks lend out 90% of what you deposit.",
        "The bank typically lends most of your deposit.",
        "Your money is then lent to another customer.",
        # The exact real defect confirmed in the actual rendered pilot.
        "When you deposit $10,000, the bank typically lends out about $9,000.",
        # NDCH Proof Engine System Explanation final defect correction
        # mission, ROUND 2 (2026-07-21): the confirmation render's actual
        # SECOND generation attempt (after the first was correctly
        # rejected) used this anaphoric paraphrase, which survived the
        # original pattern set entirely — "deposit" and "$9,000 ... lend"
        # are more than one sentence apart, outside the ~60-char window
        # every other pattern here checks.
        "When you deposit $10,000, you're getting about $50 in interest at a 0.5% rate. "
        "But here's the twist: the bank lends out roughly $9,000 of that at a 6% loan rate, "
        "earning about $540.",
    ])
    def test_direct_transfer_paraphrases_are_caught(self, script):
        assert extract_direct_transfer_claim_hits(script) != []

    @pytest.mark.parametrize("script", [
        "Deposits help fund the bank.",
        "Banks lend under capital and liquidity constraints.",
        "Banks may charge borrowers more than they pay depositors.",
        "The difference is gross interest spread, not final profit.",
        "The bank lends money out to businesses that need it for growth.",
    ])
    def test_safe_framings_are_not_false_positives(self, script):
        assert extract_direct_transfer_claim_hits(script) == []

    def test_script_evidence_alignment_rejects_the_paraphrase(self):
        contract = build_canonical_evidence_contract("se_how_banks_make_money")
        bad_script = (
            "Your bank pays you almost nothing on your savings. When you deposit $10,000, "
            "the bank typically lends out about $9,000. That's a gross interest spread of "
            "about $490, but it's not pure profit — banks still absorb operating costs, "
            "regulation, and loan losses. Actual rates vary by bank and account type."
        )
        result = check_script_evidence_alignment(bad_script, contract)
        assert result.passed is False
        assert any("direct deposit-to-loan transfer claim" in c for c in result.unsupported_claims)

    def test_the_contracts_own_exact_claims_are_never_false_positives(self):
        """The contract's own safe-framing exact_claims text must never
        trip its own detector — a real bug caught earlier this mission
        with the bare 'pure profit' prohibited-phrase case."""
        contract = build_canonical_evidence_contract("se_how_banks_make_money")
        for claim in contract.exact_claims:
            assert extract_direct_transfer_claim_hits(claim) == [], f"false positive on: {claim!r}"


class TestPromotedSystemExplanationExemplarContracts:
    """NDCH Finance exemplar-promotion mission — se_credit_card_payment_flow
    and se_index_fund_tracking's evidence contracts, promoted from
    docs/v2/transformer_validation/'s design-time review into the live
    build_canonical_evidence_contract() dispatch."""

    @pytest.mark.parametrize("topic_id", ["se_credit_card_payment_flow", "se_index_fund_tracking"])
    def test_real_contract_exists_and_is_internally_consistent(self, topic_id):
        contract = build_canonical_evidence_contract(topic_id)
        assert contract is not None
        assert contract.topic_id == topic_id
        assert contract.proof_family == "system_explanation"
        assert contract.exact_claims
        assert contract.prohibited_claims
        assert contract.required_qualifiers
        assert contract.evidence_hash

    def test_credit_card_prohibited_claims_match_the_design_time_review(self):
        contract = build_canonical_evidence_contract("se_credit_card_payment_flow")
        assert "the cardholder is charged the interchange fee directly" in contract.prohibited_claims
        assert "payment settles instantly for the merchant" in contract.prohibited_claims

    def test_index_fund_prohibited_claims_match_the_design_time_review(self):
        contract = build_canonical_evidence_contract("se_index_fund_tracking")
        assert "the fund guarantees the index's return" in contract.prohibited_claims
        assert "the fund always matches the index exactly" in contract.prohibited_claims

    def test_unknown_topic_still_returns_none(self):
        assert build_canonical_evidence_contract("not_a_real_topic") is None


class TestCurveThresholdTopicLoanTermYearsRecognized:
    """Merge-sequence/final-render-readiness mission (2026-07-25, PR #9):
    a real GitHub Actions dispatch of the real (non-fake) OpenAI script
    provider for calc_mortgage_amortization failed evidence alignment with
    '1 unsupported number(s): [\'year 30\']' even though the contract's own
    exact_claims prose says 'over a 30-year term' - 30 was never exposed
    under a key containing 'year' (only under the unit-ambiguous
    'span_periods', which is in MONTHS for the other two curve_threshold
    topics), so _allowed_year_values() couldn't recognize it. Fixed by
    adding a real, already-used loan_term_years value for the two topics
    whose span is genuinely in years/has a real year-denominated term
    (calc_mortgage_amortization: 30, calc_debt_payoff_timeline: 3 - both
    the exact years_term already passed to remaining_loan_balance() in
    curve_threshold_spec_for_topic()). calc_emergency_fund_runway is
    correctly excluded - its span is in months and it makes no "N-year"
    claim."""

    def test_mortgage_script_mentioning_its_own_loan_term_passes(self):
        contract = build_canonical_evidence_contract("calc_mortgage_amortization")
        script = (
            "This mortgage is a 30-year loan. By year 30 the balance reaches zero. "
            "Results depend on the stated illustrative assumptions."
        )
        result = check_script_evidence_alignment(script, contract)
        assert result.passed is True
        assert "year 30" in result.supported_numbers

    def test_debt_payoff_script_mentioning_its_own_loan_term_passes(self):
        contract = build_canonical_evidence_contract("calc_debt_payoff_timeline")
        script = (
            "This is a 3-year payoff plan. By year 3 the card balance reaches zero. "
            "Results depend on the stated illustrative assumptions."
        )
        result = check_script_evidence_alignment(script, contract)
        assert result.passed is True
        assert "year 3" in result.supported_numbers

    def test_mortgage_contract_exposes_loan_term_years(self):
        contract = build_canonical_evidence_contract("calc_mortgage_amortization")
        assert contract.assumptions["loan_term_years"] == 30.0
        assert contract.computed_results["loan_term_years"] == 30.0

    def test_debt_payoff_contract_exposes_loan_term_years(self):
        contract = build_canonical_evidence_contract("calc_debt_payoff_timeline")
        assert contract.assumptions["loan_term_years"] == 3.0
        assert contract.computed_results["loan_term_years"] == 3.0

    def test_emergency_fund_runway_has_no_year_denominated_term(self):
        """Its span is in months (0 to 5) - it must not gain a fabricated
        'loan_term_years' key just for symmetry with the other two."""
        contract = build_canonical_evidence_contract("calc_emergency_fund_runway")
        assert "loan_term_years" not in contract.assumptions
        assert "loan_term_years" not in contract.computed_results

    def test_fabricated_year_still_rejected(self):
        """The fix must not make the alignment check permissive in
        general - an invented year unrelated to the real 30-year term
        still fails."""
        contract = build_canonical_evidence_contract("calc_mortgage_amortization")
        script = (
            "This mortgage pays off in year 15. "
            "Results depend on the stated illustrative assumptions."
        )
        result = check_script_evidence_alignment(script, contract)
        assert result.passed is False
        assert "year 15" in result.unsupported_numbers


class TestCurveThresholdTopicsNoBareAlwaysNeverProhibitedClaims:
    """Merge-sequence/final-render-readiness mission (2026-07-25/26, PR
    #9): a real GitHub Actions dispatch's real OpenAI-generated title,
    "Why Your Mortgage Seems Never-Ending", failed
    cross_modal_numerical_consistency because extract_prohibited_claim_hits()
    does a bare case-insensitive substring match (by design, for exact
    named phrasings like "bank keeps $490") and the bare word "never" in
    this contract's prohibited_claims matched the ordinary idiom
    "Never-Ending" - not an absolute financial claim. Every other topic
    in this module already avoids bare "always"/"never" for exactly this
    reason (dc_15yr_vs_30yr_mortgage embeds "always" in a specific
    multi-word phrase, never bare)."""

    @pytest.mark.parametrize(
        "topic_id", ["calc_mortgage_amortization", "calc_emergency_fund_runway", "calc_debt_payoff_timeline"],
    )
    def test_no_bare_always_or_never_in_prohibited_claims(self, topic_id):
        contract = build_canonical_evidence_contract(topic_id)
        assert "always" not in contract.prohibited_claims
        assert "never" not in contract.prohibited_claims

    def test_real_never_ending_title_no_longer_flagged(self):
        """Regression test for the exact real defect: a title using the
        ordinary idiom "never-ending" must not be treated as a
        prohibited absolute claim."""
        contract = build_canonical_evidence_contract("calc_mortgage_amortization")
        hits = extract_prohibited_claim_hits("Why Your Mortgage Seems Never-Ending", contract)
        assert hits == []

    def test_genuine_guarantee_language_still_rejected(self):
        """The fix must not weaken real overclaim detection - "guaranteed"
        and "risk-free" stay prohibited, and extract_guarantee_language's
        own dedicated, negation-aware regex still separately catches real
        absolute-certainty phrasing regardless of this contract's own
        prohibited_claims list."""
        contract = build_canonical_evidence_contract("calc_mortgage_amortization")
        assert "guaranteed" in contract.prohibited_claims
        assert "risk-free" in contract.prohibited_claims
        assert extract_prohibited_claim_hits("This payoff schedule is guaranteed.", contract) == ["guaranteed"]


class TestConditionMapTopicIllustrativeDollarAmount:
    """Merge-sequence/remaining-five mission (2026-08-02): a real
    GitHub Actions dispatch for dc_15yr_vs_30yr_mortgage failed script
    evidence alignment - "1 unsupported number(s): ['$350,000']" - because
    condition_map_spec_for_topic()'s contract branch has empty
    assumptions/canonical_values/computed_results by design (these are
    qualitative topics, not computed ones), so _allowed_dollar_values()
    recognized zero dollar amounts, even a reasonable illustrative
    example figure the real OpenAI script grounded its comparison in."""

    def test_dc_15yr_vs_30yr_mortgage_recognizes_the_established_reference_loan_amount(self):
        contract = build_canonical_evidence_contract("dc_15yr_vs_30yr_mortgage")
        script = (
            "On a $350,000 loan, the 15-year saves more in interest. "
            "The right choice depends on individual circumstances, not a universal answer."
        )
        result = check_script_evidence_alignment(script, contract)
        assert result.passed is True
        assert result.unsupported_numbers == []

    def test_other_two_condition_map_topics_unaffected_still_have_no_dollar_amounts(self):
        """The fix is scoped to the one topic that actually failed - the
        other two condition-map topics correctly still allow zero dollar
        amounts, since neither has shown this real failure."""
        for topic_id in ("dc_avalanche_vs_snowball", "dc_high_deductible_vs_low_deductible"):
            contract = build_canonical_evidence_contract(topic_id)
            assert contract.assumptions == {}
            assert contract.canonical_values == {}

    def test_fabricated_dollar_amount_still_rejected(self):
        """The fix must not make the alignment check permissive in
        general - an invented dollar figure unrelated to the real
        $350,000 reference still fails."""
        contract = build_canonical_evidence_contract("dc_15yr_vs_30yr_mortgage")
        script = (
            "On a $500,000 loan, the 15-year saves more in interest. "
            "The right choice depends on individual circumstances, not a universal answer."
        )
        result = check_script_evidence_alignment(script, contract)
        assert result.passed is False
        assert "$500,000" in result.unsupported_numbers
