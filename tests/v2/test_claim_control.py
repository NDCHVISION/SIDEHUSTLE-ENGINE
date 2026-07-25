"""
tests/v2/test_claim_control.py
Tests for youtube/v2/claim_control.py — the NDCH Proof Engine locked-claim-
control mission's core module: structured script assembly at three
risk-appropriate control levels, replacing blacklist-dependent narration
control for topics where paraphrasing itself is the risk.

Run: python -m pytest tests/v2/test_claim_control.py -v
"""

import pytest
from v2.canonical_evidence import (
    build_canonical_evidence_contract,
    check_script_evidence_alignment,
    extract_direct_transfer_claim_hits,
    extract_prohibited_claim_hits,
)
from v2.claim_control import (
    ClaimBlock,
    assemble_structured_script,
    build_structured_generation_prompt,
    fill_missing_free_fields_with_fallback,
    free_field_ids_for_topic,
    parse_structured_free_fields,
    structured_fields_for_topic,
    validate_locked_blocks_intact,
)


class TestStructuredFieldsForTopic:
    def test_known_topic_returns_structure(self):
        structured = structured_fields_for_topic("se_how_banks_make_money")
        assert structured is not None
        assert "field_order" in structured
        assert "blocks" in structured

    def test_unknown_topic_returns_none(self):
        assert structured_fields_for_topic("compound_100mo_20yr") is None
        assert structured_fields_for_topic("dc_rent_vs_buy_breakeven") is None
        assert structured_fields_for_topic("some_topic_this_module_has_no_template_for") is None

    def test_four_blocks_are_locked(self):
        structured = structured_fields_for_topic("se_how_banks_make_money")
        locked = [fid for fid, b in structured["blocks"].items() if b.control_level == "locked"]
        assert set(locked) == {"locked_mechanism", "locked_rate_statement", "locked_example", "locked_qualification"}

    def test_six_blocks_are_free(self):
        structured = structured_fields_for_topic("se_how_banks_make_money")
        free = [fid for fid, b in structured["blocks"].items() if b.control_level == "free"]
        assert set(free) == {
            "hook", "transition_to_mechanism", "transition_to_rate",
            "transition_to_example", "implication", "brand_close",
        }

    def test_locked_blocks_have_nonempty_text(self):
        structured = structured_fields_for_topic("se_how_banks_make_money")
        for fid, block in structured["blocks"].items():
            if block.control_level == "locked":
                assert block.text and len(block.text) > 10

    def test_field_order_matches_mission_specification(self):
        structured = structured_fields_for_topic("se_how_banks_make_money")
        assert structured["field_order"] == [
            "hook", "transition_to_mechanism", "locked_mechanism",
            "transition_to_rate", "locked_rate_statement",
            "transition_to_example", "locked_example", "locked_qualification",
            "implication", "brand_close",
        ]


class TestFreeFieldIdsForTopic:
    def test_known_topic(self):
        ids = free_field_ids_for_topic("se_how_banks_make_money")
        assert len(ids) == 6
        assert "locked_mechanism" not in ids

    def test_unknown_topic_returns_empty_list(self):
        assert free_field_ids_for_topic("compound_100mo_20yr") == []


class TestBuildStructuredGenerationPrompt:
    def test_known_topic_returns_prompt(self):
        prompt = build_structured_generation_prompt("se_how_banks_make_money")
        assert prompt is not None
        assert "HOOK:" in prompt
        assert "BRAND_CLOSE:" in prompt

    def test_prompt_never_asks_llm_to_write_locked_text(self):
        """The locked sentences must appear only as fixed CONTEXT the LLM
        is told not to rewrite — never as something to generate."""
        prompt = build_structured_generation_prompt("se_how_banks_make_money")
        assert "Do NOT write these yourself" in prompt or "do not write these" in prompt.lower()

    def test_unknown_topic_returns_none(self):
        assert build_structured_generation_prompt("compound_100mo_20yr") is None


class TestParseStructuredFreeFields:
    def test_parses_well_formed_response(self):
        raw = (
            "HOOK: Your bank might be paying you almost nothing.\n"
            "TRANSITION_TO_MECHANISM: Here is why.\n"
            "TRANSITION_TO_RATE: The numbers explain it.\n"
            "TRANSITION_TO_EXAMPLE: Let's break it down.\n"
            "IMPLICATION: This is one of the hidden systems of banking.\n"
            "BRAND_CLOSE: Follow NDCH Finance for more.\n"
        )
        parsed = parse_structured_free_fields(raw, free_field_ids_for_topic("se_how_banks_make_money"))
        assert parsed["hook"] == "Your bank might be paying you almost nothing."
        assert parsed["brand_close"] == "Follow NDCH Finance for more."
        assert len(parsed) == 6

    def test_unlabeled_response_parses_to_empty(self):
        parsed = parse_structured_free_fields(
            "some plain narrative with no labels at all",
            free_field_ids_for_topic("se_how_banks_make_money"),
        )
        assert parsed == {}

    def test_partial_response_parses_only_present_labels(self):
        raw = "HOOK: A real hook.\nBRAND_CLOSE: Follow us.\n"
        parsed = parse_structured_free_fields(raw, free_field_ids_for_topic("se_how_banks_make_money"))
        assert parsed == {"hook": "A real hook.", "brand_close": "Follow us."}


