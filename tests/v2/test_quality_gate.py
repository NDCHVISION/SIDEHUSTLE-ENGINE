"""
tests/v2/test_quality_gate.py
Quality Gate tests — a deterministic rules engine, fully testable with
synthetic inputs standing in for upstream engine outputs.

Run: python -m pytest tests/v2/test_quality_gate.py -v
"""

import pytest
from v2.evidence import EvidenceBrief, check_calculation, scan_for_overclaims
from v2.quality_gate import QualityGateInputs, run_quality_gate
from v2.schema import SceneRecord


def make_scene(video_id="vid_1", novelty=7.0, relevance=7.0, media_type="motion_graphic", start=0.0, end=4.0):
    return SceneRecord(
        video_id=video_id, narration_start=start, narration_end=end, purpose="proof",
        visual_subject="running total", visual_action="counting up", media_type=media_type,
        expected_duration=end - start, transition_reason="narration beat change",
        semantic_relevance_score=relevance, novelty_score=novelty,
    )


def make_passing_brief(channel="finance"):
    if channel == "finance":
        check = check_calculation("compound interest", claimed_value=52000, computed_value=52093)
        brief = EvidenceBrief(video_id="vid_1", channel="finance", central_question="q", core_claim="c", calculation_checks=[check])
    elif channel == "tech":
        brief = EvidenceBrief(video_id="vid_1", channel="tech", central_question="q", core_claim="c", demonstration_requirements=["show real input/output"])
    else:
        from v2.evidence import EvidenceItem
        brief = EvidenceBrief(
            video_id="vid_1", channel="luxury", central_question="q", core_claim="c",
            evidence_found=[EvidenceItem(text="Craftsmanship description with no hard number", source_quality="unverified")],
        )
    brief.validation_status = "passed"
    return brief


def make_passing_inputs(channel="finance", **overrides) -> QualityGateInputs:
    defaults = dict(
        video_id="vid_1",
        channel=channel,
        topic_score=7.5,
        evidence_brief=make_passing_brief(channel),
        scenes=[
            make_scene(novelty=6.0, relevance=8.0, end=4.0, media_type="screen_recording" if channel == "tech" else "motion_graphic"),
            make_scene(novelty=8.0, relevance=8.0, start=4.0, end=20.0, media_type="screen_recording" if channel == "tech" else "motion_graphic"),
            make_scene(novelty=7.0, relevance=7.0, start=20.0, end=35.0, media_type="screen_recording" if channel == "tech" else "motion_graphic"),
        ],
        format_id=f"{channel}.some_format",
        media_types_used=["motion_graphic"] if channel == "finance" else (
            ["screen_recording"] if channel == "tech" else ["licensed_stock"]
        ),
        exact_duplicate_found=False,
        near_duplicate_count=0,
        cta_type="subscribe",
        affiliate_keyword_matched=None,
        audio_file_exists=True,
        audio_duration_seconds=35.0,
        duration_seconds=35.0,
        target_duration_range=(20.0, 40.0),
        output_file_valid=True,
        title_length=45,
        description_length=200,
        tag_count=8,
        scene_asset_files_valid=True,
    )
    defaults.update(overrides)
    return QualityGateInputs(**defaults)


class TestFullyPassingVideo:
    def test_finance_video_passes_all_checks(self):
        result = run_quality_gate(make_passing_inputs("finance"))
        assert result.passed is True
        assert result.requires_human_review is False
        assert len(result.failed_checks) == 0

    def test_tech_video_passes_all_checks(self):
        result = run_quality_gate(make_passing_inputs("tech"))
        assert result.passed is True

    def test_luxury_video_passes_all_checks(self):
        result = run_quality_gate(make_passing_inputs("luxury"))
        assert result.passed is True


