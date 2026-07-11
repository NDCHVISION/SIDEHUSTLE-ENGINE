# Migration Plan

## Feature-flag matrix (`youtube/v2/flags.py`, implemented)

| Flag | Default | Gates |
|---|---|---|
| `V2_TOPIC_ENGINE` | `false` | Scored/cooled-down topic selection replacing `pipeline.py`'s `_select_topic()` |
| `V2_EVIDENCE_ENGINE` | `false` | Claim validation before script generation |
| `V2_SCENE_PLANNER` | `false` | Structured per-scene planning replacing whole-script keyword search |
| `V2_VISUAL_ENGINE` | `false` | Free-tier-first media mixer + duplicate detection |
| `V2_QUALITY_GATE` | `false` | Automated pre-upload checks |
| `V2_ANALYTICS` | `false` | Durable `PerformanceSnapshot` capture + experiment framework |
| `V2_DASHBOARD` | `false` | New dashboard sections (Visual Health, Content Queue, etc.) |
| `HUMAN_APPROVAL_REQUIRED` | **`true`** | Forces `pending_review` regardless of Quality Gate outcome |
| `TWO_UPLOADS_PER_DAY` | `false` | Stage C cadence (guardrail #10: never auto-enabled) |
| `V2_AI_FOOTAGE` | `false` | Paid Kling/PiAPI generation (guardrail: no assumed paid spend — confirmed never configured in production) |

All ten default to the safe state (V2 features off, human review on, cadence unchanged) — a fresh checkout of this branch with no env vars set behaves identically to `main` in every pipeline-affecting way. Confirmed by test (`tests/v2/test_flags.py::TestDefaults`).

## Data backfill plan
No backfill is required to *start* using V2 — `VideoRecord`/`SceneRecord`/`AssetRecord`/`PerformanceSnapshot` are new records populated going forward, not a migration of the existing `pipeline_log.jsonl`/`pending_ab_tests.json` data. A one-time, optional backfill script (`youtube/v2/backfill.py`, **not built in this PR** — flagged as a follow-up in [PRODUCTION_READINESS_CHECKLIST.md](PRODUCTION_READINESS_CHECKLIST.md)) could parse the historical JSONL into `VideoRecord`s for continuity of the dashboard's Content Queue view, but the learning/analytics system doesn't need it — [ANALYTICS_AND_EXPERIMENTATION.md](ANALYTICS_AND_EXPERIMENTATION.md) already requires a minimum sample size before acting, so it starts cold regardless.

## Compatibility layer
`youtube/v2/` is an entirely new package — nothing in `youtube/pipeline.py`, `generate_script.py`, `generate_voice.py`, `fetch_footage.py`, `ab_test.py`, or any existing file was modified in this PR. `youtube/v2/providers.py` *wraps* `generate_script.py`/`generate_voice.py` via `import generate_script as legacy` / `import generate_voice as legacy` rather than duplicating their logic — when V2 is enabled, it calls the same OpenAI/ElevenLabs code path main already uses, just with logging wrapped around it. `web/lib/pipeline/v2/` is additive alongside the existing `web/lib/pipeline/{index,kv,schema}.ts` — the current dashboard continues rendering from the current schema unchanged until `V2_DASHBOARD` is flipped.

## Rollout sequence (original build + hardening pass, both already executed on this branch)

**Original build (13 commits):**
1. `docs: map current architecture and risks` (`4361a5a`)
2. `analytics: implement explicit data states and repair telemetry` (`80ed61d`)
3. `topics: add scoring, history, and cooldowns` (`3e6e8d0`)
4. `evidence: add evidence and validation layer` (`2540518`)
5. `visuals: add free-tier-first media mixer and duplicate detection` (`c110685`)
6. `providers: add provider-neutral script/voice adapters with cost logging` (`4b863da`)
7. `quality: add automated quality gate` (`e66ceb1`)
8. `experiments: add controlled testing framework` (`081681d`)
9. `dashboard: add truthful operating metrics` (`265d8a8`)
10. `cost: add cost aggregation and reliability documentation` (`64d99b2`)
11. `tests: add feature-flag matrix and end-to-end DRY_RUN mode` (`751c801`)
12. `docs: migration, rollback, and production-readiness report` (`057bf08`)
13. `ci: add manual-trigger V2 dry-run workflow` (`1f0b626`)

**Hardening pass (6 commits, additive on top):**
14. `docs: critical architecture review before hardening pass` (`ff0a63e`)
15. `schema: harden data model per architecture review (v2)` (`ae8658d`)
16. `experiments: require practical effect size alongside significance` (`a6e97b5`)
17. `quality: harden gate with title/duplicate-opening/caption checks` (`ce8db67`)
18. `reliability: add idempotent upload system` (`4e183e1`)
19. `docs: visual system, live validation/canary, and O11y/perf/security reviews` (`4a27ea0`)

Full hash list and file counts in [IMPLEMENTATION_REPORT.md](IMPLEMENTATION_REPORT.md).

## Security rotation — independent track, not blocking V2 code
Per [SECURITY_ROTATION_CHECKLIST.md](SECURITY_ROTATION_CHECKLIST.md), rotate YouTube OAuth credentials **before** enabling any V2 flag in production, as its own isolated, verified step — not bundled into the same deploy as flipping `V2_TOPIC_ENGINE` etc., so a failure is attributable to one change at a time (Risk #7, [MIGRATION_RISK_REGISTER.md](MIGRATION_RISK_REGISTER.md)).
