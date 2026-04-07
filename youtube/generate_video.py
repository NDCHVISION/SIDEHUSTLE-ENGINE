"""
youtube/generate_video.py
Assembles footage + voice + captions into a 9:16 YouTube Shorts MP4.
"""

import os
import textwrap
from pathlib import Path
from typing import Any

import numpy as np
from moviepy.editor import (
    AudioFileClip,
    ColorClip,
    CompositeAudioClip,
    CompositeVideoClip,
    ImageClip,
    TextClip,
    VideoFileClip,
    concatenate_videoclips,
)
from PIL import Image, ImageDraw, ImageFont

TARGET_W = 1080
TARGET_H = 1920
FPS = 30
MUSIC_VOLUME = 0.15
OUTRO_DURATION = 3
CAPTION_FONT_SIZE = 56
CAPTION_WORDS_PER_CHUNK = 5
WATERMARK_TEXT = "NDCH"
MUSIC_DIR = Path(__file__).parent.parent / "assets" / "music"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _resize_clip_to_portrait(clip: VideoFileClip) -> VideoFileClip:
    """Scale and crop a clip to 1080×1920 (fill, centre crop)."""
    target_ratio = TARGET_W / TARGET_H
    clip_ratio = clip.w / clip.h

    if clip_ratio > target_ratio:
        # Wider than target — scale by height
        clip = clip.resize(height=TARGET_H)
    else:
        # Taller than target — scale by width
        clip = clip.resize(width=TARGET_W)

    # Centre crop
    x_center = clip.w / 2
    y_center = clip.h / 2
    clip = clip.crop(
        x_center=x_center,
        y_center=y_center,
        width=TARGET_W,
        height=TARGET_H,
    )
    return clip


def _build_caption_clips(
    script: str,
    total_duration: float,
    font_size: int = CAPTION_FONT_SIZE,
) -> list[TextClip]:
    """
    Split script into word-chunks and time them evenly across the video duration.
    Returns list of TextClip objects positioned at the vertical centre.
    """
    words = script.split()
    chunks: list[str] = []
    for i in range(0, len(words), CAPTION_WORDS_PER_CHUNK):
        chunks.append(" ".join(words[i : i + CAPTION_WORDS_PER_CHUNK]))

    if not chunks:
        return []

    chunk_duration = total_duration / len(chunks)
    clips = []
    for idx, chunk in enumerate(chunks):
        start = idx * chunk_duration
        # Wrap long chunks
        wrapped = "\n".join(textwrap.wrap(chunk, width=20))
        try:
            txt_clip = (
                TextClip(
                    wrapped,
                    fontsize=font_size,
                    color="white",
                    stroke_color="black",
                    stroke_width=2,
                    font="DejaVu-Sans-Bold",
                    method="caption",
                    size=(TARGET_W - 80, None),
                    align="center",
                )
                .set_start(start)
                .set_duration(chunk_duration)
                .set_position(("center", "center"))
            )
        except Exception:  # noqa: BLE001
            # Fallback font
            txt_clip = (
                TextClip(
                    wrapped,
                    fontsize=font_size,
                    color="white",
                    stroke_color="black",
                    stroke_width=2,
                    method="caption",
                    size=(TARGET_W - 80, None),
                    align="center",
                )
                .set_start(start)
                .set_duration(chunk_duration)
                .set_position(("center", "center"))
            )
        clips.append(txt_clip)
    return clips


def _build_watermark(duration: float) -> ImageClip:
    """Create a semi-transparent watermark text in the bottom-right corner."""
    img = Image.new("RGBA", (200, 60), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 28)
    except OSError:
        font = ImageFont.load_default()
    draw.text((10, 10), WATERMARK_TEXT, fill=(255, 255, 255, 120), font=font)

    wm_arr = np.array(img)
    wm_clip = (
        ImageClip(wm_arr, ismask=False)
        .set_duration(duration)
        .set_position((TARGET_W - 220, TARGET_H - 80))
    )
    return wm_clip


def _build_outro(duration: float = OUTRO_DURATION) -> list:
    """Build subscribe outro overlay for the last N seconds."""
    bg = ColorClip(size=(TARGET_W, 160), color=(0, 0, 0)).set_opacity(0.6).set_duration(duration)
    try:
        txt = (
            TextClip(
                "SUBSCRIBE FOR MORE",
                fontsize=52,
                color="white",
                stroke_color="black",
                stroke_width=2,
                font="DejaVu-Sans-Bold",
                method="label",
            )
            .set_duration(duration)
            .set_position("center")
        )
    except Exception:  # noqa: BLE001
        txt = (
            TextClip(
                "SUBSCRIBE FOR MORE",
                fontsize=52,
                color="white",
                stroke_color="black",
                stroke_width=2,
                method="label",
            )
            .set_duration(duration)
            .set_position("center")
        )
    return [bg, txt]