class TestIndividualRejections:
    def test_low_topic_score_rejects(self):
        result = run_quality_gate(make_passing_inputs(topic_score=2.0))
        assert result.passed is False
        assert any(c.name == "topic_passed_scoring" for c in result.failed_checks)

    def test_failed_evidence_rejects(self):
        brief = make_passing_brief("finance")
        brief.validation_status = "refused"
        result = run_quality_gate(make_passing_inputs(evidence_brief=brief))
        assert result.passed is False
        assert any(c.name == "evidence_sufficient" for c in result.failed_checks)

    def test_overclaim_flags_reject(self):
        brief = make_passing_brief("finance")
        brief.overclaim_flags = scan_for_overclaims("This is guaranteed to work.")
        result = run_quality_gate(make_passing_inputs(evidence_brief=brief))
        assert result.passed is False
        assert any(c.name == "no_unsupported_claims" for c in result.failed_checks)

    def test_exact_duplicate_rejects(self):
        result = run_quality_gate(make_passing_inputs(exact_duplicate_found=True))
        assert result.passed is False
        assert any(c.name == "duplicate_threshold" for c in result.failed_checks)

    def test_excess_near_duplicates_warns_not_rejects(self):
        """Near-duplicates are a warn (human review), not an automatic reject."""
        result = run_quality_gate(make_passing_inputs(near_duplicate_count=5))
        assert result.passed is True  # warn doesn't block passed
        assert result.requires_human_review is True
        assert any(c.name == "duplicate_threshold" for c in result.warned_checks)

    def test_too_few_scenes_rejects(self):
        result = run_quality_gate(make_passing_inputs(scenes=[make_scene()]))
        assert result.passed is False
        assert any(c.name == "minimum_scene_changes" for c in result.failed_checks)

    def test_static_video_rejected(self):
        """
        Direct regression test for the audit's confirmed finding: a video
        with scenes that show no meaningful novelty-score spread (i.e. no
        real visual movement) must be rejected, not published.
        """
        static_scenes = [
            make_scene(novelty=5.0, relevance=7.0, end=4.0),
            make_scene(novelty=5.0, relevance=7.0, start=4.0, end=20.0),
            make_scene(novelty=5.0, relevance=7.0, start=20.0, end=35.0),
        ]
        result = run_quality_gate(make_passing_inputs(scenes=static_scenes))
        assert result.passed is False
        assert any(c.name == "no_accidental_static_video" for c in result.failed_checks)

    def test_moving_video_passes_static_check(self):
        moving_scenes = [
            make_scene(novelty=3.0, relevance=7.0, end=4.0),
            make_scene(novelty=9.0, relevance=7.0, start=4.0, end=20.0),
            make_scene(novelty=5.0, relevance=7.0, start=20.0, end=35.0),
        ]
        result = run_quality_gate(make_passing_inputs(scenes=moving_scenes))
        static_check = [c for c in result.passed_checks if c.name == "no_accidental_static_video"]
        assert len(static_check) == 1

    def test_affiliate_cta_without_match_rejects(self):
        result = run_quality_gate(
            make_passing_inputs(cta_type="affiliate", affiliate_keyword_matched=False)
        )
        assert result.passed is False
        assert any(c.name == "no_forced_affiliate_mismatch" for c in result.failed_checks)

    def test_affiliate_cta_with_match_passes(self):
        result = run_quality_gate(
            make_passing_inputs(cta_type="affiliate", affiliate_keyword_matched=True)
        )
        assert result.passed is True

    def test_wrong_channel_media_type_rejects(self):
        """Tech video using ai_video (not in Tech's allowed media list at all) must reject."""
        result = run_quality_gate(
            make_passing_inputs("tech", media_types_used=["ai_video"])
        )
        assert result.passed is False
        assert any(c.name == "channel_identity_match" for c in result.failed_checks)

    def test_missing_audio_rejects(self):
        result = run_quality_gate(make_passing_inputs(audio_file_exists=False, audio_duration_seconds=0))
        assert result.passed is False
        assert any(c.name == "audio_present_and_intelligible" for c in result.failed_checks)

    def test_duration_outside_range_warns(self):
        result = run_quality_gate(make_passing_inputs(duration_seconds=90.0, target_duration_range=(20.0, 40.0)))
        assert result.passed is True  # warn only
        assert result.requires_human_review is True

    def test_corrupted_assets_reject(self):
        result = run_quality_gate(make_passing_inputs(scene_asset_files_valid=False))
        assert result.passed is False

    def test_invalid_output_file_rejects(self):
        result = run_quality_gate(make_passing_inputs(output_file_valid=False))
        assert result.passed is False

    def test_oversized_title_rejects(self):
        result = run_quality_gate(make_passing_inputs(title_length=150))
        assert result.passed is False
        assert any(c.name == "upload_metadata_valid" for c in result.failed_checks)


class TestAggregateBehavior:
    def test_multiple_failures_all_reported(self):
        result = run_quality_gate(
            make_passing_inputs(topic_score=1.0, exact_duplicate_found=True, audio_file_exists=False)
        )
        failed_names = {c.name for c in result.failed_checks}
        assert "topic_passed_scoring" in failed_names
        assert "duplicate_threshold" in failed_names
        assert "audio_present_and_intelligible" in failed_names

    def test_warn_only_video_still_passes_but_needs_review(self):
        result = run_quality_gate(make_passing_inputs(near_duplicate_count=10))
        assert result.passed is True
        assert result.requires_human_review is True


