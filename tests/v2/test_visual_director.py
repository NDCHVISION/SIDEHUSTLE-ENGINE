"""
tests/v2/test_visual_director.py
Tests for youtube/v2/visual_director.py — the Director's per-scene visual
source selection. Restores free-footage sourcing as a controlled, ranked
option alongside real motion graphics after an earlier over-correction
forced every scene of a graphics-template topic into motion_graphics only.

Scoped strictly to the two real sources that exist today (motion_graphics,
free_footage) plus their combination (hybrid, at the video level — the
current renderer concatenates whole clips, it doesn't composite multiple
sources within one scene). No internal-asset-library concept anywhere —
that was explicitly deferred, not approved, and must not be referenced.

Run: python -m pytest tests/v2/test_visual_director.py -v
"""

from v2.visual_director import (
    FINANCE_GROWTH_EXCLUDED_TERMS,
    TEMPLATE_FAMILIES,
    VisualSourceStrategy,
    direct_scene_visual_source,
    family_for_topic,
)


class TestDirectorDoesNotForceEverySceneToOneSource:
    def test_finance_proof_scene_with_template_uses_motion_graphics_only(self):
        strategy = direct_scene_visual_source("finance", "proof", "compound_100mo_20yr", has_real_graphic_template=True)
        assert strategy.primary_source == "motion_graphics"
        assert strategy.secondary_source is None

    def test_finance_hook_scene_with_template_uses_motion_graphics_primary(self):
        """Editorial direction (creative-refinement pass): generic cloud
        footage does not create curiosity in the first second — the hook
        beat now gets the stacking numeric reveal
        (finance_graphics.render_hook_reveal_clip), matching proof's
        unconditional-graphic, no-footage-fallback pattern."""
        strategy = direct_scene_visual_source("finance", "hook", "compound_100mo_20yr", has_real_graphic_template=True)
        assert strategy.primary_source == "motion_graphics"
        assert strategy.secondary_source is None

    def test_finance_explanation_scene_with_template_uses_free_footage_primary(self):
        strategy = direct_scene_visual_source("finance", "explanation", "compound_100mo_20yr", has_real_graphic_template=True)
        assert strategy.primary_source == "free_footage"

    def test_within_one_video_different_scenes_get_different_sources(self):
        """The core fix: a single video (compound_100mo_20yr) must not be
        forced entirely into one source type — proof and hook are both
        code-generated graphics, but explanation still gets real footage,
        so the video isn't one uniform source type end to end."""
        proof = direct_scene_visual_source("finance", "proof", "compound_100mo_20yr", has_real_graphic_template=True)
        explanation = direct_scene_visual_source("finance", "explanation", "compound_100mo_20yr", has_real_graphic_template=True)
        assert proof.primary_source != explanation.primary_source

    def test_bank_interest_explanation_scene_uses_motion_graphic_not_footage(self):
        """NDCH Proof Engine System Explanation final defect correction
        mission (2026-07-21): se_how_banks_make_money's explanation beat
        previously used the same free_footage default as every other
        topic, which surfaced a real, confirmed defect — visible
        handwritten text in the returned stock clip. Topic-specific
        override eliminates footage sourcing for this beat entirely."""
        strategy = direct_scene_visual_source("finance", "explanation", "se_how_banks_make_money", has_real_graphic_template=True)
        assert strategy.primary_source == "motion_graphics"

    def test_other_topics_explanation_scene_is_unaffected(self):
        """The override is topic-specific — every other topic's
        explanation beat keeps its existing free_footage behavior."""
        strategy = direct_scene_visual_source("finance", "explanation", "compound_100mo_20yr", has_real_graphic_template=True)
        assert strategy.primary_source == "free_footage"
        strategy2 = direct_scene_visual_source("finance", "explanation", "dc_rent_vs_buy_breakeven", has_real_graphic_template=True)
        assert strategy2.primary_source == "free_footage"

    def test_hook_and_proof_are_both_motion_graphics_but_never_disagree_with_footage_scene(self):
        hook = direct_scene_visual_source("finance", "hook", "compound_100mo_20yr", has_real_graphic_template=True)
        proof = direct_scene_visual_source("finance", "proof", "compound_100mo_20yr", has_real_graphic_template=True)
        assert hook.primary_source == proof.primary_source == "motion_graphics"


