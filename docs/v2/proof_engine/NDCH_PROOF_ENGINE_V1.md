# NDCH Proof Engine V1 — System Architecture

**This document reframes what was previously described as "the NDCH Finance system" as what it actually is: one implementation of a channel-agnostic Proof Engine.** Finance is the first validated *editorial layer* over that engine, not the engine itself. Nothing in the Media Engine's rendering core needed to change to support this reframing — the grounding evidence for that claim is in §1.

## 0. Why this reframe is accurate, not aspirational

Before writing a new hierarchy, the actual repository was checked for channel-coupling at each layer. Findings:

| Layer | File | Channel-coupled? | Evidence |
|---|---|---|---|
| Compositor | `compositor.py` | **No** | Zero `channel ==` branches anywhere in the file. `RenderScene`, `render_scene_aware_video()`, `analyze_scene_fulfillment()` operate on scene/asset data only. |
| Captions | `captions.py` | **No** | Zero channel references. Caption-safe-zone logic, chunking, and layout are purely a function of text/timing/frame geometry. |
| Quality Gate | `quality_gate.py` | **Parametrized, not coupled** | `CHANNEL_MIN_SCENES`, `CHANNEL_MIN_HOOK_SCORE` are dicts keyed by channel (trivially extensible); exactly one check (`_check_tech_demonstration_has_screen_recording`) is channel-specific, and it explicitly no-ops for every other channel. |
| Visual sourcing | `visual.py` | **Parametrized, not coupled** | `CHANNEL_ALLOWED_MEDIA` already declares a distinct allowed-media-type list per channel (Finance: motion_graphic-first; Tech: screen_recording-first; Luxury: licensed_stock/ai_video-first) — this is the exact "channel determines expression, not architecture" principle already implemented. |
| Topic scoring | `topics.py` | **Parametrized, not coupled** | `DEFAULT_WEIGHTS` is a dict of per-channel dimension weights over the same `TopicCandidate` schema — no channel-specific code path, just different weights. |
| Evidence contract | `canonical_evidence.py` | **Currently Finance-only by content, not by design** | `CanonicalEvidenceContract`, `check_script_evidence_alignment()`, `check_cross_modal_evidence_alignment()` take a `channel` field and operate on generic numeric/claim extraction — nothing in the claim-extraction or alignment logic assumes Finance. Only `build_canonical_evidence_contract()`'s topic-specific branches are Finance-only today, because only Finance topics have been built. |
| Graphics rendering | `finance_graphics.py` | **Yes, by name and content** | This is the one real gap: the module name and its topic-spec functions are Finance-specific. The *technique* (PIL-frames-then-ffmpeg) is channel-agnostic; the *content* (compound-interest counters, rent-vs-buy comparison) is not. |

**Conclusion:** the Media Engine's core (compositor, captions, quality gate, topic scoring, evidence contract) was already built channel-agnostic, evidently by design (dict-keyed-by-channel is a deliberate, recurring pattern, not an accident). The only place channel-coupling actually exists is in the graphics-rendering layer's *content*, which is precisely what Proof Families and Visual Modules exist to generalize. **This mission does not require redesigning anything already built — it requires naming and extending what's already there.**

## 1. The corrected hierarchy

```
NDCH Media Engine                  (compositor, captions, evidence contract, quality gate — channel-agnostic, already built)
  └─ NDCH Proof Engine             (this document — proof families, visual modules, scene grammars)
       └─ Proof Family             (Calculation, Decision Comparison, System Explanation, Risk & Protection,
                                     Behavioral Systems, Ownership & Wealth)
            └─ Reusable Visual Modules   (Counter, Comparison, Timeline, Flow, Ownership Tree, ... — see
                                           UNIVERSAL_VISUAL_MODULES.md)
                 └─ Scene Grammar          (the ordered beat sequence a proof family uses — hook/proof/reset/
                                            explanation/payoff/brand_close, with which module fills "proof")
                      └─ Channel Styling    (Finance/Tech/Luxury: query pools, color emphasis, narration voice —
                                             editorial expression, never new rendering logic)
                           └─ Topic          (a specific claim within a channel, e.g. "rent vs buy" under Finance)
                                └─ Render Pipeline  (script -> voice -> footage/graphics -> compositor)
                                     └─ Quality Gate  (channel-agnostic core checks + family-specific checks)
                                          └─ Analytics & Learning
```