class TestSceneFulfillment:
    """youtube/v2/compositor.py's analyze_scene_fulfillment() results
    plugged into the gate — direct fix for the confirmed defect where a
    video whose required proof scene was silently dropped still passed
    _check_live_render_has_real_visual_variance (aggregate, whole-video
    variance can't see a single missing scene)."""

    def _fulfillment(self, passed=True, scene_id="scn_1", purpose="proof", reason=None):
        from v2.compositor import SceneFulfillmentResult
        return SceneFulfillmentResult(
            scene_id=scene_id, purpose=purpose, expected_asset="/fake/asset.mp4",
            expected_start=4.0, expected_end=20.0, detected=passed,
            similarity_score=0.9 if passed else 0.2, variance_score=0.05,
            fallback_used=False, passed=passed, failure_reason=reason,
        )

    def test_not_supplied_is_na_and_passes(self):
        result = run_quality_gate(make_passing_inputs())
        assert any(c.name == "scene_fulfillment" and c.passed for c in result.passed_checks)

    def test_all_scenes_passing_fulfillment_passes(self):
        result = run_quality_gate(make_passing_inputs(
            scene_fulfillment_results=[self._fulfillment(passed=True)],
        ))
        assert result.passed is True
        assert any(c.name == "scene_fulfillment" for c in result.passed_checks)

    def test_required_proof_scene_not_detected_rejects_the_whole_video(self):
        """The exact confirmed scenario: proof scene's real asset never
        appeared in its window — this must reject, not just warn, even if
        every other check (including aggregate visual variance) passes."""
        result = run_quality_gate(make_passing_inputs(
            scene_fulfillment_results=[
                self._fulfillment(passed=False, purpose="proof", reason="rendered window is black/near-flat — asset did not appear"),
            ],
        ))
        assert result.passed is False
        assert result.requires_human_review is True
        failed = next(c for c in result.failed_checks if c.name == "scene_fulfillment")
        assert "proof" in failed.message

    def test_generic_variance_elsewhere_cannot_mask_a_failed_required_scene(self):
        """Even with measured_visual_variance high (aggregate motion
        present somewhere in the video), a failed per-scene fulfillment
        result must still reject — this is the whole point of the check."""
        result = run_quality_gate(make_passing_inputs(
            measured_visual_variance=0.9,  # plenty of aggregate motion
            scene_fulfillment_results=[self._fulfillment(passed=False)],
        ))
        assert result.passed is False

    def test_one_failed_scene_among_several_passing_still_rejects(self):
        result = run_quality_gate(make_passing_inputs(
            scene_fulfillment_results=[
                self._fulfillment(passed=True, scene_id="scn_hook", purpose="hook"),
                self._fulfillment(passed=False, scene_id="scn_proof", purpose="proof"),
                self._fulfillment(passed=True, scene_id="scn_explanation", purpose="explanation"),
            ],
        ))
        assert result.passed is False
        failed = next(c for c in result.failed_checks if c.name == "scene_fulfillment")
        assert "scn_proof" in failed.message


