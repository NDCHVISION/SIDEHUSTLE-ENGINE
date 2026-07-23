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

    def test_confirmed_bad_video_ceiling_now_correctly_passes_this_check(self):
        """Recalibration note: the first-batch black video's measured
        value (0.044) and legitimate real counter-graphic content
        (0.042-0.052, measured directly against an actual rendered clip)
        turned out to be statistically indistinguishable once captions
        are involved — generate_video.py burns caption text over the
        background either way, and captions dominate the measured
        frame-to-frame signal in both cases. A threshold cannot sit
        between those ranges without also rejecting legitimate content,
        so VISUAL_VARIANCE_REJECT_BELOW was lowered to 0.01 — this check
        is now a weak secondary sanity floor (catches a render with
        LITERALLY zero visual change, captions included), not the
        primary defense. scene_asset_files_valid (ground-truth: did real
        asset files actually get produced) is the real fix for the
        original bug."""
        result = run_quality_gate(make_inputs(measured_visual_variance=0.044))
        assert not any(c.name == "live_render_has_real_visual_variance" for c in result.failed_checks)

    def test_true_zero_variance_no_captions_no_content_still_rejects(self):
        """A render with literally zero visual change anywhere (not even
        captions) is still a real, catchable failure mode — e.g. caption
        generation also silently failed."""
        result = run_quality_gate(make_inputs(measured_visual_variance=0.0))
        assert result.passed is False
        failure = next(c for c in result.failed_checks if c.name == "live_render_has_real_visual_variance")
        assert "static" in failure.message.lower() or "blank" in failure.message.lower()

    def test_exactly_at_threshold_passes(self):
        result = run_quality_gate(make_inputs(measured_visual_variance=VISUAL_VARIANCE_REJECT_BELOW))
        assert not any(c.name == "live_render_has_real_visual_variance" for c in result.failed_checks)

    def test_just_below_threshold_rejects(self):
        result = run_quality_gate(make_inputs(measured_visual_variance=VISUAL_VARIANCE_REJECT_BELOW - 0.001))
        assert any(c.name == "live_render_has_real_visual_variance" for c in result.failed_checks)

    def test_this_check_alone_can_fail_an_otherwise_perfect_video(self):
        """A render with genuinely zero visual change (well below the
        recalibrated threshold) should be the only thing that fails when
        every other check (scene plan, evidence, hook score, title,
        captions) genuinely passes."""
        result = run_quality_gate(make_inputs(measured_visual_variance=0.001))
        assert result.passed is False
        assert len(result.failed_checks) == 1
        assert result.failed_checks[0].name == "live_render_has_real_visual_variance"

    def test_real_counter_graphic_measured_values_pass(self):
        """Both directly-measured real values from this pass's actual
        rendered counter clips must pass — confirms the recalibration
        fixes the false-positive rejection of legitimate content."""
        for real_measured_value in (0.0415, 0.0522):
            result = run_quality_gate(make_inputs(measured_visual_variance=real_measured_value))
            assert not any(c.name == "live_render_has_real_visual_variance" for c in result.failed_checks), (
                f"real measured value {real_measured_value} was incorrectly rejected"
            )