**This explicitly replaces** the old mental model (`Finance → Tech → Luxury`, each with its own pipeline) with the correct one: **one pipeline, three editorial skins.** The channel never determines *how a claim is taught* (that's the proof family's job) — it only determines *how it looks and sounds* (query pools, color emphasis, voice).

## 2. The Six Proof Families

Each family below is specified with all 13 required fields. Implementation status reflects real code, not intent.

### 2.1 Calculation

- **Purpose:** teach a specific computed number and how it was reached.
- **Audience value:** "I now know the real number, not an estimate."
- **Topic runway:** broad, evergreen across all three channels (any domain with a formula).
- **Engineering requirements:** a deterministic calculator function (`evidence.py`) + a counter/equation-reveal renderer. Already built.
- **Visual grammar:** a single dominant number, revealed in stages (inputs settle, then the derived value fades in last).
- **Proof mechanisms:** counters, running totals, contribution-vs-growth splits.
- **Scene grammar:** hook (stacked numeric reveal) → proof (equation reveal) → reset → explanation → payoff (escalating reveal) → brand close.
- **Visual modules:** Counter, Cost Accumulation, Break-Even (when the calculation has a threshold), Attention Reset, Brand Close.
- **Quality Gates:** `final_equation_matches_canonical_source` (contributions + growth = balance, exactly).
- **Analytics requirements:** completion rate vs. proof-scene duration (does the reveal hold long enough to register).
- **Automation complexity:** Low — the calculator is pure arithmetic, and the counter renderer is parametric over any (start, end, label) triple.
- **Estimated rendering cost:** ~$0.05-0.08/video (matches the validated Finance implementation).
- **Cross-channel transferability:** **High.** Finance (compound interest), Tech (GPU throughput over a training run), Luxury (true cost-per-wear/cost-per-use of an asset) are all "a number that changes over a stated interval, reached by a stated formula" — identical visual grammar, only the formula and labels change.
- **Status: implemented and locked (Finance: `compound_100mo_20yr`).**

### 2.2 Decision Comparison

