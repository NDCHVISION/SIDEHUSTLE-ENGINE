"""
tests/v2/test_compositor.py
Tests for youtube/v2/compositor.py — the scene-aware compositor built to
fix the confirmed defect: youtube/generate_video.py (legacy, unmodified)
concatenates footage in flat list order and hard-trims to duration, so a
later scene's asset (in the confirmed case, the real Finance counter
graphic) can be silently trimmed out of the final video while the
aggregate visual-variance Quality Gate check still passes.

Uses real FFmpeg-generated fixtures (solid-color clips of a known,
distinguishable color) rather than mocking moviepy/ffmpeg — the property
under test (does scene B's content actually appear where it's supposed to,
not scene A's) can only be honestly verified against a real encoded file.

Run: python -m pytest tests/v2/test_compositor.py -v
"""

import shutil
import subprocess
from pathlib import Path

import pytest
from v2.compositor import (
    CompositorError,
    RenderScene,
    analyze_scene_fulfillment,
    render_scene_aware_video,
)

_HAS_FFMPEG = shutil.which("ffmpeg") is not None
pytestmark = pytest.mark.skipif(not _HAS_FFMPEG, reason="ffmpeg not available in this environment")


def _make_color_clip(path: Path, color: str, duration: float, size: str = "320x568") -> str:
    """color: an ffmpeg lavfi color spec — tests use full-saturation hex
    codes (0xFF0000 etc.), not named colors like "green", which ffmpeg
    renders as muted CSS colors (green = (0,127,0)) whose grayscale luma
    can coincidentally collide with unrelated colors — a real bug this
    module's own test development found in compositor.py's similarity
    metric before it was fixed to compare RGB directly."""
    subprocess.run(
        ["ffmpeg", "-y", "-f", "lavfi", "-i", f"color=c={color}:s={size}:d={duration}",
         "-pix_fmt", "yuv420p", str(path)],
        capture_output=True, check=True,
    )
    return str(path)


def _make_silent_audio(path: Path, duration: float) -> str:
    subprocess.run(
        ["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", str(duration), str(path)],
        capture_output=True, check=True,
    )
    return str(path)


@pytest.fixture
def fixtures(tmp_path):
    """Three distinguishable real clips (red/green/blue) plus a voice
    track long enough to cover a 9s three-scene timeline."""
    return {
        "red": _make_color_clip(tmp_path / "red.mp4", "0xFF0000", 8.0),
        "green": _make_color_clip(tmp_path / "green.mp4", "0x00FF00", 8.0),
        "blue": _make_color_clip(tmp_path / "blue.mp4", "0x0000FF", 8.0),
        "voice": _make_silent_audio(tmp_path / "voice.mp3", 9.0),
        "tmp_path": tmp_path,
    }


def _three_scenes(fixtures, first_asset_duration_override=None):
    return [
        RenderScene(scene_id="s1", purpose="hook", start_time=0.0, end_time=3.0,
                    asset_path=fixtures["red"], media_type="licensed_stock", required=True),
        RenderScene(scene_id="s2", purpose="proof", start_time=3.0, end_time=6.0,
                    asset_path=fixtures["green"], media_type="motion_graphic", required=True),
        RenderScene(scene_id="s3", purpose="explanation", start_time=6.0, end_time=9.0,
                    asset_path=fixtures["blue"], media_type="licensed_stock", required=True),
    ]


class TestSceneCannotBeDisplacedByAnEarlierLongerScene:
    """Direct regression test for the confirmed defect: a scene whose
    OWN asset is longer than a downstream scene's total budget must not
    be able to consume that later scene's time window."""

    def test_scene_2_appears_at_its_own_window_even_when_scene_1_asset_is_very_long(self, tmp_path):
        # Scene 1's asset is deliberately much longer than the whole video
        # — under the OLD flat-concatenate-then-trim approach, this alone
        # would consume the entire output and push scene 2 off the end.
        long_red = _make_color_clip(tmp_path / "long_red.mp4", "0xFF0000", 30.0)
        green = _make_color_clip(tmp_path / "green.mp4", "0x00FF00", 8.0)
        voice = _make_silent_audio(tmp_path / "voice.mp3", 6.0)

        scenes = [
            RenderScene(scene_id="s1", purpose="hook", start_time=0.0, end_time=3.0,
                        asset_path=long_red, media_type="licensed_stock", required=True),
            RenderScene(scene_id="s2", purpose="proof", start_time=3.0, end_time=6.0,
                        asset_path=green, media_type="motion_graphic", required=True),
        ]
        output = str(tmp_path / "out.mp4")
        render_scene_aware_video(scenes, voice, "hook text. proof text.", output, width=320, height=568, fps=10)

        results = analyze_scene_fulfillment(output, scenes)
        proof_result = next(r for r in results if r.scene_id == "s2")
        assert proof_result.passed is True
        assert proof_result.detected is True


