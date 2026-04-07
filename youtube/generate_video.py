"""
youtube/generate_video.py
Assembles footage + voice + captions into a 9:16 YouTube Shorts MP4.
No ImageMagick required — captions are rendered with pure PIL.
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
    VideoFileClip,
    concatenate_videoclips,
)
from PIL import Image, ImageDraw, ImageFont

# Pillow 10+ removed ANTIALIAS; moviepy.resize still references it
if not hasattr(Image, "ANTIALIAS"):
    Image.ANTIALIAS = Image.LANCZOS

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
# PIL caption helpers — zero ImageMagick dependency
# ---------------------------------------------------------------------------

def _get_font(size: int) -> ImageFont.FreeTypeFont:
    """Load a TTF font, falling back to PIL default if none found."""
    candidates = [
        # Windows
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/calibrib.ttf",
        "C:/Windows/Fonts/verdanab.ttf",
        # Linux (GitHub Actions)
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    # Ultimate fallback — PIL built-in bitmap font (no size param)
    return ImageFont.load_default()


def _make_caption_frame(text: str, font_size: int = CAPTION_FONT_SIZE) -> np.ndarray:
    """
    Render a caption string onto a transparent RGBA image (1080 wide).
    Returns a numpy array suitable for ImageClip.
    """
    font = _get_font(font_size)
    width = TARGET_W - 80
    # Measure text height
    dummy = Image.new("RGBA", (1, 1))
    dummy_draw = ImageDraw.Draw(dummy)

    wrapped = textwrap.fill(text, width=22)
    try:
        bbox = dummy_draw.multiline_textbbox((0, 0), wrapped, font=font)
        text_w = bbox[2] - bbox[0]
        text_h = bbox[3] - bbox[1]
    except AttributeError:
        # Pillow < 8
        text_w, text_h = dummy_draw.multiline_textsize(wrapped, font=font)

    pad = 20
    img_w = width
    img_h = text_h + pad * 2

    img = Image.new("RGBA", (img_w, img_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    x = (img_w - text_w) // 2
    y = pad

    # Drop shadow
    shadow_offset = 3
    draw.multiline_text(
        (x + shadow_offset, y + shadow_offset),
        wrapped,
        font=font,
        fill=(0, 0, 0, 180),
        align="center",
    )
    # Main text
    draw.multiline_text(
        (x, y),
        wrapped,
        font=font,
        fill=(255, 255, 255, 255),
        align="center",
    )

    return np.array(img)


def _build_caption_clips(script: str, total_duration: float) -> list:
    """
    Split script into word-chunks, render each as a PIL ImageClip,
    and time them evenly across the video duration.
    """
    words = script.split()
    chunks: list[str] = []
    for i in range(0, len(words), CAPTION_WORDS_PER_CHUNK):
        chunks.append(" ".join(words[i: i + CAPTION_WORDS_PER_CHUNK]))

    if not chunks:
        return []

    chunk_duration = total_duration / len(chunks)
    clips = []
    for idx, chunk in enumerate(chunks):
        start = idx * chunk_duration
        try:
            frame = _make_caption_frame(chunk)
            clip = (
                ImageClip(frame, ismask=False)
                .set_start(start)
                .set_duration(chunk_duration)
                .set_position(("center", "center"))
            )
            clips.append(clip)
        except Exception as exc:
            print(f"[generate_video] Caption chunk skipped: {exc}")

    return clips


# ---------------------------------------------------------------------------
# Watermark
# ---------------------------------------------------------------------------

def _build_watermark(duration: float) -> ImageClip:
    """Semi-transparent NDCH watermark — bottom right."""
    font = _get_font(28)
    img = Image.new("RGBA", (200, 60), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.text((10, 10), WATERMARK_TEXT, fill=(255, 255, 255, 120), font=font)
    arr = np.array(img)
    return (
        ImageClip(arr, ismask=False)
        .set_duration(duration)
        .set_position((TARGET_W - 220, TARGET_H - 80))
    )


# ---------------------------------------------------------------------------
# Outro
# ---------------------------------------------------------------------------

def _build_outro(duration: float = OUTRO_DURATION) -> list:
    """Subscribe outro overlay for the last N seconds."""
    bg = (
        ColorClip(size=(TARGET_W, 160), color=(0, 0, 0))
        .set_opacity(0.6)
        .set_duration(duration)
        .set_position(("center", "bottom"))
    )
    try:
        frame = _make_caption_frame("SUBSCRIBE FOR MORE ▶", font_size=52)
        txt = (
            ImageClip(frame, ismask=False)
            .set_duration(duration)
            .set_position("center")
        )
    except Exception:
        txt = bg  # silent fallback
    return [bg, txt]


# ---------------------------------------------------------------------------
# Background music
# ---------------------------------------------------------------------------

def _get_background_music(target_duration: float):
    if not MUSIC_DIR.exists():
        return None
    music_files = list(MUSIC_DIR.glob("*.mp3")) + list(MUSIC_DIR.glob("*.wav"))
    if not music_files:
        return None
    try:
        from moviepy.editor import concatenate_audioclips
        music = AudioFileClip(str(music_files[0]))
        if music.duration < target_duration:
            loops = int(target_duration / music.duration) + 1
            music = concatenate_audioclips([music] * loops)
        return music.subclip(0, target_duration).volumex(MUSIC_VOLUME)
    except Exception as exc:
        print(f"[generate_video] Could not load background music: {exc}")
        return None


# ---------------------------------------------------------------------------
# Resize helper
# ---------------------------------------------------------------------------

def _resize_clip_to_portrait(clip: VideoFileClip) -> VideoFileClip:
    """Scale and centre-crop to 1080x1920."""
    target_ratio = TARGET_W / TARGET_H
    clip_ratio = clip.w / clip.h
    if clip_ratio > target_ratio:
        clip = clip.resize(height=TARGET_H)
    else:
        clip = clip.resize(width=TARGET_W)
    clip = clip.crop(
        x_center=clip.w / 2,
        y_center=clip.h / 2,
        width=TARGET_W,
        height=TARGET_H,
    )
    return clip


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def generate_video(
    footage_paths: list[str],
    voice_path: str,
    script: str,
    channel_config: dict[str, Any],
    output_path: str,
) -> str:
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

            # Convert MP3 to WAV and hard-trim via ffmpeg to fix duration issues
    import subprocess, json
    wav_path = str(Path(voice_path).with_suffix('.wav'))
    # Get real duration via ffprobe
    probe = subprocess.run(
        ['ffprobe', '-v', 'quiet', '-print_format', 'json', '-show_format', voice_path],
        capture_output=True, text=True,
    )
    try:
        real_dur = float(json.loads(probe.stdout)['format']['duration'])
    except Exception:
        real_dur = 60.0  # fallback
    trim_dur = max(1.0, real_dur - 1.0)
    # Hard-trim and convert to WAV
    subprocess.run(
        ['ffmpeg', '-y', '-i', voice_path, '-t', str(trim_dur), '-acodec', 'pcm_s16le', wav_path],
        capture_output=True,
    )
    voice_audio = AudioFileClip(wav_path)
    total_duration = voice_audio.duration + OUTRO_DURATION

    # Load footage
    raw_clips = []
    for p in footage_paths:
        try:
            clip = VideoFileClip(p, audio=False)
            clip = _resize_clip_to_portrait(clip)
            raw_clips.append(clip)
        except Exception as exc:
            print(f"[generate_video] Skipping clip {p}: {exc}")

    if not raw_clips:
        raw_clips = [ColorClip(size=(TARGET_W, TARGET_H), color=(0, 0, 0)).set_duration(total_duration)]

    # Loop footage to fill duration
    total_footage = sum(c.duration for c in raw_clips)
    if total_footage < total_duration:
        repeats = int(total_duration / total_footage) + 2
        raw_clips = raw_clips * repeats

    background = concatenate_videoclips(raw_clips, method="compose").subclip(0, total_duration)

    # Captions (pure PIL — no ImageMagick)
    caption_clips = _build_caption_clips(script, voice_audio.duration)

    # Watermark
    watermark = _build_watermark(total_duration)

    # Outro
    outro_start = total_duration - OUTRO_DURATION
    outro_elements = [el.set_start(outro_start) for el in _build_outro(OUTRO_DURATION)]

    # Composite
    layers = [background, *caption_clips, watermark, *outro_elements]
    final_video = CompositeVideoClip(layers, size=(TARGET_W, TARGET_H))

    # Audio
    bg_music = _get_background_music(total_duration)
    if bg_music:
        mixed_audio = CompositeAudioClip([voice_audio.set_start(0), bg_music.set_start(0)])
    else:
        mixed_audio = CompositeAudioClip([voice_audio.set_start(0)])

    final_video = final_video.set_audio(mixed_audio).set_duration(total_duration)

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

    for clip in raw_clips:
        try:
            clip.close()
        except Exception:
            pass

    return str(out)


if __name__ == "__main__":
    import sys
    print("generate_video.py — run via pipeline.py")
    sys.exit(0)
