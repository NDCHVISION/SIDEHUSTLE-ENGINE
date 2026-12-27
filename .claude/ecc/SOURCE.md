# Source: ECC review setup

- Upstream: https://github.com/affaan-m/ECC
- Commit: `4adeee6732a12d1540f49a4d50a38ce8c97f9a53` (same pin as DreamForge, PR #432 there)
- Licence: MIT (see `LICENSE` in this folder).
- Same trimmed set as DreamForge, with the Python reviewer in place of the TypeScript one.

## What was taken (copied, not installed)

| Piece | Where | Change from upstream |
| --- | --- | --- |
| `code-reviewer`, `python-reviewer`, `security-reviewer`, `build-error-resolver` | `.claude/agents/` | `description` narrowed so they run once before a PR, not after every edit ("MUST BE USED" removed) |
| `silent-failure-hunter` | `.claude/agents/` | none |
| `security-scan` (AgentShield) | `.claude/skills/security-scan/` | NDCH_RULES.md added: version pin, `.claude/`-only scope |
| `verification-loop` | `.claude/skills/engine-verify/` | rewritten for this engine's tests, polish gate and public-repo rules |

## What was left out, and why

- **The plugin and `npx ecc-universal` installer** (72 agents, 328 skills, 99 commands): mostly other stacks, would clutter every session and could clash with CLAUDE.md.
- **Hooks**: they run on every tool call or session end; the engine needs none.
- **Publishing and video skills** (`short-video-distribution`, `social-publisher`, `crosspost`, `video-editing`): the engine already has its own pipeline, polish gate and Trial Reels flow.
- **`/astra-review`** (sends diffs to OpenAI) and **`multi-*`** commands: not wanted.

## Review at pin time

The five agent files were read in full (`python-reviewer.md` added 2026-12-26): review instructions plus a "prompt defence baseline", no network calls, no telemetry, no hidden characters. AgentShield 1.6.0 on `.claude/` (2026-12-26): grade A (99/100); the one medium is a size flag on `code-reviewer.md` (long file), read in full and cleared. Re-check before moving either pin.
