"""
youtube/v2/compositor.py
V2-only scene-aware compositor. Direct fix for the confirmed defect found
in the compound_100mo_20yr live validation render: youtube/generate_video.py
(unmodified, still used by daily_upload.yml/legacy production) receives a
flat list of footage paths, concatenates them in list order, and hard-trims
the result to the narration duration. Scene timing from the scene plan is
never consulted — an earlier scene's footage can consume enough runtime
that a later scene's asset (in the confirmed case, the real Finance counter
graphic) is silently trimmed out of the final video, while the Quality
Gate's aggregate visual-variance check still passes because *some* footage
is moving somewhere in the frame.

This module never touches youtube/generate_video.py. It is a new, parallel
render path that V2 live generation can opt into: it consumes explicit
RenderScene records (absolute start_time/end_time) rather than a flat list,
and positions each scene's asset at its own timeline offset via
CompositeVideoClip, not concatenate_videoclips — so no clip can ever
occupy another scene's window.
"""

from __future__ import annotations

import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import numpy as np
from moviepy.editor import (
    AudioFileClip,
    ColorClip,
    CompositeVideoClip,
    ImageClip,
    VideoFileClip,
)
from PIL import Image

from v2.captions import build_v2_captions, render_caption_clips

# Pillow 10+ removed ANTIALIAS; moviepy 1.0.3's resize fx still references
# it. generate_video.py patches this at its own module level; compositor.py
# is deliberately independent of that file (see module docstring), so the
# same one-line compatibility shim is repeated here rather than imported.
if not hasattr(Image, "ANTIALIAS"):
    Image.ANTIALIAS = Image.LANCZOS

# Fit modes a RenderScene's asset can be placed with — mirrors
# generate_video.py's own scale+center-crop behavior for "cover" (the only
# mode legacy production has), plus "contain" (letterbox, no crop) as a
# real second option this new compositor actually supports.
FIT_MODES = {"cover", "contain"}
TRANSITIONS = {None, "cut", "crossfade"}
MAX_TRANSITION_SECONDS = 0.5  # never let a fade eat a meaningful fraction of a short scene


class CompositorError(Exception):
    pass


_KNOWN_BACKGROUND_TREATMENT_KEYS = {"dark_overlay_opacity"}
# finance_graphics.py's render_counter_clip/render_hook_reveal_clip both
# paint onto this exact fixed solid color — the known, deliberate value
# _load_scene_clip's hybrid path keys transparent via mask_color. Not
# configurable; if finance_graphics.py's background color ever changes,
# this must change with it (there is no way to introspect it from the
# rendered MP4 itself).
_GRAPHIC_BACKGROUND_COLOR = (10, 12, 18)


@dataclass
class RenderScene:
    scene_id: str
    purpose: str
    start_time: float
    end_time: float
    asset_path: str
    media_type: str
    fit_mode: str = "cover"
    transition_in: Optional[str] = None
    transition_out: Optional[str] = None
    caption_safe_zone: str = "lower"  # "upper" | "lower" | "center" — see captions.py
    required: bool = True
    expected_visual_subject: str = ""
    # ── Hybrid compositing (attention-architecture pass) — additive, all
    # inert by default so every existing single-layer scene is unaffected.
    # When hybrid_enabled, asset_path/media_type describe the FOREGROUND
    # (graphic) layer as before; background_asset_path/background_media_type
    # describe a second layer placed BENEATH it, e.g. atmospheric footage
    # under a numeric graphic. See _load_scene_clip.
    hybrid_enabled: bool = False
    background_asset_path: Optional[str] = None
    background_media_type: Optional[str] = None
    # Only "dark_overlay_opacity" (float, 0-1) is implemented this pass —
    # deliberately narrow rather than silently ignoring keys this module
    # doesn't actually support yet (blur_radius_px, saturation, ...).
    background_treatment: dict = field(default_factory=dict)
    purpose_family: Optional[str] = None  # coarse category for load-bearing branches; see visual_director.py

    @property
    def duration(self) -> float:
        return self.end_time - self.start_time


