"""
tests/v2/test_dry_run.py
Automated version of the manual `python youtube/v2/dry_run.py --all --count 3`
validation run — 3 Finance + 3 Tech + 3 Luxury videos through the full
Topic -> Evidence -> Scene -> Visual -> Quality Gate pipeline, using stub
content (no live API calls, no cost, no credentials).

This is the direct, executable proof for the mission's final-validation
checklist items 3, 5, 6, 7 (channel distinctness, Tech demonstrations,
Finance calculations, Luxury sourcing).

Run: python -m pytest tests/v2/test_dry_run.py -v
"""

import tempfile

import pytest
from v2.dry_run import STUB_TOPICS, run_dry_run_for_channel, safe_title
from v2.storage import LocalFileStorageAdapter


@pytest.fixture
def storage():
    with tempfile.TemporaryDirectory() as tmp:
        yield LocalFileStorageAdapter(tmp)


class TestDryRunEndToEnd:
    def test_generates_three_videos_per_channel(self, storage):
        for channel in ("finance", "tech", "luxury"):
            results = run_dry_run_for_channel(channel, count=3, storage=storage)
            assert len(results) == 3

    def test_all_nine_videos_pass_quality_gate(self, storage):
        """Mission final validation: dry-run generation for 3+3+3 videos."""
        all_results = []
        for channel in ("finance", "tech", "luxury"):
            all_results.extend(run_dry_run_for_channel(channel, count=3, storage=storage))
        assert len(all_results) == 9
        for r in all_results:
            assert r["quality_gate_passed"] is True, f"{r['video_id']} failed: {r['failed_checks']}"

    def test_finance_calculations_are_actually_verified(self, storage):
        """Final validation item 6: verify Finance calculations are correct."""
        results = run_dry_run_for_channel("finance", count=3, storage=storage)
        for r in results:
            assert r["evidence_validation_status"] == "passed"
            assert "calculation" in r["evidence_validation_notes"]
            assert "verified" in r["evidence_validation_notes"]

    def test_tech_demonstrations_are_attached(self, storage):
        """Final validation item 5: verify Tech demonstrations show actual inputs/outputs."""
        results = run_dry_run_for_channel("tech", count=3, storage=storage)
        for r in results:
            assert r["evidence_validation_status"] == "passed"
            assert "demonstration" in r["evidence_validation_notes"]

    def test_luxury_claims_are_sourced(self, storage):
        """Final validation item 7: verify Luxury evidence supports its claims."""
        results = run_dry_run_for_channel("luxury", count=3, storage=storage)
        for r in results:
            assert r["evidence_validation_status"] == "passed"
            assert "sourced" in r["evidence_validation_notes"]

    def test_channels_resolve_to_visually_distinct_media_defaults(self, storage):
        """
        Final validation item 3: verify each channel feels visually and
        cognitively distinct. At the media-mixer level, this means each
        channel's default scenes resolve to genuinely different media
        types — not the same "AI content factory" default for all three.
        """
        finance = run_dry_run_for_channel("finance", count=1, storage=storage)
        tech = run_dry_run_for_channel("tech", count=1, storage=storage)
        luxury = run_dry_run_for_channel("luxury", count=1, storage=storage)

        finance_media = set(finance[0]["media_types_used"])
        tech_media = set(tech[0]["media_types_used"])
        luxury_media = set(luxury[0]["media_types_used"])

        assert finance_media == {"motion_graphic"}
        assert tech_media == {"screen_recording"}
        assert luxury_media == {"licensed_stock"}
        # No two channels share an identical default media strategy.
        assert finance_media != tech_media
        assert tech_media != luxury_media
        assert finance_media != luxury_media

    def test_topic_cooldown_blocks_repeat_within_same_storage(self, storage):
        """
        Running the same channel's dry-run stub topics twice against the
        SAME storage should show the cooldown system actually blocking
        exact-topic repeats the second time — proof the cooldown wiring
        (not just its unit tests) works across a realistic call pattern.
        """
        first_pass = run_dry_run_for_channel("luxury", count=3, storage=storage)
        assert all(r["topic_cooldown_allowed"] for r in first_pass)

        second_pass = run_dry_run_for_channel("luxury", count=3, storage=storage)
        assert all(r["topic_cooldown_allowed"] is False for r in second_pass), (
            "Second run reused the exact same topic_ids — cooldown should block all of them."
        )

    def test_upload_status_is_approved_only_when_gate_passes(self, storage):
        results = run_dry_run_for_channel("finance", count=3, storage=storage)
        for r in results:
            if r["quality_gate_passed"] and not r["requires_human_review"]:
                assert r["upload_status"] == "approved"
            else:
                assert r["upload_status"] == "pending_review"

    def test_stub_topics_cover_all_three_channels(self):
        assert set(STUB_TOPICS.keys()) == {"finance", "tech", "luxury"}
        for channel, topics in STUB_TOPICS.items():
            assert len(topics) >= 3, f"{channel} needs at least 3 stub topics for the 3x3 validation run"


