# Scene Planner Spec

Converts an `EvidenceBrief` ([EVIDENCE_ENGINE_SPEC.md](EVIDENCE_ENGINE_SPEC.md)) plus narration timing into a structured `list[SceneRecord]` ([DATA_MODEL.md](DATA_MODEL.md)). Every scene must answer: **"What must the viewer see to understand this moment?"** — not "what stock clip vaguely matches this sentence's keywords," which is what `fetch_footage.py`'s current keyword-blob search does.

## Why the current approach fails this test

Confirmed by direct read of `fetch_footage.py`/`generate_ai_footage.py` ([CURRENT_SYSTEM_MAP.md](CURRENT_SYSTEM_MAP.md)): footage selection today extracts the top-5 keywords from the *entire script* as a single blob, then searches once. There's no per-scene structure — a 40-second script gets one keyword search that has to somehow serve every moment of the video. The Scene Planner exists specifically to fix this: **one structured decision per scene, not one keyword search for the whole video.**

## Scene fields (implemented in `youtube/v2/schema.py`'s `SceneRecord`)
`scene_id, video_id, narration_start, narration_end, purpose, visual_subject, visual_action, media_type, source_asset_ids, search_query, generation_prompt, negative_prompt, expected_duration, semantic_relevance_score, novelty_score, transition_reason`

## Planning algorithm (implemented — `youtube/v2/scenes.py`)

1. Split narration into beats using the script structure from [V2_SYSTEM_DESIGN.md](V2_SYSTEM_DESIGN.md) (hook / proof / explanation / cta), not a fixed clip count.
2. For each beat, derive `visual_subject` and `visual_action` from the `EvidenceBrief` — the hook beat's visual subject is the immediate visual premise (e.g. the specific number or object named in the hook), never a generic establishing shot.
3. Select `media_type` via the channel-specific Media Mixer defaults ([VISUAL_ENGINE_SPEC.md](VISUAL_ENGINE_SPEC.md)).
4. Build a scene-specific `search_query` (for stock-sourced scenes) that includes the specific object/number/tool named in that beat — not the whole-script keyword blob.
5. Attach `negative_prompt` and `novelty_constraints` from the channel's prohibited-imagery list ([CHANNEL_STRATEGIES.md](CHANNEL_STRATEGIES.md)).
6. `transition_reason` is always populated — a scene change must be justified by the narration moving to a new beat, not inserted just to hit a scene-count minimum.

## Minimum meaningful scene changes

Per-channel minimums from [CHANNEL_STRATEGIES.md](CHANNEL_STRATEGIES.md) (Finance: 3-5, Tech: 3-4, Luxury: 3-4) are enforced by the Quality Gate ([QUALITY_GATE_SPEC.md](QUALITY_GATE_SPEC.md)), not the planner itself — the planner produces what the narration actually calls for; the gate catches the case where that turns out to be a single static scene for the whole video, directly informed by this audit's pixel-sampled finding of one zero-view video with literally zero measurable visual change across 43.7 seconds ([docs/audits/VISUAL_REPETITION_REPORT.md](../audits/VISUAL_REPETITION_REPORT.md)).
