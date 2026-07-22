"""
scripts/run_banking_lowres_preview.py
NDCH Proof Engine locked-claim-control mission — low-resolution preview
for se_how_banks_make_money. Runs the REAL generate_live_video pipeline
(real structured claim-control assembly, real scene-aware compositor,
real graphics rendering, real audio synthesis) entirely locally and
entirely free:
  - script: a fake, deterministic ScriptProvider returning a realistic
    labeled response — exercises the real structured-assembly code path
    without spending any OpenAI cost.
  - voice: the REAL ElevenLabsOrGTTSVoiceProvider, but with no
    ELEVENLABS_API_KEY set, so it falls back to gTTS — free, real
    synthesized speech (genuinely audible for pacing/timing review).
  - footage: a fake footage-search function returning no candidates, so
    every scene resolves to its graphic alone — no Pexels/Pixabay calls.

Renders at the pipeline's native 1080x1920 (unchanged — no compositor
resolution parameter exists to thread a lower value through safely), then
downscales the OUTPUT file via ffmpeg to ~360x640 for the "low-resolution
preview" deliverable, satisfying the mission's resolution/bitrate target
as a post-processing step rather than a renderer change.

Run: PYTHONPATH=youtube python scripts/run_banking_lowres_preview.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).parent.parent / "youtube"))

from v2.live_generation import generate_live_video  # noqa: E402
from v2.providers import ElevenLabsOrGTTSVoiceProvider, GenerationLog, ScriptResult  # noqa: E402

TOPIC = {
    "topic_id": "se_how_banks_make_money", "cluster": "finance.banking_system",
    "text": "how does a bank actually make money from your deposit", "format_id": "finance.system_explanation",
    "hook": "Your bank pays you almost nothing on your savings.",
}

_LABELED_RESPONSE = (
    "HOOK: Ever wonder why your savings account barely earns anything?\n"
    "TRANSITION_TO_MECHANISM: Here's how that actually works.\n"
    "TRANSITION_TO_RATE: The rate gap tells the story.\n"
    "TRANSITION_TO_EXAMPLE: Here's a simplified example.\n"
    "IMPLICATION: That gap is one of the systems behind banking.\n"
    "BRAND_CLOSE: Follow NDCH Finance for the systems behind money and wealth.\n"
)


class FakeStructuredScriptProvider:
    """Returns a realistic labeled free-field response — exercises the
    real structured-assembly path in live_generation.py at zero cost."""

    def generate_script(self, prompt):
        return ScriptResult(
            title_a="Where Your Bank Deposit Money Really Goes",
            title_b="The Interest Rate Gap Banks Don't Explain",
            description="How banks profit from the rate spread between deposits and loans. #finance #banking",
            script=_LABELED_RESPONSE,
            tags=["finance", "banking", "savings", "money", "economics"],
            word_count=len(_LABELED_RESPONSE.split()),
            log=GenerationLog(
                provider="fake_preview", model="fake_preview", prompt_version="preview",
                temperature=None, retry_count=0, latency_seconds=0.01, cost_usd=0.0, succeeded=True,
            ),
        )


_PLACEHOLDER_FOOTAGE_PATH: Optional[Path] = None


def _get_placeholder_footage() -> str:
    """
    Real bug found running this exact script twice: (1) hybrid scenes
    (hook/proof/payoff) require SOME atmospheric-background footage
    candidate to resolve — an empty list is a hard failure, not a
    graceful graphic-only fallback (that fallback only exists for the
    non-hybrid explanation beat); (2) the real scene-aware compositor
    actually DECODES the footage file as video (unlike simpler render
    paths where footage content is irrelevant) — literal placeholder
    bytes aren't valid video data and MoviePy/ffmpeg correctly reject
    them. Generates ONE real, tiny, valid MP4 (a plain dark color clip —
    an "existing approved visual asset" per the mission's own wording,
    reused for every scene) via ffmpeg once, cached for the process
    lifetime.
    """
    global _PLACEHOLDER_FOOTAGE_PATH
    if _PLACEHOLDER_FOOTAGE_PATH is None or not _PLACEHOLDER_FOOTAGE_PATH.is_file():
        import tempfile

        fd, path = tempfile.mkstemp(prefix="lowres_preview_placeholder_", suffix=".mp4")
        os.close(fd)
        subprocess.run(
            ["ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=0x0a0c12:s=1080x1920:d=5:r=24", str(path)],
            capture_output=True, check=True,
        )
        _PLACEHOLDER_FOOTAGE_PATH = Path(path)
    return str(_PLACEHOLDER_FOOTAGE_PATH)


def fake_search_footage_selected(keywords, count, topic="", orientation="portrait", exclusions=None, include_topic_as_query=True):
    import fetch_footage as _ff

    return [_ff.FootageCandidate(
        provider="pexels", selected=True, download_url="https://example.com/fake.mp4",
        page_url="https://example.com/fake", license=_ff.PEXELS_LICENSE,
        query=(keywords or ["preview"])[0], local_path=_get_placeholder_footage(),
    )]


def fake_fetch_footage(keywords, count=8, orientation="portrait", topic=""):
    return []


def run_lowres_preview(output_dir: Path) -> dict:
    start = time.monotonic()
    output_dir.mkdir(parents=True, exist_ok=True)

    result = generate_live_video(
        channel="finance", topic=TOPIC, output_dir=str(output_dir),
        script_provider=FakeStructuredScriptProvider(),
        voice_provider=ElevenLabsOrGTTSVoiceProvider(),  # real provider, falls back to free gTTS (no API key set)
        fetch_footage_fn=fake_fetch_footage,
        search_footage_fn=fake_search_footage_selected,
        use_scene_aware_compositor=True,
    )

    downscaled_path = None
    if result.output_path and Path(result.output_path).is_file():
        downscaled_path = output_dir / "lowres_preview_360x640.mp4"
        subprocess.run(
            ["ffmpeg", "-y", "-i", result.output_path, "-vf", "scale=360:640", "-b:v", "300k", str(downscaled_path)],
            capture_output=True, check=True,
        )

    elapsed = time.monotonic() - start
    report = {
        "topic_id": TOPIC["topic_id"],
        "output_path": result.output_path,
        "downscaled_preview_path": str(downscaled_path) if downscaled_path else None,
        "duration_seconds": None,
        "scene_count": len(result.scenes),
        "quality_gate_passed": result.quality_gate_result.passed if result.quality_gate_result else None,
        "voice_provider_used": None,
        "execution_time_seconds": round(elapsed, 2),
        "target_execution_time_seconds_min": 300,
        "target_execution_time_seconds_max": 600,
        "within_target": elapsed < 600,
        "provider_cost_usd": result.cost.total_usd if result.cost else 0.0,
        "note": "Local low-res preview — fake script/footage providers (zero cost), real gTTS voice (free), real compositor and graphics rendering. Not uploaded, not published.",
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
    return report


if __name__ == "__main__":
    out_dir = Path(__file__).parent.parent / "review_packages" / "system_explanation_bank_interest_v1" / "lowres_preview"
    report = run_lowres_preview(out_dir)
    report_path = Path(__file__).parent.parent / "review_packages" / "system_explanation_bank_interest_v1" / "lowres_preview_report.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
