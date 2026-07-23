# Rollback Plan

## Because nothing in `main`'s existing code was modified, rollback is trivial by construction

Every file changed on `feat/ndch-media-engine-v2` is either (a) a new file under `youtube/v2/`, `web/lib/pipeline/v2/`, `web/components/dashboard/v2/`, `tests/v2/`, or `docs/v2/`, or (b) an additive change to `requirements.txt`/`requirements-dev.txt`/`web/package.json` (new dependency lines, nothing removed or changed). Confirmed by the commit-by-commit diffs in [IMPLEMENTATION_REPORT.md](IMPLEMENTATION_REPORT.md).

## Rollback levels

**Level 0 — do nothing.** Since every V2 flag defaults to `false`/current-behavior ([MIGRATION_PLAN.md](MIGRATION_PLAN.md)), merging this branch with no env var changes leaves production behavior identical to today. This is not a hypothetical — it's the actual verified state of every flag's default.

**Level 1 — flip flags back off.** If a V2 flag was enabled in a specific environment and needs to be reverted, set it to `false` (or unset it) — no code change, no redeploy of anything but env config. Takes effect on the next pipeline run / next dashboard request.

**Level 2 — revert the branch merge.** `git revert -m 1 <merge-commit-sha>` (once merged) or simply don't merge `feat/ndch-media-engine-v2` at all — `main` is unaffected either way, confirmed by `git log main -1` showing no commits from this branch.

**Level 3 — full branch deletion.** `git branch -D feat/ndch-media-engine-v2` (local) / delete on GitHub — since nothing was merged to `main` and nothing outside this branch depends on `youtube/v2/`'s existence (it's never imported by any file outside itself and the new tests), this is a clean, complete removal.

## What rollback does NOT need to touch
- YouTube OAuth credentials — rotation ([SECURITY_ROTATION_CHECKLIST.md](SECURITY_ROTATION_CHECKLIST.md)) is independent of V2 and should not be rolled back even if V2 code is.
- Upstash Redis data — V2's `RedisStorageAdapter` writes to a new `v2:*` key namespace (documented in [DATA_MODEL.md](DATA_MODEL.md)); it never touches the existing `channel:last:*`, `pipeline:runs`, `pipeline:ab_tests`, or `earnings:latest` keys the current dashboard reads. Rolling back V2 leaves those keys and the current dashboard's behavior completely unaffected.
- `pipeline_log.jsonl` / `pending_ab_tests.json` — untouched by this PR; the existing `daily_upload.yml` commit-logs job continues writing them exactly as before.

## Verification after rollback
1. `git log main -1` still shows the pre-V2 commit as HEAD (or the merge-revert commit, never a V2 commit).
2. `python youtube/pipeline.py --channel finance` (the existing entry point) runs unchanged — nothing in `youtube/v2/` is imported by it.
3. Vercel dashboard renders identically — `web/app/dashboard/page.tsx` still imports only from `@/lib/pipeline` (the original `index.ts`/`kv.ts`/`schema.ts`), not `@/lib/pipeline/v2`.
