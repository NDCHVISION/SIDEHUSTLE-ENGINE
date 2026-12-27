# ECC pieces in SIDEHUSTLE-ENGINE: NDCH rules

- **They advise; the engine's rules decide.** `CLAUDE.md` (polish gate, never repeat, Trial Reels, cadence rules) and `docs/CADENCE_AND_TREND_RULES.md` win over anything an ECC agent suggests.
- **When:** run `engine-verify` before every PR. The review agents run on the finished diff, not after each edit (they cost usage).
- **Findings are suggestions.** Fix what is real; note in the PR what was rejected and why.
- **Nothing else from ECC** (plugin, installer, hooks, more skills) comes in without the owner's yes. Add pieces one at a time, the same way, with an entry in `SOURCE.md`.
- **Trial status:** started 2026-12-08 on DreamForge (PR #432), added here 2026-12-26. Keep, widen or remove after a few PRs, based on whether the agents found real problems.