class TestFallbackNeverSilent:
    def test_hook_has_no_fallback_needed(self):
        """Matches proof's pattern: a hook this specific (the topic's own
        real numbers) has no generic-footage substitute worth falling
        back to — refusing to render is more honest than a silent
        substitute."""
        strategy = direct_scene_visual_source("finance", "hook", "compound_100mo_20yr", has_real_graphic_template=True)
        assert strategy.secondary_source is None
        assert strategy.fallback_source is None

    def test_footage_scenes_have_motion_graphics_as_explicit_secondary(self):
        """If footage search yields nothing usable, the fallback is the
        real counter graphic (never a generic/unrelated substitute, never
        an unlogged silent fallback) — the strategy names this explicitly.
        Explanation is now the only footage-primary Finance scene with a
        real graphic template (hook moved to motion_graphics-only)."""
        strategy = direct_scene_visual_source("finance", "explanation", "compound_100mo_20yr", has_real_graphic_template=True)
        assert strategy.secondary_source == "motion_graphics"

    def test_proof_scene_has_no_fallback_needed(self):
        strategy = direct_scene_visual_source("finance", "proof", "compound_100mo_20yr", has_real_graphic_template=True)
        assert strategy.secondary_source is None
        assert strategy.fallback_source is None


class TestNoTemplateFallsBackToExistingBehavior:
    def test_finance_topic_without_template_is_free_footage_only(self):
        strategy = direct_scene_visual_source("finance", "proof", "mortgage_30yr_interest", has_real_graphic_template=False)
        assert strategy.primary_source == "free_footage"
        assert strategy.secondary_source is None

    def test_tech_channel_unaffected(self):
        strategy = direct_scene_visual_source("tech", "hook", "pdf_to_course_v2", has_real_graphic_template=False)
        assert strategy.primary_source == "free_footage"

    def test_luxury_channel_unaffected(self):
        strategy = direct_scene_visual_source("luxury", "proof", "watch_price_breakdown_v1", has_real_graphic_template=False)
        assert strategy.primary_source == "free_footage"


class TestSearchQueriesAndExclusions:
    def test_footage_scene_has_real_search_queries(self):
        strategy = direct_scene_visual_source("finance", "explanation", "compound_100mo_20yr", has_real_graphic_template=True)
        assert len(strategy.search_queries) > 0

    def test_hook_scene_has_no_search_queries_for_its_own_primary_content(self):
        """The hook beat's PRIMARY content (primary_source/secondary_source/
        fallback_source) never searches — unchanged. search_queries/
        exclusions ARE now populated, but describe the hybrid BACKGROUND
        layer's search only (see TestHybridAttentionArchitectureFields),
        same quality bar as any other free-footage scene — never empty,
        never missing exclusion coverage."""
        strategy = direct_scene_visual_source("finance", "hook", "compound_100mo_20yr", has_real_graphic_template=True)
        assert strategy.secondary_source is None
        assert strategy.fallback_source is None
        assert len(strategy.search_queries) > 0
        assert len(strategy.exclusions) > 0
        for query in strategy.search_queries:
            for banned in FINANCE_GROWTH_EXCLUDED_TERMS:
                assert banned.lower() not in query.lower(), f"query {query!r} contains banned term {banned!r}"

    def test_no_search_query_contains_a_banned_finance_term(self):
        """Positive-intent queries must never themselves be built from
        excluded concepts — this is the proactive half of exclusion
        enforcement (the reactive half is per-candidate filtering, tested
        in test_fetch_footage_provenance.py)."""
        strategy = direct_scene_visual_source("finance", "explanation", "compound_100mo_20yr", has_real_graphic_template=True)
        for query in strategy.search_queries:
            for banned in FINANCE_GROWTH_EXCLUDED_TERMS:
                assert banned.lower() not in query.lower(), f"query {query!r} contains banned term {banned!r}"

    def test_exclusions_cover_the_explicitly_named_banned_categories(self):
        combined = " ".join(FINANCE_GROWTH_EXCLUDED_TERMS).lower()
        for must_have in ["trader", "crypto", "cash rain", "luxury car", "candlestick", "motivational", "meme", "debtor", "money stack"]:
            assert must_have in combined

    def test_hook_query_pool_no_longer_contains_the_confirmed_offending_query(self):
        """Regression test for the real, confirmed defect: 'calendar
        pages turning close up' surfaced real Pexels footage with visible
        multi-language day-of-week labels. Removed outright, not just
        added to the exclusion list, since the offending content was
        baked into the video frame, not a tag the query itself surfaced."""
        strategy = direct_scene_visual_source("finance", "hook", "compound_100mo_20yr", has_real_graphic_template=True)
        assert "calendar pages turning close up" not in strategy.search_queries

    def test_exclusions_cover_text_agnostic_visual_enforcement_categories(self):
        """NDCH Finance V2 Canonical Evidence Contract mission, Phase 6 —
        the confirmed defect (a calendar with visible multi-language day
        labels) plus the general category it belongs to."""
        combined = " ".join(FINANCE_GROWTH_EXCLUDED_TERMS).lower()
        for must_have in [
            "calendar with visible dates", "day of week labels", "multilingual calendar",
            "institution name", "baked-in captions", "title card", "foreign language text",
        ]:
            assert must_have in combined

    def test_proof_scene_has_exclusions_for_its_hybrid_background_search(self):
        """Proof's PRIMARY content (the counter) never searches — its
        secondary_source/fallback_source stay None, unchanged. exclusions
        now cover the hybrid BACKGROUND layer's search, same as hook's
        (see TestHybridAttentionArchitectureFields) — the gap this test
        used to assert (no exclusions at all) would have meant the
        atmospheric background footage had zero protection against
        finance-cliché imagery."""
        strategy = direct_scene_visual_source("finance", "proof", "compound_100mo_20yr", has_real_graphic_template=True)
        assert strategy.secondary_source is None
        assert strategy.fallback_source is None
        assert len(strategy.exclusions) > 0

    def test_footage_scene_carries_ranking_criteria(self):
        strategy = direct_scene_visual_source("finance", "explanation", "compound_100mo_20yr", has_real_graphic_template=True)
        assert len(strategy.ranking_criteria) > 0