@dataclass
class SceneFulfillmentResult:
    scene_id: str
    purpose: str
    expected_asset: str
    expected_start: float
    expected_end: float
    detected: bool
    similarity_score: Optional[float]
    variance_score: Optional[float]
    fallback_used: bool
    passed: bool
    failure_reason: Optional[str] = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "scene_id": self.scene_id, "purpose": self.purpose,
            "expected_asset": self.expected_asset,
            "expected_start": self.expected_start, "expected_end": self.expected_end,
            "detected": self.detected, "similarity_score": self.similarity_score,
            "variance_score": self.variance_score, "fallback_used": self.fallback_used,
            "passed": self.passed, "failure_reason": self.failure_reason,
        }


@dataclass
class CompositorResult:
    output_path: str
    total_duration: float
    scenes: list[RenderScene]
    duration_adjustments: list[dict[str, Any]] = field(default_factory=list)
    caption_layout_report: dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Scene validation — refuse to render rather than silently drop or
# substitute a required scene's asset.
# ---------------------------------------------------------------------------

def _validate_scenes(scenes: list[RenderScene]) -> None:
    if not scenes:
        raise CompositorError("no scenes supplied — refusing to render an empty timeline")

    for scene in scenes:
        if scene.fit_mode not in FIT_MODES:
            raise CompositorError(f"scene {scene.scene_id}: unknown fit_mode {scene.fit_mode!r}")
        if scene.transition_in not in TRANSITIONS or scene.transition_out not in TRANSITIONS:
            raise CompositorError(f"scene {scene.scene_id}: unknown transition (in={scene.transition_in!r}, out={scene.transition_out!r})")
        if scene.end_time <= scene.start_time:
            raise CompositorError(
                f"scene {scene.scene_id}: end_time ({scene.end_time}) must be after start_time ({scene.start_time})"
            )
        if scene.hybrid_enabled:
            unknown_keys = set(scene.background_treatment) - _KNOWN_BACKGROUND_TREATMENT_KEYS
            if unknown_keys:
                raise CompositorError(
                    f"scene {scene.scene_id}: background_treatment has unsupported key(s) "
                    f"{sorted(unknown_keys)} — only {sorted(_KNOWN_BACKGROUND_TREATMENT_KEYS)} "
                    "are implemented; refusing to silently ignore an unimplemented treatment"
                )
            opacity = scene.background_treatment.get("dark_overlay_opacity")
            if opacity is not None and not (0.0 <= opacity <= 1.0):
                raise CompositorError(
                    f"scene {scene.scene_id}: dark_overlay_opacity must be in [0.0, 1.0], got {opacity!r}"
                )
            if scene.required:
                if not scene.background_asset_path:
                    raise CompositorError(
                        f"required hybrid scene {scene.scene_id} ({scene.purpose}) has no "
                        "background_asset_path — refusing to render a hybrid scene missing its background layer"
                    )
                if not Path(scene.background_asset_path).is_file():
                    raise CompositorError(
                        f"required hybrid scene {scene.scene_id} ({scene.purpose}) background_asset_path "
                        f"does not exist: {scene.background_asset_path!r} — refusing to silently drop it"
                    )

        if scene.required:
            if not scene.asset_path:
                raise CompositorError(
                    f"required scene {scene.scene_id} ({scene.purpose}) has no asset_path — "
                    "refusing to render with a required scene missing its asset"
                )
            if not Path(scene.asset_path).is_file():
                raise CompositorError(
                    f"required scene {scene.scene_id} ({scene.purpose}) asset_path does not exist: "
                    f"{scene.asset_path!r} — refusing to silently drop it"
                )
            if scene.media_type == "motion_graphic" and scene.purpose == "proof":
                # The single most important guarantee this module exists to
                # enforce: never let a required proof-scene motion graphic
                # be silently swapped for something else at render time.
                pass  # asset_path existence check above already covers this;
                      # named explicitly so the invariant is visible in code,
                      # not just implied by the generic required-scene check.

    # Never allow an earlier scene's window to overlap a later one — that
    # is exactly the flat-concatenation failure mode this module replaces.
    ordered = sorted(scenes, key=lambda s: s.start_time)
    for prev, nxt in zip(ordered, ordered[1:]):
        if prev.end_time > nxt.start_time:
            raise CompositorError(
                f"scene {prev.scene_id} (ends {prev.end_time}s) overlaps scene "
                f"{nxt.scene_id} (starts {nxt.start_time}s) — refusing to render "
                "overlapping scene windows"
            )