class TestBackgroundAssetRepetitionWarning:
    """Editorial direction (item 10, review of the 2026-07-14 validation
    render): a single visual asset dominating the reel (or an "attention
    reset" that never actually resets the visual environment) is a real
    signal worth flagging, structural from the scene plan's own recorded
    asset paths."""

    def _scene(self, scene_id, purpose, source_asset_ids=None, background_asset_id=None, start=0.0, end=4.0, novelty=7.0):
        return SceneRecord(
            scene_id=scene_id, video_id="vid_1", narration_start=start, narration_end=end, purpose=purpose,
            visual_subject="x", visual_action="y", media_type="motion_graphic",
            expected_duration=end - start, transition_reason="beat change",
            semantic_relevance_score=7.0, novelty_score=novelty,
            source_asset_ids=source_asset_ids or [], background_asset_id=background_asset_id,
        )

    def test_no_repeated_asset_passes_cleanly(self):
        scenes = [
            self._scene("s1", "hook", background_asset_id="/fake/bg_a.mp4", novelty=5.0),
            self._scene("s2", "proof", background_asset_id="/fake/bg_b.mp4", start=4.0, end=17.0, novelty=8.0),
            self._scene("s3", "reset", source_asset_ids=["/fake/footage_c.mp4"], start=17.0, end=20.0, novelty=6.0),
        ]
        result = run_quality_gate(make_passing_inputs(scenes=scenes))
        check = next(c for c in result.passed_checks if c.name == "background_asset_repetition")
        assert check.passed is True

    def test_two_scenes_sharing_one_asset_is_the_tolerated_fallback_still_passes(self):
        """Constraint A's own documented fallback: hook and proof MAY
        share one background file (with a distinct overlay treatment)
        when no distinct candidate exists — two scenes sharing an asset
        is not itself a red flag. A third, unrelated scene is included
        only to satisfy the unrelated minimum-scene-count check."""
        scenes = [
            self._scene("s1", "hook", background_asset_id="/fake/bg_shared.mp4", novelty=5.0),
            self._scene("s2", "proof", background_asset_id="/fake/bg_shared.mp4", start=4.0, end=17.0, novelty=8.0),
            self._scene("s3", "reset", source_asset_ids=["/fake/footage_c.mp4"], start=17.0, end=20.0, novelty=6.0),
        ]
        result = run_quality_gate(make_passing_inputs(scenes=scenes))
        check = next(c for c in result.passed_checks if c.name == "background_asset_repetition")
        assert check.passed is True

    def test_three_or_more_scenes_sharing_one_asset_warns(self):
        scenes = [
            self._scene("s1", "hook", background_asset_id="/fake/bg_shared.mp4", novelty=5.0),
            self._scene("s2", "proof", background_asset_id="/fake/bg_shared.mp4", start=4.0, end=17.0, novelty=8.0),
            self._scene("s3", "payoff", background_asset_id="/fake/bg_shared.mp4", start=27.0, end=31.0, novelty=6.0),
        ]
        result = run_quality_gate(make_passing_inputs(scenes=scenes))
        assert result.passed is True  # warn-severity, never rejects
        assert result.requires_human_review is True
        warned = next(c for c in result.warned_checks if c.name == "background_asset_repetition")
        assert not warned.passed

    def test_a_reset_scene_landing_on_proofs_own_background_counts_toward_the_same_signal(self):
        """A 'false attention reset' — reset's own plain footage search
        happening to resolve to the identical file proof's background
        already used — is the same underlying signal as asset dominance,
        detected via the same check rather than a second, separate one."""
        scenes = [
            self._scene("s1", "hook", background_asset_id="/fake/bg_a.mp4", novelty=5.0),
            self._scene("s2", "proof", background_asset_id="/fake/bg_shared.mp4", start=4.0, end=17.0, novelty=8.0),
            self._scene("s3", "reset", source_asset_ids=["/fake/bg_shared.mp4"], start=17.0, end=20.0, novelty=6.0),
            self._scene("s4", "payoff", background_asset_id="/fake/bg_shared.mp4", start=27.0, end=31.0, novelty=6.5),
        ]
        result = run_quality_gate(make_passing_inputs(scenes=scenes))
        warned = next(c for c in result.warned_checks if c.name == "background_asset_repetition")
        assert not warned.passed


class TestProofSceneShowsRelationshipWarning:
    """Editorial direction (item 10): a pilot-topic proof scene not
    backed by a real generated graphic would show no computed numbers at
    all. Strictly scoped to purpose_family == "proof" — see the check's
    own docstring for why the bare `purpose` string isn't used."""

    def _scene(self, purpose_family, media_type, purpose="PROOF_GRAPHIC"):
        return SceneRecord(
            video_id="vid_1", narration_start=4.0, narration_end=17.0, purpose=purpose,
            purpose_family=purpose_family, visual_subject="x", visual_action="y", media_type=media_type,
            expected_duration=13.0, transition_reason="beat change",
            semantic_relevance_score=7.0, novelty_score=7.0,
        )

    def test_pilot_proof_scene_as_real_graphic_passes(self):
        scenes = [self._scene("proof", "motion_graphic")]
        result = run_quality_gate(make_passing_inputs(scenes=scenes))
        check = next(c for c in result.passed_checks if c.name == "proof_scene_shows_relationship")
        assert check.passed is True

    def test_pilot_proof_scene_not_a_graphic_warns(self):
        scenes = [self._scene("proof", "licensed_stock")]
        result = run_quality_gate(make_passing_inputs(scenes=scenes))
        warned = next(c for c in result.warned_checks if c.name == "proof_scene_shows_relationship")
        assert not warned.passed
        assert "licensed_stock" in warned.message

    def test_non_pilot_proof_scene_as_footage_is_not_flagged(self):
        """purpose_family is None for every non-pilot topic — a plain
        footage proof scene there is normal, existing, unchanged
        behavior, not a defect to warn about."""
        scenes = [self._scene(None, "licensed_stock", purpose="proof")]
        result = run_quality_gate(make_passing_inputs(scenes=scenes))
        check = next(c for c in result.passed_checks if c.name == "proof_scene_shows_relationship")
        assert check.passed is True
        assert "n/a" in check.message


