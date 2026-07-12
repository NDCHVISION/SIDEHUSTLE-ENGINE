"""
tests/v2/test_quality_gate_visual_variance.py
Tests for _check_live_render_has_real_visual_variance — the direct fix
for a confirmed defect: the first live Finance batch's Quality Gate
reported every visual check as passing for a video that actually
rendered as a solid black frame, because those checks all validate the
PLANNED scene metadata (hardcoded novelty/relevance scores), never the
rendered output itself.

Run: python -m pytest tests/v2/test_quality_gate_visual_variance.py -v
"""

from v2.evidence import EvidenceBrief, check_calculation
from v2.quality_gate import VISUAL_VARIANCE_REJECT_BELOW, QualityGateInputs, run_quality_gate
from v2.schema import SceneRecord


def make_scene(novelty=7.0, relevance=7.0, start=0.0, end=4.0):
    return SceneRecord(
        video_id="vid_1", narration_start=start, narration_end=end, purpose="proof",
        visual_subject="x", visual_action="y", media_type="licensed_stock",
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
        scenes=[
            make_scene(novelty=6.0, end=4.0), make_scene(novelty=8.0, start=4.0, end=20.0),
            make_scene(novelty=7.0, start=20.0, end=35.0),
        ],
        format_id="finance.math_behind", media_types_used=["licensed_stock"],
        exact_duplicate_found=False, near_duplicate_count=0, cta_type="subscribe",
        affiliate_keyword_matched=None, audio_file_exists=True, audio_duration_seconds=35.0,
        duration_seconds=35.0, target_duration_range=(20.0, 40.0), output_file_valid=True,
        title_length=45, description_length=200, tag_count=8, scene_asset_files_valid=True,
    )
    defaults.update(overrides)
    return QualityGateInputs(**defaults)


class TestLiveRenderVisualVarianceCheck:
    def test_not_supplied_is_n_a_stub_mode_backward_compatible(self):
        """dry_run.py's stub mode has no rendered file to measure —
        must not regress any existing dry-run behavior."""
        result = run_quality_gate(make_inputs(measured_visual_variance=None))
        assert not any(c.name == "live_render_has_real_visual_variance" for c in result.failed_checks)

    def test_real_measured_variance_above_threshold_passes(self):
        result = run_quality_gate(make_inputs(measured_visual_variance=VISUAL_VARIANCE_REJECT_BELOW + 0.05))
        assert not any(c.name == "live_render_has_real_visual_variance" for c in result.failed_checks)

    def test_measured_variance_at_the_confirmed_black_video_ceiling_rejects(self):
        """The real, measured value observed on the actual first-batch
        black-video output (max scene-change score 0.044) must reject."""
        result = run_quality_gate(make_inputs(measured_visual_variance=0.044))
        assert result.passed is False
        assert any(c.name == "live_render_has_real_visual_variance" for c in result.failed_checks)

    def test_zero_variance_rejects(self):
        result = run_quality_gate(make_inputs(measured_visual_variance=0.0))
        assert result.passed is False
        failure = next(c for c in run_quality_gate(make_inputs(measured_visual_variance=0.0)).failed_checks if c.name == "live_render_has_real_visual_variance")
        assert "static" in failure.message.lower() or "blank" in failure.message.lower()

    def test_exactly_at_threshold_passes(self):
        result = run_quality_gate(make_inputs(measured_visual_variance=VISUAL_VARIANCE_REJECT_BELOW))
        assert not any(c.name == "live_render_has_real_visual_variance" for c in result.failed_checks)

    def test_just_below_threshold_rejects(self):
        result = run_quality_gate(make_inputs(measured_visual_variance=VISUAL_VARIANCE_REJECT_BELOW - 0.001))
        assert any(c.name == "live_render_has_real_visual_variance" for c in result.failed_checks)

    def test_this_check_alone_can_fail_an_otherwise_perfect_video(self):
        """This is the exact scenario that shipped in the first live
        batch: every other check (scene plan, evidence, hook score,
        title, captions) genuinely passes, and only the real-render
        measurement catches the problem."""
        result = run_quality_gate(make_inputs(measured_visual_variance=0.01))
        assert result.passed is False
        assert len(result.failed_checks) == 1
        assert result.failed_checks[0].name == "live_render_has_real_visual_variance"