def _get_background_music(target_duration: float) -> AudioFileClip | None:
    """Load a background music file from assets/music/, looping if needed."""
    if not MUSIC_DIR.exists():
        return None
    music_files = list(MUSIC_DIR.glob("*.mp3")) + list(MUSIC_DIR.glob("*.wav"))
    if not music_files:
        return None
    music_path = music_files[0]
    try:
        music = AudioFileClip(str(music_path))
        if music.duration < target_duration:
            loops = int(target_duration / music.duration) + 1
            from moviepy.editor import concatenate_audioclips
            music = concatenate_audioclips([music] * loops)
        music = music.subclip(0, target_duration).volumex(MUSIC_VOLUME)
        return music
    except Exception as exc:  # noqa: BLE001
        print(f"[generate_video] Could not load background music: {exc}")
        return None


# ---------------------------------------------------------------------------
# Main function
# ---------------------------------------------------------------------------

def generate_video(
    footage_paths: list[str],
    voice_path: str,
    script: str,
    channel_config: dict[str, Any],
    output_path: str,
) -> str:
    """
    Assemble a complete 1080×1920 YouTube Shorts video.

    Args:
        footage_paths:  List of local paths to stock video clips.
        voice_path:     Path to the voiceover MP3.
        script:         Plain-text voiceover script (for captions).
        channel_config: Loaded channel YAML dict.
        output_path:    Destination MP4 file path.

    Returns:
        Path to the generated MP4 file.
    """
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    # ── Load voice audio ──────────────────────────────────────────────────
    voice_audio = AudioFileClip(voice_path)
    total_duration = voice_audio.duration + OUTRO_DURATION

    # ── Load and resize footage clips ────────────────────────────────────
    raw_clips = []
    for p in footage_paths:
        try:
            clip = VideoFileClip(p, audio=False)
            clip = _resize_clip_to_portrait(clip)
            raw_clips.append(clip)
        except Exception as exc:  # noqa: BLE001
            print(f"[generate_video] Skipping clip {p}: {exc}")

    if not raw_clips:
        # Fallback: black background
        raw_clips = [ColorClip(size=(TARGET_W, TARGET_H), color=(0, 0, 0)).set_duration(total_duration)]

    # ── Concatenate clips to match total duration ──────────────────────────
    total_footage = sum(c.duration for c in raw_clips)
    if total_footage < total_duration:
        # Loop footage
        repeats = int(total_duration / total_footage) + 2
        raw_clips = raw_clips * repeats

    background = concatenate_videoclips(raw_clips, method="compose")
    background = background.subclip(0, total_duration)

    # ── Captions ──────────────────────────────────────────────────────────
    caption_clips = _build_caption_clips(script, voice_audio.duration)

    # ── Watermark ────────────────────────────────────────────────────────
    watermark = _build_watermark(total_duration)

    # ── Outro (last N seconds) ────────────────────────────────────────────
    outro_start = total_duration - OUTRO_DURATION
    outro_elements = _build_outro(OUTRO_DURATION)

    # ── Composite video ──────────────────────────────────────────────────
    layers = [background, *caption_clips, watermark]
    for el in outro_elements:
        layers.append(el.set_start(outro_start))

    final_video = CompositeVideoClip(layers, size=(TARGET_W, TARGET_H))

    # ── Audio mix ────────────────────────────────────────────────────────
    bg_music = _get_background_music(total_duration)
    if bg_music:
        mixed_audio = CompositeAudioClip([
            voice_audio.set_start(0),
            bg_music.set_start(0),
        ])
    else:
        mixed_audio = voice_audio

    final_video = final_video.set_audio(mixed_audio).set_duration(total_duration)

    # ── Export ────────────────────────────────────────────────────────────
    print(f"[generate_video] Exporting → {out} ({total_duration:.1f}s)…")
    final_video.write_videofile(
        str(out),
        fps=FPS,
        codec="libx264",
        audio_codec="aac",
        temp_audiofile=str(out.with_suffix(".temp.m4a")),
        remove_temp=True,
        logger=None,
    )
    print(f"[generate_video] Done → {out}")

    # Clean up
    for clip in raw_clips:
        try:
            clip.close()
        except Exception:  # noqa: BLE001
            pass

    return str(out)


if __name__ == "__main__":
    import sys

    print("generate_video.py — run via pipeline.py")
    sys.exit(0)
