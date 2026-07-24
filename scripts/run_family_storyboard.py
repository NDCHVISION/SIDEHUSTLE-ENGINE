"""
scripts/run_family_storyboard.py
NDCH Finance capability/variety/scale audit — Phase 4.

Generic, contract-driven storyboard generator across all three
implemented proof families (calculation, decision_comparison,
system_explanation). Extends scripts/run_transformer_storyboard.py's
approach (which covered System Explanation only) to the other two
families — Phase 1 of this audit found that render_counter_clip() and
render_decision_comparison_clip() are exactly as generic (data in, video
out, no topic_id parameter) as render_hook_reveal_clip() already was, so
the same "read a topic_contract.yaml, call the existing renderer
directly" pattern applies without new renderer/compositor code.

Scene grammar per family (verified against live_generation.py's
_render_scene_graphic dispatch in Phase 1):
  calculation:         hook (stacked reveal) -> proof (equation counter,
                        contributed/growth/balance phases) -> payoff
                        (stacked reveal, same primitive as hook) ->
                        brand_close
  decision_comparison:  hook (stacked reveal) -> proof (comparison panel +
                        cost line + breakeven marker) -> payoff (stacked
                        reveal of the winner) -> brand_close
  system_explanation:   hook -> mechanism -> payoff -> qualification ->
                        brand_close (unchanged from run_transformer_
                        storyboard.py)

No premium voice, no footage retrieval, no full video encode — only the
final frame of each short/low-fps clip is kept, matching the existing
storyboard scripts' approach.

Run: PYTHONPATH=youtube python scripts/run_family_storyboard.py <contract.yaml> [output_dir]
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent.parent / "youtube"))

from v2.finance_graphics import (  # noqa: E402
    render_brand_close_clip,
    render_counter_clip,
    render_decision_comparison_clip,
    render_hook_reveal_clip,
)

SHORT_DURATION = 3.0
LOW_FPS = 8


def _extract_final_frame(video_path: Path, frame_path: Path) -> None:
    subprocess.run(
        ["ffmpeg", "-y", "-sseof", "-0.2", "-i", str(video_path), "-frames:v", "1", str(frame_path)],
        capture_output=True, check=True,
    )


def _render_stacked(out_dir: Path, name: str, stage_texts: list[str]) -> str:
    video_path = out_dir / f"{name}.mp4"
    frame_path = out_dir / f"{name}.png"
    render_hook_reveal_clip(str(video_path), stages=[{"text": t} for t in stage_texts], duration=SHORT_DURATION, fps=LOW_FPS)
    _extract_final_frame(video_path, frame_path)
    video_path.unlink()
    return frame_path.name


def load_contract(contract_path: Path) -> dict:
    return yaml.safe_load(contract_path.read_text(encoding="utf-8"))


def run_storyboard(contract: dict, out_dir: Path) -> dict:
    start = time.monotonic()
    out_dir.mkdir(parents=True, exist_ok=True)
    topic_id = contract["topic_id"]
    family = contract["family"]
    scenes = contract["scenes"]

    frames_written: list[str] = []
    scenes_rendered: list[str] = []
    modules_used: list[str] = []

    if family == "calculation":
        frames_written.append(_render_stacked(out_dir, "1_hook", scenes["hook"]["stages"]))
        scenes_rendered.append("hook")
        modules_used.append("render_hook_reveal_clip")

        c = scenes["counter"]
        video_path = out_dir / "2_proof.mp4"
        frame_path = out_dir / "2_proof.png"
        render_counter_clip(
            str(video_path), end_value=c["end_value"], label=c["label"],
            start_value=c.get("start_value", 0.0), prefix=c.get("prefix", "$"),
            decimals=c.get("decimals", 0), duration=SHORT_DURATION, fps=LOW_FPS,
            contributions_end_value=c.get("contributions_end_value"),
            contributions_label=c.get("contributions_label", "You contributed"),
            growth_label=c.get("growth_label", "Growth"),
            phase_boundaries=(0.35, 0.7) if c.get("contributions_end_value") is not None else None,
        )
        _extract_final_frame(video_path, frame_path)
        video_path.unlink()
        frames_written.append(frame_path.name)
        scenes_rendered.append("proof")
        modules_used.append("render_counter_clip")

        frames_written.append(_render_stacked(out_dir, "3_payoff", scenes["payoff"]["stages"]))
        scenes_rendered.append("payoff")
        modules_used.append("render_hook_reveal_clip")

    elif family == "decision_comparison":
        frames_written.append(_render_stacked(out_dir, "1_hook", scenes["hook"]["stages"]))
        scenes_rendered.append("hook")
        modules_used.append("render_hook_reveal_clip")

        c = scenes["comparison"]
        video_path = out_dir / "2_proof.mp4"
        frame_path = out_dir / "2_proof.png"
        render_decision_comparison_clip(
            str(video_path),
            option_a_label=c["option_a_label"], option_a_series=c["option_a_series"],
            option_b_label=c["option_b_label"], option_b_series=c["option_b_series"],
            years=c["years"], breakeven_year=c.get("breakeven_year"),
            prefix=c.get("prefix", "$"), decimals=c.get("decimals", 0),
            duration=SHORT_DURATION, fps=LOW_FPS,
        )
        _extract_final_frame(video_path, frame_path)
        video_path.unlink()
        frames_written.append(frame_path.name)
        scenes_rendered.append("proof")
        modules_used.append("render_decision_comparison_clip")

        frames_written.append(_render_stacked(out_dir, "3_payoff", scenes["payoff"]["stages"]))
        scenes_rendered.append("payoff")
        modules_used.append("render_hook_reveal_clip")

    elif family == "system_explanation":
        for idx, name in enumerate(["hook", "mechanism", "payoff", "qualification"], start=1):
            if name not in scenes:
                continue
            frames_written.append(_render_stacked(out_dir, f"{idx}_{name}", scenes[name]["stages"]))
            scenes_rendered.append(name)
            modules_used.append("render_hook_reveal_clip")
    else:
        raise ValueError(f"Unknown family: {family!r}")

    brand_cfg = contract.get("brand_close", {})
    brand_idx = len(scenes_rendered) + 1
    brand_video = out_dir / f"{brand_idx}_brand_close.mp4"
    brand_frame = out_dir / f"{brand_idx}_brand_close.png"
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
    modules_used.append("render_brand_close_clip")

    elapsed = time.monotonic() - start
    return {
        "topic_id": topic_id,
        "family": family,
        "scenes_rendered": scenes_rendered,
        "frames_written": frames_written,
        "renderer_functions_used": sorted(set(modules_used)),
        "execution_time_seconds": round(elapsed, 2),
        "target_execution_time_seconds": 30,
        "within_target": elapsed < 30,
        "provider_cost_usd": 0.0,
        "new_renderer_code_added": False,
        "note": "Contract-driven storyboard across any of the three implemented proof families. No premium voice, no footage retrieval, no full video render.",
    }


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: run_family_storyboard.py <contract.yaml> [output_dir]", file=sys.stderr)
        sys.exit(1)
    contract_path = Path(sys.argv[1])
    contract = load_contract(contract_path)
    out_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else (
        Path(__file__).parent.parent / "docs" / "v2" / "finance_scale" / "storyboards" / contract["topic_id"]
    )
    report = run_storyboard(contract, out_dir)
    report_path = out_dir / "storyboard_report.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"[{report['family']}] {report['topic_id']}: {len(report['frames_written'])} frames in {report['execution_time_seconds']}s (target <{report['target_execution_time_seconds']}s: {report['within_target']})")