class TestMasterTemplateLockChecks:
    """2026-07-17 master-template lock pass: the minimum quality-gate
    checks needed to enforce the locked template's own rules — captions
    stopping before the brand card, no duplicated end-card messaging, no
    orphaned caption fragments, and the final equation matching its
    canonical source. All four are optional-field-gated (None = n/a,
    passes) so non-compositor/non-finance callers are unaffected."""

    def _brand_close_scene(self, start=28.0, end=30.0):
        return SceneRecord(
            video_id="vid_1", narration_start=start, narration_end=end, purpose="BRAND_CLOSE",
            purpose_family="brand_close", visual_subject="x", visual_action="y", media_type="motion_graphic",
            expected_duration=end - start, transition_reason="beat change",
            semantic_relevance_score=5.0, novelty_score=5.0,
        )

    def test_no_caption_chunks_supplied_is_na_and_passes(self):
        result = run_quality_gate(make_passing_inputs(caption_chunks=None))
        for name in ("captions_stop_before_brand_card", "no_duplicated_end_card_messaging", "no_orphaned_caption_fragments"):
            check = next(c for c in result.passed_checks if c.name == name)
            assert check.passed is True
            assert "n/a" in check.message

    def test_captions_ending_before_brand_card_passes(self):
        scenes = [self._brand_close_scene()]
        chunks = [{"text": "Follow NDCH Finance", "start": 26.0, "end": 27.9}]
        result = run_quality_gate(make_passing_inputs(scenes=scenes, caption_chunks=chunks))
        check = next(c for c in result.passed_checks if c.name == "captions_stop_before_brand_card")
        assert check.passed is True

    def test_caption_running_into_brand_card_warns(self):
        scenes = [self._brand_close_scene(start=28.0)]
        chunks = [{"text": "the systems behind money", "start": 27.0, "end": 29.0}]
        result = run_quality_gate(make_passing_inputs(scenes=scenes, caption_chunks=chunks))
        warned = next(c for c in result.warned_checks if c.name == "captions_stop_before_brand_card")
        assert not warned.passed

    def test_caption_overlapping_brand_card_repeating_its_subtext_warns(self):
        scenes = [self._brand_close_scene(start=28.0)]
        chunks = [{"text": "the systems behind money and wealth", "start": 27.5, "end": 29.5}]
        result = run_quality_gate(make_passing_inputs(scenes=scenes, caption_chunks=chunks))
        warned = next(c for c in result.warned_checks if c.name == "no_duplicated_end_card_messaging")
        assert not warned.passed

    def test_caption_before_brand_card_speaking_the_cta_is_not_flagged(self):
        """Speaking the CTA once, before the card, is the intended
        design (narration + a visual echo) — only a caption OVERLAPPING
        the card's own window repeating its text is the real defect."""
        scenes = [self._brand_close_scene(start=28.0)]
        chunks = [{"text": "the systems behind money and wealth", "start": 20.0, "end": 21.5}]
        result = run_quality_gate(make_passing_inputs(scenes=scenes, caption_chunks=chunks))
        check = next(c for c in result.passed_checks if c.name == "no_duplicated_end_card_messaging")
        assert check.passed is True

    def test_single_word_orphan_fragment_warns(self):
        chunks = [{"text": "Most people think", "start": 0.0, "end": 1.0}, {"text": "matter", "start": 1.0, "end": 1.5}]
        result = run_quality_gate(make_passing_inputs(caption_chunks=chunks))
        warned = next(c for c in result.warned_checks if c.name == "no_orphaned_caption_fragments")
        assert not warned.passed
        assert "matter" in warned.message

    def test_all_multi_word_chunks_pass(self):
        chunks = [{"text": "Most people think", "start": 0.0, "end": 1.0}, {"text": "too small to matter.", "start": 1.0, "end": 2.5}]
        result = run_quality_gate(make_passing_inputs(caption_chunks=chunks))
        check = next(c for c in result.passed_checks if c.name == "no_orphaned_caption_fragments")
        assert check.passed is True

    def test_no_canonical_spec_supplied_is_na_and_passes(self):
        result = run_quality_gate(make_passing_inputs(canonical_financial_spec=None))
        check = next(c for c in result.passed_checks if c.name == "final_equation_matches_canonical_source")
        assert check.passed is True
        assert "n/a" in check.message

    def test_matching_equation_passes(self):
        spec = {"contributions": 24000, "growth": 28093, "balance": 52093}
        result = run_quality_gate(make_passing_inputs(canonical_financial_spec=spec))
        check = next(c for c in result.passed_checks if c.name == "final_equation_matches_canonical_source")
        assert check.passed is True

    def test_contradictory_equation_rejects_the_whole_video(self):
        """Direct regression test for the real, user-confirmed bug this
        check exists to catch: a balance that does not equal contributed
        + growth (e.g. $24,000 + $28,093 shown alongside a contradictory
        $39,753) must reject, not merely warn — this is the one defect
        priority the whole pass exists to prevent."""
        spec = {"contributions": 24000, "growth": 28093, "balance": 39753}
        result = run_quality_gate(make_passing_inputs(canonical_financial_spec=spec))
        assert result.passed is False
        failed = next(c for c in result.failed_checks if c.name == "final_equation_matches_canonical_source")
        assert not failed.passed