# ---------------------------------------------------------------------------
# Per-scene asset loading — trim or loop to EXACTLY the assigned scene
# duration, fit to frame, never let content bleed past its own window.
# ---------------------------------------------------------------------------

def _fit_to_frame(clip: VideoFileClip, width: int, height: int, fit_mode: str) -> VideoFileClip:
    target_ratio = width / height
    clip_ratio = clip.w / clip.h

    if fit_mode == "cover":
        if clip_ratio > target_ratio:
            clip = clip.resize(height=height)
        else:
            clip = clip.resize(width=width)
        clip = clip.crop(x_center=clip.w / 2, y_center=clip.h / 2, width=width, height=height)
        return clip

    # "contain" — letterbox, never crop content out.
    if clip_ratio > target_ratio:
        clip = clip.resize(width=width)
    else:
        clip = clip.resize(height=height)
    background = ColorClip(size=(width, height), color=(0, 0, 0)).set_duration(clip.duration)
    return CompositeVideoClip([background, clip.set_position("center")], size=(width, height))


def _trim_or_loop(clip: VideoFileClip, duration: float) -> tuple[VideoFileClip, bool]:
    """Returns (clip trimmed/looped to exactly `duration`, whether looping was needed)."""
    if clip.duration >= duration:
        return clip.subclip(0, duration), False
    from moviepy.editor import concatenate_videoclips
    repeats = int(duration / clip.duration) + 2
    looped = concatenate_videoclips([clip] * repeats, method="compose")
    return looped.subclip(0, duration), True


def _load_scene_clip(scene: RenderScene, width: int, height: int) -> tuple[VideoFileClip, bool]:
    if scene.hybrid_enabled:
        return _load_hybrid_scene_clip(scene, width, height)

    raw = VideoFileClip(scene.asset_path, audio=False)
    fitted = _fit_to_frame(raw, width, height, scene.fit_mode)
    trimmed, looped = _trim_or_loop(fitted, scene.duration)

    if scene.transition_in == "crossfade":
        fade = min(MAX_TRANSITION_SECONDS, scene.duration / 4)
        trimmed = trimmed.crossfadein(fade)
    if scene.transition_out == "crossfade":
        fade = min(MAX_TRANSITION_SECONDS, scene.duration / 4)
        trimmed = trimmed.crossfadeout(fade)

    return trimmed.set_start(scene.start_time).set_duration(scene.duration), looped


def _load_hybrid_scene_clip(scene: RenderScene, width: int, height: int) -> tuple[VideoFileClip, bool]:
    """
    Two layers, bottom to top: background_asset_path (footage, graded with
    a dark overlay for text safety), then asset_path (a finance_graphics.py
    graphic, keyed transparent over its own known solid background color
    via mask_color — see _GRAPHIC_BACKGROUND_COLOR). Never modifies
    finance_graphics.py itself: both render functions already paint onto a
    fixed, known color, so masking it out at composite time needs no
    change to how those clips are produced.

    Known trade-off (documented, not hidden): mask_color is a threshold
    keying operation, not true per-pixel alpha — anti-aliased glyph edges
    can show a faint dark fringe over bright/high-contrast backgrounds.
    Acceptable for dark atmospheric footage with a moderate overlay; a
    true-alpha PNG-sequence pipeline is deferred future work if fringing
    becomes visible against brighter backgrounds later.
    """
    from moviepy.video.fx.mask_color import mask_color

    looped_any = False

    bg_raw = VideoFileClip(scene.background_asset_path, audio=False)
    bg_fitted = _fit_to_frame(bg_raw, width, height, scene.fit_mode)
    bg_trimmed, bg_looped = _trim_or_loop(bg_fitted, scene.duration)
    looped_any = looped_any or bg_looped

    opacity = scene.background_treatment.get("dark_overlay_opacity", 0.5)
    overlay = (
        ColorClip(size=(width, height), color=(0, 0, 0))
        .set_opacity(opacity)
        .set_duration(scene.duration)
    )

    # Direct resize, not _fit_to_frame's "contain" mode — finance_graphics.py
    # always renders at exactly (width, height) already (both render
    # functions take width/height params the compositor controls), so
    # there is no aspect mismatch to letterbox. Critically, _fit_to_frame's
    # "contain" path wraps the clip in its own CompositeVideoClip over a
    # plain black (0,0,0) background, which would sit BEHIND the graphic's
    # real (10,12,18) background rather than matching it — mask_color below
    # must key against the graphic's actual painted color, not a
    # reconstructed black backdrop.
    fg_raw = VideoFileClip(scene.asset_path, audio=False)
    fg_fitted = fg_raw if (fg_raw.w, fg_raw.h) == (width, height) else fg_raw.resize((width, height))
    fg_trimmed, fg_looped = _trim_or_loop(fg_fitted, scene.duration)
    looped_any = looped_any or fg_looped
    fg_masked = fg_trimmed.fx(mask_color, color=_GRAPHIC_BACKGROUND_COLOR, thr=30, s=6)

    layered = CompositeVideoClip([bg_trimmed, overlay, fg_masked], size=(width, height)).set_duration(scene.duration)

    if scene.transition_in == "crossfade":
        fade = min(MAX_TRANSITION_SECONDS, scene.duration / 4)
        layered = layered.crossfadein(fade)
    if scene.transition_out == "crossfade":
        fade = min(MAX_TRANSITION_SECONDS, scene.duration / 4)
        layered = layered.crossfadeout(fade)

    return layered.set_start(scene.start_time).set_duration(scene.duration), looped_any


