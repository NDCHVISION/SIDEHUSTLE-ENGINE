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

from media_quality import caption_chunks, plan_shots, read_words_sidecar

# Pillow 10+ removed ANTIALIAS; moviepy.resize still references it
if not hasattr(Image, "ANTIALIAS"):
    Image.ANTIALIAS = Image.LANCZOS

# Format presets
FORMAT_PRESETS = {
    "short": {"width": 1080, "height": 1920, "caption_font": 56, "wrap_width": 22, "words_per_chunk": 7},
    "long":  {"width": 1920, "height": 1080, "caption_font": 44, "wrap_width": 45, "words_per_chunk": 10},
}

FPS = 30
MUSIC_VOLUME = 0.12
HOOK_CARD_SECONDS = 2.2       # bold title card over the first shot (the feed has no thumbnail)
SHOT_SECONDS = 2.2            # cut length; was one shot per stock clip (~5 s)
ZOOM_PER_SHOT = 0.06          # slow push-in on every shot
END_TAIL_SECONDS = 0.4        # keep the last word whole (audio used to be trimmed 0.3 s short)
CAPTION_Y_RATIO = 0.60        # captions just below centre, clear of the hook card and Shorts UI
HIGHLIGHT_RGB = (255, 213, 74)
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
    return _bundled_font(size)


BUNDLED_FONT = Path(__file__).parent.parent / "assets" / "fonts" / "Anton-Regular.ttf"


def _bundled_font(size: int) -> ImageFont.FreeTypeFont:
    """Last resort when no system bold font is installed. Never Pillow's
    load_default(): that is a tiny bitmap font, so captions would come out
    unreadable and no quality check would notice. The repo ships Anton."""
    print(f"[fonts] WARNING: no system bold font found; using bundled {BUNDLED_FONT.name}")
    return ImageFont.truetype(str(BUNDLED_FONT), size)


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


