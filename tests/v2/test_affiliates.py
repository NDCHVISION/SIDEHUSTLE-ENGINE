"""
tests/v2/test_affiliates.py
Tests for youtube/v2/affiliates.py. Uses fixture companies and example.com
URLs only — never a real referral URL from youtube/affiliates/*.yaml, per
docs/v2/AFFILIATE_AND_REFERRAL_POLICY.md's "never print referral URLs in
tests" rule.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from v2.affiliates import (
    AffiliateRecord,
    affiliate_is_eligible_for_video,
    affiliate_requires_disclosure,
    get_verified_referral_url,
    redact_url,
    strip_affiliate_metadata_for_growth_mode,
    validate_referral_url,
    verify_description_contains_referral_url,
)

FIXTURE_REFERRAL_URL = "https://example.com/join?ref=TESTCODE123"
FIXTURE_HOMEPAGE_URL = "https://example.com"


def make_record(**overrides) -> AffiliateRecord:
    defaults = dict(
        affiliate_id="aff_test_001",
        company="TestBrand",
        product="TestBrand Invest",
        channel_eligibility=["finance"],
        referral_url=FIXTURE_REFERRAL_URL,
        url_kind="referral",
        public_display_domain="example.com",
        relationship_status="active",
        verified_at=datetime.now(timezone.utc),
        expires_at=None,
        disclosure_text="This video contains a paid partnership with TestBrand.",
        allowed_content_formats=["explainer"],
        prohibited_claims=["guaranteed returns"],
        human_approval_required=True,
        active=True,
        last_validation_status="valid",
    )
    defaults.update(overrides)
    return AffiliateRecord(**defaults)


class TestValidateReferralUrl:
    def test_valid_referral_url_with_query_param(self):
        result = validate_referral_url(FIXTURE_REFERRAL_URL)
        assert result.valid is True

    def test_bare_homepage_is_rejected_as_not_a_referral_url(self):
        result = validate_referral_url(FIXTURE_HOMEPAGE_URL)
        assert result.valid is False
        assert "homepage" in result.reason.lower()

    def test_bare_homepage_with_trailing_slash_is_rejected(self):
        result = validate_referral_url("https://example.com/")
        assert result.valid is False

    def test_empty_url_is_invalid(self):
        result = validate_referral_url("")
        assert result.valid is False

    def test_malformed_scheme_is_invalid(self):
        result = validate_referral_url("ftp://example.com/join?ref=x")
        assert result.valid is False

    def test_no_host_is_invalid(self):
        result = validate_referral_url("https:///join?ref=x")
        assert result.valid is False

    def test_path_segment_without_query_is_still_valid(self):
        result = validate_referral_url("https://example.com/r/TESTCODE123")
        assert result.valid is True


class TestVerifyDescriptionContainsReferralUrl:
    """Directly targets the confirmed root-cause risk: generate_script.py
    passes a referral URL into an LLM prompt with no downstream check that
    the model's output preserved it verbatim."""

    def test_exact_match_passes(self):
        description = f"Check out TestBrand: {FIXTURE_REFERRAL_URL}"
        result = verify_description_contains_referral_url(description, FIXTURE_REFERRAL_URL)
        assert result.valid is True

    def test_truncated_url_fails(self):
        truncated = "https://example.com/join?ref=TESTCODE"
        description = f"Check out TestBrand: {truncated}"
        result = verify_description_contains_referral_url(description, FIXTURE_REFERRAL_URL)
        assert result.valid is False

    def test_paraphrased_to_bare_domain_fails(self):
        description = "Check out TestBrand at example.com"
        result = verify_description_contains_referral_url(description, FIXTURE_REFERRAL_URL)
        assert result.valid is False

    def test_missing_entirely_fails(self):
        description = "This video is about budgeting basics."
        result = verify_description_contains_referral_url(description, FIXTURE_REFERRAL_URL)
        assert result.valid is False

    def test_empty_expected_url_fails_closed(self):
        result = verify_description_contains_referral_url("anything", "")
        assert result.valid is False