class TestVisualSourceStrategySerialization:
    def test_as_dict_round_trips_all_fields(self):
        strategy = VisualSourceStrategy(
            scene_purpose="hook", primary_source="free_footage", secondary_source="motion_graphics",
            fallback_source=None, search_intent="test intent", search_queries=["a", "b"],
            exclusions=["c"], ranking_criteria=["d"], cache_policy="test policy",
        )
        d = strategy.as_dict()
        assert d["scene_purpose"] == "hook"
        assert d["primary_source"] == "free_footage"
        assert d["secondary_source"] == "motion_graphics"
        assert d["search_queries"] == ["a", "b"]
        assert d["exclusions"] == ["c"]
        assert d["cache_policy"] == "test policy"

    def test_every_strategy_from_the_director_has_no_internal_asset_library_reference(self):
        """Explicit guard against scope creep — no strategy this Director
        produces may reference a source type other than the two that
        actually exist plus their combination."""
        for channel, purpose, topic, has_template in [
            ("finance", "proof", "compound_100mo_20yr", True),
            ("finance", "hook", "compound_100mo_20yr", True),
            ("finance", "proof", "mortgage_30yr_interest", False),
            ("tech", "hook", "pdf_to_course_v2", False),
            ("luxury", "proof", "watch_price_breakdown_v1", False),
        ]:
            strategy = direct_scene_visual_source(channel, purpose, topic, has_template)
            for source in (strategy.primary_source, strategy.secondary_source, strategy.fallback_source):
                assert source in (None, "motion_graphics", "free_footage", "hybrid")


