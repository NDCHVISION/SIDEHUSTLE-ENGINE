"""
tests/v2/test_quality_gate_tech_screen_recording.py
Tests for _check_tech_demonstration_has_screen_recording (Phase 10,
docs/v2/TECH_SCREEN_RECORDING.md): a Tech video's claim is "watch this
tool actually do the thing" — stock/generic/AI footage cannot substitute
for a real screen recording of the tool being used.

Run: python -m pytest tests/v2/test_quality_gate_tech_screen_recording.py -v
"""

from v2.evidence import EvidenceBrief, check_calculation
from v2.quality_gate import QualityGateInputs, run_quality_gate
from v2.schema import SceneRecord


def make_scene(media_type, novelty=7.0, relevance=7.0, start=0.0, end=4.0):
    return SceneRecord(
        video_id="vid_1", narration_start=start, narration_end=end, purpose="proof",
        visual_subject="x", visual_action="y", media_type=media_type,
        expected_duration=end - start, transition_reason="beat change",
        semantic_relevance_score=relevance, novelty_score=novelty,
    )


def make_tech_demo_brief():
    brief = EvidenceBrief(
        video_id="vid_1", channel="tech", central_question="q", core_claim="c",
        demonstration_requirements=["show the tool actually completing the task"],
    )
    brief.validation_status = "passed"
    return brief


def make_finance_brief():
    check = check_calculation("x", claimed_value=100, computed_value=100)
    brief = EvidenceBrief(video_id="vid_1", channel="finance", central_question="q", core_claim="c", calculation_checks=[check])
    brief.validation_status = "passed"
    return brief


def make_inputs(channel, scenes, evidence_brief, **overrides) -> QualityGateInputs:
    defaults = dict(
        video_id="vid_1", channel=channel, topic_score=7.5, evidence_brief=evidence_brief,
        scenes=scenes, format_id=f"{channel}.some_format",
        media_types_used=list({s.media_type for s in scenes}),
        exact_duplicate_found=False, near_duplicate_count=0, cta_type="subscribe",
        affiliate_keyword_matched=None, audio_file_exists=True, audio_duration_seconds=35.0,
        duration_seconds=35.0, target_duration_range=(20.0, 40.0), output_file_valid=True,
        title_length=45, description_length=200, tag_count=8, scene_asset_files_valid=True,
    )
    defaults.update(overrides)
    return QualityGateInputs(**defaults)


class TestTechDemonstrationRequiresScreenRecording:
    def test_tech_demo_with_screen_recording_scene_passes(self):
        scenes = [make_scene("screen_recording", end=4.0), make_scene("screen_recording", start=4.0, end=20.0)]
        result = run_quality_gate(make_inputs("tech", scenes, make_tech_demo_brief()))
        assert not any(c.name == "tech_demonstration_has_screen_recording" for c in result.failed_checks)

    def test_tech_demo_with_only_stock_footage_rejects(self):
        scenes = [make_scene("licensed_stock", end=4.0), make_scene("licensed_stock", start=4.0, end=20.0)]
        result = run_quality_gate(make_inputs("tech", scenes, make_tech_demo_brief()))
        assert result.passed is False
        assert any(c.name == "tech_demonstration_has_screen_recording" for c in result.failed_checks)

    def test_tech_demo_with_only_generic_motion_graphic_rejects(self):
        scenes = [make_scene("motion_graphic", end=4.0), make_scene("typography", start=4.0, end=20.0)]
        result = run_quality_gate(make_inputs("tech", scenes, make_tech_demo_brief()))
        assert result.passed is False
        failure = next(c for c in result.failed_checks if c.name == "tech_demonstration_has_screen_recording")
        assert "stock" in failure.message.lower() or "generic" in failure.message.lower()

    def test_tech_demo_with_mix_including_one_screen_recording_passes(self):
        """At least one real screen-recording scene is required — not
        every scene needs to be one."""
        scenes = [make_scene("screen_recording", end=4.0), make_scene("typography", start=4.0, end=20.0)]
        result = run_quality_gate(make_inputs("tech", scenes, make_tech_demo_brief()))
        assert not any(c.name == "tech_demonstration_has_screen_recording" for c in result.failed_checks)

    def test_non_tech_channel_is_not_subject_to_this_check(self):
        scenes = [make_scene("motion_graphic", end=4.0), make_scene("motion_graphic", start=4.0, end=20.0)]
        result = run_quality_gate(make_inputs("finance", scenes, make_finance_brief()))
        assert not any(c.name == "tech_demonstration_has_screen_recording" for c in result.failed_checks)

    def test_tech_video_without_demonstration_requirements_is_not_subject_to_this_check(self):
        """A Tech video whose evidence brief carries no demonstration
        claim (demonstration_requirements empty) isn't asserting 'watch
        this tool work' — the requirement doesn't apply."""
        brief = EvidenceBrief(video_id="vid_1", channel="tech", central_question="q", core_claim="c")
        brief.validation_status = "passed"
        scenes = [make_scene("licensed_stock", end=4.0), make_scene("licensed_stock", start=4.0, end=20.0)]
        result = run_quality_gate(make_inputs("tech", scenes, brief))
        assert not any(c.name == "tech_demonstration_has_screen_recording" for c in result.failed_checks)
