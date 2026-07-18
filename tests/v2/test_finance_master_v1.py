"""
tests/v2/test_finance_master_v1.py
Cross-checks youtube/v2/templates/finance_master_v1.py's duplicated
constants against the real values in captions.py/quality_gate.py so the
config can never silently drift from the actual implementation — the
config file itself says these are duplicated for import-cleanliness,
not re-derived, so a test is the only thing keeping that honest.

Run: python -m pytest tests/v2/test_finance_master_v1.py -v
"""

from v2.captions import (
    LOWER_ZONE_MAX_WORDS_PER_CHUNK,
    MAX_WORDS_PER_CHUNK,
    MIN_WORDS_PER_CHUNK,
    _SAFE_ZONE_FONT_SCALE,
)
from v2.quality_gate import ALL_CHECKS
from v2.visual_director import FINANCE_GROWTH_EXCLUDED_TERMS, _RESET_EXPLANATION_QUERIES
from v2.templates.finance_master_v1 import (
    CALCULATION_PROOF_PHASES,
    CAPTION_RULES,
    CONTENT_MODES,
    LOCKED_CTA,
    LOCKED_QUALITY_GATE_CHECKS,
    TEXT_AGNOSTIC_PROHIBITED_EXAMPLES,
    BRAND_CARD_SUBTEXT,
    CHANNEL_PROMISE,
)


class TestCaptionRulesMatchRealConstants:
    def test_max_words_per_chunk_matches(self):
        assert CAPTION_RULES.max_words_per_chunk == MAX_WORDS_PER_CHUNK

    def test_min_words_per_chunk_matches(self):
        assert CAPTION_RULES.min_words_per_chunk == MIN_WORDS_PER_CHUNK

    def test_lower_zone_max_words_per_chunk_matches(self):
        assert CAPTION_RULES.lower_zone_max_words_per_chunk == LOWER_ZONE_MAX_WORDS_PER_CHUNK

    def test_lower_zone_font_scale_matches(self):
        assert CAPTION_RULES.lower_zone_font_scale == _SAFE_ZONE_FONT_SCALE["lower"]


class TestLockedQualityGateChecksMatchRealChecks:
    def test_every_locked_check_name_is_a_real_registered_check(self):
        real_names = {fn.__name__.removeprefix("_check_") for fn in ALL_CHECKS}
        for check_ref in LOCKED_QUALITY_GATE_CHECKS:
            assert check_ref.name in real_names, f"{check_ref.name!r} is not a real check in ALL_CHECKS"


class TestContentModes:
    def test_exactly_six_modes_defined(self):
        assert len(CONTENT_MODES) == 6

    def test_only_calculation_mode_is_implemented(self):
        """Editorial direction (2026-07-17 master-template lock pass):
        only mode A has a real, tested template as of this lock — the
        other five are documented, not implemented, and this test is the
        guardrail against silently claiming otherwise."""
        implemented = [m for m in CONTENT_MODES.values() if m.implemented]
        assert len(implemented) == 1
        assert implemented[0].key == "calculation"

    def test_every_mode_has_at_least_one_example_topic(self):
        for mode in CONTENT_MODES.values():
            assert len(mode.example_topics) > 0


class TestCalculationProofPhases:
    def test_exactly_four_phases_a_through_d(self):
        assert [p.name for p in CALCULATION_PROOF_PHASES] == ["A", "B", "C", "D"]


class TestChannelPositioning:
    def test_cta_never_mentions_investing_specifically(self):
        assert "invest" not in LOCKED_CTA.lower()

    def test_cta_is_broad_not_calculation_only(self):
        assert "math" not in LOCKED_CTA.lower()
        assert "calculat" not in LOCKED_CTA.lower()

    def test_brand_card_subtext_matches_channel_promise(self):
        assert CHANNEL_PROMISE.upper() in BRAND_CARD_SUBTEXT.replace("\n", " ")


class TestTextAgnosticSupportingVisuals:
    """2026-07-17 final template correction: a real, confirmed defect —
    an English query ("handwritten ledger notebook close up") surfaced
    real footage with visible Arabic writing. Cross-checks the actual
    query pool and exclusion list stay consistent with the documented
    text-agnostic rule, so this can't silently regress."""

    _WRITING_RISK_TERMS = ("handwritten", "writing", "written", "notebook writing")

    def test_reset_explanation_queries_never_invite_visible_writing(self):
        for query in _RESET_EXPLANATION_QUERIES:
            for risky in self._WRITING_RISK_TERMS:
                assert risky not in query.lower(), f"query {query!r} risks surfacing visible writing ({risky!r})"

    def test_exclusion_list_covers_the_confirmed_defect_categories(self):
        combined = " ".join(FINANCE_GROWTH_EXCLUDED_TERMS).lower()
        for must_have in ("handwriting", "handwritten text", "written text", "newspaper", "tax form"):
            assert must_have in combined

    def test_prohibited_examples_are_reflected_in_the_real_exclusion_list(self):
        """Not every prohibited example maps 1:1 to an exclusion term
        (some are query-pool-level, not exclusion-list-level) — this
        checks the ones that plausibly should be, so the documented rule
        and the real enforcement mechanism don't quietly diverge."""
        combined = " ".join(FINANCE_GROWTH_EXCLUDED_TERMS).lower()
        assert "newspaper headlines" in TEXT_AGNOSTIC_PROHIBITED_EXAMPLES
        assert "newspaper" in combined
        assert "tax forms" in TEXT_AGNOSTIC_PROHIBITED_EXAMPLES
        assert "tax form" in combined
