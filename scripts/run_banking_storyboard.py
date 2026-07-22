"""
scripts/run_banking_storyboard.py
NDCH Proof Engine locked-claim-control mission — static storyboard for
se_how_banks_make_money. Renders the FULLY-REVEALED final frame of every
graphic scene (hook, mechanism/proof, payoff arithmetic, explanation
qualification, brand close) using the real rendering functions, at short
duration/low fps for speed — no premium voice, no footage retrieval, no
full video render.

Run: PYTHONPATH=youtube python scripts/run_banking_storyboard.py
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "youtube"))

from v2.finance_graphics import (  # noqa: E402
    flow_diagram_explanation_stages_for_topic,
    flow_diagram_hook_stages_for_topic,
    flow_diagram_payoff_stages_for_topic,
    flow_diagram_proof_stages_for_topic,
    render_brand_close_clip,
    render_hook_reveal_clip,
)

TOPIC_ID = "se_how_banks_make_money"
OUT_DIR = Path(__file__).parent.parent / "review_packages" / "system_explanation_bank_interest_v1" / "storyboard"
SHORT_DURATION = 3.0
LOW_FPS = 8


def _extract_final_frame(video_path: Path, frame_path: Path) -> None:
    subprocess.run(
        ["ffmpeg", "-y", "-sseof", "-0.2", "-i", str(video_path), "-frames:v", "1", str(frame_path)],
        capture_output=True, check=True,
    )


def run_storyboard() -> dict:
    start = time.monotonic()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    scenes = [
        ("1_hook", flow_diagram_hook_stages_for_topic(TOPIC_ID)),
        ("2_mechanism", flow_diagram_proof_stages_for_topic(TOPIC_ID)),
        ("3_arithmetic", flow_diagram_payoff_stages_for_topic(TOPIC_ID)),
        ("4_qualification", flow_diagram_explanation_stages_for_topic(TOPIC_ID)),
    ]

    frames_written = []
    for name, stages in scenes:
        video_path = OUT_DIR / f"{name}.mp4"
        frame_path = OUT_DIR / f"{name}.png"
        render_hook_reveal_clip(str(video_path), stages=stages, duration=SHORT_DURATION, fps=LOW_FPS)
        _extract_final_frame(video_path, frame_path)
        video_path.unlink()  # only the frame is needed for storyboard review
        frames_written.append(str(frame_path.relative_to(OUT_DIR.parent.parent.parent)))

    brand_video = OUT_DIR / "5_brand_close.mp4"
    brand_frame = OUT_DIR / "5_brand_close.png"
    render_brand_close_clip(str(brand_video), duration=SHORT_DURATION)
    _extract_final_frame(brand_video, brand_frame)
    brand_video.unlink()
    frames_written.append(str(brand_frame.relative_to(OUT_DIR.parent.parent.parent)))

    elapsed = time.monotonic() - start
    report = {
        "topic_id": TOPIC_ID,
        "scenes_rendered": [name for name, _ in scenes] + ["5_brand_close"],
        "frames_written": frames_written,
        "execution_time_seconds": round(elapsed, 2),
        "target_execution_time_seconds": 120,
        "within_target": elapsed < 120,
        "provider_cost_usd": 0.0,
        "note": "Static storyboard — no premium voice, no footage retrieval, no full video render.",
    }
    return report


if __name__ == "__main__":
    report = run_storyboard()
    report_path = Path(__file__).parent.parent / "review_packages" / "system_explanation_bank_interest_v1" / "storyboard_report.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Rendered {len(report['frames_written'])} storyboard frames in {report['execution_time_seconds']}s")
    print(f"Within 2-minute target: {report['within_target']}")
    print(f"Report written to {report_path}")
