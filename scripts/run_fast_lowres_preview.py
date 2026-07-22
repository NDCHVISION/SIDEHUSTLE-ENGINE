"""
scripts/run_fast_lowres_preview.py
NDCH Proof Engine reviewability/fast-preview/transformer-validation mission.

Successor to scripts/run_banking_lowres_preview.py. That script rendered
the REAL pipeline at full 1080x1920/30fps native resolution and only
downscaled the OUTPUT FILE to ~360x640 afterward via a post-hoc ffmpeg
pass — the most expensive possible way to get a small preview file, since
MoviePy's per-frame compositing and ffmpeg's encode both scale with pixel
count and fps directly, and none of that native-resolution work was ever
kept. Measured at 2231.56s (37.2 min) against a 300-600s target.

This script instead renders NATIVELY small, using generate_live_video()'s
render_width/render_height/render_fps passthrough (youtube/v2/
live_generation.py) — parameters that always existed on compositor.py's
render_scene_aware_video (default 1080/1920/30) but were never threaded
through generate_live_video()'s one call site until this pass. No
post-render downscale step exists in this script at all.

Stage-level timing without touching compositor.py: generate_live_video()
accepts injectable voice_provider/search_footage_fn/compositor_fn
parameters (existing seams, used elsewhere for test fakes) — this script
wraps each one with a timer, isolating footage-decode, audio-generation,
and composition+encoding time precisely. Caption generation happens
inside render_scene_aware_video (render_caption_clips is called from
there), so it is folded into the composition+encoding bucket — noted
explicitly in the report rather than claimed as separately measured.

Reusable across any topic/script-provider pair — not banking-specific —
so it doubles as the transformer-validation mission's lightweight-preview
path for any System Explanation topic, if/when a real script provider is
wired up for one.

Run: PYTHONPATH=youtube python scripts/run_fast_lowres_preview.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

sys.path.insert(0, str(Path(__file__).parent.parent / "youtube"))

from v2.live_generation import generate_live_video  # noqa: E402
from v2.providers import ElevenLabsOrGTTSVoiceProvider, GenerationLog, ScriptResult  # noqa: E402

PREVIEW_WIDTH = 360
PREVIEW_HEIGHT = 640
PREVIEW_FPS = 12

BANKING_TOPIC = {
    "topic_id": "se_how_banks_make_money", "cluster": "finance.banking_system",
    "text": "how does a bank actually make money from your deposit", "format_id": "finance.system_explanation",
    "hook": "Your bank pays you almost nothing on your savings.",
}

_BANKING_LABELED_RESPONSE = (
    "HOOK: Ever wonder why your savings account barely earns anything?\n"
    "TRANSITION_TO_MECHANISM: Here's how that actually works.\n"
    "TRANSITION_TO_RATE: The rate gap tells the story.\n"
    "TRANSITION_TO_EXAMPLE: Here's a simplified example.\n"
    "IMPLICATION: That gap is one of the systems behind banking.\n"
    "BRAND_CLOSE: Follow NDCH Finance for the systems behind money and wealth.\n"
)


class _FakeStructuredScriptProvider:
    """Zero-cost stand-in exercising the real structured-assembly code
    path, same fixture used by the original banking lowres preview."""

    def __init__(self, labeled_response: str):
        self._labeled_response = labeled_response

    def generate_script(self, prompt):
        return ScriptResult(
            title_a="Preview title A", title_b="Preview title B",
            description="Preview description. #finance", script=self._labeled_response,
            tags=["finance", "preview"], word_count=len(self._labeled_response.split()),
            log=GenerationLog(
                provider="fake_preview", model="fake_preview", prompt_version="preview",
                temperature=None, retry_count=0, latency_seconds=0.01, cost_usd=0.0, succeeded=True,
            ),
        )


class _TimedVoiceProvider:
    def __init__(self, real_provider):
        self._real = real_provider
        self.elapsed_seconds = 0.0

    def synthesize(self, *args, **kwargs):
        t0 = time.monotonic()
        try:
            return self._real.synthesize(*args, **kwargs)
        finally:
            self.elapsed_seconds += time.monotonic() - t0


class _TimedCompositor:
    """Wraps the REAL render_scene_aware_video — no compositor.py edits."""

    def __init__(self):
        from v2 import compositor as _compositor_module
        self._real = _compositor_module.render_scene_aware_video
        self.elapsed_seconds = 0.0
        self.call_count = 0

    def __call__(self, *args, **kwargs):
        t0 = time.monotonic()
        try:
            return self._real(*args, **kwargs)
        finally:
            self.elapsed_seconds += time.monotonic() - t0
            self.call_count += 1


_PLACEHOLDER_FOOTAGE_PATH: Optional[Path] = None


def _get_placeholder_footage() -> str:
    global _PLACEHOLDER_FOOTAGE_PATH
    if _PLACEHOLDER_FOOTAGE_PATH is None or not _PLACEHOLDER_FOOTAGE_PATH.is_file():
        fd, path = tempfile.mkstemp(prefix="fast_preview_placeholder_", suffix=".mp4")
        os.close(fd)
        subprocess.run(
            ["ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=0x0a0c12:s=1080x1920:d=5:r=24", str(path)],
            capture_output=True, check=True,
        )
        _PLACEHOLDER_FOOTAGE_PATH = Path(path)
    return str(_PLACEHOLDER_FOOTAGE_PATH)


def _make_timed_search_footage_fn(timing: dict[str, float]):
    def fake_search_footage_selected(keywords, count, topic="", orientation="portrait", exclusions=None, include_topic_as_query=True):
        t0 = time.monotonic()
        import fetch_footage as _ff
        result = [_ff.FootageCandidate(
            provider="pexels", selected=True, download_url="https://example.com/fake.mp4",
            page_url="https://example.com/fake", license=_ff.PEXELS_LICENSE,
            query=(keywords or ["preview"])[0], local_path=_get_placeholder_footage(),
        )]
        timing["footage_decode_seconds"] = timing.get("footage_decode_seconds", 0.0) + (time.monotonic() - t0)
        return result
    return fake_search_footage_selected


def fake_fetch_footage(keywords, count=8, orientation="portrait", topic=""):
    return []


def run_fast_lowres_preview(
    topic: dict, script_provider, output_dir: Path,
    width: int = PREVIEW_WIDTH, height: int = PREVIEW_HEIGHT, fps: int = PREVIEW_FPS,
) -> dict:
    start = time.monotonic()
    output_dir.mkdir(parents=True, exist_ok=True)

    timing: dict[str, float] = {}
    timed_voice = _TimedVoiceProvider(ElevenLabsOrGTTSVoiceProvider())
    timed_compositor = _TimedCompositor()
    timed_search_fn = _make_timed_search_footage_fn(timing)

    scene_compile_start = time.monotonic()
    result = generate_live_video(
        channel="finance", topic=topic, output_dir=str(output_dir),
        script_provider=script_provider,
        voice_provider=timed_voice,
        fetch_footage_fn=fake_fetch_footage,
        search_footage_fn=timed_search_fn,
        compositor_fn=timed_compositor,
        use_scene_aware_compositor=True,
        render_width=width, render_height=height, render_fps=fps,
    )
    total_orchestration = time.monotonic() - scene_compile_start

    timing["audio_generation_seconds"] = round(timed_voice.elapsed_seconds, 2)
    timing["composition_and_encoding_seconds"] = round(timed_compositor.elapsed_seconds, 2)
    timing["footage_decode_seconds"] = round(timing.get("footage_decode_seconds", 0.0), 2)
    measured = timing["audio_generation_seconds"] + timing["composition_and_encoding_seconds"] + timing["footage_decode_seconds"]
    timing["scene_compile_script_qa_other_seconds"] = round(max(0.0, total_orchestration - measured), 2)

    elapsed = time.monotonic() - start
    report = {
        "topic_id": topic["topic_id"],
        "render_resolution": f"{width}x{height}@{fps}fps",
        "output_path": result.output_path,
        "scene_count": len(result.scenes),
        "quality_gate_passed": result.quality_gate_result.passed if result.quality_gate_result else None,
        "execution_time_seconds": round(elapsed, 2),
        "target_execution_time_seconds_min": 180,
        "target_execution_time_seconds_max": 600,
        "within_target": elapsed < 600,
        "provider_cost_usd": result.cost.total_usd if result.cost else 0.0,
        "stage_timing_seconds": {
            "footage_decode": timing["footage_decode_seconds"],
            "audio_generation": timing["audio_generation_seconds"],
            "composition_and_encoding_incl_captions": timing["composition_and_encoding_seconds"],
            "scene_compile_script_evidence_qa_other": timing["scene_compile_script_qa_other_seconds"],
        },
        "note": (
            "Renders NATIVELY at the target resolution via render_width/render_height/"
            "render_fps — no post-hoc downscale step. Fake script/footage providers "
            "(zero cost), real gTTS voice (free, no ELEVENLABS_API_KEY set locally), "
            "real compositor and graphics rendering. Caption generation happens inside "
            "render_scene_aware_video, so it is folded into composition_and_encoding, "
            "not measured separately. Not uploaded, not published."
        ),
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
    return report


if __name__ == "__main__":
    out_dir = Path(__file__).parent.parent / "review_packages" / "system_explanation_bank_interest_v1" / "fast_lowres_preview"
    report = run_fast_lowres_preview(
        BANKING_TOPIC, _FakeStructuredScriptProvider(_BANKING_LABELED_RESPONSE), out_dir,
    )
    report_path = Path(__file__).parent.parent / "review_packages" / "system_explanation_bank_interest_v1" / "fast_lowres_preview_report.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