class TestFillMissingFreeFieldsWithFallback:
    def test_fills_all_missing_fields(self):
        filled = fill_missing_free_fields_with_fallback({}, free_field_ids_for_topic("se_how_banks_make_money"), "se_how_banks_make_money")
        for fid in free_field_ids_for_topic("se_how_banks_make_money"):
            assert filled[fid].strip() != ""

    def test_preserves_provided_values(self):
        provided = {"hook": "A custom hook."}
        filled = fill_missing_free_fields_with_fallback(provided, free_field_ids_for_topic("se_how_banks_make_money"), "se_how_banks_make_money")
        assert filled["hook"] == "A custom hook."


class TestAssembleStructuredScript:
    def test_unknown_topic_returns_none(self):
        assert assemble_structured_script("compound_100mo_20yr", {}) is None

    def test_locked_text_appears_verbatim(self):
        filled = fill_missing_free_fields_with_fallback({}, free_field_ids_for_topic("se_how_banks_make_money"), "se_how_banks_make_money")
        assembled = assemble_structured_script("se_how_banks_make_money", filled)
        structured = structured_fields_for_topic("se_how_banks_make_money")
        for fid, block in structured["blocks"].items():
            if block.control_level == "locked":
                assert block.text in assembled

    def test_free_fields_appear_in_order(self):
        filled = {
            "hook": "HOOK_MARKER", "transition_to_mechanism": "TRANS1_MARKER",
            "transition_to_rate": "TRANS2_MARKER", "transition_to_example": "TRANS3_MARKER",
            "implication": "IMPL_MARKER", "brand_close": "CLOSE_MARKER",
        }
        assembled = assemble_structured_script("se_how_banks_make_money", filled)
        markers = ["HOOK_MARKER", "TRANS1_MARKER", "TRANS2_MARKER", "TRANS3_MARKER", "IMPL_MARKER", "CLOSE_MARKER"]
        positions = [assembled.index(m) for m in markers]
        assert positions == sorted(positions), "free fields must appear in field_order sequence"


class TestValidateLockedBlocksIntact:
    def test_correctly_assembled_script_has_no_missing_blocks(self):
        filled = fill_missing_free_fields_with_fallback({}, free_field_ids_for_topic("se_how_banks_make_money"), "se_how_banks_make_money")
        assembled = assemble_structured_script("se_how_banks_make_money", filled)
        assert validate_locked_blocks_intact("se_how_banks_make_money", assembled) == []

    def test_corrupted_script_reports_missing_blocks(self):
        assert "locked_mechanism" in validate_locked_blocks_intact(
            "se_how_banks_make_money", "this script is missing every locked block entirely",
        )

    def test_unknown_topic_returns_empty_list(self):
        assert validate_locked_blocks_intact("compound_100mo_20yr", "anything") == []


