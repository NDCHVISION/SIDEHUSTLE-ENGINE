# TypeScript CI

Phase 8 of the integration/parity pass. New workflow: [`.github/workflows/web_v2_ci.yml`](../../.github/workflows/web_v2_ci.yml).

## Why this exists
Local `npm install`/`npm test` in this development environment is genuinely broken — not a project configuration issue, a corrupted global npm installation:
```
npm error code MODULE_NOT_FOUND
npm error path ...\npm\node_modules\@npmcli\installed-package-contents\package.json
npm error Cannot find module '...\@npmcli\installed-package-contents\lib\index.js'
```
Confirmed by a direct `npx vitest run` attempt against `web/lib/pipeline/v2/__tests__/schema.test.ts` (Phase 2 of this pass) failing on the same error before vitest itself ever runs — `node_modules/` was never successfully installed. This means every TypeScript file and test added or modified across this whole effort (`web/lib/pipeline/v2/schema.ts`'s full record-type mirror, its parity tests, `web/lib/pipeline/v2/__tests__/labels.test.ts`, etc.) has only ever been verified by manual review, never by actual execution, in this environment.

## What the workflow does
`web_v2_ci.yml` runs on a clean GitHub-hosted Ubuntu runner (unaffected by whatever's broken locally):
1. `npm ci` inside `web/` — a clean install matching `web/package-lock.json` exactly (not `npm install`, which can silently drift the lockfile).
2. `npm run lint` — the project's existing ESLint flat config (`web/eslint.config.mjs`).
3. `npm test` — `vitest run`, including every test in `web/lib/pipeline/v2/__tests__/`.
4. `npm run build` — `next build`, with no Upstash env vars set on purpose (`web/lib/pipeline/kv.ts`'s `getRedis()` returns `null` immediately when unset, and every read helper short-circuits to an empty/null result — build succeeds with zero credentials and no network call to a placeholder host).

## Triggers
`workflow_dispatch` (manual), plus `push` to `feat/ndch-media-engine-v2` and `pull_request`, both scoped to `paths: web/**`. Does not touch, modify, or interact with `daily_upload.yml` or any other existing workflow — purely additive, read-only `permissions: contents: read`, no deploy step.

## Status as of this pass
Not yet triggered — this document records the workflow's existence and intent; the actual green/red CI run against the newly-added TS record-type mirrors and their parity tests is the next step to close the loop this doc's "Status" section describes, and should be the first thing checked once this branch is pushed.