class TestTemplateFamilies:
    """TEMPLATE_FAMILIES/family_for_topic() — structure-only families that
    refuse to render for any topic not explicitly listed in
    topics_implemented, matching finance_graphics.py's counter_spec_for_topic
    'return None, never fabricate' contract."""

    def test_compound_100mo_20yr_belongs_to_time_and_compounding(self):
        assert family_for_topic("compound_100mo_20yr") == "TIME_AND_COMPOUNDING"

    def test_unknown_topic_returns_none(self):
        assert family_for_topic("some_topic_with_no_real_evidence") is None

    def test_dc_rent_vs_buy_breakeven_belongs_to_cost_and_tradeoff(self):
        """Decision Comparison family (Phase 6, NDCH Finance V2 Proof
        Architecture mission) — the first real topic in COST_AND_TRADEOFF,
        backed by finance_graphics.comparison_spec_for_topic()."""
        assert family_for_topic("dc_rent_vs_buy_breakeven") == "COST_AND_TRADEOFF"

    def test_se_how_banks_make_money_belongs_to_system_explanation(self):
        """System Explanation family (NDCH Proof Engine V1 mission) — the
        first real topic in SYSTEM_EXPLANATION, backed by
        finance_graphics.flow_diagram_spec_for_topic()."""
        assert family_for_topic("se_how_banks_make_money") == "SYSTEM_EXPLANATION"

    def test_system_explanation_has_machine_readable_family_rules(self):
        """NDCH Proof Engine bank-interest pilot correction mission
        (2026-07-20) — docs/v2/proof_engine/SYSTEM_EXPLANATION_FAMILY_RULES.md's
        required-stage-category and simplification-classification rules
        must exist as structured config, not only prose."""
        rules = TEMPLATE_FAMILIES["SYSTEM_EXPLANATION"]["family_rules"]
        assert set(rules["required_stage_categories"]) == {
            "inputs", "mechanism", "constraints_or_transformation", "outputs", "implication",
        }
        assert set(rules["simplification_classes"]) == {
            "harmless_abstraction", "qualified_approximation", "prohibited_distortion",
        }
        assert "gross_vs_net" in rules["required_distinctions"]

    def test_only_three_families_have_implemented_topics(self):
        """Updated by the Finance exemplar-promotion + second-grammar mission
        (2026-07-22/23): TIME_AND_COMPOUNDING and COST_AND_TRADEOFF each grew
        from one pilot topic to four (the original pilot plus three real,
        evidence-backed topics validating calculation_curve_v1 /
        decision_comparison_condition_map_v1), and SYSTEM_EXPLANATION grew
        from one to three (two promoted exemplars, no grammar redesign). This
        is intentional expansion, not scope creep — the guard below still
        enforces that every OTHER family stays empty.

        Finance production batch 002 (2026-08-30) added six more real,
        evidence-backed topics to these same three families — no new
        family, no grammar redesign, same reuse-before-build discipline as
        the mission above. Asserted as set membership (not list equality)
        so future additions in this exact spirit don't require reordering
        this test — the real invariant is "every listed topic actually has
        a real spec," covered separately by
        TestFlowDiagramSpecForTopic/TestConditionMapSpecForTopic/etc. in
        test_finance_graphics.py, not this test's job to re-verify."""
        implemented = {name: fam["topics_implemented"] for name, fam in TEMPLATE_FAMILIES.items()}
        assert set(implemented["TIME_AND_COMPOUNDING"]) == {
            "compound_100mo_20yr", "calc_mortgage_amortization",
            "calc_emergency_fund_runway", "calc_debt_payoff_timeline",
            "calc_car_loan_total_cost", "calc_retirement_savings_timeline",
        }
        assert set(implemented["COST_AND_TRADEOFF"]) == {
            "dc_rent_vs_buy_breakeven", "dc_15yr_vs_30yr_mortgage",
            "dc_avalanche_vs_snowball", "dc_high_deductible_vs_low_deductible",
            "dc_fixed_vs_variable_rate", "dc_lease_vs_buy_car",
        }
        assert set(implemented["SYSTEM_EXPLANATION"]) == {
            "se_how_banks_make_money", "se_credit_card_payment_flow", "se_index_fund_tracking",
            "se_how_credit_scores_work", "se_how_insurance_pools_risk", "se_how_inflation_erodes_value",
        }
        implemented_families = ("TIME_AND_COMPOUNDING", "COST_AND_TRADEOFF", "SYSTEM_EXPLANATION")
        for name, topics in implemented.items():
            if name not in implemented_families:
                assert topics == [], f"{name} should have no implemented topics yet"

    def test_every_family_has_six_beats_and_matching_default_modes(self):
        for name, fam in TEMPLATE_FAMILIES.items():
            assert fam["beat_sequence"] == ["hook", "proof", "reset", "explanation", "payoff", "brand_close"], name
            assert set(fam["default_modes"]) == set(fam["beat_sequence"]), name


