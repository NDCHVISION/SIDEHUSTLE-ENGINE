# Implementation Report

## Branch
`feat/ndch-media-engine-v2`, based on `main` @ `b45c0664cb9a537a1a37123de68d4fd4767fddd6` (unchanged throughout).

## Commits (11, chronological)
| Hash | Message |
|---|---|
| `4361a5a` | docs: map current architecture and risks |
| `80ed61d` | analytics: implement explicit data states and repair telemetry |
| `3e6e8d0` | topics: add scoring, history, and cooldowns |
| `2540518` | evidence: add evidence and validation layer |
| `c110685` | visuals: add free-tier-first media mixer and duplicate detection |
| `4b863da` | providers: add provider-neutral script/voice adapters with cost logging |
| `e66ceb1` | quality: add automated quality gate |
| `081681d` | experiments: add controlled testing framework |
| `265d8a8` | dashboard: add truthful operating metrics |
| `64d99b2` | cost: add cost aggregation and reliability documentation |
| `751c801` | tests: add feature-flag matrix and end-to-end DRY_RUN mode |

(A 12th commit adding this report and the migration/rollback/readiness docs follows.)

## Files changed
50 files, +6,181 / −2 lines. Breakdown: 15 files under `docs/v2/`, 13 under `youtube/v2/` (new Python package), 12 under `tests/v2/`, 5 under `web/lib/pipeline/v2/` + `web/components/dashboard/v2/` (new TypeScript), 2 pre-existing files touched (`requirements.txt`, `web/package.json`), both purely additive.

## Tests
- **Python: 189/189 passing**, run directly in this session (`python -m pytest tests/v2/`), zero live credentials required.
- **TypeScript: 18 test cases written, not executed** — machine's global npm installation is broken, confirmed unrelated to this repo. Flagged as a blocker in [PRODUCTION_READINESS_CHECKLIST.md](PRODUCTION_READINESS_CHECKLIST.md), not silently skipped.
- **3 real bugs caught and fixed by these tests during this session**, not shipped: (1) `select_media_type()` was re-sorting channel-specific media candidates by a global priority list, causing Tech to resolve to "diagram" instead of "screen_recording"; (2) a "preferred but gated" media type (e.g. `ai_video` requested with the flag off) had no fallback path and raised instead of degrading gracefully; (3) `two_sample_z_test()`'s divide-by-zero guard incorrectly reported "no difference" for two zero-variance groups with clearly different means, which would have scored a textbook-clear experiment winner as `cool_down` instead of `promote`.

## Dry-run generation
3 Finance + 3 Tech + 3 Luxury videos, via `youtube/v2/dry_run.py`, stub content (no live OpenAI/ElevenLabs calls — swapping in `OpenAIScriptProvider`/`ElevenLabsOrGTTSVoiceProvider` from `youtube/v2/providers.py` is the only change needed to make this a live run). All 9 passed the Quality Gate. Full results: [`dry_run_results.json`](dry_run_results.json).

