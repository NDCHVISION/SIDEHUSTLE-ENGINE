"""
youtube/media_quality.py
Retention-focused helpers for the legacy Shorts renderer (generate_video.py).

What this fixes, measured against the Oct 2026 audit:
  * Captions were 7-word chunks spread evenly over the clip, drifting out of
    sync with the voice. → word_timings_from_alignment() + caption_chunks()
    use ElevenLabs' real per-character timings (same endpoint DreamForge uses).
  * 8 stock clips over ~40 s = ~5 s per shot. → plan_shots() cuts every ~2 s,
    rotating through the clips.
  * No music (assets/music never existed). → generate_music_bed() asks the
    ElevenLabs sound-generation API for a short instrumental bed to loop.

Everything here is pure or best-effort: any failure returns an empty result
and the renderer falls back to its old behaviour.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import requests

WORDS_SIDECAR_SUFFIX = ".words.json"
SOUND_GEN_URL = "https://api.elevenlabs.io/v1/sound-generation"
SOUND_GEN_MAX_SECS = 22  # API cap; the renderer loops the bed

MUSIC_PROMPTS = {
    "finance": "calm minimal lo-fi instrumental, soft piano and warm sub bass, steady slow beat, no vocals",
    "tech": "minimal electronic instrumental, soft synth pulse and light percussion, modern and clean, no vocals",
    "luxury": "elegant cinematic ambient instrumental, soft strings and warm piano, slow and refined, no vocals",
}
DEFAULT_MUSIC_PROMPT = "calm cinematic ambient instrumental bed, soft and steady, no vocals"


# ---------------------------------------------------------------------------
# Word timings
# ---------------------------------------------------------------------------

def word_timings_from_alignment(alignment: dict[str, Any] | None) -> list[dict[str, Any]]:
    """
    Collapse ElevenLabs character alignment into words:
    [{"word": "Most", "start": 0.0, "end": 0.31}, ...]
    Returns [] for anything malformed so callers fall back to estimates.
    """
    if not isinstance(alignment, dict):
        return []
    chars = alignment.get("characters")
    starts = alignment.get("character_start_times_seconds")
    ends = alignment.get("character_end_times_seconds")
    if not (isinstance(chars, list) and isinstance(starts, list) and isinstance(ends, list)):
        return []
    if not chars or not (len(chars) == len(starts) == len(ends)):
        return []

    words: list[dict[str, Any]] = []
    current, w_start, w_end = "", 0.0, 0.0
    for ch, s, e in zip(chars, starts, ends):
        if not isinstance(ch, str) or not ch or ch.isspace():
            if current:
                words.append({"word": current, "start": float(w_start), "end": float(w_end)})
            current = ""
            continue
        if not current:
            w_start = s
        current += ch
        w_end = e
    if current:
        words.append({"word": current, "start": float(w_start), "end": float(w_end)})
    return [w for w in words if w["end"] >= w["start"]]


def write_words_sidecar(voice_path: str, words: list[dict[str, Any]]) -> None:
    try:
        Path(voice_path + WORDS_SIDECAR_SUFFIX).write_text(json.dumps(words))
    except OSError:
        pass


def read_words_sidecar(voice_path: str) -> list[dict[str, Any]]:
    try:
        data = json.loads(Path(voice_path + WORDS_SIDECAR_SUFFIX).read_text())
        return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


# ---------------------------------------------------------------------------
# Captions
# ---------------------------------------------------------------------------

def caption_chunks(
    words: list[dict[str, Any]],
    max_words: int = 3,
    max_chars: int = 18,
) -> list[dict[str, Any]]:
    """
    Group timed words into short on-screen chunks (2–3 words), breaking early
    at sentence/clause punctuation. Each chunk keeps its words so the renderer
    can highlight the one being spoken:
    [{"start": 0.0, "end": 0.9, "words": [ {word,start,end}, ... ]}, ...]
    Chunk boundaries are made contiguous (each chunk lasts until the next
    starts) so captions never blink off mid-sentence.
    """
    chunks: list[dict[str, Any]] = []
    current: list[dict[str, Any]] = []

    def flush() -> None:
        if current:
            chunks.append({"start": current[0]["start"], "end": current[-1]["end"], "words": list(current)})
            current.clear()

    for w in words:
        text_len = sum(len(x["word"]) + 1 for x in current) + len(w["word"])
        if current and (len(current) >= max_words or text_len > max_chars):
            flush()
        current.append(w)
        if w["word"][-1:] in ".!?,;:…":
            flush()
    flush()

    for i in range(len(chunks) - 1):
        chunks[i]["end"] = max(chunks[i]["end"], chunks[i + 1]["start"])
    return chunks


# ---------------------------------------------------------------------------
# Shot pacing
# ---------------------------------------------------------------------------

def plan_shots(
    clip_durations: list[float],
    total: float,
    shot_len: float = 2.2,
) -> list[dict[str, Any]]:
    """
    Cut list covering `total` seconds with ~shot_len shots that follow the
    clips in order. Clips arrive in script order (fetch_footage keeps search
    order), so the timeline is split into consecutive groups of two clips
    (three for an odd tail) and each group's shots alternate between its
    clips. Footage for the end of the script plays at the end instead of
    the opening clips cycling back in; consecutive shots still never come
    from the same clip when there are 2+. Each clip is consumed from where
    it was last cut, wrapping back to the start once exhausted.
    [{"clip": 0, "start": 0.0, "end": 2.2}, {"clip": 1, ...}, ...]
    """
    usable = [i for i, d in enumerate(clip_durations) if d and d > 0.3]
    if not usable or total <= 0:
        return []
    groups: list[list[int]] = [usable[g:g + 2] for g in range(0, len(usable), 2)]
    if len(groups) > 1 and len(groups[-1]) == 1:
        groups[-2].extend(groups.pop())
    span = total / len(groups)
    cursor = {i: 0.0 for i in usable}
    shots: list[dict[str, Any]] = []
    t, k, last, cur = 0.0, 0, None, -1
    while t < total - 1e-6:
        gi = min(int((t + 1e-6) / span), len(groups) - 1)
        if gi != cur:                            # new group: start at its first clip
            cur, k = gi, 0
        g = groups[gi]
        idx = g[k % len(g)]
        if idx == last and len(usable) > 1:      # group boundary repeat
            k += 1
            idx = g[k % len(g)]
            if idx == last:
                idx = next(i for i in usable if i != last)
        length = min(shot_len, total - t, clip_durations[idx])
        start = cursor[idx]
        if start + length > clip_durations[idx]:
            start = 0.0
        shots.append({"clip": idx, "start": round(start, 3), "end": round(start + length, 3)})
        cursor[idx] = start + length
        t += length
        k += 1
        last = idx
    return shots


# ---------------------------------------------------------------------------
# Music bed
# ---------------------------------------------------------------------------

def generate_music_bed(channel: str, output_path: str, timeout: int = 90) -> str | None:
    """
    A short instrumental bed (looped by the renderer), or None on any failure.

    Made for free by youtube/sound.py. It used to come from ElevenLabs, which spent voice
    credits on music and left videos silent underneath when they ran out (Dec 21, 2026).
    MUSIC_SOURCE=elevenlabs brings the old source back.
    """
    if os.environ.get("MUSIC_SOURCE", "free").strip().lower() != "elevenlabs":
        try:
            import zlib

            from sound import save_bed
            return save_bed(channel.lower(), output_path, zlib.crc32(output_path.encode()) % 10000)
        except Exception as exc:  # noqa: BLE001
            print(f"[media_quality] Free music bed failed (non-fatal): {exc}")
            return None
    api_key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if not api_key:
        return None
    prompt = MUSIC_PROMPTS.get(channel.lower(), DEFAULT_MUSIC_PROMPT)
    try:
        resp = requests.post(
            SOUND_GEN_URL,
            headers={"xi-api-key": api_key, "Content-Type": "application/json", "Accept": "audio/mpeg"},
            json={"text": prompt, "duration_seconds": SOUND_GEN_MAX_SECS, "prompt_influence": 0.3},
            timeout=timeout,
        )
        resp.raise_for_status()
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(resp.content)
        print(f"[media_quality] Music bed saved → {out}")
        return str(out)
    except Exception as exc:  # noqa: BLE001
        print(f"[media_quality] Music bed failed (non-fatal): {exc}")
        return None
