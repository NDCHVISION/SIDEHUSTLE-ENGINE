# NDCH Finance — Proof Architecture (Phase 2)

Companion to [`docs/v2/finance_templates/FINANCE_MASTER_TEMPLATE_V1.md`](../finance_templates/FINANCE_MASTER_TEMPLATE_V1.md) (visual grammar, locked) and [`FINANCE_FORMAT_COMPARISON.md`](FINANCE_FORMAT_COMPARISON.md) (family ranking). This document defines the **pipeline** a topic travels through and the **reusable visual modules** available at the Visual Modules stage — a module catalog, not one hardcoded template per topic.

## The Pipeline

```
Topic
  -> Content Mode        (which of the 6 broad teaching modes — see FINANCE_MASTER_TEMPLATE_V1.md §7)
  -> Proof Family        (which of the 6 proof families this doc defines — determines the visual treatment)
  -> Scene Grammar        (which beats: hook/mechanism/proof/reset/explanation/payoff/brand_close — not
                           every video uses all 7, see FINANCE_MASTER_TEMPLATE_V1.md §2)
  -> Visual Modules       (which reusable proof modules render the proof beat's actual content)
  -> Channel Styling      (Void Black / Bone White / Telemetry Gold / Crimson, locked, family-agnostic)
  -> Script               (LLM-generated AFTER the proof family and its real numbers are known —
                           "the proof determines the visuals, never the reverse")
  -> Render               (scene-aware compositor, unchanged across families)
  -> Quality Gate         (family-agnostic checks + family-specific checks, see §Quality Checks per module)
  -> Analytics            (tracked per proof family, see FINANCE_CADENCE_CAPACITY.md)
  -> Learning             (which families/modules perform — feeds back into topic-inventory scoring weights)
```

**The proof type determines the visual treatment — never the reverse.** For an implemented family this means: the topic's real evidence (two computed numbers, a system's real nodes, a risk's real exposure points) is computed *first*; the script is generated *after*, describing numbers/structures that already exist, the same discipline `compound_100mo_20yr` already proved (`counter_spec_for_topic()` computes the real figures before any script is written).

## The Six Proof Families

| # | Family | Status | Proof mechanisms | Visual modules used |
|---|---|---|---|---|
| 1 | **Calculation** | **Locked, implemented** (`compound_100mo_20yr`) | counters, equations, cumulative timelines, contribution vs. growth | equation-reveal (existing `_render_equation_frame`), payoff card |
| 2 | **Decision Comparison** | **Selected for Phase 6 implementation** | side-by-side comparison, cumulative cost lines, break-even point, criteria matrix | comparison panel, cumulative cost line, break-even marker, criteria matrix, payoff card |
| 3 | System Explanation | Documented, not implemented | flow diagrams, nodes/connections, inputs/outputs, feedback loops | flow node, process arrow, input-output block |
| 4 | Risk & Protection | Documented, not implemented | exposure maps, failure chains, probability vs. impact, protection layers | risk heatmap, protection-layer stack |
| 5 | Behavioral Finance | Documented, not implemented | decision trees, behavioral loops, before/after framing | behavioral loop, scenario branch, decision-condition card |
| 6 | Ownership & Wealth | Documented, not implemented | ownership trees, cash-flow maps, capital compounding | ownership tree, cash-flow path |

Full per-topic detail (best-for lists, desired viewer response, cross-channel reuse notes) lives in the original mission brief and is condensed into [`FINANCE_TOPIC_INVENTORY.md`](FINANCE_TOPIC_INVENTORY.md)'s per-topic rows rather than repeated here.

## Reusable Visual Module Catalog