class TestDecisionComparisonHardening:
    """Decision Comparison family (Phase 6, NDCH Finance V2 Proof
    Architecture mission) — same numerical-integrity discipline as
    TestMasterTemplateLockHardening above, generalized to Decision
    Comparison's own two claims: which option wins, and where (if
    anywhere) the break-even point falls."""

    def test_no_canonical_spec_supplied_is_na_and_passes(self):
        result = run_quality_gate(make_passing_inputs(canonical_decision_comparison_spec=None))
        winner_check = next(c for c in result.passed_checks if c.name == "comparison_winner_matches_canonical_source")
        breakeven_check = next(c for c in result.passed_checks if c.name == "breakeven_marker_matches_canonical_source")
        assert winner_check.passed is True and "n/a" in winner_check.message
        assert breakeven_check.passed is True and "n/a" in breakeven_check.message

    def test_correct_winner_and_breakeven_pass(self):
        spec = {
            "option_a_final": 585_459, "option_b_final": -54_753,
            "asserted_winner": "b", "breakeven_year": 12.0, "asserted_breakeven_year": 12.0,
        }
        result = run_quality_gate(make_passing_inputs(canonical_decision_comparison_spec=spec))
        winner_check = next(c for c in result.passed_checks if c.name == "comparison_winner_matches_canonical_source")
        breakeven_check = next(c for c in result.passed_checks if c.name == "breakeven_marker_matches_canonical_source")
        assert winner_check.passed is True
        assert breakeven_check.passed is True

    def test_wrong_asserted_winner_rejects_the_whole_video(self):
        """Regression guard for the exact defect class this check exists
        to prevent: the graphic/script asserting option_a wins when
        option_b's final net cost is actually lower."""
        spec = {
            "option_a_final": 585_459, "option_b_final": -54_753,
            "asserted_winner": "a", "breakeven_year": 12.0, "asserted_breakeven_year": 12.0,
        }
        result = run_quality_gate(make_passing_inputs(canonical_decision_comparison_spec=spec))
        assert result.passed is False
        failed = next(c for c in result.failed_checks if c.name == "comparison_winner_matches_canonical_source")
        assert not failed.passed

    def test_fabricated_breakeven_year_rejects(self):
        """A break-even claim that doesn't match the canonically computed
        crossover — never a hand-picked or rounded-differently number."""
        spec = {
            "option_a_final": 585_459, "option_b_final": -54_753,
            "asserted_winner": "b", "breakeven_year": 12.0, "asserted_breakeven_year": 8.0,
        }
        result = run_quality_gate(make_passing_inputs(canonical_decision_comparison_spec=spec))
        assert result.passed is False
        failed = next(c for c in result.failed_checks if c.name == "breakeven_marker_matches_canonical_source")
        assert not failed.passed

    def test_asserting_a_breakeven_that_never_happens_rejects(self):
        """A topic whose series genuinely never crosses (computed=None)
        but whose script/graphic still asserts a break-even year is a
        fabricated crossover — must reject."""
        spec = {
            "option_a_final": 100_000, "option_b_final": 200_000,
            "asserted_winner": "a", "breakeven_year": None, "asserted_breakeven_year": 10.0,
        }
        result = run_quality_gate(make_passing_inputs(canonical_decision_comparison_spec=spec))
        assert result.passed is False
        failed = next(c for c in result.failed_checks if c.name == "breakeven_marker_matches_canonical_source")
        assert not failed.passed

    def test_no_crossover_and_none_asserted_is_consistent_and_passes(self):
        """'Renting wins the whole way' is a valid, real answer — not a
        missing check when neither side ever computes/asserts a break-even."""
        spec = {
            "option_a_final": 100_000, "option_b_final": 200_000,
            "asserted_winner": "a", "breakeven_year": None, "asserted_breakeven_year": None,
        }
        result = run_quality_gate(make_passing_inputs(canonical_decision_comparison_spec=spec))
        breakeven_check = next(c for c in result.passed_checks if c.name == "breakeven_marker_matches_canonical_source")
        assert breakeven_check.passed is True


