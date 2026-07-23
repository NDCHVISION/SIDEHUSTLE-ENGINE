# Visual Sourcing Policy

Corrects an over-correction. The Tech screen-recording rule ([`TECH_SCREEN_RECORDING.md`](TECH_SCREEN_RECORDING.md)) and the black-video bug fix ([`LIVE_GENERATION.md`](LIVE_GENERATION.md)) together led to a Finance video with a real graphic template being forced entirely into `motion_graphics` — every scene, no exceptions. That was never the objective. The objective was to eliminate paid, generic, and low-quality stock dependence while preserving free, relevant visual sourcing through the existing Pexels/Pixabay pipeline. This document defines the corrected policy: a **Director** that decides, scene by scene, which real source best serves that scene — never forcing a whole video into one source type.

## Allowed sources (exactly three, all real today)

1. **Original motion graphics** — `youtube/v2/finance_graphics.py`'s real, code-generated counter/label clips. Currently one template exists (`compound_100mo_20yr`); more are real future work, not represented here as already built.
2. **Approved free footage** — the existing Pexels-first, Pixabay-fallback pipeline. **Unchanged.** `youtube/fetch_footage.py`'s `fetch_footage()` and its private `_search_pexels()`/`_search_pixabay()` helpers are exactly what they were before this pass — still what `youtube/pipeline.py` (production) calls, still Pexels tried first, Pixabay only as fallback. The provider is an implementation detail; the Director cares about fit, quality, licensing, crop safety, and repetition risk, not which of the two free APIs happened to answer.
3. **Hybrid** — different scenes within one video drawn from different sources. This is the *only* form of "hybrid" the current renderer supports: `generate_video.py` concatenates whole clips passed via `footage_paths`, it does not composite multiple sources within a single scene (no picture-in-picture, no overlay-on-footage). A video with a generated counter for its proof scene and real footage for its hook/explanation scenes *is* the hybrid — there is no deeper compositing to build here without changing `generate_video.py` itself, which this pass does not do.

**Not an allowed source: an "internal asset library."** No directory, environment variable, schema field, or lookup path for one exists anywhere in this codebase. This was explicitly considered and explicitly deferred — not approved — during this pass. If such a library comes to exist later, it is introduced as its own separate architectural change, not folded into this policy after the fact.

## Disallowed, always

