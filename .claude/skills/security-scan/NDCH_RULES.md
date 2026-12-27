# security-scan in SIDEHUSTLE-ENGINE: NDCH rules

Read this before the upstream instructions. Where they differ, this file wins.

- **Pin the version.** Run `npx --yes ecc-agentshield@1.6.0 scan --path .claude`. Never `npm install -g`, never an unpinned `npx ecc-agentshield`.
- **Scan `.claude/` only.** It checks Claude config, not Python or workflows; use `engine-verify` for those.
- **No `--fix` without the owner's yes.**
- Baseline on 2026-12-26 is in `.claude/ecc/SOURCE.md`. A new finding on a PR is something to explain in the PR.