class TestHybridAttentionArchitectureFields:
    """Additive VisualSourceStrategy fields (hybrid_enabled,
    secondary_visual_mode, conceptual_justification, etc.) — orthogonal to
    primary_source/secondary_source, which keep their original meaning
    (unchanged, still asserted by TestDirectorDoesNotForceEverySceneToOneSource
    and TestFallbackNeverSilent above)."""

    def test_proof_scene_is_hybrid_with_atmospheric_background(self):
        strategy = direct_scene_visual_source("finance", "proof", "compound_100mo_20yr", has_real_graphic_template=True)
        assert strategy.hybrid_enabled is True
        assert strategy.secondary_visual_mode == "ATMOSPHERIC_FOOTAGE"
        assert strategy.conceptual_justification
        assert strategy.maximum_duration_seconds == 13.0

    def test_hook_scene_is_hybrid_with_atmospheric_background(self):
        strategy = direct_scene_visual_source("finance", "hook", "compound_100mo_20yr", has_real_graphic_template=True)
        assert strategy.hybrid_enabled is True
        assert strategy.secondary_visual_mode == "ATMOSPHERIC_FOOTAGE"
        assert strategy.maximum_duration_seconds == 4.0

    def test_hook_and_proof_share_the_same_conceptual_justification_text(self):
        """Both hybrid scenes reuse the same atmospheric archetype
        (enforced distinct at the asset-resolution layer in
        live_generation.py, not here) — the Director's justification text
        for why cloud motion is appropriate is identical for both."""
        hook = direct_scene_visual_source("finance", "hook", "compound_100mo_20yr", has_real_graphic_template=True)
        proof = direct_scene_visual_source("finance", "proof", "compound_100mo_20yr", has_real_graphic_template=True)
        assert hook.conceptual_justification == proof.conceptual_justification

    def test_reset_scene_is_pure_footage_not_hybrid(self):
        strategy = direct_scene_visual_source("finance", "reset", "compound_100mo_20yr", has_real_graphic_template=True)
        assert strategy.primary_source == "free_footage"
        assert strategy.hybrid_enabled is False
        assert strategy.search_queries

    def test_reset_scene_uses_secondary_source_not_fallback_source_for_graphic_fallback(self):
        """live_generation.py's main loop routes on
        strategy.get('secondary_source') == 'motion_graphics' to reach the
        footage-search-with-graphic-fallback path — fallback_source is
        reporting-only. A regression here would silently misroute reset
        scenes to the older, non-provenance-tracked fetch path."""
        strategy = direct_scene_visual_source("finance", "reset", "compound_100mo_20yr", has_real_graphic_template=True)
        assert strategy.secondary_source == "motion_graphics"
        assert strategy.fallback_source is None

    def test_payoff_scene_is_motion_graphics_and_now_hybrid(self):
        """Editorial direction (review of the 2026-07-14 validation
        render, item 8): a bare number on a vacant black frame reads as
        visually dead at the reel's culmination — payoff is now hybrid, a
        darkened continuation of proof's atmospheric footage, while the
        primary TAUGHT content stays the generated graphic (unchanged)."""
        strategy = direct_scene_visual_source("finance", "payoff", "compound_100mo_20yr", has_real_graphic_template=True)
        assert strategy.primary_source == "motion_graphics"
        assert strategy.hybrid_enabled is True
        assert strategy.secondary_visual_mode == "ATMOSPHERIC_FOOTAGE"

    def test_brand_close_scene_is_motion_graphics_not_hybrid(self):
        """The restrained CTA end card is deliberately text-only — no
        footage search, no competing visual right after payoff."""
        strategy = direct_scene_visual_source("finance", "brand_close", "compound_100mo_20yr", has_real_graphic_template=True)
        assert strategy.primary_source == "motion_graphics"
        assert strategy.hybrid_enabled is False

    def test_explanation_scene_has_no_hybrid_fields_set(self):
        """Explanation keeps its original free-footage-with-graphic-
        fallback behavior — no background-layering hybrid fields."""
        strategy = direct_scene_visual_source("finance", "explanation", "compound_100mo_20yr", has_real_graphic_template=True)
        assert strategy.hybrid_enabled is False
        assert strategy.secondary_visual_mode is None

    def test_non_finance_or_no_template_scenes_have_every_new_field_at_its_inert_default(self):
        for channel, purpose, topic, has_template in [
            ("finance", "proof", "mortgage_30yr_interest", False),
            ("tech", "hook", "pdf_to_course_v2", False),
            ("luxury", "proof", "watch_price_breakdown_v1", False),
        ]:
            strategy = direct_scene_visual_source(channel, purpose, topic, has_template)
            assert strategy.hybrid_enabled is False
            assert strategy.secondary_visual_mode is None
            assert strategy.conceptual_justification is None
            assert strategy.maximum_duration_seconds is None

    def test_as_dict_includes_every_hybrid_field(self):
        strategy = direct_scene_visual_source("finance", "proof", "compound_100mo_20yr", has_real_graphic_template=True)
        d = strategy.as_dict()
        for key in (
            "hybrid_enabled", "secondary_visual_mode", "conceptual_justification",
            "background_motion_requirement", "protected_text_region", "caption_density",
            "maximum_duration_seconds", "transition_in", "transition_out",
        ):
            assert key in d
        assert d["hybrid_enabled"] is True