## Estimated per-video production cost
Using `youtube/v2/cost.py`'s rate table against the current system's actual word counts (~95-130 words/script, confirmed in `generate_script.py`'s existing prompt):
- Script (OpenAI GPT-4o, ~500 input + ~150 output tokens): **≈$0.005**
- Voice (ElevenLabs, ~130 words ≈ 700 characters, if `VOICE_MODE=premium`): **≈$0.07** — or **$0.00** on gTTS fallback
- Footage (Pexels/Pixabay, free tier, confirmed the actual production reality): **$0.00**
- **Total: ≈$0.005–$0.08/video**, depending on voice provider — consistent with this being a low-cost, mostly-free-tier pipeline both before and after V2; V2 adds cost only in the optional, off-by-default `V2_AI_FOOTAGE` path.

## Remaining blockers (also listed in [PRODUCTION_READINESS_CHECKLIST.md](PRODUCTION_READINESS_CHECKLIST.md))
1. Run the TypeScript test suite once npm is functional.
2. Build and run CANARY mode (single real video, live providers, human-triggered upload).
3. Rotate YouTube OAuth credentials (human-executed, [SECURITY_ROTATION_CHECKLIST.md](SECURITY_ROTATION_CHECKLIST.md)).
4. Wire idempotent-upload check into the live `upload_youtube.py` path.
5. Optional: historical data backfill script.

## Security actions requiring human intervention
Rotate the shared YouTube OAuth client secret and all 3 channel refresh tokens in Google Cloud Console ([SECURITY_ROTATION_CHECKLIST.md](SECURITY_ROTATION_CHECKLIST.md)) — the original values remain in git history (`1330b3b`) despite `HEAD` being clean since `64fce0c`. Not urgent (repo is private) but still correct practice. This session did not and will not perform rotation itself.

## Recommended rollout schedule
Follows [V2_SYSTEM_DESIGN.md](V2_SYSTEM_DESIGN.md#cadence-rollout)'s Stage A → B → C, gated on the [PRODUCTION_READINESS_CHECKLIST.md](PRODUCTION_READINESS_CHECKLIST.md) blockers above being cleared first. No calendar dates are proposed here — the mission's own promotion criteria (14 days no critical failures, ≥95% analytics completeness, ≥10 accepted uploads per tested format, etc.) are the actual gate, not a fixed schedule.

## Exact commands for local review
```bash
# Python: schema, storage, topics, evidence, visual, providers, quality gate,
# experiments, cost, flags, and end-to-end dry-run — 189 tests
cd SIDEHUSTLE-ENGINE
python -m pip install -r requirements-dev.txt
python -m pytest tests/v2/ -v

# Run the actual dry-run generator yourself
PYTHONPATH=youtube python youtube/v2/dry_run.py --all --count 3

# TypeScript (once npm works — untested in this session)
cd web
npm install
npm test
```

## Exact commands for Vercel preview deployment
```bash
cd web
vercel link          # if not already linked to prj_HwCWqvReqR2NJiKzodCFIDR1LXEk
vercel               # preview deploy — does NOT touch production
```
No Vercel CLI/auth was available in this session to run this directly; commands are provided for the user to run themselves, per the mission's requirement not to open a production PR or deploy without explicit approval.

## Exact steps for rollback
See [ROLLBACK_PLAN.md](ROLLBACK_PLAN.md) in full. Summary: do nothing (all V2 flags default off) → flip flags back off if enabled → `git revert` the merge if merged → delete the branch. No step touches credentials, Redis data outside the new `v2:*` key namespace, or any file `main` didn't already have.

## Final comparison: current system vs. V2

| | Current (main) | V2 (this branch) |
|---|---|---|
| Topic selection | `random.choice()`, 3 tiers, zero dedup | Scored, per-channel-weighted, storage-backed cooldowns |
| Hook selection | `random.choice()` from a static 50-line file | ≥5 candidates, heuristically scored, cooldown-checked |
| Evidence | None — Perplexity was never configured; scripts had zero fact-grounding | Real arithmetic validation (Finance), demonstration requirements (Tech), sourcing requirements (Luxury) |
| Visual sourcing | Whole-script keyword blob, one search for the entire video | Per-scene search queries; free-tier-first media mixer; real perceptual-hash duplicate detection |
| Performance telemetry | Always-zero on API failure (confirmed, 266/266 sampled entries) | Explicit `DataState` enum; a real zero is structurally distinguishable from a broken fetch |
| Revenue reporting | Hardcoded `200` views/video, silently | `estimate_revenue()`/`cost_per_1000_views()` refuse to compute from broken data, return `UNAVAILABLE` instead |
| Durable memory | Two append-only JSONL files committed to git; `analytics_{channel}.json` never survives a run at all | Versioned records in Upstash Redis (already provisioned), queryable, with a swappable storage adapter |
| Quality control | None — a generated video uploads unconditionally | 15-check automated gate + human-approval workflow during rollout |
| Cadence | 1×/day/channel (silently cut from an advertised 3×/day) | Same today; 2×/day gated behind measured promotion criteria, never automatic |
| Cost visibility | None | Per-video, per-provider, per-1000-views, per-subscriber, all state-labeled |

## Remaining limitations (stated plainly)
- Content *generation* quality (actual script prose, actual scene visuals) was validated only against stub data in this session — the real quality bar can only be assessed once CANARY mode runs against live providers.
- TypeScript changes are unexecuted pending an npm fix outside this repo's control.
- The Evidence Engine's *brief generation* (as opposed to its validation logic) requires a live LLM call not exercised here.
- No live Vercel deployment was performed or verified.

## Production risks
See [MIGRATION_RISK_REGISTER.md](MIGRATION_RISK_REGISTER.md) for the full register — highest-priority open risk is #11 (this migration was designed and scaffolded without live-system verification; integration bugs may only surface once run against real GitHub Actions and real provider APIs).

## Recommendation
Merge-ready as a **non-production, fully-flagged-off branch** for review. Do not enable any `V2_*` flag in the production workflow until the "Remaining blockers" above are cleared, starting with the TypeScript test run and CANARY mode.