# ---------------------------------------------------------------------------
# Audio — same real-duration trim technique generate_video.py uses (probe
# real duration via ffprobe, trim 0.3s to avoid a trailing-silence
# artifact), reimplemented locally rather than imported so this module has
# zero coupling to the legacy renderer.
# ---------------------------------------------------------------------------

def _prepare_voice_audio(voice_path: str) -> tuple[AudioFileClip, float]:
    import json as _json
    if not Path(voice_path).is_file():
        raise CompositorError(f"voice_path does not exist: {voice_path!r}")

    wav_path = str(Path(voice_path).with_suffix(".v2composited.wav"))
    probe = subprocess.run(
        ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", voice_path],
        capture_output=True, text=True,
    )
    try:
        real_dur = float(_json.loads(probe.stdout)["format"]["duration"])
    except Exception:  # noqa: BLE001
        real_dur = 60.0
    trim_dur = max(1.0, real_dur - 0.3)
    convert = subprocess.run(
        ["ffmpeg", "-y", "-i", voice_path, "-t", str(trim_dur), "-acodec", "pcm_s16le", wav_path],
        capture_output=True, text=True,
    )
    if convert.returncode != 0 or not Path(wav_path).is_file():
        raise CompositorError(
            f"ffmpeg failed to convert voice audio {voice_path!r} to WAV "
            f"(exit {convert.returncode}): {convert.stderr[-500:]}"
        )
    audio = AudioFileClip(wav_path)
    return audio, audio.duration


# ---------------------------------------------------------------------------
# Main render entry point
# ---------------------------------------------------------------------------