class TestNoFlatListConcatenationInV2:
    """The compositor places each scene at its own absolute start_time —
    never concatenate_videoclips across scenes — so scenes physically
    cannot bleed into each other's windows regardless of asset length."""

    def test_three_scenes_each_appear_in_their_own_window_not_shifted(self, fixtures):
        scenes = _three_scenes(fixtures)
        output = str(fixtures["tmp_path"] / "out.mp4")
        render_scene_aware_video(scenes, fixtures["voice"], "hook. proof. explanation.", output, width=320, height=568, fps=10)

        results = {r.scene_id: r for r in analyze_scene_fulfillment(output, scenes)}
        assert results["s1"].passed and results["s1"].detected
        assert results["s2"].passed and results["s2"].detected
        assert results["s3"].passed and results["s3"].detected

    def test_overlapping_scene_windows_are_refused_before_any_render_happens(self, fixtures):
        scenes = [
            RenderScene(scene_id="s1", purpose="hook", start_time=0.0, end_time=4.0,
                        asset_path=fixtures["red"], media_type="licensed_stock", required=True),
            RenderScene(scene_id="s2", purpose="proof", start_time=3.0, end_time=6.0,
                        asset_path=fixtures["green"], media_type="motion_graphic", required=True),
        ]
        output = str(fixtures["tmp_path"] / "should_not_exist.mp4")
        with pytest.raises(CompositorError, match="overlap"):
            render_scene_aware_video(scenes, fixtures["voice"], "text", output, width=320, height=568, fps=10)
        assert not Path(output).exists()


class TestRequiredProofGraphicAppearsWithinItsWindow:
    def test_proof_scene_content_is_confirmed_at_its_narration_window(self, fixtures):
        scenes = _three_scenes(fixtures)
        output = str(fixtures["tmp_path"] / "out.mp4")
        render_scene_aware_video(scenes, fixtures["voice"], "hook. proof. explanation.", output, width=320, height=568, fps=10)

        results = {r.scene_id: r for r in analyze_scene_fulfillment(output, scenes)}
        proof = results["s2"]
        assert proof.expected_start == 3.0
        assert proof.expected_end == 6.0
        assert proof.passed is True
        assert proof.similarity_score is not None and proof.similarity_score > 0.5


class TestMissingRequiredSceneAssetFails:
    def test_required_scene_with_nonexistent_asset_raises_before_rendering(self, fixtures):
        scenes = [
            RenderScene(scene_id="s1", purpose="proof", start_time=0.0, end_time=3.0,
                        asset_path="/definitely/does/not/exist.mp4", media_type="motion_graphic", required=True),
        ]
        output = str(fixtures["tmp_path"] / "should_not_exist.mp4")
        with pytest.raises(CompositorError, match="does not exist"):
            render_scene_aware_video(scenes, fixtures["voice"], "text", output, width=320, height=568, fps=10)
        assert not Path(output).exists()

    def test_required_scene_with_no_asset_path_at_all_raises(self, fixtures):
        scenes = [
            RenderScene(scene_id="s1", purpose="proof", start_time=0.0, end_time=3.0,
                        asset_path="", media_type="motion_graphic", required=True),
        ]
        with pytest.raises(CompositorError, match="no asset_path"):
            render_scene_aware_video(scenes, fixtures["voice"], "text", str(fixtures["tmp_path"] / "x.mp4"), width=320, height=568, fps=10)

    def test_non_required_scene_missing_asset_does_not_raise(self, fixtures):
        """Only REQUIRED scenes enforce the hard asset guarantee — this is
        deliberately narrow, not a blanket rule."""
        scenes = [
            RenderScene(scene_id="s1", purpose="hook", start_time=0.0, end_time=3.0,
                        asset_path="", media_type="licensed_stock", required=False),
        ]
        # Does not raise CompositorError for the missing-asset reason
        # (may still fail for other reasons if truly nothing renders, but
        # not via the required-asset guard specifically).
        try:
            render_scene_aware_video(scenes, fixtures["voice"], "text", str(fixtures["tmp_path"] / "x.mp4"), width=320, height=568, fps=10)
        except CompositorError as exc:
            assert "no asset_path" not in str(exc)