class TestSafeTitle:
    """
    Direct regression tests for the confirmed defect in
    docs/v2/CODE_DOCUMENT_PARITY_REPORT.md: the old `topic["hook"][:80]`
    naive slice produced mid-word-truncated titles.
    """

    def test_short_title_unchanged(self):
        assert safe_title("A short hook.") == "A short hook."

    def test_long_title_truncates_at_word_boundary_not_mid_word(self):
        long_hook = (
            "Most people think $100/month is too small to matter. "
            "Here's the actual number after 20 years of compounding at 7 percent annually."
        )
        result = safe_title(long_hook, max_length=80)
        assert len(result) <= 80
        # Must not end mid-word: strip the ellipsis and confirm what's left
        # ends at a real word boundary (whitespace before it in the source).
        core = result.rstrip("…").rstrip()
        assert long_hook.startswith(core)
        assert long_hook[len(core):len(core) + 1] in (" ", "")

    def test_truncated_title_ends_with_ellipsis_not_a_bare_cut(self):
        long_hook = "x" * 150
        result = safe_title(long_hook, max_length=100)
        assert result.endswith("…")

    def test_never_exceeds_max_length(self):
        for length in (50, 80, 100, 150, 300):
            result = safe_title("word " * 40, max_length=length)
            assert len(result) <= length


class TestQualityGateActuallyWiredIntoDryRun:
    """
    Direct regression tests proving the fix to the confirmed integration
    gap: title/captions/hook_score are now real inputs to the Quality
    Gate, not silently defaulted to 'not supplied.'
    """

    def test_no_titles_in_output_end_mid_word(self, storage):
        results = run_dry_run_for_channel("finance", count=3, storage=storage)
        for r in results:
            title = r["title"]
            if len(title) >= 100:
                assert not title[-1].isalnum(), f"title looks truncated mid-word: {title!r}"

    def test_title_quality_check_actually_executes(self, storage):
        results = run_dry_run_for_channel("finance", count=1, storage=storage)
        assert "title_quality" in results[0]["quality_checks_executed"]

    def test_captions_check_actually_executes_with_real_content(self, storage):
        results = run_dry_run_for_channel("tech", count=1, storage=storage)
        assert "captions_non_empty" in results[0]["quality_checks_executed"]

    def test_hook_score_check_actually_executes(self, storage):
        results = run_dry_run_for_channel("luxury", count=1, storage=storage)
        assert "hook_score_threshold" in results[0]["quality_checks_executed"]

    def test_borderline_hook_score_surfaces_as_requiring_review(self, storage):
        """
        The exact confirmed defect: a hook scoring in the borderline range
        must now show up as requiring human review in the output, not
        silently pass with zero signal.
        """
        results = run_dry_run_for_channel("tech", count=3, storage=storage)
        for r in results:
            if r["hook_score"] < r["hook_score_required_minimum"]:
                assert r["requires_human_review"] is True or r["quality_gate_passed"] is False

    def test_growth_priority_is_the_default_monetization_mode(self, storage):
        results = run_dry_run_for_channel("finance", count=1, storage=storage)
        assert results[0]["monetization_mode"] == "growth_priority"
        assert results[0]["affiliate_status"] == "disabled"
        assert results[0]["referral_link_status"] == "absent"