def render_scene_aware_video(
    scenes: list[RenderScene],
    voice_path: str,
    script_text: str,
    output_path: str,
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
) -> CompositorResult:
    """
    Builds the visual timeline first — each scene's asset placed at its own
    absolute start_time/end_time via CompositeVideoClip, never
    concatenate_videoclips — then adds captions, then narration, exactly in
    that order (item 11 of the mission spec). Raises CompositorError before
    any rendering happens if a required scene is missing its asset or
    scenes overlap; never produces a partial file for those cases.
    """
    _validate_scenes(scenes)
    ordered_scenes = sorted(scenes, key=lambda s: s.start_time)
    total_duration = max(s.end_time for s in ordered_scenes)

    duration_adjustments: list[dict[str, Any]] = []
    positioned_clips = []
    for scene in ordered_scenes:
        # Non-required scenes with no real asset are skipped entirely
        # (nothing to place) rather than attempting to load an empty/
        # missing path — required scenes are already guaranteed a real,
        # existing asset_path by _validate_scenes() above.
        if not scene.asset_path or not Path(scene.asset_path).is_file():
            duration_adjustments.append({
                "scene_id": scene.scene_id, "purpose": scene.purpose,
                "adjustment": "skipped_no_asset_non_required_scene",
            })
            continue
        clip, looped = _load_scene_clip(scene, width, height)
        positioned_clips.append(clip)
        if looped:
            duration_adjustments.append({
                "scene_id": scene.scene_id, "purpose": scene.purpose,
                "adjustment": "looped_to_fill_scene_duration",
                "scene_duration": scene.duration,
            })

    background = ColorClip(size=(width, height), color=(10, 12, 18)).set_duration(total_duration)
    visual_timeline = CompositeVideoClip([background, *positioned_clips], size=(width, height)).set_duration(total_duration)

    # Every code-generated-graphic scene (not just "proof") gets the
    # smaller lower-zone caption treatment — editorial direction: numbers
    # should dominate, captions support. The hook's stacking numeric
    # reveal (finance_graphics.py's render_hook_reveal_clip) is just as
    # much "on-screen numbers a caption shouldn't compete with" as the
    # proof counter is.
    graphic_windows = [(s.start_time, s.end_time) for s in ordered_scenes if s.media_type == "motion_graphic"]
    # Editorial direction (2026-07-17 master-template lock pass): captions
    # must end before the brand card begins, never repeat its own subtext
    # underneath it. brand_close's start_time is the hard cutoff.
    brand_close_start = next((s.start_time for s in ordered_scenes if s.purpose_family == "brand_close"), None)
    caption_chunks = build_v2_captions(script_text, total_duration, graphic_windows, caption_end_time=brand_close_start)
    caption_clips, caption_report = render_caption_clips(caption_chunks, width, height)

    voice_audio, voice_duration = _prepare_voice_audio(voice_path)

    final = CompositeVideoClip([visual_timeline, *caption_clips], size=(width, height))
    final = final.set_duration(min(total_duration, voice_duration) if voice_duration else total_duration)
    final = final.set_audio(voice_audio.set_start(0))

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    final.write_videofile(
        str(out), fps=fps, codec="libx264", audio_codec="aac",
        temp_audiofile=str(out.with_suffix(".temp.m4a")), remove_temp=True, logger=None,
    )

    for clip in positioned_clips:
        try:
            clip.close()
        except Exception:  # noqa: BLE001
            pass

    return CompositorResult(
        output_path=str(out), total_duration=final.duration, scenes=ordered_scenes,
        duration_adjustments=duration_adjustments, caption_layout_report=caption_report,
    )


# ---------------------------------------------------------------------------
# Scene-fulfillment analysis — runs against the REAL final MP4, never the
# plan. Direct answer to "Quality Gate checks can pass despite missing
# required scenes": samples frames from the actual rendered output inside
# each scene's assigned window and compares them against the asset that
# was supposed to be there.
# ---------------------------------------------------------------------------

def _extract_frame(video_path: str, timestamp: float) -> Optional[Image.Image]:
    with tempfile.TemporaryDirectory(prefix="scene_fulfillment_") as tmp:
        out_path = Path(tmp) / "frame.png"
        proc = subprocess.run(
            ["ffmpeg", "-y", "-i", video_path, "-ss", str(max(0.0, timestamp)),
             "-frames:v", "1", str(out_path)],
            capture_output=True, text=True, timeout=60,
        )
        if proc.returncode != 0 or not out_path.is_file():
            return None
        return Image.open(out_path).convert("RGB").copy()


def _rgb_thumbnail_array(img: Image.Image, size: int = 32) -> np.ndarray:
    small = img.resize((size, size)).convert("RGB")
    return np.asarray(small, dtype=np.float32) / 255.0


def _similarity(img_a: Image.Image, img_b: Image.Image) -> float:
    """
    Color-aware (RGB, not grayscale) similarity. A grayscale-only
    comparison was tried first and found to be a real bug during this
    module's own test development: FFmpeg's named color "green" renders
    as CSS dark-green (0,127,0), whose luma is coincidentally almost
    identical to red's — a solid red frame and a solid green frame scored
    ~99.6% "similar" under a pure-luma metric despite being completely
    different content. Comparing RGB channels directly catches exactly
    this case.
    """
    a, b = _rgb_thumbnail_array(img_a), _rgb_thumbnail_array(img_b)
    mean_abs_diff = float(np.mean(np.abs(a - b)))
    return max(0.0, 1.0 - mean_abs_diff)