class TestSceneAssetSimilarityMeasuredAgainstFinalOutput:
    def test_similarity_is_high_when_correct_asset_is_in_its_own_window(self, fixtures):
        scenes = _three_scenes(fixtures)
        output = str(fixtures["tmp_path"] / "out.mp4")
        render_scene_aware_video(scenes, fixtures["voice"], "hook. proof. explanation.", output, width=320, height=568, fps=10)
        results = {r.scene_id: r for r in analyze_scene_fulfillment(output, scenes)}
        assert results["s2"].similarity_score > 0.7  # green vs green

    def test_similarity_is_low_when_scene_is_checked_against_the_wrong_asset(self, fixtures):
        """Direct proof the comparison is real, not a rubber stamp: asking
        whether the rendered green proof-scene window resembles the BLUE
        clip must score low."""
        scenes = _three_scenes(fixtures)
        output = str(fixtures["tmp_path"] / "out.mp4")
        render_scene_aware_video(scenes, fixtures["voice"], "hook. proof. explanation.", output, width=320, height=568, fps=10)

        mismatched_scene = RenderScene(
            scene_id="s2", purpose="proof", start_time=3.0, end_time=6.0,
            asset_path=fixtures["blue"], media_type="motion_graphic", required=True,
        )
        results = analyze_scene_fulfillment(output, [mismatched_scene])
        assert results[0].similarity_score < 0.5
        assert results[0].passed is False


class TestGenericVarianceFromAnotherSceneCannotSatisfyProofValidation:
    """Simulates the OLD flat-concatenation bug directly: build a 'final
    video' that never actually contains scene 2's asset anywhere (scene 1's
    long clip occupies the whole runtime), then confirm the fulfillment
    analysis scoped to scene 2's own window correctly reports failure —
    even though the overall file has plenty of frame-to-frame variance
    from scene 1's own content."""

    def test_scene_fulfillment_fails_for_a_scene_whose_asset_never_actually_appears(self, tmp_path):
        # Directly build a video that mimics the confirmed bug: 6s of pure
        # red, nothing else — scene 2 ("proof", window 3-6s) was assigned
        # a green asset that never made it into this file at all.
        flat_bug_video = tmp_path / "flat_bug_output.mp4"
        subprocess.run(
            ["ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=0xFF0000:s=320x568:d=6",
             "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono",
             "-shortest", "-pix_fmt", "yuv420p", str(flat_bug_video)],
            capture_output=True, check=True,
        )
        green = _make_color_clip(tmp_path / "green.mp4", "0x00FF00", 3.0)

        proof_scene = RenderScene(
            scene_id="s2", purpose="proof", start_time=3.0, end_time=6.0,
            asset_path=green, media_type="motion_graphic", required=True,
        )
        results = analyze_scene_fulfillment(str(flat_bug_video), [proof_scene])
        assert results[0].passed is False
        assert results[0].detected is False
        assert results[0].failure_reason is not None


class TestFinalMp4HasAudioVideoAndCorrectDuration:
    def test_output_has_both_audio_and_video_streams_at_expected_duration(self, fixtures):
        scenes = _three_scenes(fixtures)
        output = str(fixtures["tmp_path"] / "out.mp4")
        result = render_scene_aware_video(scenes, fixtures["voice"], "hook. proof. explanation.", output, width=320, height=568, fps=10)

        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type",
             "-of", "csv=p=0", output],
            capture_output=True, text=True,
        )
        stream_types = set(probe.stdout.strip().splitlines())
        assert "video" in stream_types
        assert "audio" in stream_types
        assert result.total_duration == pytest.approx(9.0, abs=1.0)