- **Purpose:** teach which of two options wins, and under what condition.
- **Audience value:** "I know which option is better for my situation, not just in general."
- **Topic runway:** broad, evergreen (any "A vs B" claim with a crossover).
- **Engineering requirements:** a two-series cumulative-cost simulator + comparison-panel/line-chart/break-even renderer. Already built.
- **Visual grammar:** two-column headline totals, then a two-line chart sweeping in, then a break-even marker at the real crossover (if one exists).
- **Proof mechanisms:** side-by-side totals, cumulative cost lines, break-even point, criteria matrix (for non-numeric comparisons).
- **Scene grammar:** hook (states the tension) → proof (comparison panel + cost line + break-even marker) → reset → explanation → payoff (restates the "better when" conclusion) → brand close.
- **Visual modules:** Comparison, Timeline (as the cost-line), Break-Even, Criteria Matrix, Attention Reset, Brand Close.
- **Quality Gates:** `comparison_winner_matches_canonical_source`, `breakeven_marker_matches_canonical_source`.
- **Analytics requirements:** which "side" (A vs B) viewers self-report agreeing with post-hoc (via comments/completion) — a future analytics hook, not yet built.
- **Automation complexity:** Medium — the simulator needs a genuine opportunity-cost model (the rent-vs-buy pilot's real fix was crediting the renter with investing their unspent down payment) to avoid a naive, wrong answer.
- **Estimated rendering cost:** ~$0.05-0.08/video (matches the validated Finance implementation).
- **Cross-channel transferability:** **High.** Finance (rent vs buy), Tech (local AI vs SaaS subscription cost over N months), Luxury (lease vs own over N years of use) are all "two cumulative-cost paths that cross at a specific point" — identical visual grammar.
- **Status: implemented and validated (Finance: `dc_rent_vs_buy_breakeven`, Decision Comparison V1 validated).**

### 2.3 System Explanation

- **Purpose:** teach *how* a system works, mechanically — not just what number it produces.
- **Audience value:** "Oh, that's how the system actually works."
- **Topic runway:** broad, evergreen (any "how X works" claim with 3-5 identifiable stages).
- **Engineering requirements:** **scoped deliberately to a LINEAR FLOW CHAIN, not an arbitrary graph** (see §3 for why). A chain of 3-5 labeled stages connected by directional arrows, laid out in one row or column with even spacing — this needs no real graph-layout engine, since a straight chain has no branching/crossing edges to resolve. Not yet built.
- **Visual grammar:** N boxes in a single row/column, connected by arrows, revealed left-to-right (or top-to-bottom) in sequence.
- **Proof mechanisms:** flow diagrams (linear only), input→process→output framing, money/data-flow chains.
- **Scene grammar:** hook (names the mechanism) → proof (flow chain reveal, stage by stage) → reset → explanation → payoff (restates the mechanism in one sentence) → brand close.
- **Visual modules:** Flow (chain-constrained), Timeline (for stages with a real time dimension), Attention Reset, Brand Close.
- **Quality Gates:** a new `flow_chain_stage_count_matches_canonical_source` check (the number of stages shown must match the number of real, cited stages — no invented intermediate steps) + the existing evidence-contract checks (script/graphics agreement).
- **Analytics requirements:** stage-level drop-off (does the reel lose viewers at stage 2 of 4, suggesting a pacing problem).
- **Automation complexity:** Medium — building the linear-chain renderer is new work, but the constrained (non-branching) shape keeps it parametric, unlike a general graph layout.
- **Estimated rendering cost:** ~$0.05-0.08/video (same technique family as Calculation/Decision Comparison).
- **Cross-channel transferability:** **High, and arguably the highest conceptual parallelism of the three unvalidated families** — "how banks make money," "how an AI agent completes a task," and "how scarcity creates luxury value" are all naturally told as a 3-5 stage linear chain.
- **Status: documented, not yet implemented.**

### 2.4 Risk and Protection

- **Purpose:** teach where a risk enters a system and what contains it.
- **Audience value:** "I can see exactly where the risk enters and how it's controlled."
- **Topic runway:** broad, evergreen.
- **Engineering requirements:** a risk heatmap (2D probability × impact grid) + a protection-layer stack renderer. Needs a new color-scale system (beyond the locked Telemetry Gold/Bone White/Crimson palette) to encode risk intensity. Not yet built.
- **Visual grammar:** a heatmap cell highlighting where a specific risk sits, or a vertical stack of protection layers with one highlighted as "where you are now."
- **Proof mechanisms:** exposure maps, protection stacks, downside boundaries.
- **Scene grammar:** hook → proof (heatmap or stack reveal) → reset → explanation → payoff → brand close.
- **Visual modules:** Risk Map, Protection Stack, Attention Reset, Brand Close.
- **Quality Gates:** an overclaim check specific to risk language (no "this eliminates the risk" absolute claims — only "reduces" claims with a stated boundary).
- **Analytics requirements:** none beyond the standard set.
- **Automation complexity:** Medium — the heatmap needs a genuinely new color-scale design, the one real new engineering cost.
- **Estimated rendering cost:** ~$0.05-0.08/video.
- **Cross-channel transferability:** **Medium-High.** Finance (diversification), Tech (privacy/vendor lock-in), Luxury (authenticity/depreciation risk) all map to "exposure map + protection stack," but the heatmap's color-scale work is a one-time cost this family pays that others don't.
- **Status: documented, not yet implemented.**

### 2.5 Behavioral Systems

- **Purpose:** teach why people (including the viewer) behave a certain way.
- **Audience value:** "I recognize why people make this mistake, including me."
- **Topic runway:** broad, fully evergreen (psychology doesn't date).
- **Engineering requirements:** a behavioral-loop renderer (trigger → action → consequence, a 3-node CYCLE, not a chain) + a citation/source-quality layer, since behavioral claims are psychology-research-backed, not self-computed.
- **Visual grammar:** a looping 3-node diagram (trigger/action/consequence, connecting back to trigger) — genuinely a cycle, not a line, but bounded at exactly 3 nodes so it still needs no general graph-layout engine (a fixed 3-point triangular layout is parametric).
- **Proof mechanisms:** behavioral loops, before/after framing, cognitive-trap sequences.
- **Scene grammar:** hook → proof (loop reveal) → reset → explanation → payoff (the "recognize this?" moment) → brand close.
- **Visual modules:** Behavioral Loop, Scenario Branch, Attention Reset, Brand Close.
- **Quality Gates:** a new `citation_quality_sufficient` check — this family's claims are the only ones in the whole system that are NOT self-computed, so they need a real source-quality bar the Canonical Evidence Contract's `source_references` field can carry but nothing currently validates.
- **Analytics requirements:** comment-sentiment signal ("I do this too") as a soft validation metric — not yet built.
- **Automation complexity:** **Highest of the six** — no citation-quality infrastructure exists yet, and behavioral claims are the easiest of the six families to overstate.
- **Estimated rendering cost:** ~$0.05-0.08/video.
- **Cross-channel transferability:** **High** (lifestyle inflation / tool addiction / status consumption are structurally identical claims), but gated behind the citation-quality work.
- **Status: documented, not yet implemented — lowest priority (see PROOF_FAMILY_COMPARISON.md).**

### 2.6 Ownership and Wealth

- **Purpose:** teach how ownership changes the economics of an asset.
- **Audience value:** "I understand how ownership changes the economics."
- **Topic runway:** narrower — several strong topics are jurisdiction/tax-code-specific (already flagged in the Finance-only topic inventory).
- **Engineering requirements:** an ownership-tree renderer (a shallow, fixed-depth tree — e.g., Owner → Entity → Asset, 2-3 levels) + a cash-flow-path renderer (a linear chain, reusing System Explanation's Flow module).
- **Visual grammar:** a shallow tree (never deeper than 3 levels, to stay parametric without a real tree-layout algorithm) or a linear cash-flow chain.
- **Proof mechanisms:** ownership trees, cash-flow maps, capital compounding.
- **Scene grammar:** hook → proof (tree or cash-flow reveal) → reset → explanation → payoff → brand close.
- **Visual modules:** Ownership Tree (shallow, fixed-depth), Cash Flow (reuses Flow), Attention Reset, Brand Close.
- **Quality Gates:** the existing evidence-contract checks; no new family-specific check identified yet.
- **Analytics requirements:** none beyond the standard set.
- **Automation complexity:** Medium — shares System Explanation's/Behavioral Systems' layout-constraint discipline (shallow tree, not deep), so no new layout engine, but real topic-specific tax/jurisdiction research burden.
- **Estimated rendering cost:** ~$0.05-0.08/video.
- **Cross-channel transferability:** **Medium.** Finance (equity ownership), Tech (platform ownership economics), Luxury (asset ownership/provenance) are conceptually parallel, but Finance's own topic runway here is the narrowest of the six per the existing 60-topic Finance inventory.
- **Status: documented, not yet implemented.**

## 3. The System Explanation reframing (a real design decision, not an oversight)

The first Finance-only Proof Architecture pass (see `docs/v2/finance/FINANCE_FORMAT_COMPARISON.md`) concluded System Explanation was the *hardest* remaining family to build, because it assumed the family's visual grammar was **arbitrary node/edge graphs** — the kind that need either a real graph-layout algorithm or non-parametric per-topic hand layout.

That conclusion is still correct for arbitrary graphs. But nothing about "how a system works" *requires* an arbitrary graph. Every System Explanation example this mission names — how banks make money, how an AI agent completes a workflow, how scarcity creates luxury value — is naturally told as **a short, non-branching, non-cyclic chain of 3-5 stages**. Constraining the module's scope to exactly that shape (explicitly excluding branching/cyclic diagrams, which stay out of scope) removes the graph-layout blocker entirely: a linear chain of N boxes is exactly as parametric as the Comparison module's two columns, just generalized from 2 to N.

**This is why the family's `engineering requirements` field above says "scoped deliberately to a linear flow chain" rather than repeating the old "hardest family" conclusion.** See `PROOF_FAMILY_COMPARISON.md` for how this changes the actual recommended implementation order.

## 4. What must NOT change

Per this mission's explicit constraints: the Media Engine's compositor, the locked Calculation template, and the currently-validated Decision Comparison implementation are untouched by everything in this document. Every new module described here is additive — a new renderer function, a new Quality Gate check, a new scene-grammar entry — never a modification to `compositor.py`'s rendering core or the two already-validated families' code paths.
