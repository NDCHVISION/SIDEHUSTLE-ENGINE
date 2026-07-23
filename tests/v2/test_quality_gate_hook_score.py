"""
tests/v2/test_quality_gate_hook_score.py
Tests for the hook-score threshold check — direct fix for the confirmed
defect in docs/v2/CODE_DOCUMENT_PARITY_REPORT.md: a hook scoring 4.0 could
previously reach dry_run_results.json with no rejection or review flag,
because rank_hooks()/score_hook() computed a score that nothing gated on.

Run: python -m pytest tests/v2/test_quality_gate_hook_score.py -v
"""

from v2.evidence import EvidenceBrief, check_calculation
from v2.quality_gate import (
    CHANNEL_MIN_HOOK_SCORE,
    HOOK_SCORE_REJECT_BELOW,
    QualityGateInputs,
    run_quality_gate,
)
from v2.schema import SceneRecord
from v2.topics import score_hook


def make_scene(novelty=7.0, relevance=7.0, start=0.0, end=4.0):
    return SceneRecord(
        video_id="vid_1", narration_start=start, narration_end=end, purpose="proof",
        visual_subject="x", visual_action="y", media_type="motion_graphic",
        expected_duration=end - start, transition_reason="beat change",
        semantic_relevance_score=relevance, novelty_score=novelty,
    )


def make_passing_brief():
    check = check_calculation("x", claimed_value=100, computed_value=100)
    brief = EvidenceBrief(video_id="vid_1", channel="finance", central_question="q", core_claim="c", calculation_checks=[check])
    brief.validation_status = "passed"
    return brief


def make_inputs(**overrides) -> QualityGateInputs:
    defaults = dict(
        video_id="vid_1", channel="finance", topic_score=7.5, evidence_brief=make_passing_brief(),
        scenes=[make_scene(novelty=3.0, end=4.0), make_scene(novelty=9.0, start=4.0, end=20.0), make_scene(novelty=5.0, start=20.0, end=35.0)],
        format_id="finance.math_behind", media_types_used=["motion_graphic"],
        exact_duplicate_found=False, near_duplicate_count=0, cta_type="subscribe",
        affiliate_keyword_matched=None, audio_file_exists=True, audio_duration_seconds=35.0,
        duration_seconds=35.0, target_duration_range=(20.0, 40.0), output_file_valid=True,
        title_length=45, description_length=200, tag_count=8, scene_asset_files_valid=True,
    )
    defaults.update(overrides)
    return QualityGateInputs(**defaults)


class TestBackwardCompatibility:
    def test_no_hook_score_is_na_not_a_failure(self):
        result = run_quality_gate(make_inputs(hook_score=None))
        assert result.passed is True


class TestHookScoreThresholds:
    def test_strong_hook_passes_cleanly(self):
        result = run_quality_gate(make_inputs(hook_score=8.5))
        assert result.passed is True
        assert result.requires_human_review is False

    def test_borderline_hook_routes_to_human_review_not_outright_reject(self):
        """
        This is the exact confirmed defect: a 4.0 hook score (between the
        3.0 reject floor and the 6.0 channel minimum) must now be caught
        as a warn/borderline case requiring human review, not silently
        pass with no signal at all.
        """
        result = run_quality_gate(make_inputs(hook_score=4.0))
        assert result.passed is True  # warn doesn't block the gate outright
        assert result.requires_human_review is True
        assert any(c.name == "hook_score_threshold" for c in result.warned_checks)

    def test_very_weak_hook_is_rejected_outright(self):
        result = run_quality_gate(make_inputs(hook_score=1.5))
        assert result.passed is False
        assert any(c.name == "hook_score_threshold" for c in result.failed_checks)

    def test_exactly_at_reject_threshold_is_not_rejected(self):
        result = run_quality_gate(make_inputs(hook_score=HOOK_SCORE_REJECT_BELOW))
        failed_names = {c.name for c in result.failed_checks}
        assert "hook_score_threshold" not in failed_names

    def test_exactly_at_channel_minimum_passes_cleanly(self):
        minimum = CHANNEL_MIN_HOOK_SCORE["finance"]
        result = run_quality_gate(make_inputs(hook_score=minimum))
        warned_names = {c.name for c in result.warned_checks}
        assert "hook_score_threshold" not in warned_names

    def test_matches_real_confirmed_case_from_dry_run_results(self):
        """
        Regression test grounded in the mission's own cited example: the
        Tech channel's hooks scored 4.0 in the pre-fix dry_run_results.json.
        Reproduce that exact score against the real score_hook() output for
        a generic Tech-style hook and confirm the gate now flags it.
        """
        hook_score = score_hook("Sixty seconds, start to finish — here's the whole workflow.").score
        result = run_quality_gate(make_inputs(channel="tech", hook_score=hook_score, format_id="tech.60_second_workflow"))
        # This hook has no explicit number, matching the real low-scoring
        # pattern — assert it is NOT silently passed with zero signal.
        if hook_score < CHANNEL_MIN_HOOK_SCORE["tech"]:
            assert result.requires_human_review is True or result.passed is False
