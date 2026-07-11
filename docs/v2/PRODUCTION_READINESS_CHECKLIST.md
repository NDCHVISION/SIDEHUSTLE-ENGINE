# Production Readiness Checklist

Status as of this branch, verified directly (not asserted) in this session.

## Guardrail verification (run directly, not assumed)

- [x] **No merge to main** — `git log main -1` = `b45c0664...`, unchanged from the branch's base commit.
- [x] **No modification to existing production code** — `git diff main --name-status` shows 50 files changed; 48 are new files under `youtube/v2/`, `web/lib/pipeline/v2/`, `web/components/dashboard/v2/`, `tests/v2/`, `docs/v2/`; the remaining 2 (`requirements.txt`, `web/package.json`) are purely additive (new lines only, confirmed via `git diff`).
- [x] **No secrets committed** — diff scanned for OpenAI/Google/Slack key-shape patterns (`sk-`, `GOCSPX-`, `AIza`, `xox[baprs]-`); zero matches.
- [x] **No credential rotation performed** — [SECURITY_ROTATION_CHECKLIST.md](SECURITY_ROTATION_CHECKLIST.md) is a checklist for a human to execute, nothing in this PR touches Google Cloud Console or GitHub Secrets.
- [x] **Cadence not increased** — `TWO_UPLOADS_PER_DAY` defaults `false` (tested, `tests/v2/test_flags.py`).
- [x] **Human approval not disabled** — `HUMAN_APPROVAL_REQUIRED` defaults `true` (tested).
- [x] **No production PR opened** — this branch has not been pushed or opened as a PR against `main`.
- [x] **No channel-scoring cross-contamination** — `youtube/v2/topics.py` and `youtube/v2/experiments.py` both take per-channel weight profiles/baselines; tested directly with real-shaped audit data (Finance ~2.4 avg views vs Luxury ~143.4) proving the same raw value scores oppositely per channel.
- [x] **Luxury not overhauled** — [CHANNEL_STRATEGIES.md](CHANNEL_STRATEGIES.md)'s Luxury section explicitly preserves existing pacing/format; only the confirmed "$50k hotel room" repetition gets a cooldown.

## Tests

- [x] Python: **189/189 passing** (`python -m pytest tests/v2/`), covering schema/storage, analytics truth-states, topic scoring/cooldowns, evidence validation (real arithmetic), visual duplicate detection (real perceptual hashing), quality gate (21 scenarios), experiments (real two-sample z-test), providers, cost model, feature flags, and full end-to-end DRY_RUN (9 videos).
- [ ] **TypeScript: written but not executed.** `web/lib/pipeline/v2/__tests__/*.test.ts` (18 test cases across schema parity and label formatting) could not be run in this session — the machine's global npm installation is broken (`MODULE_NOT_FOUND` on an internal npm module, confirmed unrelated to this repo via `npm --version` / `npm cache verify` both failing identically). `package.json`/`vitest.config.ts` are correctly wired for `npm test` to run them once npm is repaired locally or in CI. **This must be run and confirmed green before Stage A rollout.**
- [x] Real, non-mocked-math validation: `compound_growth(100, 0.07, 20)` checked against the standard textbook figure (~$52,093); `loan_payment(300_000, 0.06, 30)` checked against the standard mortgage-calculator figure (~$1,798.65).
- [x] Real image data: perceptual-hash tests generate actual PIL images and hash them, not synthetic pixel arrays.

## Dry-run validation

- [x] 3 Finance + 3 Tech + 3 Luxury videos generated via `youtube/v2/dry_run.py` (stub content, no live API calls) — all 9 passed the Quality Gate. Results: [`docs/v2/dry_run_results.json`](dry_run_results.json), automated as `tests/v2/test_dry_run.py` (9 tests, all passing).
- [x] Finance calculations verified against real computed values, not asserted.
- [x] Tech demonstration requirements attached to every video.
- [x] Luxury claims sourced.
- [x] Channels resolve to visually distinct default media types (Finance: motion_graphic, Tech: screen_recording, Luxury: licensed_stock).

## Not yet done — explicit blockers before Stage A

1. **Run the TypeScript test suite** once npm is functional (see above) — `cd web && npm install && npm test`.
2. **CANARY mode** — a single real video through a real provider (OpenAI, already funded) to a real (test/unlisted) YouTube upload, explicitly triggered by a human — not built in this PR; see [MIGRATION_PLAN.md](MIGRATION_PLAN.md). Needed to prove the `OpenAIScriptProvider`/`ElevenLabsOrGTTSVoiceProvider` wrappers work against the real APIs, not just the stub content this session validated.
3. **YouTube OAuth rotation** ([SECURITY_ROTATION_CHECKLIST.md](SECURITY_ROTATION_CHECKLIST.md)) — human-executed, not done, not blocking V2 code merge but should happen before Stage A goes live with real credentials.
4. **`upload_youtube.py` idempotency integration** — the idempotent-upload check (verify `VideoRecord.youtube_video_id` before uploading) is specified but not yet wired into the actual upload call path, since that would touch the live `upload_youtube.py` this PR deliberately left unmodified.
5. **Data backfill script** (optional) — `youtube/v2/backfill.py` to populate `VideoRecord`s from the historical `pipeline_log.jsonl` for dashboard continuity; not required for V2 to function, only for the Content Queue view to show pre-V2 history.

## Sign-off gate
Stage A (per [V2_SYSTEM_DESIGN.md](V2_SYSTEM_DESIGN.md#cadence-rollout)) should not begin until items 1-3 above are complete, in addition to the guardrail/test checklist above.
