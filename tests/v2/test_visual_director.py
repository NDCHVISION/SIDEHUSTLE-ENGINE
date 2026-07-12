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
    VisualSourceStrategy,
    direct_scene_visual_source,
)


class TestDirectorDoesNotForceEverySceneToOneSource:
    def test_finance_proof_scene_with_template_uses_motion_graphics_only(self):
        strategy = direct_scene_visual_source("finance", "proof", "compound_100mo_20yr", has_real_graphic_template=True)
        assert strategy.primary_source == "motion_graphics"
        assert strategy.secondary_source is None

    def test_finance_hook_scene_with_template_uses_free_footage_primary(self):
        strategy = direct_scene_visual_source("finance", "hook", "compound_100mo_20yr", has_real_graphic_template=True)
        assert strategy.primary_source == "free_footage"

    def test_finance_explanation_scene_with_template_uses_free_footage_primary(self):
        strategy = direct_scene_visual_source("finance", "explanation", "compound_100mo_20yr", has_real_graphic_template=True)
        assert strategy.primary_source == "free_footage"

    def test_within_one_video_different_scenes_get_different_sources(self):
        """The core fix: a single video (compound_100mo_20yr) must not be
        forced entirely into one source type — proof stays generated,
        hook/explanation get real footage."""
        proof = direct_scene_visual_source("finance", "proof", "compound_100mo_20yr", has_real_graphic_template=True)
        hook = direct_scene_visual_source("finance", "hook", "compound_100mo_20yr", has_real_graphic_template=True)
        assert proof.primary_source != hook.primary_source


class TestFallbackNeverSilent:
    def test_footage_scenes_have_motion_graphics_as_explicit_secondary(self):
        """If footage search yields nothing usable, the fallback is the
        real counter graphic (never a generic/unrelated substitute, never
        an unlogged silent fallback) — the strategy names this explicitly."""
        strategy = direct_scene_visual_source("finance", "hook", "compound_100mo_20yr", has_real_graphic_template=True)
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
        strategy = direct_scene_visual_source("finance", "hook", "compound_100mo_20yr", has_real_graphic_template=True)
        assert len(strategy.search_queries) > 0

    def test_no_search_query_contains_a_banned_finance_term(self):
        """Positive-intent queries must never themselves be built from
        excluded concepts — this is the proactive half of exclusion
        enforcement (the reactive half is per-candidate filtering, tested
        in test_fetch_footage_provenance.py)."""
        strategy = direct_scene_visual_source("finance", "hook", "compound_100mo_20yr", has_real_graphic_template=True)
        for query in strategy.search_queries:
            for banned in FINANCE_GROWTH_EXCLUDED_TERMS:
                assert banned.lower() not in query.lower(), f"query {query!r} contains banned term {banned!r}"

    def test_exclusions_cover_the_explicitly_named_banned_categories(self):
        combined = " ".join(FINANCE_GROWTH_EXCLUDED_TERMS).lower()
        for must_have in ["trader", "crypto", "cash rain", "luxury car", "candlestick", "motivational"]:
            assert must_have in combined

    def test_proof_scene_has_no_exclusions_since_it_never_searches(self):
        strategy = direct_scene_visual_source("finance", "proof", "compound_100mo_20yr", has_real_graphic_template=True)
        assert strategy.exclusions == []

    def test_footage_scene_carries_ranking_criteria(self):
        strategy = direct_scene_visual_source("finance", "hook", "compound_100mo_20yr", has_real_graphic_template=True)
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
