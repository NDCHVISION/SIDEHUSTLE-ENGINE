# NDCH Media Engine V2 — Executive Architecture

Branch: `feat/ndch-media-engine-v2`. Base: `main` @ `b45c066`. Built on the evidence in `docs/audits/` and re-verified directly in `docs/v2/CURRENT_SYSTEM_MAP.md`.

## What this is

A redesign of SIDEHUSTLE-ENGINE from a volume-oriented, unverifiable, largely-blind automation system into one that knows what it published, why, what evidence supported it, what the viewer actually saw, and what to do differently next time — while running on the providers actually funded today (OpenAI, ElevenLabs-or-gTTS, Pexels/Pixabay, YouTube), not the aspirational feature set the current landing page describes.

## The one-sentence diagnosis

The current system isn't failing because it lacks AI sophistication — it's failing because **it can't tell the difference between a real zero and a broken measurement**, and because **nothing it learns survives past the GitHub Actions runner it ran on**. Fix truth and memory first; everything else (better hooks, better visuals, smarter topics) is wasted effort on top of a system that can't see its own results.

## Architecture at a glance

```
                    ┌─────────────────────────────────────────┐
                    │         CHANNEL STRATEGY (static)         │
                    │   Finance / Tech / Luxury identity docs   │
                    └──────────────────┬────────────────────────┘
                                       ↓
   ┌────────────┐   ┌────────────┐   ┌────────────┐   ┌────────────┐
   │   TOPIC &   │──▶│  EVIDENCE   │──▶│   SCENE     │──▶│   VISUAL    │
   │   FORMAT    │   │   ENGINE    │   │  PLANNER    │   │   ENGINE    │
   │   ENGINE    │   │ (validates, │   │ (structures │   │ (free-tier- │
   │ (scored,    │   │  refuses    │   │  what must  │   │  first media│
   │  cooled-    │   │  unsupported│   │  be shown)  │   │  mixer +    │
   │  down)      │   │  claims)    │   │             │   │  dup control│
   └────────────┘   └────────────┘   └────────────┘   └──────┬─────┘
                                                                ↓
   ┌────────────┐   ┌────────────┐   ┌────────────┐   ┌────────────┐
   │  ANALYTICS  │◀──│  QUALITY    │◀──│   SCRIPT/   │◀──│  ASSEMBLY   │
   │  & LEARNING │   │   GATE +    │   │  NARRATION  │   │             │
   │ (durable,   │   │  HUMAN      │   │ (evidence-  │   │             │
   │  normalized)│   │  APPROVAL   │   │  driven)    │   │             │
   └──────┬──────┘   └─────────────┘   └────────────┘   └────────────┘
          │
          └──▶ feeds back into TOPIC & FORMAT ENGINE (with minimum-sample gating)
```

Every box above is specified in its own doc (see index below) and backed by the durable data model in [DATA_MODEL.md](DATA_MODEL.md) — the schemas are what make the feedback arrow at the bottom actually work, unlike today's system where it silently doesn't.

## The four foundational fixes (must land before anything else matters)

1. **Explicit data states** — `live | measured_zero | unavailable | api_error | unauthorized | stale | estimated | placeholder`. A `0` and an `unavailable` are never conflated again, anywhere in the system. See [DATA_MODEL.md](DATA_MODEL.md).
2. **Durable, queryable state** — replace the current append-only JSONL-committed-to-git pattern with real records in the already-provisioned Upstash Redis, via a storage adapter that could later swap to Postgres without touching business logic. See [DATA_MODEL.md](DATA_MODEL.md).
3. **Free-tier-first media** — Pexels/Pixabay stock (already funded, already the entire real visual pipeline per `CURRENT_SYSTEM_MAP.md` §1) plus code-generated motion graphics/charts/diagrams (zero marginal cost) as the *default*, not a fallback. AI video generation (Kling) stays fully specified but off by default, gated behind `V2_AI_FOOTAGE`. See [VISUAL_ENGINE_SPEC.md](VISUAL_ENGINE_SPEC.md).
4. **Evidence before script** — a script can't cite a number the system didn't actually check. See [EVIDENCE_ENGINE_SPEC.md](EVIDENCE_ENGINE_SPEC.md).

## Non-negotiables carried through every spec in this package
No merge to `main`. No credential rotation performed automatically. No cadence increase without meeting the Stage A→B→C criteria in [V2_SYSTEM_DESIGN.md](V2_SYSTEM_DESIGN.md#cadence). No channel's learned behavior silently overwrites another's identity. Every new behavior is behind a feature flag (see [MIGRATION_PLAN.md](MIGRATION_PLAN.md) for the flag matrix).

## Document index
| Doc | Covers |
|---|---|
| [CURRENT_SYSTEM_MAP.md](CURRENT_SYSTEM_MAP.md) | What actually exists and runs today, verified directly |
| [V2_SYSTEM_DESIGN.md](V2_SYSTEM_DESIGN.md) | Full pipeline architecture, cadence rollout, reliability |
| [CHANNEL_STRATEGIES.md](CHANNEL_STRATEGIES.md) | Finance/Tech/Luxury identity, formats, proof requirements |
| [DATA_MODEL.md](DATA_MODEL.md) | Schemas, data-state truth model, storage adapter |
| [EVIDENCE_ENGINE_SPEC.md](EVIDENCE_ENGINE_SPEC.md) | Claim validation, anti-fabrication rules per channel |
| [SCENE_PLANNER_SPEC.md](SCENE_PLANNER_SPEC.md) | Evidence → structured scenes |
| [VISUAL_ENGINE_SPEC.md](VISUAL_ENGINE_SPEC.md) | Free-tier-first media mixer, asset registry, dup control |
| [QUALITY_GATE_SPEC.md](QUALITY_GATE_SPEC.md) | Automated checks + human approval workflow |
| [ANALYTICS_AND_EXPERIMENTATION.md](ANALYTICS_AND_EXPERIMENTATION.md) | Multi-horizon capture, normalization, promote/retire logic |
| [DASHBOARD_SPEC.md](DASHBOARD_SPEC.md) | 10-section operating console, truthful labeling |
| [COST_MODEL.md](COST_MODEL.md) | Per-video/per-1000-views cost tracking, reliability patterns |
| [SECURITY_ROTATION_CHECKLIST.md](SECURITY_ROTATION_CHECKLIST.md) | Human-executed credential rotation steps |
| [MIGRATION_PLAN.md](MIGRATION_PLAN.md) | Feature flags, backfill, compatibility layer |
| [ROLLBACK_PLAN.md](ROLLBACK_PLAN.md) | Exact steps to revert |
| [PRODUCTION_READINESS_CHECKLIST.md](PRODUCTION_READINESS_CHECKLIST.md) | Go/no-go gate |
| [IMPLEMENTATION_REPORT.md](IMPLEMENTATION_REPORT.md) | What was actually built vs. specified-only, final report |
| [ARCHITECTURE_REVIEW.md](ARCHITECTURE_REVIEW.md) | Hardening pass: critical re-read of the original build, 9 findings |
| [VISUAL_SYSTEM_REVIEW.md](VISUAL_SYSTEM_REVIEW.md) | Hardening pass: what's proven, what's deliberately deferred and why |
| [LIVE_VALIDATION_AND_CANARY.md](LIVE_VALIDATION_AND_CANARY.md) | Hardening pass: pre-production validation checklist + canary rollout design |
| [OBSERVABILITY_PERFORMANCE_SECURITY_REVIEW.md](OBSERVABILITY_PERFORMANCE_SECURITY_REVIEW.md) | Hardening pass: O11y/perf/security/five-year maintainability review |