class TestCanonicalEvidenceContractHardening:
    """NDCH Finance V2 Canonical Evidence Contract mission — the 7
    'blocking checks' Phase 5 explicitly asks for, plus the text-agnostic
    visual check. All reject severity except footage_text_agnostic_visual
    (three-tier, matching _check_hook_score's pattern)."""

    _PASSING_ALIGNMENT = {
        "supported_numbers": ["year 12"], "unsupported_numbers": [], "supported_claims": [],
        "unsupported_claims": [], "missing_required_qualifiers": [], "rounding_violations": [],
        "passed": True, "failure_reasons": [],
    }
    _FAILING_ALIGNMENT = {
        "supported_numbers": [], "unsupported_numbers": ["$50,000"], "supported_claims": [],
        "unsupported_claims": ["year range '7 to 10 years'"], "missing_required_qualifiers": ["results depend on the stated assumptions"],
        "rounding_violations": [], "passed": False,
        "failure_reasons": ["1 unsupported number(s)", "1 unsupported claim(s)", "missing required qualifier(s)"],
    }
    _PASSING_CROSS_MODAL = {
        "script_vs_contract": True, "captions_vs_contract": True, "graphics_vs_contract": True,
        "title_vs_contract": True, "description_vs_contract": True, "script_vs_graphics": True,
        "captions_vs_graphics": True, "passed": True, "failure_reasons": [],
    }
    _FAILING_CROSS_MODAL = {
        "script_vs_contract": False, "captions_vs_contract": True, "graphics_vs_contract": True,
        "title_vs_contract": True, "description_vs_contract": True, "script_vs_graphics": False,
        "captions_vs_graphics": True, "passed": False, "failure_reasons": ["script_vs_contract failed"],
    }

    def test_all_na_when_nothing_supplied(self):
        result = run_quality_gate(make_passing_inputs())
        names = {
            "canonical_evidence_contract_present", "script_evidence_alignment_passed",
            "cross_modal_numerical_consistency", "required_assumption_qualifier_present",
            "no_unsupported_financial_claims", "no_unapproved_rounding",
            "no_conflicting_break_even_result", "footage_text_agnostic_visual",
        }
        passed_names = {c.name for c in result.passed_checks}
        assert names <= passed_names

    def test_contract_present_and_alignment_passed_passes_everything(self):
        result = run_quality_gate(make_passing_inputs(
            canonical_evidence_contract_present=True,
            script_evidence_alignment=self._PASSING_ALIGNMENT,
            cross_modal_alignment_result=self._PASSING_CROSS_MODAL,
        ))
        assert result.passed is True

    def test_contract_absent_rejects(self):
        result = run_quality_gate(make_passing_inputs(canonical_evidence_contract_present=False))
        assert result.passed is False
        failed = next(c for c in result.failed_checks if c.name == "canonical_evidence_contract_present")
        assert not failed.passed

    def test_script_alignment_failed_rejects(self):
        result = run_quality_gate(make_passing_inputs(
            canonical_evidence_contract_present=True,
            script_evidence_alignment=self._FAILING_ALIGNMENT,
        ))
        assert result.passed is False
        failed = next(c for c in result.failed_checks if c.name == "script_evidence_alignment_passed")
        assert not failed.passed

    def test_cross_modal_contradiction_rejects(self):
        result = run_quality_gate(make_passing_inputs(
            canonical_evidence_contract_present=True,
            script_evidence_alignment=self._PASSING_ALIGNMENT,
            cross_modal_alignment_result=self._FAILING_CROSS_MODAL,
        ))
        assert result.passed is False
        failed = next(c for c in result.failed_checks if c.name == "cross_modal_numerical_consistency")
        assert not failed.passed

    def test_missing_required_qualifier_rejects(self):
        result = run_quality_gate(make_passing_inputs(
            canonical_evidence_contract_present=True,
            script_evidence_alignment=self._FAILING_ALIGNMENT,
        ))
        failed = next(c for c in result.failed_checks if c.name == "required_assumption_qualifier_present")
        assert not failed.passed

    def test_unsupported_financial_claims_rejects(self):
        result = run_quality_gate(make_passing_inputs(
            canonical_evidence_contract_present=True,
            script_evidence_alignment=self._FAILING_ALIGNMENT,
        ))
        failed = next(c for c in result.failed_checks if c.name == "no_unsupported_financial_claims")
        assert not failed.passed

    def test_unapproved_rounding_rejects(self):
        spec = {**self._PASSING_ALIGNMENT, "rounding_violations": ["$54,800"], "passed": False, "failure_reasons": ["1 rounding violation(s)"]}
        result = run_quality_gate(make_passing_inputs(
            canonical_evidence_contract_present=True, script_evidence_alignment=spec,
        ))
        failed = next(c for c in result.failed_checks if c.name == "no_unapproved_rounding")
        assert not failed.passed

    def test_conflicting_break_even_result_rejects(self):
        """Direct answer to the confirmed pilot defect: script/captions
        disagreeing with the rendered graphic about the break-even year."""
        result = run_quality_gate(make_passing_inputs(
            canonical_evidence_contract_present=True,
            script_evidence_alignment=self._PASSING_ALIGNMENT,
            cross_modal_alignment_result=self._FAILING_CROSS_MODAL,
        ))
        failed = next(c for c in result.failed_checks if c.name == "no_conflicting_break_even_result")
        assert not failed.passed

    def test_footage_text_presence_low_confidence_passes(self):
        result = run_quality_gate(make_passing_inputs(
            footage_text_presence_estimates=[{"scene_id": "s1", "confidence": 0.05, "requires_human_review": False}],
        ))
        check = next(c for c in result.passed_checks if c.name == "footage_text_agnostic_visual")
        assert check.passed is True

    def test_footage_text_presence_moderate_confidence_warns(self):
        result = run_quality_gate(make_passing_inputs(
            footage_text_presence_estimates=[{"scene_id": "s1", "confidence": 0.5, "requires_human_review": True}],
        ))
        assert result.passed is True  # warn, not reject
        warned = next(c for c in result.warned_checks if c.name == "footage_text_agnostic_visual")
        assert not warned.passed

    def test_footage_text_presence_strong_confidence_rejects(self):
        """Regression test for the real, confirmed defect: a calendar
        scene with visible multi-language day labels should be strong
        enough evidence to reject outright, not merely warn."""
        result = run_quality_gate(make_passing_inputs(
            footage_text_presence_estimates=[{"scene_id": "s1", "confidence": 0.85, "requires_human_review": True}],
        ))
        assert result.passed is False
        failed = next(c for c in result.failed_checks if c.name == "footage_text_agnostic_visual")
        assert not failed.passed

    def test_footage_text_presence_no_scenes_flagged_passes_cleanly(self):
        result = run_quality_gate(make_passing_inputs(
            footage_text_presence_estimates=[{"scene_id": "s1", "confidence": 0.0, "requires_human_review": False}],
        ))
        check = next(c for c in result.passed_checks if c.name == "footage_text_agnostic_visual")
        assert check.passed is True


