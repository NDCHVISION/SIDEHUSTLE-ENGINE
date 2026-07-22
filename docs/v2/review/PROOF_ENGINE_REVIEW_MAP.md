# Proof Engine Review Map (PR #6)

**Purpose:** PR #6 is 169 changed files / 68 commits. That number is intimidating out of context, but it decomposes cleanly into a small high-risk core, a large low-risk periphery, and one coherent eight-stage build narrative. This document lets a reviewer navigate it in the right order instead of scrolling the file list top to bottom.

## Mergeability status (resolved)

PR #6 previously reported `mergeable: CONFLICTING` / `mergeStateStatus: DIRTY`. Root cause: `main` independently added minimal, dispatch-only stub versions of `.github/workflows/v2_live_generation.yml` and `.github/workflows/web_v2_ci.yml` — neither file existed at the merge-base, so this was a genuine add/add conflict, not a logic conflict. Both stub files' own comments stated the richer feature-branch version (this branch's) was the intended long-term content; the stubs existed only because GitHub requires a `workflow_dispatch` definition to live on the default branch to be dispatchable via API/CLI pre-merge.

Resolved in commit `2d475d3` by merging `origin/main` into this branch: kept this branch's full trigger surface and functionality (topic_id filtering, push/pull_request triggers), folded in main's two genuinely useful hardening additions from each stub (`timeout-minutes`, `concurrency` group), and dropped the stubs' redundant `ref`-input/"refuse to run against main" indirection, which existed only so the stub could avoid executing main's own tree pre-merge — moot once this file is what lives on main. `pending_ab_tests.json`/`pipeline_log.jsonl` (bot-authored, untouched by this branch since divergence) auto-merged cleanly; verified valid JSON/JSONL after merge. Fast-gate tests (113 tests) rerun clean post-merge. PR #6 now reports `mergeable: MERGEABLE`.

## Decision: keep PR #6 as the integration PR (Option A)

Not split into stacked PRs. Reasoning:

- **Mergeability is restored cleanly** (above) — the only conflict was two CI files, now reconciled without discarding either side's intent.
- **The diff is not 169 independent concerns.** File-count breakdown:

  | Category | Files | Review depth needed |
  |---|---|---|
  | Generated review-package artifacts (`review_packages/`) | 31 | Spot-check only — pure output, not logic |
  | Documentation (`docs/v2/`) | 43 | Skim for narrative accuracy, no runtime risk |
  | Tests (`tests/v2/`) | 37 | Review paired with the source file they cover |
  | Real source (`youtube/v2/`, `youtube/*.py`, `scripts/`, `web/`) | ~41 | Careful review — this is the actual engine |
  | CI (`.github/workflows/`) | 3 | Already reconciled above |

  The genuinely risky surface is ~41 files, not 169.
- **The history is logically coherent, not accumulated noise.** All 68 commits form one continuous narrative: a V2 media engine built from a zero-state architecture review through provider adapters → evidence/quality-gate layer → hardening pass → live generation + canary → scene-aware compositor → Proof Engine core (Calculation, Decision Comparison) → Canonical Evidence Contract → System Explanation family → locked claim control. Later commits are corrections to earlier ones in the *same* subsystem (e.g., three narration-defect fixes on the same claim-control code), not unrelated work — splitting them into separate PRs would separate a fix from the defect it fixes.
- **Rollback risk is low.** Nothing in this PR has touched an existing production file's *behavior* — `daily_upload.yml` and the V1 upload pipeline are untouched. This is additive: a new `youtube/v2/` package, new `tests/v2/`, new `docs/v2/`, and (now-reconciled) new CI workflows. Reverting the merge, if ever needed, reverts cleanly as a single unit.

Splitting into Option B's proposed 6-PR stack was considered and rejected for this pass: it would require rebasing/cherry-picking 68 commits across artificial boundaries that don't match how the work actually happened (fixes interleaved with the code they fix), which the mission itself flagged as a risk ("do not blindly cherry-pick all 67 commits," "do not rewrite validated logic unless necessary"). The review map below exists specifically to substitute for that split — it gives a reviewer the same "digestible chunks" benefit without the rebase risk.

## Architecture overview

```
Topic contract → Content mode → Proof family → Scene grammar → Visual modules
→ Channel styling → Script (claim-control gated) → Render → Quality Gate
→ Review package → Analytics/Learning
```