class TestAssembledScriptPassesEvidenceAlignment:
    """The whole point of locked blocks: the assembled script must always
    pass evidence alignment and never trigger the direct-transfer
    detector, REGARDLESS of what the free fields say (as long as the free
    fields themselves are clean) — because the high-risk sentences are
    fixed, correct text, not LLM output."""

    @pytest.fixture
    def contract(self):
        return build_canonical_evidence_contract("se_how_banks_make_money")

    def test_fully_fallback_script_passes(self, contract):
        filled = fill_missing_free_fields_with_fallback({}, free_field_ids_for_topic("se_how_banks_make_money"), "se_how_banks_make_money")
        assembled = assemble_structured_script("se_how_banks_make_money", filled)
        result = check_script_evidence_alignment(assembled, contract)
        assert result.passed is True

    def test_fully_fallback_script_has_no_direct_transfer_hits(self):
        filled = fill_missing_free_fields_with_fallback({}, free_field_ids_for_topic("se_how_banks_make_money"), "se_how_banks_make_money")
        assembled = assemble_structured_script("se_how_banks_make_money", filled)
        assert extract_direct_transfer_claim_hits(assembled) == []

    def test_realistic_llm_response_script_passes(self, contract):
        raw = (
            "HOOK: Ever wonder why your savings barely grow?\n"
            "TRANSITION_TO_MECHANISM: Here's the real mechanism.\n"
            "TRANSITION_TO_RATE: The rate gap is the key.\n"
            "TRANSITION_TO_EXAMPLE: Consider a simplified example.\n"
            "IMPLICATION: Understanding this changes how you see your bank statement.\n"
            "BRAND_CLOSE: Follow NDCH Finance for the systems behind money and wealth.\n"
        )
        free_ids = free_field_ids_for_topic("se_how_banks_make_money")
        parsed = parse_structured_free_fields(raw, free_ids)
        filled = fill_missing_free_fields_with_fallback(parsed, free_ids, "se_how_banks_make_money")
        assembled = assemble_structured_script("se_how_banks_make_money", filled)
        result = check_script_evidence_alignment(assembled, contract)
        assert result.passed is True
        assert extract_direct_transfer_claim_hits(assembled) == []

    def test_a_free_field_that_smuggles_a_prohibited_claim_is_still_caught(self, contract):
        """Defense in depth: even though locked blocks are safe by
        construction, a free field is still just LLM output and must be
        checked. A hook that itself states a direct-transfer claim should
        still be caught by the existing detectors running on the final
        assembled script."""
        raw = "HOOK: When you deposit $10,000, the bank lends out $9,000 of it.\n"
        free_ids = free_field_ids_for_topic("se_how_banks_make_money")
        parsed = parse_structured_free_fields(raw, free_ids)
        filled = fill_missing_free_fields_with_fallback(parsed, free_ids, "se_how_banks_make_money")
        assembled = assemble_structured_script("se_how_banks_make_money", filled)
        assert extract_direct_transfer_claim_hits(assembled) != []


class TestPromotedSystemExplanationExemplars:
    """NDCH Finance exemplar-promotion mission — se_credit_card_payment_flow
    and se_index_fund_tracking promoted from design-time-only contracts
    (docs/v2/transformer_validation/) into the live claim-control dispatch
    table. Same structural guarantees as se_how_banks_make_money."""

    @pytest.mark.parametrize("topic_id", ["se_credit_card_payment_flow", "se_index_fund_tracking"])
    def test_has_real_structured_fields(self, topic_id):
        structured = structured_fields_for_topic(topic_id)
        assert structured is not None
        assert len(structured["field_order"]) == len(set(structured["field_order"]))
        locked_ids = [fid for fid in structured["field_order"] if structured["blocks"][fid].control_level == "locked"]
        assert len(locked_ids) >= 2, "each promoted topic must lock at least its highest-risk claims"
        for fid in locked_ids:
            assert structured["blocks"][fid].text, f"{fid} is locked but has no text"

    @pytest.mark.parametrize("topic_id", ["se_credit_card_payment_flow", "se_index_fund_tracking"])
    def test_assembles_with_full_fallback_and_all_locked_blocks_survive(self, topic_id):
        free_ids = free_field_ids_for_topic(topic_id)
        filled = fill_missing_free_fields_with_fallback({}, free_ids, topic_id)
        for fid in free_ids:
            assert filled[fid], f"topic-specific fallback missing for {topic_id}/{fid} — would silently blank the field"
        assembled = assemble_structured_script(topic_id, filled)
        assert validate_locked_blocks_intact(topic_id, assembled) == []

    def test_fallback_text_is_topic_specific_not_borrowed_from_banking(self):
        """Regression test for the real defect this promotion caught: the
        original fallback dict was flat (keyed only by field name), so a
        second topic's 'hook' field would have silently reused banking's
        factually-specific fallback sentence. Confirms the fix: each
        topic's fallback text is genuinely about that topic."""
        banking_hook = fill_missing_free_fields_with_fallback(
            {}, ["hook"], "se_how_banks_make_money",
        )["hook"]
        card_hook = fill_missing_free_fields_with_fallback(
            {}, ["hook"], "se_credit_card_payment_flow",
        )["hook"]
        fund_hook = fill_missing_free_fields_with_fallback(
            {}, ["hook"], "se_index_fund_tracking",
        )["hook"]
        assert banking_hook != card_hook != fund_hook
        assert "bank" in banking_hook.lower()
        assert "card" in card_hook.lower()
        assert "index fund" in fund_hook.lower()

    def test_unknown_topic_gets_empty_fallback_not_a_crash(self):
        """A topic with no fallback entry at all must not raise or borrow
        another topic's text — empty string, same as the pre-fix behavior
        for any field key not in the old flat dict."""
        filled = fill_missing_free_fields_with_fallback({}, ["hook"], "not_a_real_topic")
        assert filled["hook"] == ""
