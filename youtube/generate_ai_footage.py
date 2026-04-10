"""
youtube/generate_ai_footage.py
AI video clip generation via Kling (PiAPI) — replaces generic stock footage.

Each clip is generated from a scene description derived from the script,
so visuals actually MATCH what's being said.

Gracefully returns [] if PIAPI_KEY is not set — pipeline falls back to stock footage.
All jobs are submitted in parallel before polling to minimise total wait time.
"""

import os
import time
import requests
from pathlib import Path
from typing import Optional

PIAPI_BASE = "https://api.piapi.ai"
POLL_INTERVAL = 12    # seconds between status checks
MAX_WAIT = 360        # 6 min max per clip (Kling standard is 3-5 min)
REQUEST_TIMEOUT = 30

# Visual style prefix per niche — gives Kling strong aesthetic direction
NICHE_STYLE: dict[str, str] = {
    "finance": (
        "Cinematic 4K, professional financial aesthetics, modern city skyline or office, "
        "clean minimalist design, confident business atmosphere, smooth camera movement, "
    ),
    "tech": (
        "Cinematic 4K, sleek futuristic tech aesthetic, clean UI screens and devices, "
        "cool blue and white tones, dynamic camera movement, modern and energetic, "
    ),
    "luxury": (
        "Cinematic 4K, luxury lifestyle, elegant and aspirational, high-end materials, "
        "warm golden tones, slow smooth camera movement, premium quality, "
    ),
}

DEFAULT_STYLE = "Cinematic 4K, professional, smooth camera movement, high quality, "

NEGATIVE_PROMPT = (
    "text overlay, watermark, subtitles, blurry, low quality, amateur, shaky camera, "
    "distorted faces, ugly, bad lighting, grainy"
)


# ---------------------------------------------------------------------------
# PiAPI / Kling job management
# ---------------------------------------------------------------------------

