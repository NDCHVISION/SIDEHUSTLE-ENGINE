# Manual Review — System Explanation Bank-Interest Pilot v1

**Full report:** `docs/v2/proof_engine/BANK_INTEREST_PILOT_CORRECTION_REPORT.md` and `docs/v2/proof_engine/CLAIM_CONTROL_AND_FAST_VALIDATION.md` (this file is the condensed, artifact-folder copy — see those for full detail).

**Video ID:** `vid_7e505492c31b` · **Run:** [`v2_live_generation.yml` #29892717948](https://github.com/NDCHVISION/SIDEHUSTLE-ENGINE/actions/runs/29892717948) · **Classification: SYSTEM_EXPLANATION_V1_LOCK_CANDIDATE**

(Round 1 video `vid_f83b187243e7` #29788448158 and round 2 video `vid_02d8b9945693` #29853047088 remain referenced in the full report for history — this file reflects the final, round-3 state.)

## rendered_video.mp4 is intentionally NOT committed to this repository

**Reason:** it is a generated, reproducible artifact (~7MB), not source — committing binary video files to git history bloats the repository permanently with no meaningful diff value, and this repo has no LFS configured.

- **SHA-256 checksum:** `7309b5c044ed71390e515aff024d3bff3dac86dc6f77429183178416a2ee6429`
- **Durable copy:** the source GitHub Actions run's own `live-review-finance-29892717948` artifact (30-day retention, private to the repo) at the run URL above.
- **Render cost:** $0.0755 · **Render time:** 760.13s (~12.7 min) · **Video duration:** 36.77s.

## What changed this round: locked claim control

The prior two rounds each found a new LLM paraphrase evading an expanding prohibited-phrase pattern list. This round replaced that reactive approach with structural claim control (`youtube/v2/claim_control.py`): the four highest-risk sentences (mechanism, rate statement, illustrative arithmetic, profit qualification) are now **fixed text, assembled verbatim, never rewritten by an LLM.**

## Final script — verified

```
Your bank may pay you one rate while charging someone else a much higher one. Here's how that actually works. Deposits are one source of bank funding. Banks also rely on capital and other funding, and lending occurs under liquidity, regulatory, and risk constraints. The rates tell the real story. Banks may pay depositors one interest rate while charging borrowers a higher rate. Here's a simplified example. In this simplified example, the difference is about four hundred ninety dollars in gross interest spread. That spread is not pure profit. Operating costs and loan losses still reduce it. That gap is one of the systems behind banking. Follow NDCH Finance for the systems behind money and wealth.
```

Verified programmatically (not just by eye): all four locked blocks (mechanism, rate statement, example, qualification) appear **verbatim**; `extract_direct_transfer_claim_hits()` and `extract_prohibited_claim_hits()` both return **zero hits** against the full script.

**Observation (not blocking):** the six free fields (hook, three transitions, implication, brand close) all match the deterministic safe-fallback text exactly, rather than genuine varied LLM output — meaning the real GPT-4o call's response this render didn't parse into the expected labeled format, and the system correctly degraded to the pre-approved fallback rather than risk anything unsafe. This is the fallback mechanism working exactly as designed under real conditions, but it also means the "varied free-text" aspect of the system hasn't yet been proven working with a genuinely parsed LLM response in production — worth investigating in a future pass (possibly a prompt-format issue specific to how gpt-4o responded this time), but it does not affect this render's factual correctness in any way, since the fallback text is itself pre-approved and safe.

## 12-point manual checklist — all pass

1. **Locked mechanism wording present verbatim** — confirmed programmatically and in extracted frames.
2. **No direct deposit-to-loan implication** — zero hits from `extract_direct_transfer_claim_hits()`.
3. **No "of that" anaphoric claim** — covered by the same zero-hits check (pattern specifically targets this).
4. **Gross interest spread not described as net profit** — script explicitly states "not pure profit... operating costs and loan losses still reduce it."
5. **Arithmetic correct** — $10,000 × 0.5% = $50, $9,000 × 6% = $540, spread ≈ $490, all confirmed in the payoff graphic frame.
6. **Example labeled simplified** — locked text explicitly says "In this simplified example."
7. **Designed explanation graphic present, no external footage** — confirmed at the qualification-scene frame: "GROSS SPREAD ABOUT $490 → MINUS OPERATING COSTS" on a solid dark background, no footage.
8. **No text-bearing external footage anywhere** — all atmospheric backgrounds across every scene are clocks, window light, and glass-building/sky shots; no visible writing in any frame inspected.
9. **Captions don't compete with proof graphics** — confirmed clean separation across all inspected frames.
10. **Captions stop before the end card** — confirmed.
11. **End card clean** — "NDCH Finance / the systems behind money and wealth," no competing caption.
12. **No affiliate or referral content** — confirmed.

## Upstream gates (all passed before this render was authorized)

- Script-only stress test: **25/25** variants passed, locked-block integrity held, all 9 required prohibited examples caught, all 4 required safe examples clean.
- Static storyboard: passed, 13.7s.
- Low-resolution preview: passed (took 37.2 min against a 5-10 min target — reported honestly).
- Fast gate: 113 tests, 0.27s.
- Integration gate: 4 tests, ~3.3 min.
- Full regression: **925 passed, 0 failed**, 46 min.

## Classification: SYSTEM_EXPLANATION_V1_LOCK_CANDIDATE

Every criterion the mission specified for this classification is met: 25/25 script variants comply, locked blocks remain unchanged, storyboard passes, low-resolution preview passes, this final render passes manual inspection on all 12 points, all relevant tests pass, full regression passes, no misleading narration remains, and no text-bearing footage remains.