- Paid/licensed stock (never in scope — `fetch_footage.py` only ever calls Pexels/Pixabay's free-tier APIs; confirmed no `PIAPI_KEY`/paid provider is configured anywhere, see [`CURRENT_SYSTEM_MAP.md`](CURRENT_SYSTEM_MAP.md)).
- Generic filler footage, even if a search API technically returns it as relevant to the query.
- Semantically unrelated B-roll.
- Repeated clips without justification.
- **Silent fallback when an intended asset fails.** Every fallback this system performs is recorded — see "Fallback events" below. There is no code path that quietly substitutes a different asset without logging why.

## The Director

`youtube/v2/visual_director.py`'s `direct_scene_visual_source(channel, purpose, topic_id, has_real_graphic_template) -> VisualSourceStrategy` is the decision point. Called once per scene from `youtube/v2/live_generation.py`'s `build_live_scene_plan()`, it never forces every scene in a video to the same source — each call is independent, scoped to that one scene's purpose.

### `VisualSourceStrategy` shape
```python
@dataclass
class VisualSourceStrategy:
    scene_purpose: str
    primary_source: str            # "motion_graphics" | "free_footage" | "hybrid"
    secondary_source: Optional[str]
    fallback_source: Optional[str]
    search_intent: str
    search_queries: list[str]
    exclusions: list[str]
    ranking_criteria: list[str]
    cache_policy: str
```
Stored on `SceneRecord.visual_source_strategy` (new, additive, optional field — `None` for scenes the Director hasn't been run for, e.g. Tech's screen-recording path or `dry_run.py`'s stub mode) and surfaced in every review package's manifest (`scene_plan[].visual_source_strategy`) and in a per-video human-readable report (see below).

## The compound-growth reel's specific policy (`compound_100mo_20yr`)

| Scene | Primary source | Secondary (fallback) | Why |
|---|---|---|---|
| **proof** | `motion_graphics` | none | The generated counter **is** the explanatory content — preserved as the primary layer, never replaced by footage. No search happens for this scene at all. |
| **hook** | `free_footage` | `motion_graphics` | Human/temporal context around the calculation. |
| **explanation** | `free_footage` | `motion_graphics` | Same. |

### Search intent
"Convey time, repetition, patience, gradual accumulation, or long-term construction — human/temporal context around the generated calculation, never a substitute for it."

### Search queries (`_GROWTH_CONTEXT_QUERIES`, `visual_director.py`)
`time lapse seasons changing`, `plant growing time lapse`, `coins filling jar over time`, `construction building progress time lapse`, `patient waiting quiet moment`, `sunrise time lapse slow`, `tree growing time lapse`, `hourglass sand falling`.

### Exclusions (`FINANCE_GROWTH_EXCLUDED_TERMS`, `visual_director.py`)
`trader`/`traders`/`trading floor`/`stock exchange`, `crypto`/`cryptocurrency`/`bitcoin`, `cash rain`/`money rain`/`throwing cash`/`money falling`, `luxury car`/`sports car`/`supercar`, `candlestick chart`/`stock chart`/`stock ticker`, `motivational`/`hustle`/`grind`/`success mindset`.

Enforced two ways:
1. **Proactively** — no search query is ever built from an excluded term (`tests/v2/test_visual_director.py::TestSearchQueriesAndExclusions::test_no_search_query_contains_a_banned_finance_term`).
2. **Reactively** — `youtube/fetch_footage.py`'s new `search_footage_with_provenance()` checks each candidate's search query and (Pixabay only — Pexels' free API exposes no per-clip tags) its tags against the exclusion list, rejecting matches with a logged reason. This is a real, stated limitation, not a false guarantee: a Pexels result cannot currently be reactively excluded by content, only by never issuing the query that would surface it.

### Ranking criteria
Adds human or temporal context (not decoration); vertical or crop-safe framing for 9:16 output; not repeated elsewhere in this same video; not generic filler unrelated to the specific claim; no financial-market or lifestyle-cliché imagery.

### Cache policy
Not cached — fetched fresh per generation. No cross-video reuse tracking is implemented yet (a real, stated gap, not a claimed feature).

### Fallback, never silent
If footage search returns zero selected candidates for a scene (every candidate rejected, or the API returned nothing), `generate_live_video()` falls back to rendering the real counter graphic for that scene instead — logged in `LiveGenerationResult.fallback_events` (`{scene_id, purpose, reason, fallback_used}`) and surfaced in the review package. It never falls back to a generic/unrelated stock clip, and it never happens without a record of why.

## What every generated video now includes: a real visual sourcing report

`youtube/v2/review_package.py`'s manifest gained a `visual_sourcing_report` object:
```json
{
  "fallback_events": [{"scene_id": "...", "purpose": "hook", "reason": "...", "fallback_used": "motion_graphics"}],
  "footage_candidates": [
    {"provider": "pexels", "selected": true, "download_url": "...", "page_url": "...", "license": "Pexels License — free for commercial use, no attribution required (https://www.pexels.com/license/)", "query": "...", "tags": [], "rejection_reason": null}
  ]
}
```
Every candidate the search actually considered appears — selected **and** rejected — with real provenance (which provider supplied it, its public page URL, its license text, the query that found it, and for rejected candidates, exactly why). None of this is fabricated after the fact; it is the literal `FootageCandidate` records produced during generation (`youtube/fetch_footage.py`'s `FootageCandidate` dataclass).

A companion human-readable file, `visual_sourcing_report.md`, is written alongside `manifest.json` in every review package — per-scene strategy, fallback events, and the full selected/rejected asset lists in prose form.

## What is real vs. what is not (parity discipline)

**Real, tested, wired into the actual pipeline**: the Director's per-scene decision logic, the proactive+reactive exclusion filtering, the explicit fallback-with-logging, the full visual sourcing report (JSON + markdown) in every review package. Tests: `tests/v2/test_visual_director.py` (16), `tests/v2/test_fetch_footage_provenance.py` (9), `tests/v2/test_live_generation.py::TestFinanceGraphicWiredIntoRealPipeline` (13, real ffmpeg renders + real search-fn wiring), `tests/v2/test_review_package.py::TestVisualSourcingReportInManifest` (7).

**Not built, stated plainly**:
- No internal asset library — deliberately, per explicit instruction during this pass.
- No templates for `mortgage_30yr_interest` or `acorns_vs_manual` yet — those topics still resolve every scene to `free_footage` (the pre-existing default), formalized through the Director rather than left as an implicit fallback.
- No within-scene compositing (motion graphic overlaid on footage) — the renderer concatenates whole clips only.
- No cross-video asset reuse/cooldown tracking for footage (the `cache_policy` field states this honestly rather than implying a system that isn't there).
- Reactive exclusion filtering on Pexels results — query-level exclusion only, since Pexels' free API returns no per-clip tags to check.