def _submit_kling_job(prompt: str, aspect_ratio: str = "9:16") -> Optional[str]:
    """Submit a Kling video generation job. Returns task_id or None."""
    api_key = os.environ.get("PIAPI_KEY", "").strip()
    if not api_key:
        return None

    headers = {
        "X-API-Key": api_key,
        "Content-Type": "application/json",
    }
    payload = {
        "model": "kling",
        "task_type": "video_generation",
        "input": {
            "prompt": prompt,
            "negative_prompt": NEGATIVE_PROMPT,
            "aspect_ratio": aspect_ratio,
            "duration": "5",
        },
    }

    try:
        resp = requests.post(
            f"{PIAPI_BASE}/api/v1/task",
            json=payload,
            headers=headers,
            timeout=REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
        task_id = resp.json().get("data", {}).get("task_id")
        return task_id
    except Exception as exc:  # noqa: BLE001
        print(f"[ai_footage] Job submission failed: {exc}")
        return None


def _poll_kling_job(task_id: str) -> Optional[str]:
    """Poll until job completes. Returns video URL or None on failure/timeout."""
    api_key = os.environ.get("PIAPI_KEY", "").strip()
    headers = {"X-API-Key": api_key}
    deadline = time.time() + MAX_WAIT

    while time.time() < deadline:
        try:
            resp = requests.get(
                f"{PIAPI_BASE}/api/v1/task/{task_id}",
                headers=headers,
                timeout=REQUEST_TIMEOUT,
            )
            resp.raise_for_status()
            data   = resp.json().get("data", {})
            status = data.get("status", "")

            if status == "completed":
                videos = data.get("output", {}).get("videos", [])
                return videos[0].get("url") if videos else None

            if status in ("failed", "error"):
                print(f"[ai_footage] Job {task_id} failed with status={status}")
                return None

            time.sleep(POLL_INTERVAL)

        except Exception as exc:  # noqa: BLE001
            print(f"[ai_footage] Poll error for {task_id}: {exc}")
            time.sleep(POLL_INTERVAL)

    print(f"[ai_footage] Job {task_id} timed out after {MAX_WAIT}s")
    return None


def _download_clip(url: str, output_path: str) -> Optional[str]:
    """Download a generated video clip to disk."""
    try:
        resp = requests.get(url, timeout=120, stream=True)
        resp.raise_for_status()
        Path(output_path).write_bytes(resp.content)
        return output_path
    except Exception as exc:  # noqa: BLE001
        print(f"[ai_footage] Download failed: {exc}")
        return None


# ---------------------------------------------------------------------------
# Script → scene prompt conversion
# ---------------------------------------------------------------------------

def _script_to_scene_prompts(script: str, niche: str, count: int = 5) -> list[str]:
    """
    Convert a voiceover script into Kling-ready visual scene prompts.

    Each scene prompt describes what should be SHOWN on screen while
    that part of the script is being spoken.
    """
    style = NICHE_STYLE.get(niche.lower(), DEFAULT_STYLE)

    # Split script into sentences, then group into scenes
    sentences = []
    for part in script.replace("?", ".").replace("!", ".").split("."):
        part = part.strip()
        if len(part) > 10:
            sentences.append(part)

    if not sentences:
        return [f"{style}abstract smooth background motion" for _ in range(count)]

    chunk_size = max(1, len(sentences) // count)
    prompts = []

    for i in range(0, min(len(sentences), count * chunk_size), chunk_size):
        chunk = " ".join(sentences[i: i + chunk_size]).strip()
        # Convert spoken words into a visual description
        visual = f"{style}cinematic shot depicting: {chunk[:120]}"
        prompts.append(visual)

    # Ensure we always hit the target count
    while len(prompts) < count:
        prompts.append(f"{style}smooth abstract motion, atmospheric background")

    return prompts[:count]


# ---------------------------------------------------------------------------
# Public interface
# ---------------------------------------------------------------------------

def generate_ai_footage(
    script: str,
    niche: str,
    output_dir: str,
    count: int = 6,
    video_format: str = "short",
) -> list[str]:
    """
    Generate AI video clips with Kling via PiAPI.

    Submits all jobs in parallel (minimises total wait time), then polls
    each one for completion and downloads the result.

    Args:
        script:       Full voiceover script (used to generate scene prompts).
        niche:        Channel niche ("finance", "tech", "luxury").
        output_dir:   Directory to save downloaded clips.
        count:        Number of clips to generate (default 6).
        video_format: "short" (9:16) or "long" (16:9).

    Returns:
        List of local file paths to downloaded MP4 clips.
        Returns [] if PIAPI_KEY not set or all generations fail.
        Caller should fall back to stock footage if [] is returned.
    """
    api_key = os.environ.get("PIAPI_KEY", "").strip()
    if not api_key:
        print("[ai_footage] PIAPI_KEY not set — skipping AI footage, using stock clips.")
        return []

    aspect_ratio  = "9:16" if video_format == "short" else "16:9"
    scene_prompts = _script_to_scene_prompts(script, niche, count=count)

    print(f"[ai_footage] Submitting {len(scene_prompts)} Kling jobs in parallel…")

    # ── Submit all jobs before waiting for any ───────────────────────────────
    submitted: list[tuple[int, str]] = []  # (index, task_id)
    for i, prompt in enumerate(scene_prompts):
        task_id = _submit_kling_job(prompt, aspect_ratio)
        if task_id:
            submitted.append((i, task_id))
            print(f"[ai_footage] Clip {i + 1}/{len(scene_prompts)} submitted → {task_id}")
        else:
            print(f"[ai_footage] Clip {i + 1} submission failed — will skip")

    if not submitted:
        print("[ai_footage] No jobs submitted successfully — falling back to stock footage")
        return []

    # ── Poll and download ────────────────────────────────────────────────────
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    output_paths: list[str] = []

    for i, task_id in submitted:
        print(f"[ai_footage] Waiting for clip {i + 1} (task={task_id})…")
        video_url = _poll_kling_job(task_id)

        if video_url:
            out_path = str(Path(output_dir) / f"ai_clip_{i:02d}.mp4")
            downloaded = _download_clip(video_url, out_path)
            if downloaded:
                output_paths.append(downloaded)
                print(f"[ai_footage] ✓ Clip {i + 1} saved → {out_path}")
        else:
            print(f"[ai_footage] ✗ Clip {i + 1} failed — skipping")

    print(f"[ai_footage] {len(output_paths)}/{len(submitted)} AI clips ready")
    return output_paths
