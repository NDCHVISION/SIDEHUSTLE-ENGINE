"""
tests/v2/test_quality_gate_hardening.py
Tests for the Phase 4 quality gate hardening: title quality/truncation,
duplicate-openings-against-catalog-history, and non-empty captions.

Run: python -m pytest tests/v2/test_quality_gate_hardening.py -v
"""

from v2.quality_gate import run_quality_gate
from v2.evidence import EvidenceBrief, check_calculation
from v2.quality_gate import QualityGateInputs
from v2.schema import SceneRecord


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
    def test_video_with_no_new_fields_set_still_passes(self):
        """The exact scenario every pre-hardening caller looks like."""
        result = run_quality_gate(make_inputs())
        assert result.passed is True

    def test_new_checks_report_na_when_not_supplied(self):
        result = run_quality_gate(make_inputs())
        na_checks = {c.name for c in result.passed_checks if "n/a" in c.message or "not supplied" in c.message}
        assert "title_quality" in na_checks
        assert "captions_non_empty" in na_checks


class TestTitleQuality:
    def test_clean_title_passes(self):
        result = run_quality_gate(make_inputs(title="The Math Behind Compound Interest"))
        assert result.passed is True

    def test_banned_clickbait_pattern_rejects(self):
        result = run_quality_gate(make_inputs(title="SHOCKING truth about compound interest!!!"))
        assert result.passed is False
        assert any(c.name == "title_quality" for c in result.failed_checks)

    def test_likely_truncated_title_rejects(self):
        # Exactly at the 100-char YouTube limit, ends mid-word (matches the
        # real bug pattern in youtube/ab_test.py:85's new_title[:100] slice).
        truncated = ("A $300,000 mortgage at 6% doesn't cost $300,000. Here's what it actually costs "
                     "over the full thirty year repaym")
        assert len(truncated) >= 100
        result = run_quality_gate(make_inputs(title=truncated))
        assert result.passed is False
        assert any(c.name == "title_quality" for c in result.failed_checks)

    def test_complete_title_at_length_with_punctuation_passes(self):
        complete = "A" * 95 + " end."  # ends with punctuation, not mid-word
        result = run_quality_gate(make_inputs(title=complete))
        title_check = [c for c in result.passed_checks + result.failed_checks if c.name == "title_quality"][0]
        assert title_check.passed is True

    def test_short_title_never_flagged_as_truncated(self):
        result = run_quality_gate(make_inputs(title="Short title"))
        title_check = [c for c in result.passed_checks + result.failed_checks if c.name == "title_quality"][0]
        assert title_check.passed is True


class TestDuplicateOpeningAcrossCatalog:
    def test_no_duplicate_passes(self):
        result = run_quality_gate(make_inputs(opening_frame_near_duplicate=False))
        assert result.passed is True

    def test_duplicate_opening_rejects(self):
        """
        Direct targeting of the confirmed '$50k hotel room' 9x-repetition
        pattern (docs/audits/VISUAL_REPETITION_REPORT.md) — this check
        catches it at generation time instead of after the fact.
        """
        result = run_quality_gate(
            make_inputs(opening_frame_near_duplicate=True, opening_frame_duplicate_source="vid_previous_hotel_room")
        )
        assert result.passed is False
        failed = [c for c in result.failed_checks if c.name == "no_duplicate_opening_in_catalog"][0]
        assert "vid_previous_hotel_room" in failed.message


class TestCaptionsNonEmpty:
    def test_populated_captions_pass(self):
        result = run_quality_gate(make_inputs(captions_text="This is a real caption line."))
        assert result.passed is True

    def test_empty_string_captions_reject(self):
        result = run_quality_gate(make_inputs(captions_text=""))
        assert result.passed is False
        assert any(c.name == "captions_non_empty" for c in result.failed_checks)

    def test_whitespace_only_captions_reject(self):
        result = run_quality_gate(make_inputs(captions_text="   \n  "))
        assert result.passed is False

    def test_none_captions_is_na_not_a_failure(self):
        result = run_quality_gate(make_inputs(captions_text=None))
        assert result.passed is True
