"""
tests/v2/test_captions.py
Tests for youtube/v2/captions.py — V2-only caption composition, built
separately from youtube/generate_video.py's fixed word-count/fixed-
position caption logic so Finance proof scenes can keep captions clear of
finance_graphics.py's counter.

Run: python -m pytest tests/v2/test_captions.py -v
"""

import pytest
from v2.captions import (
    CAPTION_MAX_WIDTH_FRACTION,
    LOWER_ZONE_MAX_WORDS_PER_CHUNK,
    SAFE_ZONE_ANCHOR,
    _get_font,
    _wrap_caption_text,
    build_v2_captions,
    render_caption_clips,
)


class TestBuildV2Captions:
    def test_splits_script_into_phrase_level_chunks(self):
        chunks = build_v2_captions("This is the hook. This is the proof. This is the end.", 9.0)
        assert len(chunks) == 3
        assert chunks[0].text == "This is the hook."

    def test_chunk_durations_sum_to_total_duration(self):
        chunks = build_v2_captions("Short phrase. A much longer phrase with many more words in it.", 10.0)
        assert chunks[-1].end == pytest.approx(10.0)
        assert chunks[0].start == 0.0

    def test_longer_phrase_gets_proportionally_more_time(self):
        chunks = build_v2_captions("Two words. This phrase has eight whole words in it exactly.", 10.0)
        short_duration = chunks[0].end - chunks[0].start
        long_duration = chunks[1].end - chunks[1].start
        assert long_duration > short_duration

    def test_empty_script_returns_no_chunks(self):
        assert build_v2_captions("", 10.0) == []

    def test_zero_duration_returns_no_chunks(self):
        assert build_v2_captions("Some text.", 0.0) == []

    def test_very_long_phrase_without_punctuation_still_splits_into_multiple_chunks(self):
        long_phrase = " ".join(["word"] * 30)
        chunks = build_v2_captions(long_phrase, 15.0)
        assert len(chunks) > 1

    def test_trailing_one_word_fragment_is_merged_not_left_alone(self):
        chunks = build_v2_captions("A decently long first phrase here, word.", 8.0)
        assert all(len(c.text.split()) >= 2 for c in chunks)


class TestCaptionSafeZonePlacement:
    """Direct requirement: proof-scene captions use a lower safe band and
    never cover the central numbers/graph (finance_graphics.py's counter)."""

    def test_chunk_overlapping_a_proof_window_gets_lower_safe_zone(self):
        chunks = build_v2_captions(
            "Hook text here. Proof scene numbers text. Explanation wraps up.",
            12.0, proof_windows=[(4.0, 8.0)],
        )
        for chunk in chunks:
            overlaps_proof = chunk.start < 8.0 and chunk.end > 4.0
            if overlaps_proof:
                assert chunk.safe_zone == "lower"

    def test_chunk_outside_any_proof_window_gets_center_zone(self):
        chunks = build_v2_captions("Hook text here.", 4.0, proof_windows=[(10.0, 20.0)])
        assert all(c.safe_zone == "center" for c in chunks)

    def test_no_proof_windows_supplied_defaults_everything_to_center(self):
        chunks = build_v2_captions("Some narration text here.", 5.0)
        assert all(c.safe_zone == "center" for c in chunks)

    def test_rendered_caption_block_never_crosses_frame_edges(self):
        """Regression test for a real bug found by visually inspecting an
        actual rendered frame: a tall, multi-line 'lower'-zone caption
        anchored by its top-left corner ran off the bottom of a narrow
        test frame. Block position (top/bottom in px) must always stay
        within [0, height]."""
        from v2.captions import CaptionChunk
        long_chunk = CaptionChunk(
            text="This is a fairly long caption line that will wrap into several rows of text",
            start=0.0, end=3.0, safe_zone="lower",
        )
        clips, report = render_caption_clips([long_chunk], width=320, height=568)
        entry = report["chunks"][0]
        assert entry["block_top_px"] >= 0
        assert entry["block_bottom_px"] <= 568

    def test_block_taller_than_available_safe_margin_still_fits_within_frame(self):
        """Direct regression test for a real CI failure: on a different
        platform, font metrics wrapped one more line than on the dev
        machine, and the resulting block was taller than the configured
        top/bottom margins allow — the margin-based clamp alone bounded
        only the block's TOP position, not its bottom edge, so the block
        still ran off the frame. At real production dimensions (this
        module's actual target: 1080x1920) with a long, many-line
        caption, the block must still fit fully on screen regardless of
        exactly how many lines a given platform's font wraps it into."""
        from v2.captions import CaptionChunk
        chunk = CaptionChunk(
            text="This caption text is long enough that it will wrap into quite a few separate lines no matter which specific font ends up rendering it on this particular platform",
            start=0.0, end=3.0, safe_zone="lower",
        )
        clips, report = render_caption_clips([chunk], width=1080, height=1920)
        entry = report["chunks"][0]
        assert entry["block_top_px"] >= 0
        assert entry["block_bottom_px"] <= 1920

    def test_upper_zone_block_never_crosses_top_edge(self):
        from v2.captions import CaptionChunk
        chunk = CaptionChunk(text="Top caption text that wraps a fair bit across lines", start=0.0, end=2.0, safe_zone="upper")
        clips, report = render_caption_clips([chunk], width=320, height=568)
        entry = report["chunks"][0]
        assert entry["block_top_px"] >= 0


