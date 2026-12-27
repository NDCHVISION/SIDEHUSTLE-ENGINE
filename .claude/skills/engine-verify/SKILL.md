---
name: engine-verify
description: Run SIDEHUSTLE-ENGINE's pre-PR verification (tests, polish-gate tests, secrets grep, workflow checks, AgentShield, diff review) and write a PASS/FAIL report. Use before opening any PR on the engine, after code changes, or when another session asks for a second check.
license: MIT
metadata:
  origin: Adapted from ECC verification-loop (affaan-m/ECC, MIT). See .claude/ecc/SOURCE.md.
---

# Engine verify

The engine's quality gate for code, run before every PR. It checks the code that makes and gates videos; it does not replace the polish gate on the videos themselves (CLAUDE.md, `youtube/polish_gate.py`). Paste the report into the PR description.

**This repo is public.** Anything committed, including in history, is readable by anyone.

## Phases

Run from the repo root. Stop and fix at the first FAIL.

```bash
pip install -r requirements-dev.txt                                  # if needed
PYTHONPATH=youtube python -m pytest -q --ignore=tests/v2 2>&1 | tail -5   # 1. main suite (~2 min; also runs in CI: tests.yml)
PYTHONPATH=youtube python -m pytest -q tests/test_polish_gate.py tests/test_trial_reels.py   # 2. gate tests, named in CLAUDE.md
```

3. **v2 suite** only if the PR touches `youtube/v2/`, `scripts/` used by v2, or `tests/v2/`: `PYTHONPATH=youtube python -m pytest -q tests/v2` (slow).

4. **Web** only if the PR touches `web/`: the `Web V2 CI` workflow runs lint, test and build; check it is green.

5. **Secrets.** Nothing that looks like a key, token or webhook:

```bash
git grep -nIE '(sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{30,}|github_pat_|AKIA[0-9A-Z]{16}|1//0[A-Za-z0-9_-]{20,}|discord(app)?\.com/api/webhooks/[0-9]+/|EAA[A-Za-z0-9]{40,}|-----BEGIN [A-Z ]*PRIVATE KEY)' -- ':!.claude/skills/engine-verify/SKILL.md'
```

Any hit is a FAIL. Rotate the credential first (YouTube OAuth, Instagram, ElevenLabs, Discord webhook…); deleting the line does not un-leak it in a public repo.

6. **Polish gate untouched.** If the diff touches `polish_gate.py`, `final_qa.py`, `cross_channel.py` or `POLISH_GATE` anywhere, confirm no threshold was loosened and no hold became a note. Loosening needs the owner's written OK (CLAUDE.md).

7. **Workflows.** If the PR touches `.github/workflows/`: pass `inputs.*` and `github.event.*` to shell through `env:`, never as `${{ }}` inside `run:`; every workflow keeps a `permissions:` block with the least it needs; uploads stay private where CLAUDE.md says so. Run `actionlint` if available.

8. **Claude config.** If the PR touches `.claude/`, run the `security-scan` skill on `.claude/` only.

9. **Diff.** `git diff --stat origin/main...HEAD`: no unintended files, no media over 50 MB, no B line material (that lives in the private NDCH-B-LINE repo), `docs/YOUTUBE_SCHEDULE.md` and other generated docs not hand-edited.

10. **Review agents.** Run `python-reviewer` and `silent-failure-hunter` on the diff when it touches `.py`; add `security-reviewer` for workflows, tokens or uploads. Findings are suggestions: fix what is real, say in the PR what you rejected and why.

## Report

```
ENGINE VERIFY
=============
Main tests:  PASS/FAIL (passed/total)
Gate tests:  PASS/FAIL
v2 / web:    PASS/FAIL/NOT APPLICABLE
Secrets:     PASS/FAIL
Gate rules:  UNCHANGED / CHANGED (owner OK: link)
Workflows:   PASS/FAIL/NOT APPLICABLE
Config:      PASS/FAIL/NOT APPLICABLE
Diff:        N files; large media: none; generated docs: untouched
Agents:      findings fixed / rejected (one line each)
Overall:     READY / NOT READY for review
```
