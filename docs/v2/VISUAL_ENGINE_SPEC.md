# Visual Engine V2 Spec

Supersedes and extends [`docs/audits/VISUAL_ENGINE_V2_SPEC.md`](../audits/VISUAL_ENGINE_V2_SPEC.md) from the prior audit. **Primary change from that earlier draft: this version defaults to free-tier and already-funded media sources, and treats paid AI-video generation as a fully optional, off-by-default enhancement — not the assumed default.**

## Why this default, confirmed not assumed

Verified directly in this session, not inferred ([CURRENT_SYSTEM_MAP.md](CURRENT_SYSTEM_MAP.md) §1): `PIAPI_KEY` (Kling) has **never** been configured in GitHub Actions secrets. Every one of the 276 videos in the audited catalog used Pexels/Pixabay stock footage — Kling has never generated a single real clip in production. The free-tier stock pipeline isn't a fallback-of-convenience, it's already the entire real visual production system. V2 builds on that reality rather than designing around an aspirational paid-generation feature that has never actually run.

Confirmed free-tier headroom (checked live, 2026-07): Pexels — 200 requests/hour, 20,000/month on the free tier, with unlimited-free available on request with attribution. Pixabay — 100 requests/60s (6,000/hour), no paid tier exists, must cache results 24h. At 1-2 videos/day/channel × 3 channels with 4-6 scene searches per video, this is roughly 12-36 searches/day against a combined free-tier ceiling in the tens of thousands per month — **not a binding constraint at any cadence this mission considers** (Stage A through Stage C).

## Media Mixer — free-tier-first decision order

For each scene from the Scene Planner ([SCENE_PLANNER_SPEC.md](SCENE_PLANNER_SPEC.md)), the mixer chooses `media_type` in this priority order, **stopping at the first option that satisfies the scene's requirements**:

1. **Code-generated (zero marginal cost, zero API dependency)** — `motion_graphic`, `chart`, `diagram`, `typography`, `branded_component`. Rendered locally via a lightweight Pillow/FFmpeg pipeline (Pillow is already a dependency; no new paid service). This is Finance's primary path for nearly every scene, and gives perfect script-alignment by construction — there's no "does this stock clip actually match" question when the visual *is* the data.
2. **Screen recording (zero marginal cost beyond compute)** — for Tech scenes demonstrating a specific tool. Captured via a Playwright-driven automated browser session performing the actual demonstrated workflow (new capability, see "Screen recording capture" below), or from a small curated library of previously-recorded, license-clear workflow footage.
3. **Free stock (Pexels → Pixabay, already funded and already the production reality)** — `licensed_stock`, for scenes needing real-world object/environment footage that code can't generate (Luxury's primary path: hotel interiors, material close-ups, architecture). Query construction is per-scene, not whole-script (see below) — the single highest-leverage improvement over the current `fetch_footage.py`.
4. **Generated stills (still free at low volume via already-funded OpenAI, if image generation is added to the OpenAI account; otherwise skipped)** — for Luxury scenes needing a specific object/composition no stock library has. **Not assumed available** — the mixer checks for a configured image-generation capability and falls through to (3) if none exists, rather than assuming budget.
5. **AI video generation (Kling/PiAPI — optional, off by default)** — gated behind `V2_AI_FOOTAGE` (default `false`). Only reached if a scene's requirements can't be met by any of the above **and** the flag is explicitly enabled. Fully specified (this section + the prior audit's spec) so it's ready to enable later if the user decides to fund it — but V2's default configuration, tests, and DRY_RUN mode never require it.

**No scene ever falls through all five to nothing** — if code-generation, screen recording, and free stock all fail to produce a usable asset for a scene, and AI generation is disabled, the Quality Gate holds the video rather than publishing with a missing or degraded scene (per the "if fallback quality would be unacceptable, hold the upload instead" reliability rule in [V2_SYSTEM_DESIGN.md](V2_SYSTEM_DESIGN.md)).

## Per-scene stock search (the concrete fix to `fetch_footage.py`)

Today: one search across the top-5 keywords extracted from the *entire script*. V2 (`youtube/v2/visual.py`'s `build_scene_search_query()`): one search **per scene**, built from that scene's specific `visual_subject`/`visual_action` plus the channel's niche keyword — e.g. a Luxury video's hook scene might search `"$50,000 hotel room interior marble bathroom"` while its proof scene searches `"hotel concierge service luxury"`, instead of one blended query for the whole video. This directly increases the odds that what's on screen actually matches what's being said at that moment (the mission's core visual-relevance ask) using the exact same free APIs already in production.

## Diversifying the free pool

Beyond Pexels/Pixabay (already integrated), two more genuinely free, API-accessible sources are worth adding to reduce the audit's confirmed repetition risk (same limited pool searched repeatedly): **Coverr** (free API, 500 calls/min on a production-tier key, no cost) and **Pixabay's separate Images API** (free stills, useful for Finance/Luxury typography backgrounds). Both are specified as additional `AssetSource` values in the schema-ready state but **not wired into a live integration in this PR** — adding a third stock provider is a small, low-risk follow-up once the per-scene query system (above) is live and its impact on relevance/repetition can be measured against the current two-provider baseline.

## Channel defaults (from [CHANNEL_STRATEGIES.md](CHANNEL_STRATEGIES.md), enforced in `youtube/v2/visual.py`)
- **Finance**: code-generated primary (~80%+ of scenes); stock rare, only for scenes with no computable/diagrammable content.
- **Tech**: screen recording primary; generic AI/stock "tech" footage (glowing robots, holograms) explicitly prohibited by the negative-prompt list regardless of source.
- **Luxury**: free stock primary for material/object/environment detail; code-generated typography for price callouts; AI-video generation is the one channel where enabling `V2_AI_FOOTAGE` later would add the most value (specificity for objects no stock library has) — still off by default today.

## Duplicate and fatigue control (Phase 6 — implemented, `youtube/v2/visual.py`)

Exact-duplicate detection via SHA-256 file hash (`AssetRecord.file_hash`, already in the schema). Near-duplicate and opening-frame-similarity detection via **perceptual hashing implemented with Pillow** (already a dependency, zero new cost) — a simple, real, working difference-hash (dHash) algorithm, not a placeholder:

```python
def perceptual_hash(image_path: str, hash_size: int = 8) -> str:
    """dHash — resize, grayscale, compare adjacent pixels. Real, tested, no new dependency."""
```

Two assets within a configurable Hamming-distance threshold (default 5, of a 64-bit hash) are treated as near-duplicates. `find_near_duplicates()` checks a candidate against the channel's recent asset history (`StorageAdapter.find_assets_by_channel`) before it's accepted into a scene plan.

**Rejection is by composition/sequence, not by category** — two Luxury videos both showing "a hotel room" are fine; two videos showing the *same* hotel room clip, or two videos with near-identical opening-frame compositions, are not. This matches the mission's explicit instruction: "do not reject merely because two videos contain the same category of object."

## First-frame generator

Scored for immediate subject recognition, curiosity, contrast, mobile legibility, novelty (via perceptual-hash comparison against the channel's recent opening frames — same mechanism as scene-level dedup, applied specifically to `narration_start=0` scenes), independence from audio, fit with the hook, fit with channel identity. Candidate generation for code-generated/screen-recording scenes is deterministic (render 2-3 framings, score, pick); for stock-sourced scenes it's a matter of which search result is selected, scored the same way.