class TestGetVerifiedReferralUrl:
    def test_fully_eligible_record_returns_url(self):
        record = make_record()
        assert get_verified_referral_url(record) == FIXTURE_REFERRAL_URL

    def test_inactive_record_returns_none(self):
        record = make_record(active=False)
        assert get_verified_referral_url(record) is None

    def test_relationship_not_active_returns_none(self):
        record = make_record(relationship_status="pending_verification")
        assert get_verified_referral_url(record) is None

    def test_unvalidated_url_returns_none(self):
        record = make_record(last_validation_status="unchecked")
        assert get_verified_referral_url(record) is None

    def test_invalid_url_returns_none(self):
        record = make_record(last_validation_status="invalid")
        assert get_verified_referral_url(record) is None

    def test_expired_relationship_returns_none(self):
        record = make_record(expires_at=datetime.now(timezone.utc) - timedelta(days=1))
        assert get_verified_referral_url(record) is None

    def test_malformed_stored_url_returns_none_even_if_flags_say_active(self):
        record = make_record(referral_url=FIXTURE_HOMEPAGE_URL)
        assert get_verified_referral_url(record) is None

    def test_no_fallback_to_generic_url_when_referral_missing(self):
        """The exact guardrail this module exists to enforce: when the
        referral URL is unavailable/invalid, the function must return None,
        never public_display_domain or any other URL."""
        record = make_record(referral_url="", last_validation_status="invalid")
        result = get_verified_referral_url(record)
        assert result is None
        assert result != record.public_display_domain

    def test_generic_company_url_kind_never_returned_as_referral(self):
        record = make_record(url_kind="generic_company", referral_url=FIXTURE_HOMEPAGE_URL)
        assert get_verified_referral_url(record) is None


class TestAffiliateEligibility:
    def test_eligible_for_configured_channel(self):
        record = make_record()
        result = affiliate_is_eligible_for_video(record, "finance")
        assert result.eligible is True

    def test_not_eligible_for_unconfigured_channel(self):
        record = make_record(channel_eligibility=["finance"])
        result = affiliate_is_eligible_for_video(record, "tech")
        assert result.eligible is False

    def test_not_eligible_when_inactive(self):
        record = make_record(active=False)
        result = affiliate_is_eligible_for_video(record, "finance")
        assert result.eligible is False

    def test_not_eligible_when_expired(self):
        record = make_record(expires_at=datetime.now(timezone.utc) - timedelta(days=1))
        result = affiliate_is_eligible_for_video(record, "finance")
        assert result.eligible is False

    def test_relevant_topic_keywords_pass(self):
        record = make_record()
        result = affiliate_is_eligible_for_video(record, "finance", ["testbrand", "investing", "app review"])
        assert result.eligible is True

    def test_irrelevant_topic_keywords_rejected_no_broad_keyword_matching(self):
        record = make_record()
        result = affiliate_is_eligible_for_video(record, "finance", ["budgeting", "credit score", "taxes"])
        assert result.eligible is False
        assert "not central" in result.reason.lower()


class TestDisclosureRequirement:
    def test_referral_relationship_requires_disclosure(self):
        record = make_record()
        assert affiliate_requires_disclosure(record) is True

    def test_no_disclosure_when_no_referral_url_configured(self):
        record = make_record(referral_url="", url_kind="generic_company")
        assert affiliate_requires_disclosure(record) is False