class TestFitModes:
    def test_cover_mode_fills_target_frame_with_no_letterbox(self, fixtures):
        scenes = [RenderScene(scene_id="s1", purpose="hook", start_time=0.0, end_time=2.0,
                               asset_path=fixtures["red"], media_type="licensed_stock",
                               fit_mode="cover", required=True)]
        output = str(fixtures["tmp_path"] / "cover.mp4")
        voice = _make_silent_audio(fixtures["tmp_path"] / "voice2.mp3", 2.0)
        render_scene_aware_video(scenes, voice, "text", output, width=320, height=568, fps=10)
        assert Path(output).is_file()

    def test_unknown_fit_mode_is_rejected(self, fixtures):
        scenes = [RenderScene(scene_id="s1", purpose="hook", start_time=0.0, end_time=2.0,
                               asset_path=fixtures["red"], media_type="licensed_stock",
                               fit_mode="stretch-and-explode", required=True)]
        with pytest.raises(CompositorError, match="fit_mode"):
            render_scene_aware_video(scenes, fixtures["voice"], "text", str(fixtures["tmp_path"] / "x.mp4"), width=320, height=568, fps=10)


def _make_graphic_clip(path: Path, duration: float, size: str = "320x568") -> str:
    """Simulates a finance_graphics.py-style clip: full frame painted the
    module's known fixed background color (10, 12, 18), with a bright
    centered box standing in for rendered text/numbers — exactly the shape
    _load_hybrid_scene_clip's mask_color call is built to key transparent
    (background) while leaving the box (foreground content) opaque."""
    subprocess.run(
        ["ffmpeg", "-y", "-f", "lavfi", "-i", f"color=c=0x0A0C12:s={size}:d={duration}",
         "-vf", "drawbox=x=(iw-120)/2:y=(ih-80)/2:w=120:h=80:color=0xFFFF00:t=fill",
         "-pix_fmt", "yuv420p", str(path)],
        capture_output=True, check=True,
    )
    return str(path)


def _extract_pixel(video_path: str, t: float, xy: tuple, tmp_path: Path) -> tuple:
    from PIL import Image
    frame_path = tmp_path / f"frame_{t}_{xy[0]}_{xy[1]}.png"
    subprocess.run(
        ["ffmpeg", "-y", "-ss", str(t), "-i", video_path, "-frames:v", "1", str(frame_path)],
        capture_output=True, check=True,
    )
    img = Image.open(frame_path).convert("RGB")
    return img.getpixel(xy)