Every module below follows one shared technical foundation (matching `finance_graphics.py`'s existing, proven pattern): **PIL frames rendered per-timestep, encoded to MP4 via ffmpeg**, Void Black `(10, 12, 18)` background, `_draw_centered_wrapped`-style word-wrapped text, `0.85` max-width fraction, safe margins. No module introduces a new rendering *technique* — only new drawing *content* on top of the existing technique.

Each module entry gives: purpose, supported families, required inputs, visual/animation behavior, typography, color rules, caption-safe zones, quality checks, reusable parameters, and prohibited misuse.

---

### 1. Side-by-Side Comparison Panel
**Status:** to be implemented in Phase 6.
- **Purpose:** show two options' defining numbers/labels at once, so the viewer can visually weigh them without re-reading anything.
- **Supported families:** Decision Comparison (primary); Ownership & Wealth (option A vs. B ownership structures) as future reuse.
- **Required inputs:** `option_a_label`, `option_a_value`, `option_b_label`, `option_b_value`, optional `winner` (which side the delta favors).
- **Visual behavior:** two vertical stacks, left and right half of the 1080px canvas, each built from the SAME wrapped-text/hierarchy code `_render_equation_frame` already uses — label (Bone White, small) above value (larger, colored by outcome).
- **Animation behavior:** both sides reveal together (not sequential like Calculation's phases — a comparison is inherently simultaneous, not built-up), with a brief fade-in matching the shortened `FADE_FRACTION=0.15` pattern already established.
- **Typography:** label font ~0.036×height (matches `eq_contrib_font`); value font ~0.06×height (between growth and balance sizing).
- **Color rules:** neutral option = Bone White; the option that wins on the stated criterion = Telemetry Gold; if a criterion is a risk/cost the viewer should avoid, that side may use Crimson instead of Bone White for its value (never Crimson for the "worse but not risky" side — Crimson is reserved for genuine risk/loss per the locked color system).
- **Caption-safe zones:** lower zone, same as every other motion_graphic scene.
- **Quality checks:** both sides must derive from `check_calculation()`-validated numbers; a panel with only one side computed and the other asserted is rejected (see `_check_decision_comparison_uses_validated_numbers` in Phase 6).
- **Reusable parameters:** width/height, both label/value pairs, winner side, decimals/prefix/suffix (reuses `_format_value`).
- **Prohibited misuse:** never used to compare more than 2 options (that's Criteria Matrix's job); never used when only one side has a real number (that's Calculation's job, not a comparison).

### 2. Cumulative Cost Line
**Status:** to be implemented in Phase 6.
- **Purpose:** show two cost/value totals diverging over time, so the viewer sees not just the endpoint but *when* one option overtakes the other.
- **Supported families:** Decision Comparison (primary).
- **Required inputs:** `option_a_series`/`option_b_series` (paired time/value points, already computed — never generated by the graphic itself), `x_label` (e.g. "years"), `y_label` (e.g. "$").
- **Visual behavior:** a simple two-line chart, restrained axes (thin Bone White lines, no gridlines, no chart-junk), each series drawn in its own designated color (matching whichever side "wins" the comparison, per Comparison Panel's color rule).
- **Animation behavior:** both lines draw left-to-right in sync (a genuine progression, mirroring the "growth separating" idea from Calculation's proof, but drawn as a literal line instead of a counting number).
- **Typography:** axis labels small, Bone White; no in-chart data labels except at the final point (avoids caption-density violations).
- **Color rules:** locked palette only — no third accent color invented for "a chart."
- **Caption-safe zones:** lower zone; the chart's own vertical span must stay within the block_top-to-~80%-height range already established for proof scenes, to avoid the caption band at the bottom.
- **Quality checks:** every plotted point must come from a real computed series, not an illustrative/approximate curve — same "never fabricate" contract as `counter_spec_for_topic()`.
- **Reusable parameters:** series data, axis labels, which series (if any) uses Crimson (cost/risk framing) vs. Telemetry Gold (value/benefit framing).
- **Prohibited misuse:** never used for a single series (that's Calculation's counter); never smoothed/interpolated in a way that misrepresents the real computed points.

### 3. Break-Even Marker
**Status:** to be implemented in Phase 6.
- **Purpose:** mark the exact point two diverging paths cross, the single most important moment in a comparison video.
- **Supported families:** Decision Comparison (primary, pairs with Cumulative Cost Line).
- **Required inputs:** `crossover_x`, `crossover_label` (e.g. "Year 4").
- **Visual behavior:** a vertical dashed line at the crossover point plus a small label callout — deliberately minimal, not a competing graphic element.
- **Animation behavior:** appears the instant the two lines' drawn positions cross (computed from the same real series Cumulative Cost Line uses, never independently estimated).
- **Typography/color:** Telemetry Gold (this is the payoff moment of a comparison video, same hierarchy role FINAL BALANCE plays in Calculation).
- **Caption-safe zones:** lower zone.
- **Quality checks:** crossover position must be mathematically derived from the same two series already validated, never a separately-asserted value (mirrors the numerical-integrity discipline: intermediate/derived values must never contradict their source data).
- **Reusable parameters:** crossover coordinates, label text.
- **Prohibited misuse:** never shown when there is no real crossover (some comparisons never break even — that must be stated honestly, not faked with a marker).

### 4. Criteria Matrix
**Status:** documented, not in Phase 6 scope (Decision Comparison's pilot topic uses Comparison Panel + Cost Line + Break-Even Marker only; Criteria Matrix is for comparisons with more than 2 dimensions, a later topic in the family).
- **Purpose:** compare options across several qualitative or quantitative criteria at once (e.g. rent vs. buy across cost, flexibility, maintenance burden).
- **Supported families:** Decision Comparison.
- **Required inputs:** list of `(criterion, option_a_value, option_b_value)` rows.
- **Visual behavior:** a simple restrained grid/table, Bone White gridlines, one Telemetry Gold cell-highlight per row marking that row's winner.
- **Typography/color/caption zones:** same locked system as every other module.
- **Quality checks:** every row must have a real (or clearly labeled as subjective/qualitative) basis — the video must never imply a qualitative judgment is a hard number.
- **Prohibited misuse:** never more than ~5 rows (Shorts-length video, must stay readable at a glance).

### 5. Decision-Condition Card
**Status:** documented, not in Phase 6 scope.
- **Purpose:** state the "better when..." condition a comparison resolves to (e.g. "Buying wins if you stay 5+ years").
- **Supported families:** Decision Comparison, Behavioral Finance.
- **Visual behavior:** a single restrained text card, functions as Decision Comparison's version of a payoff card.
- **Quality checks:** the condition stated must be the one the actual computed numbers support, not a generic rule of thumb layered on top.

### 6. Flow Node / 7. Process Arrow / 8. Input-Output Block
**Status:** documented, not implemented (System Explanation family, ranked #2, not selected this phase).
- **Purpose:** represent one step of a system (a node) connected to the next (an arrow), with clear inputs/outputs per step.
- **Why not now:** per `FINANCE_FORMAT_COMPARISON.md`, arbitrary node/edge layout is the single highest-effort, least-parametric visual problem of the six families — building it well requires either a real graph-layout algorithm or bespoke per-topic hand layout, neither justified until Decision Comparison is validated.

### 9. Risk Heatmap / 10. Protection-Layer Stack
**Status:** documented, not implemented (Risk & Protection family, ranked #3).
- **Purpose:** heatmap = probability-vs-impact grid; protection-layer stack = concentric/stacked bands showing how a safeguard reduces exposure.
- **Why not now:** needs a new color-scale system (beyond the fixed Void Black/Bone White/Telemetry Gold/Crimson palette) not required by any implemented family yet — a real, if moderate, new design investment better justified after Decision Comparison ships.

### 11. Ownership Tree / 12. Cash-Flow Path
**Status:** documented, not implemented (Ownership & Wealth family, ranked #4).
- **Purpose:** ownership tree = who/what owns what, branching; cash-flow path = a directed sequence showing where money moves.
- **Why not now:** shares System Explanation's node/edge layout problem at smaller scale; narrower, more jurisdiction-sensitive topic runway (see comparison doc).

### 13. Behavioral Loop / 14. Scenario Branch
**Status:** documented, not implemented (Behavioral Finance family, ranked #5, lowest-priority).
- **Purpose:** behavioral loop = a circular trigger→action→consequence→reinforcement diagram; scenario branch = a decision-tree-shaped "if X, then Y" visual.
- **Why not now:** weakest evidence story of the six families — no existing mechanical fact-check for psychology claims (see comparison doc's evidence-requirements finding).

### 15. Payoff Card
**Status:** implemented (Calculation's payoff beat already uses this shape via `render_hook_reveal_clip`'s stacking reveal).
- **Purpose:** restate the argument's conclusion with maximum hierarchy at the payoff beat, family-agnostic.
- **Supported families:** all six (already family-agnostic by construction — it just stacks whatever 2-3 final values/labels a family computes).

### 16. Attention-Reset Scene / 17. Brand-Close Scene
**Status:** implemented, family-agnostic (`_RESET_EXPLANATION_QUERIES` footage pool, `render_brand_close_clip`).
- **Purpose:** unchanged across families — a genuine visual/cognitive breath (reset) and a standalone identity card (brand close). Neither depends on which proof family the video used.

---

## Scene Grammars per Family

Not every family uses every beat identically. Decision Comparison's scene grammar (Phase 6):

| Beat | Content | Media type |
|---|---|---|
| Hook | States the two options and the tension ("Which actually costs less?") | motion_graphic (hybrid) |
| Proof | Comparison Panel reveals both totals, then Cumulative Cost Line + Break-Even Marker show *when* one overtakes the other | motion_graphic (hybrid) |
| Attention reset | Genuinely different footage (text-agnostic, per the locked rule) | licensed_stock |
| Explanation | What the break-even point means practically | licensed_stock |
| Payoff | Payoff Card restates the "better when" conclusion | motion_graphic (hybrid) |
| Brand close | Unchanged | motion_graphic |

This differs from Calculation's grammar (single counter building through four internal phases) without discarding any locked infrastructure — same seven-beat rhythm, same color system, same caption rules, different *content* inside the proof beat.