class TestLowerZoneCaptionsAreShorter:
    """Editorial direction (item 6, review of the 2026-07-14 validation
    render): captions sharing the frame with a numeric graphic (proof/
    hook/payoff — anything in a proof_windows entry) get an even tighter
    word cap than the global default, so the caption never competes for
    reading attention with the on-screen numbers it sits below."""

    def test_lower_zone_chunk_never_exceeds_the_tighter_word_cap(self):
        chunks = build_v2_captions(
            "The balance climbs steadily over each passing year of saving.",
            10.0, proof_windows=[(0.0, 10.0)],
        )
        assert all(c.safe_zone == "lower" for c in chunks)
        assert all(len(c.text.split()) <= LOWER_ZONE_MAX_WORDS_PER_CHUNK for c in chunks)

    def test_center_zone_chunk_keeps_the_normal_wider_cap(self):
        """Only lower-zone (graphic-overlapping) chunks get the tighter
        cap — a scene with no graphic in the frame is unaffected."""
        chunks = build_v2_captions(
            "The balance climbs steadily over each passing year of saving.",
            10.0, proof_windows=[],
        )
        assert all(c.safe_zone == "center" for c in chunks)
        assert any(len(c.text.split()) > LOWER_ZONE_MAX_WORDS_PER_CHUNK for c in chunks)

    def test_lower_zone_resplit_chunks_still_sum_to_the_original_window(self):
        chunks = build_v2_captions(
            "Hook text. The balance climbs steadily over each passing year of saving here. Outro text.",
            12.0, proof_windows=[(2.0, 9.0)],
        )
        lower_chunks = [c for c in chunks if c.safe_zone == "lower"]
        assert len(lower_chunks) > 1  # the long middle phrase really did get re-split
        assert lower_chunks[0].start == pytest.approx(min(c.start for c in lower_chunks))
        assert lower_chunks[-1].end == pytest.approx(max(c.end for c in lower_chunks))
        # Contiguous — no gap or overlap introduced by the re-split.
        for prev, nxt in zip(lower_chunks, lower_chunks[1:]):
            assert prev.end == pytest.approx(nxt.start)

    def test_short_lower_zone_chunk_is_a_no_op(self):
        """A lower-zone chunk already at or under the cap passes through
        unchanged — this is the common case for most narration."""
        chunks = build_v2_captions("Short phrase here.", 3.0, proof_windows=[(0.0, 3.0)])
        assert len(chunks) == 1
        assert chunks[0].text == "Short phrase here."

    def test_lower_zone_resplit_never_leaves_a_lone_word_fragment(self):
        chunks = build_v2_captions(
            "The balance climbs steadily over each passing year of saving.",
            10.0, proof_windows=[(0.0, 10.0)],
        )
        assert all(len(c.text.split()) >= 2 for c in chunks)

    def test_balanced_split_avoids_the_confirmed_orphan_fragment(self):
        """Regression test for a real complaint (2026-07-16 numerical-
        integrity follow-up pass, priority #5): the user watching a real
        render saw 'is too' and 'small to matter' as separate, awkward
        captions. Root cause: a greedy left-packed split of 'Most people
        think $100/month is too small to matter.' left a 2-word orphan
        ('is too') once the lower-zone re-split kicked in. A balanced
        split must never produce that specific orphan again."""
        chunks = build_v2_captions(
            "Most people think $100/month is too small to matter.",
            10.0, proof_windows=[(0.0, 10.0)],
        )
        texts = [c.text for c in chunks]
        assert "is too" not in texts
        assert "small to matter." not in texts

    def test_balanced_split_never_produces_a_worse_imbalance_than_greedy(self):
        """A balanced split of an evenly-divisible phrase should produce
        chunks of equal (or near-equal) size, never a large-then-tiny
        pair like the old greedy 4+2 split."""
        chunks = build_v2_captions(
            "One two three four five six seven eight.",  # 8 words, exactly 2x the lower-zone cap
            10.0, proof_windows=[(0.0, 10.0)],
        )
        word_counts = [len(c.text.split()) for c in chunks]
        assert max(word_counts) - min(word_counts) <= 1