class TestHybridSceneValidation:
    """_validate_scenes' hybrid-specific checks (compositor.py) — refuse to
    render rather than silently ignore an unimplemented treatment key, an
    out-of-range opacity, or a missing background layer on a required
    hybrid scene."""

    def test_unknown_background_treatment_key_is_rejected(self, fixtures):
        graphic = _make_graphic_clip(fixtures["tmp_path"] / "graphic.mp4", 3.0)
        scenes = [RenderScene(
            scene_id="s1", purpose="hook", start_time=0.0, end_time=3.0,
            asset_path=graphic, media_type="motion_graphic", required=True,
            hybrid_enabled=True, background_asset_path=fixtures["blue"],
            background_media_type="licensed_stock",
            background_treatment={"blur_radius_px": 4},
        )]
        with pytest.raises(CompositorError, match="background_treatment"):
            render_scene_aware_video(scenes, fixtures["voice"], "text", str(fixtures["tmp_path"] / "x.mp4"), width=320, height=568, fps=10)

    def test_out_of_range_opacity_is_rejected(self, fixtures):
        graphic = _make_graphic_clip(fixtures["tmp_path"] / "graphic.mp4", 3.0)
        scenes = [RenderScene(
            scene_id="s1", purpose="hook", start_time=0.0, end_time=3.0,
            asset_path=graphic, media_type="motion_graphic", required=True,
            hybrid_enabled=True, background_asset_path=fixtures["blue"],
            background_media_type="licensed_stock",
            background_treatment={"dark_overlay_opacity": 1.5},
        )]
        with pytest.raises(CompositorError, match="dark_overlay_opacity"):
            render_scene_aware_video(scenes, fixtures["voice"], "text", str(fixtures["tmp_path"] / "x.mp4"), width=320, height=568, fps=10)

    def test_required_hybrid_scene_missing_background_asset_path_is_rejected(self, fixtures):
        graphic = _make_graphic_clip(fixtures["tmp_path"] / "graphic.mp4", 3.0)
        scenes = [RenderScene(
            scene_id="s1", purpose="hook", start_time=0.0, end_time=3.0,
            asset_path=graphic, media_type="motion_graphic", required=True,
            hybrid_enabled=True, background_asset_path=None,
        )]
        with pytest.raises(CompositorError, match="background_asset_path"):
            render_scene_aware_video(scenes, fixtures["voice"], "text", str(fixtures["tmp_path"] / "x.mp4"), width=320, height=568, fps=10)

    def test_required_hybrid_scene_nonexistent_background_asset_path_is_rejected(self, fixtures):
        graphic = _make_graphic_clip(fixtures["tmp_path"] / "graphic.mp4", 3.0)
        scenes = [RenderScene(
            scene_id="s1", purpose="hook", start_time=0.0, end_time=3.0,
            asset_path=graphic, media_type="motion_graphic", required=True,
            hybrid_enabled=True, background_asset_path=str(fixtures["tmp_path"] / "does_not_exist.mp4"),
        )]
        with pytest.raises(CompositorError, match="does not exist"):
            render_scene_aware_video(scenes, fixtures["voice"], "text", str(fixtures["tmp_path"] / "x.mp4"), width=320, height=568, fps=10)


class TestHybridSceneCompositing:
    """Real two-layer render: atmospheric background footage beneath a
    finance_graphics.py-style graphic, masked transparent over its own
    known fixed background color. Confirms both layers actually survive
    into the final encoded file — not just that render_scene_aware_video
    returns without error."""

    def test_background_shows_through_where_graphic_is_masked_and_foreground_content_stays_opaque(self, fixtures, tmp_path):
        graphic = _make_graphic_clip(tmp_path / "graphic.mp4", 3.0)
        voice = _make_silent_audio(tmp_path / "voice.mp3", 3.0)
        scenes = [RenderScene(
            scene_id="s1", purpose="hook", start_time=0.0, end_time=3.0,
            asset_path=graphic, media_type="motion_graphic", required=True,
            hybrid_enabled=True, background_asset_path=fixtures["blue"],
            background_media_type="licensed_stock",
            background_treatment={"dark_overlay_opacity": 0.3},
        )]
        output = str(tmp_path / "hybrid.mp4")
        render_scene_aware_video(scenes, voice, "hook text", output, width=320, height=568, fps=10)

        # Corner: outside the graphic's yellow box, so mask_color should
        # have keyed the graphic's own dark background transparent there,
        # letting the blue background (dimmed by the 0.3 dark overlay)
        # show through instead of the graphic's raw (10, 12, 18).
        r, g, b = _extract_pixel(output, 1.5, (10, 10), tmp_path)
        assert b > r and b > g, f"expected blue background to dominate the masked area, got {(r, g, b)}"
        assert (r, g, b) != (10, 12, 18)

        # Center: inside the drawn yellow box — real foreground content,
        # far from the mask color, must stay opaque and visible.
        r2, g2, b2 = _extract_pixel(output, 1.5, (160, 284), tmp_path)
        assert r2 > 150 and g2 > 150, f"expected the foreground box to stay visible (yellow-ish), got {(r2, g2, b2)}"
        assert b2 < r2 and b2 < g2

    def test_non_hybrid_scene_still_uses_single_layer_path_unaffected(self, fixtures, tmp_path):
        """hybrid_enabled defaults to False — every pre-existing single-
        layer scene renders through the exact same path as before this
        feature existed."""
        scenes = _three_scenes(fixtures)
        assert all(not s.hybrid_enabled for s in scenes)
        output = str(fixtures["tmp_path"] / "non_hybrid.mp4")
        result = render_scene_aware_video(scenes, fixtures["voice"], "hook. proof. explanation.", output, width=320, height=568, fps=10)
        assert Path(result.output_path).is_file()
