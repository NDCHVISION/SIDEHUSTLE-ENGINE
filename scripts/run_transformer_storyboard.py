"""
scripts/run_transformer_storyboard.py
NDCH Proof Engine reviewability/fast-preview/transformer-validation mission.

A topic-agnostic static storyboard generator for the System Explanation
proof family. Unlike scripts/run_banking_storyboard.py (which calls
flow_diagram_hook_stages_for_topic() etc. — functions that dispatch on a
hardcoded `if topic_id == "se_how_banks_make_money"` branch inside
youtube/v2/finance_graphics.py), this script reads scene stage text
directly from a topic_contract.yaml file and calls the underlying
rendering primitives (render_hook_reveal_clip, render_brand_close_clip)
directly.

This is the proof that the *renderer* was already topic-agnostic —
render_hook_reveal_clip() has never taken a topic_id, only a list of
{"text": ...} stage dicts. The topic-specificity in the existing pilot
lived entirely in the flow_diagram_*_stages_for_topic() convenience
wrappers. New System Explanation topics do not need a new wrapper
function or any new branch in finance_graphics.py/compositor.py — they
need a topic_contract.yaml. That is the transformer claim this script
exists to demonstrate.

No voice generation, no footage retrieval/decode, no full video encode
(each scene's clip is rendered at a short duration/low fps then
discarded — only the final frame is kept).

Run: PYTHONPATH=youtube python scripts/run_transformer_storyboard.py <contract.yaml> [output_dir]
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent.parent / "youtube"))

from v2.finance_graphics import render_brand_close_clip, render_hook_reveal_clip  # noqa: E402

SHORT_DURATION = 3.0
LOW_FPS = 8
SCENE_ORDER = ["hook", "mechanism", "payoff", "qualification"]


def _extract_final_frame(video_path: Path, frame_path: Path) -> None:
    subprocess.run(
        ["ffmpeg", "-y", "-sseof", "-0.2", "-i", str(video_path), "-frames:v", "1", str(frame_path)],
        capture_output=True, check=True,
    )


def load_contract(contract_path: Path) -> dict:
    return yaml.safe_load(contract_path.read_text(encoding="utf-8"))


def run_storyboard(contract: dict, out_dir: Path) -> dict:
    """Generic across any System Explanation topic_contract — no topic_id
    branching anywhere in this function. Consumes contract['scenes'][name]
    ['stages'] (a list of plain strings) for each name in SCENE_ORDER, plus
    contract['brand_close'] ({"text":..., "subtext":...}, optional)."""
    start = time.monotonic()
    out_dir.mkdir(parents=True, exist_ok=True)
    topic_id = contract["topic_id"]
    scenes_cfg = contract["scenes"]

    frames_written = []
    scenes_rendered = []
    for idx, name in enumerate(SCENE_ORDER, start=1):
        if name not in scenes_cfg:
            continue
        stage_texts = scenes_cfg[name]["stages"]
        stages = [{"text": t} for t in stage_texts]
        video_path = out_dir / f"{idx}_{name}.mp4"
        frame_path = out_dir / f"{idx}_{name}.png"
        render_hook_reveal_clip(str(video_path), stages=stages, duration=SHORT_DURATION, fps=LOW_FPS)
        _extract_final_frame(video_path, frame_path)
        video_path.unlink()
        frames_written.append(frame_path.name)
        scenes_rendered.append(name)

    brand_cfg = contract.get("brand_close", {})
    brand_video = out_dir / f"{len(SCENE_ORDER) + 1}_brand_close.mp4"
    brand_frame = out_dir / f"{len(SCENE_ORDER) + 1}_brand_close.png"
    render_brand_close_clip(
        str(brand_video),
        text=brand_cfg.get("text", "NDCH Finance"),
        subtext=brand_cfg.get("subtext", "the systems behind money and wealth"),
        duration=SHORT_DURATION,
    )
    _extract_final_frame(brand_video, brand_frame)
    brand_video.unlink()
    frames_written.append(brand_frame.name)
    scenes_rendered.append("brand_close")

    elapsed = time.monotonic() - start
    return {
        "topic_id": topic_id,
        "scenes_rendered": scenes_rendered,
        "frames_written": frames_written,
        "execution_time_seconds": round(elapsed, 2),
        "target_execution_time_seconds": 120,
        "within_target": elapsed < 120,
        "provider_cost_usd": 0.0,
        "renderer_functions_used": ["render_hook_reveal_clip", "render_brand_close_clip"],
        "new_renderer_code_added": False,
        "note": (
            "Topic-agnostic storyboard: stage text sourced entirely from "
            "the topic_contract.yaml, not from a topic-specific finance_graphics.py "
            "function. No premium voice, no footage retrieval, no full video render."
        ),
    }


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: run_transformer_storyboard.py <contract.yaml> [output_dir]", file=sys.stderr)
        sys.exit(1)
    contract_path = Path(sys.argv[1])
    contract = load_contract(contract_path)
    out_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else (
        Path(__file__).parent.parent / "docs" / "v2" / "transformer_validation" / contract["topic_id"] / "storyboard"
    )
    report = run_storyboard(contract, out_dir)
    report_path = out_dir.parent / "storyboard_report.md"
    lines = [
        f"# Storyboard report — {report['topic_id']}",
        "",
        f"- Scenes rendered: {', '.join(report['scenes_rendered'])}",
        f"- Frames: {', '.join(report['frames_written'])}",
        f"- Execution time: {report['execution_time_seconds']}s (target < {report['target_execution_time_seconds']}s) — "
        f"{'within target' if report['within_target'] else 'OVER TARGET'}",
        f"- Provider cost: ${report['provider_cost_usd']}",
        f"- Renderer functions used: {', '.join(report['renderer_functions_used'])}",
        f"- New renderer/compositor code added for this topic: {report['new_renderer_code_added']}",
        "",
        report["note"],
    ]
    report_path.write_text("\n".join(lines), encoding="utf-8")
    (out_dir.parent / "storyboard_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Rendered {len(report['frames_written'])} storyboard frames in {report['execution_time_seconds']}s")
    print(f"Within 2-minute target: {report['within_target']}")
    print(f"Report written to {report_path}")