class TestCaptionLineWrapping:
    def test_short_text_stays_on_one_line(self):
        from PIL import Image, ImageDraw
        font = _get_font(30)
        img = Image.new("RGB", (10, 10))
        draw = ImageDraw.Draw(img)
        lines = _wrap_caption_text(draw, "Short text", font, max_width=900)
        assert len(lines) == 1

    def test_long_text_wraps_to_multiple_lines(self):
        from PIL import Image, ImageDraw
        font = _get_font(56)
        img = Image.new("RGB", (10, 10))
        draw = ImageDraw.Draw(img)
        lines = _wrap_caption_text(draw, "This is a considerably long caption that must wrap across more than one line", font, max_width=300)
        assert len(lines) > 1

    def test_no_wrapped_line_exceeds_max_width(self):
        """max_width chosen wide enough that no single word in this
        sentence exceeds it alone — matching finance_graphics.py's own
        _wrap_text_to_width contract: a wrapped line never overflows
        UNLESS a single word by itself is wider than max_width, in which
        case it still gets its own line rather than being dropped."""
        from PIL import Image, ImageDraw
        font = _get_font(56)
        img = Image.new("RGB", (10, 10))
        draw = ImageDraw.Draw(img)
        max_width = 900
        lines = _wrap_caption_text(draw, "This is a considerably long caption that must wrap across more than one line", font, max_width)
        assert len(lines) > 1
        for line in lines:
            bbox = draw.textbbox((0, 0), line, font=font)
            assert (bbox[2] - bbox[0]) <= max_width

    def test_caption_layout_report_records_overflow_status(self):
        from v2.captions import CaptionChunk
        chunk = CaptionChunk(text="Reasonably short", start=0.0, end=2.0, safe_zone="center")
        clips, report = render_caption_clips([chunk], width=1080, height=1920)
        assert report["chunks"][0]["overflowed_safe_width"] is False

    def test_report_includes_max_safe_width(self):
        clips, report = render_caption_clips([], width=1080, height=1920)
        assert report["max_safe_width_px"] == int(1080 * CAPTION_MAX_WIDTH_FRACTION)


class TestRenderCaptionClips:
    def test_zero_duration_chunk_is_skipped_not_errored(self):
        from v2.captions import CaptionChunk
        chunk = CaptionChunk(text="text", start=1.0, end=1.0, safe_zone="center")
        clips, report = render_caption_clips([chunk], width=1080, height=1920)
        assert clips == []

    def test_all_safe_zones_are_defined(self):
        assert set(SAFE_ZONE_ANCHOR.keys()) == {"upper", "center", "lower"}
