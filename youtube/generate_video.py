"""
youtube/generate_video.py
Assembles footage + voice + captions into YouTube videos.
Supports 9:16 portrait (Shorts) and 16:9 landscape (long-form).
No ImageMagick required -- captions are rendered with pure PIL.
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

# Format presets
FORMAT_PRESETS = {
    "short": {"width": 1080, "height": 1920, "caption_font": 56, "wrap_width": 22, "words_per_chunk": 7},
    "long":  {"width": 1920, "height": 1080, "caption_font": 44, "wrap_width": 45, "words_per_chunk": 10},
}

FPS = 30
MUSIC_VOLUME = 0.15
OUTRO_DURATION = 3
WATERMARK_TEXT = "NDCH"
MUSIC_DIR = Path(__file__).parent.parent / "assets" / "music"


# ---------------------------------------------------------------------------
# PIL caption helpers
# ---------------------------------------------------------------------------

def _get_font(size: int) -> ImageFont.FreeTypeFont:
    candidates = [
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return ImageFont.load_default()


def _make_caption_frame(text: str, preset: dict) -> np.ndarray:
    font_size = preset["caption_font"]
    target_w = preset["width"]
    wrap_width = preset["wrap_width"]
    font = _get_font(font_size)
    width = target_w - 80

    dummy = Image.new("RGBA", (1, 1))
    dummy_draw = ImageDraw.Draw(dummy)
    wrapped = textwrap.fill(text, width=wrap_width)
    try:
        bbox = dummy_draw.multiline_textbbox((0, 0), wrapped, font=font)
        text_w = bbox[2] - bbox[0]
        text_h = bbox[3] - bbox[1]
    except AttributeError:
        text_w, text_h = dummy_draw.multiline_textsize(wrapped, font=font)

    pad = 20
    img_w = width
    img_h = text_h + pad * 2
    img = Image.new("RGBA", (img_w, img_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    x = (img_w - text_w) // 2
    y = pad

    # Drop shadow
    draw.multiline_text((x + 3, y + 3), wrapped, font=font, fill=(0, 0, 0, 180), align="center")
    # Main text
    draw.multiline_text((x, y), wrapped, font=font, fill=(255, 255, 255, 255), align="center")
    return np.array(img)


def _build_caption_clips(script: str, total_duration: float, preset: dict) -> list:
    words = script.split()
    wpc = preset["words_per_chunk"]
    chunks = [" ".join(words[i: i + wpc]) for i in range(0, len(words), wpc)]
    if not chunks:
        return []

    chunk_duration = total_duration / len(chunks)
    clips = []
    # Position captions: bottom-center for shorts, bottom-third for landscape
    if preset["height"] > preset["width"]:  # portrait
        pos = ("center", "center")
    else:  # landscape
        pos = ("center", 0.78)  # bottom third

    for idx, chunk in enumerate(chunks):
        start = idx * chunk_duration
        try:
            frame = _make_caption_frame(chunk, preset)
            clip = (
                ImageClip(frame, ismask=False)
                .set_start(start)
                .set_duration(chunk_duration)
                .set_position(pos)
            )
            clips.append(clip)
        except Exception as exc:
            print(f"[generate_video] Caption chunk skipped: {exc}")
    return clips


# ---------------------------------------------------------------------------
# Watermark
# ---------------------------------------------------------------------------

def _build_watermark(duration: float, preset: dict) -> ImageClip:
    font = _get_font(28)
    img = Image.new("RGBA", (200, 60), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.text((10, 10), WATERMARK_TEXT, fill=(255, 255, 255, 120), font=font)
    arr = np.array(img)
    w, h = preset["width"], preset["height"]
    return (
        ImageClip(arr, ismask=False)
        .set_duration(duration)
        .set_position((w - 220, h - 80))
    )


# ---------------------------------------------------------------------------
# Outro
# ---------------------------------------------------------------------------

def _build_outro(duration: float, preset: dict) -> list:
    w, h = preset["width"], preset["height"]
    bg = (
        ColorClip(size=(w, 160), color=(0, 0, 0))
        .set_opacity(0.6)
        .set_duration(duration)
        .set_position(("center", "bottom"))
    )
    try:
        frame = _make_caption_frame("SUBSCRIBE FOR MORE", preset)
        txt = (
            ImageClip(frame, ismask=False)
            .set_duration(duration)
            .set_position("center")
        )
    except Exception:
        txt = bg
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
            loops = int(target_duration / music.duration) + 2
            music = concatenate_audioclips([music] * loops)
        return music.subclip(0, target_duration).volumex(MUSIC_VOLUME)
    except Exception as exc:
        print(f"[generate_video] Could not load background music: {exc}")
        return None


# ---------------------------------------------------------------------------
# Resize helpers
# ---------------------------------------------------------------------------

def _resize_clip(clip: VideoFileClip, preset: dict) -> VideoFileClip:
    """Scale and centre-crop to target dimensions."""
    tw, th = preset["width"], preset["height"]
    target_ratio = tw / th
    clip_ratio = clip.w / clip.h

    if clip_ratio > target_ratio:
        clip = clip.resize(height=th)
    else:
        clip = clip.resize(width=tw)

    clip = clip.crop(
        x_center=clip.w / 2,
        y_center=clip.h / 2,
        width=tw,
        height=th,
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
    video_format: str = "short",
) -> str:
    preset = FORMAT_PRESETS.get(video_format, FORMAT_PRESETS["short"])
    tw, th = preset["width"], preset["height"]

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    # Convert MP3 to WAV and hard-trim via ffmpeg
    import subprocess, json as _json
    wav_path = str(Path(voice_path).with_suffix('.wav'))

    probe = subprocess.run(
        ['ffprobe', '-v', 'quiet', '-print_format', 'json', '-show_format', voice_path],
        capture_output=True, text=True,
    )
    try:
        real_dur = float(_json.loads(probe.stdout)['format']['duration'])
    except Exception:
        real_dur = 60.0

    trim_dur = max(1.0, real_dur - 0.3)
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
            clip = _resize_clip(clip, preset)
            raw_clips.append(clip)
        except Exception as exc:
            print(f"[generate_video] Skipping clip {p}: {exc}")

    if not raw_clips:
        raw_clips = [ColorClip(size=(tw, th), color=(0, 0, 0)).set_duration(total_duration)]

    # Loop footage to fill duration
    total_footage = sum(c.duration for c in raw_clips)
    if total_footage < total_duration:
        repeats = int(total_duration / total_footage) + 2
        raw_clips = raw_clips * repeats

    background = concatenate_videoclips(raw_clips, method="compose").subclip(0, total_duration)

    # Captions
    caption_clips = _build_caption_clips(script, voice_audio.duration, preset)

    # Watermark
    watermark = _build_watermark(total_duration, preset)

    # Outro
    outro_start = total_duration - OUTRO_DURATION
    outro_elements = [el.set_start(outro_start) for el in _build_outro(OUTRO_DURATION, preset)]

    # Composite
    layers = [background, *caption_clips, watermark, *outro_elements]
    final_video = CompositeVideoClip(layers, size=(tw, th))

    # Audio
    bg_music = _get_background_music(total_duration)
    if bg_music:
        mixed_audio = CompositeAudioClip([voice_audio.set_start(0), bg_music.set_start(0)])
    else:
        mixed_audio = CompositeAudioClip([voice_audio.set_start(0)])

    final_video = final_video.set_audio(mixed_audio).set_duration(voice_audio.duration)

    print(f"[generate_video] Exporting Ã¢â€ â€™ {out} ({total_duration:.1f}s)Ã¢â‚¬Â¦")
    print(f"[DEBUG] final_video.duration before trim: {final_video.duration}")
    print(f"[DEBUG] mixed_audio.duration: {mixed_audio.duration}")
    final_video = final_video.subclip(0, mixed_audio.duration)
    final_video = final_video.set_audio(mixed_audio)
    print(f"[DEBUG] final_video.duration after trim: {final_video.duration}")

    print(f"[generate_video] Exporting {video_format} ({tw}x{th}) -> {out} ({total_duration:.1f}s)...")
    final_video.write_videofile(
        str(out),
        fps=FPS,
        codec="libx264",
        audio_codec="aac",
        temp_audiofile=str(out.with_suffix(".temp.m4a")),
        remove_temp=True,
        logger=None,
    )
    print(f"[generate_video] Done -> {out}")

    for clip in raw_clips:
        try:
            clip.close()
        except Exception:
            pass

    return str(out)


if __name__ == "__main__":
    import sys
    print("generate_video.py -- run via pipeline.py")
    sys.exit(0)


