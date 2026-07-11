# Security Rotation Checklist

No credentials were rotated, printed, or exposed in producing this checklist. No secret values appear anywhere in this document or repo. This is a checklist for a human with Google Cloud Console / GitHub / provider-dashboard access to execute — not something this session performed.

## 1. Confirmed exposure

`client_secrets.json`, `youtube/token_finance.json`, `youtube/token_tech.json`, `youtube/token_luxury.json` were committed with real values in the repo's "Initial commit" (`1330b3b`). A later commit (`64fce0c`, "security: replace leaked credentials with safe templates") replaced the content on `HEAD` with `YOUR_...` placeholders. **`HEAD` is clean. The original real values remain permanently retrievable from git history** (`git show 1330b3b:<path>`) by anyone with full clone access to this private repo — confirmed structurally in the prior audit session (refresh-token/client-secret prefix shapes matched real Google OAuth credentials, values were not reproduced).

**Does this mean the credentials are "still exposed" right now?** The repo is private (confirmed via `gh api repos/NDCHVISION/SIDEHUSTLE-ENGINE --jq '.private'` → `true`). So there is no active public leak. The risk is: anyone who has ever cloned the repo, or anyone granted collaborator access in the future, can retrieve the original values from history regardless of what `HEAD` looks like today. **Rotation is still the correct move, but this is a "close the door" action, not a "the house is currently on fire" one.**

## 2. Rotation checklist (execute in this order)

- [ ] **1. Google Cloud Console** — for the OAuth client used across all 3 YouTube channels (client ID confirmed present as `YOUTUBE_CLIENT_ID`/`YOUTUBE_CLIENT_SECRET` in GitHub Secrets): generate a new client secret. Old refresh tokens issued under the old secret will stop working once the old secret is revoked — expect all 3 channels' refresh tokens to need regeneration too (see next item).
- [ ] **2. Regenerate refresh tokens** for Finance, Tech, and Luxury channels using `youtube/get_refresh_token.py` against the **new** client credentials. This is the same script that produced the original tokens — confirmed its output path (`youtube/token_{channel}.json`) is correctly gitignored today, so re-running it locally is safe **as long as the resulting commit only stages intentionally-tracked files** (see item 5).
- [ ] **3. Update GitHub Actions secrets** — `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN_FINANCE`, `YOUTUBE_REFRESH_TOKEN_TECH`, `YOUTUBE_REFRESH_TOKEN_LUXURY` — replace with the new values from steps 1-2. Existing secret names are already correct (confirmed via `gh secret list`), this is a value replacement only.
- [ ] **4. Verify the new credentials work** — trigger `daily_upload.yml` manually (`workflow_dispatch`) in `CANARY` mode (see [MIGRATION_PLAN.md](MIGRATION_PLAN.md)) once V2's canary mode exists, or manually test upload against one channel before relying on the new tokens in the daily cron.
- [ ] **5. Decide on git history**: either (a) leave history as-is, accepting that the *old, now-revoked* credentials remain in history (safe once rotated — a revoked credential in history is inert), or (b) purge history with `git filter-repo` if the user wants a clean repo for other reasons (e.g. before ever making the repo public, or before adding new collaborators who shouldn't see even revoked-credential shapes). **Recommendation: (a) is sufficient once rotation is complete** — purging history is disruptive (rewrites every commit hash, breaks any existing clones/forks/PRs) and provides no additional security benefit once the credentials themselves are dead.
- [ ] **6. `ANTHROPIC_API_KEY`** — confirmed unused anywhere in the codebase (Section 1, [CURRENT_SYSTEM_MAP.md](CURRENT_SYSTEM_MAP.md)). Not a leak, but dead weight with real billing exposure if it's a valid, active key sitting unused. Recommend either removing the secret from GitHub or documenting an intended future use — an unused live API key is itself a minor security surface (anyone with Actions-secret read access, e.g. via a compromised workflow, could exfiltrate and use it for unrelated spend).

## 3. Ongoing hygiene going forward
- [ ] Confirm `.gitignore` continues to list all four original filenames (it does, confirmed) — no action needed, just don't remove these entries.
- [ ] `youtube/get_refresh_token.py` and `get_token.py` are both tracked in git but not gitignored themselves (only their *output* is) — confirmed by the prior audit's traceback. This is correct (the scripts contain no secrets, only the tokens they produce do) — no action needed, noted for clarity.
- [ ] No GitHub Actions workflow currently uses a blanket `git add -A`/`git add .` for commits (confirmed: `ab_test_check.yml` and `daily_upload.yml`'s `commit-logs` job both use scoped `git add -f <specific files>`) — this is the correct pattern and should be preserved in any V2 workflow changes. **Do not introduce a blanket `git add` anywhere in V2.**
- [ ] When V2 adds new provider secrets (if any optional providers like Kling/Perplexity are ever actually funded), add them to `config/secrets.example.yaml` as placeholders only, and confirm the real filenames/paths they'd write to (if any) are gitignored before first use — following the exact pattern already established for the YouTube tokens.

## 4. What this session explicitly did NOT do (by design, per guardrails)
- Did not rotate any credential.
- Did not print, log, or reproduce any secret value.
- Did not run `get_refresh_token.py` or any credential-generating script.
- Did not modify `.gitignore`, `config/secrets.example.yaml`, or any GitHub Actions secret.