class TestSystemExplanationHardening:
    """NDCH Proof Engine V1 mission — the Flow Diagram module's stage
    count must never disagree with the canonical contract."""

    def test_no_spec_supplied_is_na_and_passes(self):
        result = run_quality_gate(make_passing_inputs(canonical_system_explanation_spec=None))
        check = next(c for c in result.passed_checks if c.name == "flow_chain_stage_count_matches_canonical_source")
        assert check.passed is True
        assert "n/a" in check.message

    def test_matching_stage_count_passes(self):
        spec = {"stage_count": 4, "asserted_stage_count": 4}
        result = run_quality_gate(make_passing_inputs(canonical_system_explanation_spec=spec))
        check = next(c for c in result.passed_checks if c.name == "flow_chain_stage_count_matches_canonical_source")
        assert check.passed is True

    def test_mismatched_stage_count_rejects_the_whole_video(self):
        """Regression guard: an invented intermediate step (or a dropped
        stage) is exactly the defect class this check exists to prevent."""
        spec = {"stage_count": 4, "asserted_stage_count": 3}
        result = run_quality_gate(make_passing_inputs(canonical_system_explanation_spec=spec))
        assert result.passed is False
        failed = next(c for c in result.failed_checks if c.name == "flow_chain_stage_count_matches_canonical_source")
        assert not failed.passed