Three proof families exist: **Calculation** (compound growth), **Decision Comparison** (rent vs. buy), **System Explanation** (how banks make money — this PR's pilot). All three share one scene-aware compositor and one Quality Gate; each has its own scene grammar and topic-spec functions.

## Recommended review order (8 stages)

Read in this order — each stage assumes the previous one's output as a given, matching how the code was actually built.

| Stage | Theme | Key files | Commits (oldest→newest in group) |
|---|---|---|---|
| 1 | Architecture mapping | `docs/v2/*` (early) | `4361a5a` |
| 2 | Foundation: analytics, topics, evidence, providers, media mixer | `youtube/v2/analytics.py`, `topics.py`, `evidence.py`, `providers.py`, `visual.py` | `80ed61d`…`4b863da` |
| 3 | Quality Gate & experiments | `youtube/v2/quality_gate.py`, `experiments.py`, `cost.py` | `e66ceb1`…`751c801` |
| 4 | Hardening pass | `youtube/v2/schema.py`, `idempotency.py`, `affiliates.py`, `web/lib/pipeline/v2/schema.ts` | `057bf08`…`d41ed1b` |
| 5 | Live generation + canary | `youtube/v2/live_run.py`, `live_generation.py` (initial), `canary.py`, `.github/workflows/v2_live_generation.yml` | `6b9b3c0`…`c9005c7` |
| 6 | Scene-aware compositor + master template | `youtube/v2/compositor.py`, `captions.py`, `templates/finance_master_v1.py`, `youtube/fetch_footage.py` | `6621de7`…`c563ff7` |
| 7 | Proof Engine core + Decision Comparison | `templates/finance_proof_architecture.py`, `youtube/v2/finance_graphics.py` (initial), `canonical_evidence.py` (initial) | `2dfab19`…`ffa400c` |
| 8 | System Explanation family + banking pilot + locked claim control | `youtube/v2/finance_graphics.py` (System Explanation additions), `visual_director.py`, `claim_control.py`, `live_generation.py` (claim-control wiring) | `38e6d8a`…`ea09b02` |
| 9 (this pass) | CI reconciliation | `.github/workflows/*.yml` | `2d475d3` |

## High-risk files (read carefully, in full)

These carry factual-correctness or security-relevant logic:

- `youtube/v2/claim_control.py` — locked-claim assembly; a bug here is a factual-accuracy bug in shipped narration.
- `youtube/v2/canonical_evidence.py` — evidence contracts + prohibited/direct-transfer claim detectors; the defense-in-depth layer for every topic.
- `youtube/v2/live_generation.py` — the generation retry loop; where claim control, evidence alignment, and Quality Gate all get wired together.
- `youtube/v2/quality_gate.py` — the final automated pass/fail gate before a video is considered reviewable.
- `youtube/v2/review_package.py` — secret-redaction logic (`contains_secret_shaped_value`); a bug here could leak a credential into an artifact.
- `youtube/v2/affiliates.py` — referral-link registry; a bug here could silently enable monetization the mission requires disabled.
- `.github/workflows/v2_live_generation.yml`, `.github/workflows/web_v2_ci.yml` — already reconciled this pass; verify no scope creep (no upload steps, no new secrets).

## Low-risk generated artifacts (skim/spot-check only)

- `review_packages/system_explanation_bank_interest_v1/*` (31 files) — machine-generated JSON/text output from actual renders. Trustworthy iff the code that produced them (Stage 8) is correct; not independently risky.
- `docs/v2/*` narrative/architecture docs — informative, no runtime effect.

## Test ownership

Every high-risk file above has a corresponding test file under `tests/v2/` (e.g. `claim_control.py` ↔ `test_claim_control.py`, `canonical_evidence.py` ↔ `test_canonical_evidence.py`). Review a source file and its test together rather than as separate passes. `tests/v2/test_banking_script_stress.py` and `tests/v2/test_live_generation.py::TestSystemExplanationPilot` are the closest thing to end-to-end coverage for Stage 8.

## Rollback boundaries

- The whole PR reverts as one unit with no effect on V1 (`daily_upload.yml`, `upload_youtube.py`'s existing call sites) — V2 code is additive and namespaced under `youtube/v2/`.
- Within V2, Stage 8 (System Explanation + claim control) is the newest and least battle-tested layer; if a problem surfaces post-merge, reverting Stage 8's commits alone (claim_control.py, its live_generation.py wiring, the System Explanation finance_graphics.py additions) is safe without touching Stages 1–7, since Calculation and Decision Comparison don't depend on claim control.

## Known technical debt (newly discovered this pass)

**`web/package-lock.json` is stale relative to `web/package.json` — `web-ci` fails on `npm ci`.** Confirmed pre-existing and unrelated to this pass: `git log` shows `web/package.json` was last changed in commit `265d8a8` (part of the PR's original 67-commit history, long before this pass), and `git diff` confirms zero changes to anything under `web/` in this pass. The `web-ci` check only started actually running against this exact state because this pass's commits touched `.github/workflows/web_v2_ci.yml` itself (matching that workflow's own `pull_request: paths:` filter) — surfacing a pre-existing problem, not causing one.

**Not fixed in this pass, deliberately:** `web_v2_ci.yml`'s own file comment explains why it exists — this development machine's global npm installation is broken (confirmed directly: `npm ci --dry-run` fails with `MODULE_NOT_FOUND ... @npmcli/installed-package-contents`, a corrupted global npm install, not a project issue). Regenerating a 200+ KB lockfile by hand, blind, without a working local npm to verify the result, risks producing something worse than the current stale-but-at-least-known state. This needs a working Node/npm environment (any real one — GitHub Actions itself, a different machine, a container) running `npm install` inside `web/` and committing the resulting `package-lock.json`. Flagged here and in PR #6's description rather than silently left for the next person to rediscover.

## Known technical debt

- The free-form narration fields (hook, transitions, implication, brand_close) have not yet been proven working with a genuinely parsed real-LLM response in production — every render to date has hit the deterministic fallback path. Not a correctness risk (fallback text is pre-approved) but an unverified code path. See `docs/v2/proof_engine/BANK_INTEREST_PILOT_CORRECTION_REPORT.md`.
- The low-resolution preview script (pre-this-pass) took 37.2 minutes against a 5–10 minute target — addressed in this pass, see `docs/v2/performance/FAST_PREVIEW_PROFILE.md`.
- `constrained` is a reserved claim-control level with no implementation yet — no topic needs it today, per `docs/v2/proof_engine/CLAIM_CONTROL_AND_FAST_VALIDATION.md`.

## Intentionally out of scope (this PR and this pass)

- Tech and Luxury channels — not started.
- Cadence increase beyond validation-scale (1 render at a time).
- Compositor redesign — not touched.
- Affiliate/referral enablement — registry exists (`affiliates.py`) but is not activated; `growth_priority` monetization mode remains the pipeline default.
- Merging this PR — remains draft/open by explicit instruction across every mission that has touched it.