class TestStripAffiliateMetadataForGrowthMode:
    def test_removes_url_from_description(self):
        script_data = {
            "title": "5 Budgeting Tips",
            "description": f"Great tips here. Also try TestBrand: {FIXTURE_REFERRAL_URL}",
            "script": "Today we're covering budgeting.",
            "cta_type": "affiliate",
            "affiliate_id": "aff_test_001",
        }
        result = strip_affiliate_metadata_for_growth_mode(script_data)
        assert FIXTURE_REFERRAL_URL not in result["description"]
        assert result["affiliate_id"] is None
        assert result["cta_type"] == "subscribe"
        assert result["monetization_mode"] == "growth_priority"

    def test_removes_affiliate_cta_sentence_from_script(self):
        script_data = {
            "script": "Budgeting is important. Use my code SAVE10 to get started. Subscribe for more.",
        }
        result = strip_affiliate_metadata_for_growth_mode(script_data)
        assert "use my code" not in result["script"].lower()
        assert "budgeting is important" in result["script"].lower()

    def test_removes_affiliate_tags(self):
        script_data = {"tags": ["budgeting", "affiliate-partner", "referral-2026", "finance-tips"]}
        result = strip_affiliate_metadata_for_growth_mode(script_data)
        assert "affiliate-partner" not in result["tags"]
        assert "referral-2026" not in result["tags"]
        assert "budgeting" in result["tags"]

    def test_original_dict_not_mutated(self):
        script_data = {"description": f"Try it: {FIXTURE_REFERRAL_URL}"}
        strip_affiliate_metadata_for_growth_mode(script_data)
        assert FIXTURE_REFERRAL_URL in script_data["description"]

    def test_none_cta_type_preserved(self):
        script_data = {"cta_type": "none"}
        result = strip_affiliate_metadata_for_growth_mode(script_data)
        assert result["cta_type"] == "none"


class TestRedactUrl:
    def test_redacts_path_and_query(self):
        redacted = redact_url(FIXTURE_REFERRAL_URL)
        assert "TESTCODE123" not in redacted
        assert "example.com" in redacted

    def test_handles_malformed_url_safely(self):
        redacted = redact_url("not a url")
        assert redacted == "***"


class TestAcornsShapedScenario:
    """Reproduces the exact structural risk identified in
    docs/v2/AFFILIATE_AND_REFERRAL_POLICY.md against a fixture record
    shaped like the real Acorns config (active, populated referral_url) —
    using only fixture values, never the real YAML entry."""

    def test_active_configured_affiliate_with_verified_url_is_usable(self):
        acorns_shaped = make_record(
            affiliate_id="aff_test_acorns_shape",
            company="TestInvestApp",
            product="TestInvestApp Round-Ups",
            channel_eligibility=["finance"],
        )
        assert get_verified_referral_url(acorns_shaped) == FIXTURE_REFERRAL_URL

    def test_llm_paraphrase_of_acorns_shaped_url_is_caught(self):
        acorns_shaped = make_record()
        url = get_verified_referral_url(acorns_shaped)
        paraphrased_description = "If you want to start investing, check out TestBrand at example.com!"
        result = verify_description_contains_referral_url(paraphrased_description, url)
        assert result.valid is False

    def test_missing_referral_never_falls_back_to_display_domain(self):
        acorns_shaped = make_record(referral_url="", last_validation_status="unchecked")
        assert get_verified_referral_url(acorns_shaped) is None

    def test_acorns_shaped_but_inactive_relationship_returns_none(self):
        acorns_shaped = make_record(relationship_status="inactive", active=False)
        assert get_verified_referral_url(acorns_shaped) is None

    def test_acorns_shaped_but_malformed_url_returns_none(self):
        acorns_shaped = make_record(referral_url="not-a-valid-url", last_validation_status="invalid")
        assert get_verified_referral_url(acorns_shaped) is None

    def test_acorns_shaped_human_approval_required_defaults_true(self):
        acorns_shaped = make_record()
        assert acorns_shaped.human_approval_required is True

    def test_acorns_shaped_disclosure_present_when_url_would_be_used(self):
        acorns_shaped = make_record()
        assert affiliate_requires_disclosure(acorns_shaped) is True
        assert acorns_shaped.disclosure_text != ""
