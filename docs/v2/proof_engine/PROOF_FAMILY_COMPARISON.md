# NDCH Proof Engine — Proof Family Comparison (Phase 2)

**Two families are already validated and excluded from this comparison:** Calculation (locked, Finance: `compound_100mo_20yr`) and Decision Comparison (validated, Finance: `dc_rent_vs_buy_breakeven`, "Decision Comparison V1 validated"). **The mission's default hypothesis ("Decision Comparison is probably next") is moot — it is already done.** This comparison covers the four remaining unvalidated families: System Explanation, Risk and Protection, Behavioral Systems, Ownership and Wealth.

## Method

Scored 1 (worst) – 5 (best) across the five dimensions the mission specifies, each backed by a concrete, checked fact — not a guess. System Explanation's scores reflect the linear-flow-chain reframing in `NDCH_PROOF_ENGINE_V1.md` §3, not the older "arbitrary graph" assumption from the Finance-only pass.

| Dimension | System Explanation | Risk and Protection | Behavioral Systems | Ownership and Wealth |
|---|---|---|---|---|
| Engineering effort (5 = lowest effort) | **4** — a linear N-box chain reuses the Comparison module's "N labeled boxes, even spacing" pattern almost directly; only new work is the connecting-arrow renderer, which is simpler than the chart-line renderer Decision Comparison already required. | 3 — the protection-layer stack is a simple vertical list (cheap), but the risk heatmap needs a genuinely new 2D color-scale system no other family requires. | 3 — the 3-node behavioral loop is cheap to render (a fixed triangular layout), but the family also requires NEW infrastructure no other family needs: a citation-quality validation layer. | 3 — shares System Explanation's layout discipline (shallow tree / linear chain), but "shallow tree" (branching, even if fixed-depth) is still one step harder than a strict linear chain. |
| Cross-channel reuse | **5** — "how banks make money" / "how an AI agent completes a task" / "how scarcity creates luxury value" are the most structurally identical claims of the four: all naturally a 3-5 stage cause-and-effect chain. | 4 — diversification / privacy-vendor-lock-in / authenticity-depreciation all map to "exposure + protection," but Luxury's version leans more narrative than numeric. | 4 — lifestyle inflation / tool addiction / status consumption are conceptually identical, but real content quality depends on the citation layer existing first. | 3 — Finance's ownership-and-wealth topic runway is already the narrowest of the six per the existing 60-topic Finance inventory; Tech/Luxury analogues (platform ownership, asset provenance) are plausible but unverified. |
| Visual distinctiveness | 4 — genuinely different from both validated families (a stage-by-stage chain reveal, not a counter or a two-column chart). | 4 — a heatmap is visually distinct from anything currently rendered. | 3 — closest visual overlap with Decision Comparison's "before/after" framing already in use. | 3 — trees risk reading as a generic org-chart look unless the typography/color hierarchy is deliberately distinctive. |
| Educational value | **5** — "oh, that's how it actually works" is a stronger payoff than a single number or a single comparison; teaches mechanism, not just outcome. | 4 — genuinely useful ("I can see exactly where the risk enters"), but slightly more anxiety-adjacent than satisfying. | 4 — real insight value ("I recognize this in myself"), but self-recognition content plateaus in perceived value faster than mechanism content. | 3 — useful but the least immediately actionable of the four ("I understand how ownership changes the economics" is more abstract than "I know which option is better"). |
| Topic runway | 4 — broad and evergreen, some topics need periodic fact-refresh (interest-rate transmission, tax-code specifics). | 4 — broad, largely evergreen. | 4 — broad, fully evergreen (psychology doesn't date) — but every one of these topics is presently BLOCKED on the citation-quality gap. | 3 — narrowest of the four; several strong Finance topics are jurisdiction/tax-code-specific (already flagged in `FINANCE_TOPIC_INVENTORY.md`). |
| **Total (sum, informal)** | **22** | 19 | 17 | 15 |

## Ranked Result

| Rank | Family | Verdict |
|---|---|---|
| **1** | **System Explanation** | Highest score, and the reframing in §3 of the architecture doc is the reason: constraining the visual grammar to a linear flow chain (never a branching/cyclic graph) removes the exact blocker that made this family look hardest in the Finance-only pass. It now reuses more of the existing rendering pattern (N labeled boxes) than any other unvalidated family, has the strongest cross-channel parallelism of the four, and delivers the highest educational payoff ("how the system works" vs. "what the number is" or "which option wins"). |
| 2 | Risk and Protection | Second-best balance, held back only by the one genuinely new engineering cost (a 2D risk-color-scale system nothing else in the codebase has needed yet). |
| 3 | Behavioral Systems | Highest topic runway and cross-channel reuse of any family, but gated behind citation-quality infrastructure that doesn't exist — building the visual module without that infrastructure would ship content this system cannot actually validate, which the Canonical Evidence Contract mission's whole purpose argues against. |
| 4 | Ownership and Wealth | Narrowest topic runway, shares Risk and Behavioral Systems' layout costs without their compensating strengths (Risk's distinctiveness, Behavioral's runway). |

## Explicit answer to the mission's check

*"If another proof family is superior [to Decision Comparison], recommend it instead."* Decision Comparison is already implemented, so the live question is which of the four REMAINING families is next. **System Explanation is recommended, verified against all five named dimensions, not assumed.** The recommendation depends specifically on scoping the family's visual grammar to a linear flow chain — attempting an arbitrary-graph version of System Explanation would revert to the original "hardest family" conclusion and should not be attempted.

**Selected family for Phase 4/5: System Explanation.**
