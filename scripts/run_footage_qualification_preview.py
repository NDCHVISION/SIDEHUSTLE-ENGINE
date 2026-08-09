"""
scripts/run_footage_qualification_preview.py
NDCH Finance stop-paid-render-retry-loop mission (2026-07-26) — verifies
the real pre-render footage qualification fix against the REAL Pexels/
Pixabay integration, at genuinely zero cost.

Why this is $0: Pexels and Pixabay's search + download APIs are free to
call (subject to rate limits) — the real cost in the full pipeline comes
entirely from OpenAI (script generation) and ElevenLabs (premium voice),
neither of which this script touches. It calls
youtube/v2/live_generation.py's build_live_scene_plan() (the same real
Director-driven scene plan generate_live_video() itself builds — real
search_queries/exclusions per scene, no fabricated stand-ins) and then
youtube/fetch_footage.py's search_footage_with_provenance() directly,
with enforce_pre_render_qualification=True, for every footage-eligible
scene (both pure licensed_stock scenes and hybrid motion_graphic scenes
with a real ATMOSPHERIC_FOOTAGE search).

This is NOT a replacement for a real full-resolution render — no
script, no voice, no compositing, no Quality Gate. It answers exactly
one question cheaply: for this topic's real scene plan, does the fixed
footage pipeline (a) never reselect a denylisted asset and (b) screen
every newly-selected candidate's own pixels before accepting it.

Run (requires real PEXELS_API_KEY / PIXABAY_API_KEY — GitHub Actions
only, matching every other real-provider script in this repo):
    PYTHONPATH=youtube python scripts/run_footage_qualification_preview.py calc_mortgage_amortization
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "youtube"))

import fetch_footage  # noqa: E402
from v2.live_generation import build_live_scene_plan  # noqa: E402
from v2.storage import LocalFileStorageAdapter, StorageError, get_storage_adapter  # noqa: E402

OUT_ROOT = Path(__file__).parent.parent / "docs" / "v2" / "finance_production" / "footage_qualification_previews"


def run_footage_qualification_preview(topic_id: str, topic_text: str, out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)

    scenes = build_live_scene_plan(
        channel="finance", video_id="vid_footage_qual_preview", format_id="finance.calculation",
        topic_id=topic_id, screen_recording_path=None,
    )

    # Production-throughput fix (2026-08-07): real-provider verification
    # for the durable approved-asset pool needs this preview to actually
    # exercise it — same Redis-first/local-fallback resolution
    # live_generation.py's generate_live_video() uses, so this script's
    # own asset_cache directory here never masks whether Redis is really
    # being used.
    try:
        storage = get_storage_adapter()
        storage_degraded = False
    except StorageError:
        storage = LocalFileStorageAdapter(str(out_dir / "asset_cache"))
        storage_degraded = True

    scene_reports = []
    total_downloaded = 0

    for scene in scenes:
        strategy = scene.visual_source_strategy or {}
        search_queries = strategy.get("search_queries")
        if not search_queries:
            scene_reports.append({
                "scene_id": scene.scene_id, "purpose": scene.purpose,
                "media_type": scene.media_type, "skipped_reason": "no search_queries (not footage-eligible)",
            })
            continue

        candidates = fetch_footage.search_footage_with_provenance(
            keywords=search_queries, count=2, topic=topic_text,
            exclusions=strategy.get("exclusions", []), include_topic_as_query=False,
            enforce_pre_render_qualification=True,
            storage=storage, channel="finance", role=scene.purpose, topic_id=topic_id,
        )

        candidate_reports = []
        selected_local_path = None
        pool_hit = False
        for c in candidates:
            if c.local_path:
                total_downloaded += 1
            if c.selected:
                selected_local_path = c.local_path
                pool_hit = c.license == "approved_pool"
            candidate_reports.append({
                "provider": c.provider, "page_url": c.page_url, "query": c.query,
                "selected": c.selected, "rejection_reason": c.rejection_reason,
                "needs_human_review": c.needs_human_review, "review_reason": c.review_reason,
            })

        scene_report = {
            "scene_id": scene.scene_id, "purpose": scene.purpose, "media_type": scene.media_type,
            "search_queries": search_queries, "candidates": candidate_reports,
            "selected_local_path": selected_local_path, "selected_from_approved_pool": pool_hit,
        }
        scene_reports.append(scene_report)

        if selected_local_path:
            frame_path = out_dir / f"{scene.scene_id}_frame.png"
            _extract_middle_frame(selected_local_path, frame_path)
            scene_report["extracted_frame"] = str(frame_path.name)

    report = {
        "topic_id": topic_id,
        "provider_cost_usd": 0.0,
        "scenes_checked": len(scene_reports),
        "candidates_downloaded": total_downloaded,
        "scenes": scene_reports,
        "asset_pool_degraded": storage_degraded,
    }
    (out_dir / "footage_qualification_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def _extract_middle_frame(video_path: str, dest: Path) -> None:
    import subprocess

    try:
        probe = subprocess.run(
            ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", video_path],
            capture_output=True, text=True, timeout=30,
        )
        duration = float(json.loads(probe.stdout)["format"]["duration"])
    except Exception:  # noqa: BLE001
        duration = 2.0
    subprocess.run(
        ["ffmpeg", "-y", "-ss", str(duration / 2), "-i", video_path, "-frames:v", "1", str(dest)],
        capture_output=True, timeout=30,
    )


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: run_footage_qualification_preview.py <topic_id> [topic_text]", file=sys.stderr)
        sys.exit(1)
    topic_id_arg = sys.argv[1]
    topic_text_arg = sys.argv[2] if len(sys.argv) > 2 else topic_id_arg.replace("_", " ")
    out_dir_arg = OUT_ROOT / topic_id_arg
    report_out = run_footage_qualification_preview(topic_id_arg, topic_text_arg, out_dir_arg)
    print(json.dumps(report_out, indent=2))