def _make_timed_caption_frame(words: list[str], active: int, preset: dict) -> np.ndarray:
    """2–3 words on one or two lines, the spoken word highlighted."""
    font = _get_font(int(preset["caption_font"] * 1.35))
    width = preset["width"] - 120
    dummy_draw = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    space = dummy_draw.textlength(" ", font=font)
    widths = [dummy_draw.textlength(w.upper(), font=font) for w in words]
    line_h = int(font.size * 1.25)

    lines: list[list[int]] = [[]]
    cur = 0.0
    for i, w in enumerate(widths):
        if lines[-1] and cur + space + w > width:
            lines.append([])
            cur = 0.0
        cur += (space if lines[-1] else 0) + w
        lines[-1].append(i)

    img = Image.new("RGBA", (preset["width"], line_h * len(lines) + 40), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    for row, idxs in enumerate(lines):
        total = sum(widths[i] for i in idxs) + space * (len(idxs) - 1)
        x = (preset["width"] - total) / 2
        y = 20 + row * line_h
        for i in idxs:
            text = words[i].upper()
            fill = HIGHLIGHT_RGB + (255,) if i == active else (255, 255, 255, 255)
            draw.text((x, y), text, font=font, fill=fill, stroke_width=6, stroke_fill=(0, 0, 0, 230))
            x += widths[i] + space
    return np.array(img)


def _build_timed_caption_clips(words: list[dict], preset: dict) -> list:
    """One clip per spoken word, so the highlight follows the voice exactly."""
    clips = []
    y = int(preset["height"] * CAPTION_Y_RATIO)
    for chunk in caption_chunks(words):
        texts = [w["word"] for w in chunk["words"]]
        for j, w in enumerate(chunk["words"]):
            start = w["start"]
            end = chunk["words"][j + 1]["start"] if j + 1 < len(chunk["words"]) else chunk["end"]
            if end - start < 0.04:
                continue
            try:
                frame = _make_timed_caption_frame(texts, j, preset)
                clips.append(
                    ImageClip(frame, ismask=False)
                    .set_start(start)
                    .set_duration(end - start)
                    .set_position(("center", y))
                )
            except Exception as exc:  # noqa: BLE001
                print(f"[generate_video] Timed caption skipped: {exc}")
    return clips


def _build_hook_card(hook_text: str, preset: dict) -> list:
    """Big title card over the opening shot: the first frame is the 'thumbnail' in the feed."""
    if not hook_text:
        return []
    w = preset["width"]
    font = _get_font(int(preset["caption_font"] * 1.5))
    wrapped = textwrap.fill(hook_text.replace(" #Shorts", "").strip(), width=16)
    draw = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    bbox = draw.multiline_textbbox((0, 0), wrapped, font=font, spacing=12)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    img = Image.new("RGBA", (w, th + 120), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([(w - tw) / 2 - 40, 20, (w + tw) / 2 + 40, th + 100], radius=28, fill=(0, 0, 0, 170))
    d.multiline_text(((w - tw) / 2, 50), wrapped, font=font, fill=(255, 255, 255, 255),
                     align="center", spacing=12, stroke_width=3, stroke_fill=(0, 0, 0, 255))
    card = (
        ImageClip(np.array(img), ismask=False)
        .set_start(0)
        .set_duration(HOOK_CARD_SECONDS)
        .set_position(("center", int(preset["height"] * 0.18)))
    )
    return [card]


def _build_paced_background(raw_clips: list, total_duration: float, preset: dict, shot_seconds: float | None = None):
    """~2 s shots rotating through the clips, each with a slow push-in."""
    shots = plan_shots([c.duration for c in raw_clips], total_duration, shot_seconds or SHOT_SECONDS)
    if not shots:
        return None
    tw, th = preset["width"], preset["height"]
    pieces = []
    for shot in shots:
        sub = raw_clips[shot["clip"]].subclip(shot["start"], shot["end"])
        dur = max(sub.duration, 0.01)
        zoomed = sub.resize(lambda t, d=dur: 1.0 + ZOOM_PER_SHOT * (t / d))
        pieces.append(zoomed.crop(x_center=zoomed.w / 2, y_center=zoomed.h / 2, width=tw, height=th))
    return concatenate_videoclips(pieces, method="compose")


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

def _get_background_music(target_duration: float, music_path: str | None = None):
    music_files = []
    if music_path and Path(music_path).exists():
        music_files = [Path(music_path)]
    elif MUSIC_DIR.exists():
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
    hook_text: str = "",
    music_path: str | None = None,
    shot_seconds: float | None = None,
    use_music: bool = True,
    encode_preset: str = "slow",
    channel: str = "",
    hero: str | None = None,
    chapter: str = "",
    chapter_no: int = 0,
    subscribe: bool | None = None,
    seed: int = 0,
    info: dict[str, Any] | None = None,
    graphics: list[dict[str, Any]] | None = None,
) -> str:
    """Render one video. shot_seconds / use_music / encode_preset default to the
    Shorts behaviour; the long-form builder renders sections with longer shots,
    no per-section music (one bed is mixed over the joined video) and a faster preset."""
    # The NDCH look (youtube/studio_render.py). Anything that goes wrong there falls
    # back to the plain renderer below, so a day's video is never lost to styling.
    if os.environ.get("VIDEO_STYLE", "studio").strip().lower() != "plain":
        timed = read_words_sidecar(voice_path)
        name = channel or str(channel_config.get("niche") or "finance")
        try:
            from studio_render import render
            done = render(footage_paths, timed, voice_path, output_path, name, video_format=video_format,
                          hook=hook_text, hero=hero, chapter=chapter, chapter_no=chapter_no, subscribe=subscribe,
                          music=use_music, seed=seed, shot_seconds=shot_seconds, graphics=graphics)
            print(f"[generate_video] Studio look: {done}")
            if info is not None:
                info.update(done)
            return output_path
        except Exception as exc:  # noqa: BLE001
            print(f"[generate_video] Studio look failed ({exc}); using the plain renderer")
            if info is not None:
                info["fallback"] = str(exc)[:200]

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

    trim_dur = max(1.0, real_dur)
    subprocess.run(
        ['ffmpeg', '-y', '-i', voice_path, '-t', str(trim_dur), '-acodec', 'pcm_s16le', wav_path],
        capture_output=True,
    )

    voice_audio = AudioFileClip(wav_path)
    total_duration = voice_audio.duration + END_TAIL_SECONDS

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

    background = None
    try:
        background = _build_paced_background(raw_clips, total_duration, preset, shot_seconds)
    except Exception as exc:  # noqa: BLE001
        print(f"[generate_video] Paced cuts failed ({exc}); using straight concatenation")
    if background is None:
        background = concatenate_videoclips(raw_clips, method="compose")
    background = background.subclip(0, min(total_duration, background.duration))

    # Captions: word-synced when the voice step saved timings, else the old even split
    words = read_words_sidecar(voice_path)
    caption_clips = _build_timed_caption_clips(words, preset) if words else []
    if not caption_clips:
        caption_clips = _build_caption_clips(script, voice_audio.duration, preset)
    print(f"[generate_video] Captions: {'word-synced' if words else 'estimated'} ({len(caption_clips)} clips)")

    # Watermark
    watermark = _build_watermark(total_duration, preset)

    # Hook card (first ~2 s). The old "SUBSCRIBE FOR MORE" outro was cut off by the
    # final trim and never actually showed, so it's gone.
    hook_card = _build_hook_card(hook_text, preset) if preset["height"] > preset["width"] else []

    # Composite
    layers = [background, *caption_clips, *hook_card, watermark]
    final_video = CompositeVideoClip(layers, size=(tw, th))

    # Audio
    bg_music = _get_background_music(total_duration, music_path) if use_music else None
    if bg_music:
        mixed_audio = CompositeAudioClip([voice_audio.set_start(0), bg_music.set_start(0)])
    else:
        mixed_audio = CompositeAudioClip([voice_audio.set_start(0)])

    final_video = final_video.set_audio(mixed_audio).set_duration(total_duration)

    final_video = final_video.subclip(0, min(total_duration, mixed_audio.duration))
    final_video = final_video.set_audio(mixed_audio)

    print(f"[generate_video] Exporting {video_format} ({tw}x{th}) -> {out} ({total_duration:.1f}s)...")
    final_video.write_videofile(
        str(out),
        fps=FPS,
        codec="libx264",
        audio_codec="aac",
        audio_bitrate="192k",
        preset=encode_preset,  # "slow" for Shorts: better compression at the same quality; render time is not the bottleneck
        # CRF 18 is visually lossless; YouTube re-encodes everything, so a clean master
        # keeps captions and footage sharp after its compression. yuv420p + faststart
        # match YouTube's recommended upload settings.
        ffmpeg_params=["-crf", "18", "-pix_fmt", "yuv420p", "-profile:v", "high", "-movflags", "+faststart"],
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