def _luma_mean(img: Image.Image) -> float:
    return float(np.mean(np.asarray(img.convert("L"), dtype=np.float32) / 255.0))


def _content_variance(img: Image.Image) -> float:
    """Near-zero for a flat/near-uniform frame (e.g. a solid-color
    fallback) — a real, meaningful proxy for 'is there actual visual
    content here', independent of similarity-to-asset."""
    return float(np.var(np.asarray(img.convert("L"), dtype=np.float32) / 255.0))

# Thresholds — deliberately conservative, lightweight heuristics (per the
# mission's own "do not attempt a perfect CV system" instruction), tuned
# against the real measurements taken during this pass's investigation:
# a solid near-black frame has luma ~0.0-0.05 and variance ~0.0; real
# rendered content (footage or the counter graphic) measured well above both.
_BLACK_LUMA_CEILING = 0.03
_FLAT_VARIANCE_FLOOR = 0.0005
_SIMILARITY_PASS_THRESHOLD = 0.55


def analyze_scene_fulfillment(video_path: str, scenes: list[RenderScene]) -> list[SceneFulfillmentResult]:
    """
    For every scene, samples frames from the ACTUAL rendered output within
    [start_time, end_time] and compares them against a reference frame
    taken from the scene's own assigned asset. A scene fails if its window
    is black/flat (nothing rendered) or if the rendered content doesn't
    resemble the asset that was supposed to occupy that window — generic
    variance from an unrelated clip elsewhere in the video cannot satisfy
    this, because the comparison is scoped to that scene's own asset only.
    """
    results: list[SceneFulfillmentResult] = []

    for scene in scenes:
        mid = (scene.start_time + scene.end_time) / 2
        rendered_frame = _extract_frame(video_path, mid)

        if rendered_frame is None:
            results.append(SceneFulfillmentResult(
                scene_id=scene.scene_id, purpose=scene.purpose, expected_asset=scene.asset_path,
                expected_start=scene.start_time, expected_end=scene.end_time,
                detected=False, similarity_score=None, variance_score=None,
                fallback_used=False, passed=not scene.required,
                failure_reason="could not extract a frame from the rendered output at this scene's window",
            ))
            continue

        luma = _luma_mean(rendered_frame)
        variance = _content_variance(rendered_frame)
        is_black = luma <= _BLACK_LUMA_CEILING and variance <= _FLAT_VARIANCE_FLOOR

        reference_frame = None
        if scene.asset_path and Path(scene.asset_path).is_file():
            ref_probe = subprocess.run(
                ["ffprobe", "-v", "error", "-show_entries", "format=duration",
                 "-of", "default=noprint_wrappers=1:nokey=1", scene.asset_path],
                capture_output=True, text=True,
            )
            try:
                ref_duration = float(ref_probe.stdout.strip())
            except ValueError:
                ref_duration = scene.duration
            ref_timestamp = min(ref_duration * 0.5, max(0.0, ref_duration - 0.1))
            reference_frame = _extract_frame(scene.asset_path, ref_timestamp)

        similarity = _similarity(rendered_frame, reference_frame) if reference_frame is not None else None

        if is_black:
            passed = not scene.required
            reason = "rendered window is black/near-flat — asset did not appear"
            detected = False
        elif similarity is not None and similarity < _SIMILARITY_PASS_THRESHOLD:
            passed = not scene.required
            reason = (
                f"rendered content does not resemble the assigned asset "
                f"(similarity={similarity:.2f}, threshold {_SIMILARITY_PASS_THRESHOLD}) — "
                "another scene's footage may have displaced this one"
            )
            detected = False
        else:
            passed = True
            reason = None
            detected = True

        results.append(SceneFulfillmentResult(
            scene_id=scene.scene_id, purpose=scene.purpose, expected_asset=scene.asset_path,
            expected_start=scene.start_time, expected_end=scene.end_time,
            detected=detected, similarity_score=similarity, variance_score=variance,
            fallback_used=False, passed=passed, failure_reason=reason,
        ))

    return results
