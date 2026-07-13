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
