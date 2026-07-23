# NDCH Proof Engine — Universal Visual Modules

The mission names 16 modules. All 16 are specified below. 14 already exist (built during the Finance-only Proof Architecture and Decision Comparison missions, catalogued in `youtube/v2/templates/finance_proof_architecture.py`) — this document renames/reconciles them to channel-agnostic terms and confirms none require Finance-specific content to function. 2 (Flow Diagram, Value-Chain) require new rendering work, scoped per `NDCH_PROOF_ENGINE_V1.md` §3's linear-chain constraint.

Every module below is reusable, configurable, and channel-agnostic by construction: none accept a `channel` parameter, and none contain channel-specific strings — channel identity is applied entirely at the styling layer (query pools, color emphasis, narration), never inside a module's rendering function.

| Module | Status | Reuses |
|---|---|---|
| Counter | Implemented | `finance_graphics._render_equation_frame` / `render_counter_clip` |
| Comparison | Implemented | `finance_graphics._draw_comparison_panel` / `render_decision_comparison_clip` |
| Timeline | Implemented | `finance_graphics._draw_cost_line_chart` |
| Flow Diagram | **New — not yet built** | Will reuse the Comparison module's "N labeled boxes, even spacing" layout pattern |
| Ownership Tree | Documented, not built | — |
| Risk Map | Documented, not built | — |
| Behavioral Loop | Documented, not built | — |
| Cash Flow | Documented, not built | Will reuse Flow Diagram once built |
| Scenario Branch | Documented, not built | — |
| Break-Even | Implemented | `finance_graphics._draw_cost_line_chart`'s marker logic |
| Cost Accumulation | Implemented | `finance_graphics.render_counter_clip`'s contribution counter |
| Protection Stack | Documented, not built | — |
| Criteria Matrix | Documented, not built | — |
| Value-Chain | **New — not yet built** | Will reuse Flow Diagram once built |
| Attention Reset | Implemented | scene-grammar beat, text-agnostic footage query pools |
| Brand Close | Implemented | `finance_graphics.render_brand_close_clip` |

---

### Counter

- **Purpose:** reveal a single computed number, staged so contributing inputs settle before the derived total appears.
- **Supported families:** Calculation (primary); any family with a single dominant number.
- **Required inputs:** `start_value`, `end_value`, `label`, optional `contributions_end_value` for a 3-part reveal.
- **Visual behavior:** ease-out count-up; final value locks with a bordered hold.
- **Animation behavior:** phased (contribute → grow → total), never all three animating simultaneously.
- **Typography:** the final total is always the largest, most dominant type on screen.
- **Color rules:** Telemetry Gold for the derived/growth value; Bone White for the settled input value.
- **Caption-safe zones:** value block occupies the upper ~60% of frame; captions stay in the lower safe zone.
- **Quality checks:** `final_equation_matches_canonical_source` (inputs sum to the displayed total, exactly).
- **Reusable parameters:** prefix/suffix, decimals, duration, phase boundaries.
- **Prohibited misuse:** never animate the derived total independently of its inputs — it must always be computed live from the same settled values on screen.

### Comparison

- **Purpose:** show two options' headline totals side by side, with the winner visually distinguished.
- **Supported families:** Decision Comparison (primary); Ownership and Wealth (comparing two ownership structures).
- **Required inputs:** `option_a_label`, `option_a_value`, `option_b_label`, `option_b_value`, computed `winner`.
- **Visual behavior:** two columns, count up independently, winner highlighted after both settle.
- **Animation behavior:** simultaneous count-up, winner-color reveal only once both values are final.
- **Typography:** equal-weight labels; equal-size values (winner distinguished by color, never by size — size differences would bias the reveal before the count-up finishes).
- **Color rules:** Telemetry Gold on the winning column; Bone White on the other. Never Crimson here — Crimson is reserved for risk/loss framing, not "the losing option."
- **Caption-safe zones:** panel occupies the upper third; never extend below caption-safe midline.
- **Quality checks:** `comparison_winner_matches_canonical_source` (winner must equal whichever series is actually lower/better, never asserted independently).
- **Reusable parameters:** prefix/suffix, decimals, panel duration fraction.
- **Prohibited misuse:** never compare more than 2 options (use Criteria Matrix instead); never resolve a winner before both values have finished counting.

### Timeline

- **Purpose:** show one or more series' values changing over a stated interval.
- **Supported families:** Decision Comparison (two-series cost lines), System Explanation (a stage's value over time, if relevant), Calculation (a single series, e.g. balance over years).
- **Required inputs:** `years` (or other x-axis unit), one or more `series` arrays, axis labels.
- **Visual behavior:** left-to-right sweep reveal, drawing the line(s) progressively rather than appearing instantly.
- **Animation behavior:** sweep fraction tied to scene duration; a marker (see Break-Even) may attach once the sweep passes a specific x-value.
- **Typography:** axis labels small and muted; the chart itself carries no large text (headline numbers belong to Counter/Comparison, shown above the chart).
- **Color rules:** Bone White for a baseline/neutral series, Telemetry Gold for the series being emphasized (e.g., the winning option).
- **Caption-safe zones:** chart occupies the middle third of frame, leaving the lower third clear for captions.
- **Quality checks:** every plotted point must trace back to a real computed series — never a smoothed/estimated interpolation that misrepresents the underlying values.
- **Reusable parameters:** number of series (1+), color per series, sweep duration, marker overlay on/off.
- **Prohibited misuse:** never plot more than 2 series at once in a single chart (readability); never let the sweep animation imply real-time motion the underlying data doesn't have (e.g., don't animate a static historical fact as if it's "happening now").

### Flow Diagram (new)

- **Purpose:** teach a mechanism as a sequence of 3-5 causally connected stages.
- **Supported families:** System Explanation (primary), Ownership and Wealth (cash-flow chains).
- **Required inputs:** an ordered list of `{label, brief_description}` stage dicts (3-5 entries).
- **Visual behavior:** N boxes laid out in a single row (portrait: a single column) with even spacing, connected by directional arrows; boxes reveal in sequence, left-to-right (or top-to-bottom).
- **Animation behavior:** one stage reveals at a time, connected arrow animates between reveals; all revealed stages stay visible (accumulating), matching the existing hook-reveal stacking pattern.
- **Typography:** stage labels are short (2-4 words); the final stage may be visually emphasized (larger/gold) if it represents the mechanism's payoff.
- **Color rules:** Bone White for intermediate stages, Telemetry Gold for the final/payoff stage.
- **Caption-safe zones:** the chain must fit within the frame's center two-thirds, leaving the lower safe zone clear.
- **Quality checks (new):** `flow_chain_stage_count_matches_canonical_source` — the number of stages shown must equal the number of real, cited stages; no invented intermediate steps.
- **Reusable parameters:** stage count (3-5), orientation (row/column), final-stage emphasis on/off.
- **Prohibited misuse:** **never branching or cyclic** — if a topic's real mechanism has a loop or a fork, it does not qualify for this module (Behavioral Loop exists for the specific 3-node-cycle case; anything more complex is out of scope, not force-fit here).

### Ownership Tree

- **Purpose:** show a shallow ownership/control structure (who owns what, at what level).
- **Supported families:** Ownership and Wealth (primary).
- **Required inputs:** a fixed-depth (2-3 level) tree: `{owner, [entities], [assets]}`.
- **Visual behavior:** a vertical tree, root at top, branches evenly spaced.
- **Animation behavior:** root reveals first, then each level in sequence.
- **Typography:** root label largest, leaf labels smallest.
- **Color rules:** Bone White throughout; Telemetry Gold reserved for the specific node the narration is currently discussing.
- **Caption-safe zones:** tree must not exceed 3 levels deep — deeper trees would collide with the caption-safe lower zone.
- **Quality checks:** none new; standard evidence-contract checks apply if the tree encodes numeric ownership percentages.
- **Reusable parameters:** depth (2-3), node count per level.
- **Prohibited misuse:** never a general (unbounded-depth) tree — that reintroduces the graph-layout problem this whole module catalog is designed to avoid.

### Risk Map

- **Purpose:** show where a specific risk sits on a probability × impact grid.
- **Supported families:** Risk and Protection (primary).
- **Required inputs:** a 2D grid, the specific risk's `(probability, impact)` coordinate.
- **Visual behavior:** a heatmap grid with one cell/marker highlighted.
- **Animation behavior:** grid draws in first (neutral color), then the specific risk's position fades in.
- **Typography:** axis labels only; no large numeric text (this module is spatial, not numeric).
- **Color rules:** **requires a new color-scale system** — a gradient from Bone White (low risk) toward Crimson (high risk), the one legitimate use of Crimson in this whole system, reserved exclusively for this module and Protection Stack.
- **Caption-safe zones:** grid occupies the center; captions in the lower zone.
- **Quality checks:** an overclaim check — no "eliminates the risk" language permitted when only "reduces" is supportable.
- **Reusable parameters:** grid resolution, marker style.
- **Prohibited misuse:** never plot more than one risk per scene (comparing multiple risks at once needs Criteria Matrix instead).

### Behavioral Loop

- **Purpose:** show a 3-stage behavioral cycle (trigger → action → consequence → back to trigger).
- **Supported families:** Behavioral Systems (primary).
- **Required inputs:** `trigger`, `action`, `consequence` labels.
- **Visual behavior:** a fixed 3-point triangular layout with arrows forming a closed loop.
- **Animation behavior:** each point reveals in sequence, the closing arrow (consequence → trigger) draws last, visually completing the cycle.
- **Typography:** all three labels equal weight (no stage is "the point" the way Flow Diagram's final stage is).
- **Color rules:** Bone White for all three nodes; the closing arrow may pulse Telemetry Gold once to mark "and it repeats."
- **Caption-safe zones:** the triangle occupies the center third.
- **Quality checks (new):** `citation_quality_sufficient` — every Behavioral Systems claim must carry a `source_reference` in its Canonical Evidence Contract; this module refuses to render without one.
- **Reusable parameters:** none beyond the three labels — deliberately not generalized to N nodes, since a loop with more than 3 nodes reintroduces graph-layout complexity.
- **Prohibited misuse:** never more than 3 nodes; never presented without a cited source.

### Cash Flow

- **Purpose:** show money moving through a linear sequence of accounts/entities.
- **Supported families:** Ownership and Wealth (primary).
- **Required inputs:** an ordered list of `{label, amount}` steps.
- **Visual behavior:** identical to Flow Diagram, with each stage additionally showing a dollar amount.
- **Animation behavior:** reuses Flow Diagram's sequential reveal.
- **Typography:** stage label + amount, amount in Telemetry Gold.
- **Color rules:** shares Flow Diagram's palette.
- **Caption-safe zones:** shares Flow Diagram's zones.
- **Quality checks:** every amount must trace to a real computed or cited figure (standard evidence-contract checks).
- **Reusable parameters:** shares Flow Diagram's (stage count 3-5, orientation).
- **Prohibited misuse:** shares Flow Diagram's non-branching constraint.

### Scenario Branch

- **Purpose:** show two possible outcomes diverging from one shared decision point.
- **Supported families:** Behavioral Systems, Decision Comparison (secondary use).
- **Required inputs:** `condition`, `branch_a_label`, `branch_b_label`.
- **Visual behavior:** a single point splitting into two paths.
- **Animation behavior:** shared trunk reveals first, then both branches reveal simultaneously (never one before the other, to avoid implying one is more likely).
- **Typography:** both branch labels equal weight.
- **Color rules:** Bone White for both branches — this module never declares a winner (that's Comparison's job); it only shows that a fork exists.
- **Caption-safe zones:** center third.
- **Quality checks:** none new.
- **Reusable parameters:** none beyond the three labels.
- **Prohibited misuse:** never more than 2 branches (a 3+-way fork needs a different module, not yet specified — out of scope until a real topic needs it).

### Break-Even

- **Purpose:** mark the specific point where two series cross.
- **Supported families:** Decision Comparison (primary).
- **Required inputs:** `crossover_x`, `crossover_label`.
- **Visual behavior:** a vertical line + dot + label, drawn once a Timeline's sweep passes the crossover point.
- **Animation behavior:** fades in only after the sweep reaches it — never shown before the sweep arrives, and never shown at all if no real crossover exists.
- **Typography:** small, positioned to avoid overlapping either series line.
- **Color rules:** the locked "crossover gold" `(255,250,210)` — visually distinct from both series' colors.
- **Caption-safe zones:** shares its parent Timeline's zones.
- **Quality checks:** `breakeven_marker_matches_canonical_source` (the marked x-value must equal the actually-computed crossover).
- **Reusable parameters:** fade-in duration.
- **Prohibited misuse:** never fabricate a crossover marker for a topic whose series never actually cross.

### Cost Accumulation

- **Purpose:** show a single value building up toward a total, distinct from Timeline's multi-series comparison — this is specifically the "watch one number grow" pattern.
- **Supported families:** Calculation (primary — this IS the Counter module's contribution sub-component).
- **Required inputs:** `start_value`, `end_value`, linear or eased growth curve.
- **Visual behavior:** a single number counting up, optionally with a secondary derived value shown alongside (see Counter).
- **Animation behavior:** linear (contribution) or eased (compounding) count-up, per the underlying math.
- **Typography:** shares Counter's hierarchy.
- **Color rules:** shares Counter's palette.
- **Caption-safe zones:** shares Counter's zones.
- **Quality checks:** shares Counter's `final_equation_matches_canonical_source`.
- **Reusable parameters:** shares Counter's.
- **Prohibited misuse:** shares Counter's — never animate independently of the real computed curve.

### Protection Stack

- **Purpose:** show layered defenses against a risk, with the current gap or coverage level highlighted.
- **Supported families:** Risk and Protection (primary).
- **Required inputs:** an ordered list of `{layer_label}`, plus which layer (if any) represents "where the viewer currently is."
- **Visual behavior:** a vertical stack of horizontal bands.
- **Animation behavior:** stack draws bottom-to-top, current-position layer highlighted last.
- **Typography:** layer labels small, left-aligned.
- **Color rules:** shares Risk Map's new risk-color-scale system for the highlighted layer.
- **Caption-safe zones:** stack occupies center; captions lower zone.
- **Quality checks:** none new.
- **Reusable parameters:** layer count (typically 3-5).
- **Prohibited misuse:** never imply a "fully protected" state — the top layer is always framed as "reduces further," never "eliminates."

### Criteria Matrix

- **Purpose:** compare more than 2 options, or compare 2 options across more than 1 dimension.
- **Supported families:** Decision Comparison (secondary — when a simple two-column Comparison isn't enough).
- **Required inputs:** rows of `{criterion, option_a_value, option_b_value, ...}`.
- **Visual behavior:** a simple table, revealed row by row.
- **Animation behavior:** one row at a time, previous rows stay visible.
- **Typography:** header row distinct (bold/underlined), data rows plain.
- **Color rules:** Bone White throughout; no winner-highlighting (a matrix presents facts, it doesn't declare an overall winner — that's what Comparison is for).
- **Caption-safe zones:** table occupies upper two-thirds; must stay under ~5 rows to leave room for captions.
- **Quality checks:** none new.
- **Reusable parameters:** row count (≤5), column count (≤3).
- **Prohibited misuse:** never more than 5 rows (readability) or 3 columns; never used to imply a hard numeric judgment where the underlying criterion is qualitative.

### Value-Chain (new)

- **Purpose:** show how value is added as a good/service moves from raw input to end consumer.
- **Supported families:** Ownership and Wealth (secondary), Risk and Protection (Luxury's scarcity/authenticity chains).
- **Required inputs:** identical shape to Flow Diagram — an ordered list of `{label}` stages (raw material → manufacturing → distribution → retail → consumer, or similar).
- **Visual behavior/animation/typography/color/caption zones:** identical to Flow Diagram — this is Flow Diagram applied to an economic-value-chain topic, not a separate rendering technique.
- **Quality checks:** shares Flow Diagram's `flow_chain_stage_count_matches_canonical_source`.
- **Reusable parameters:** shares Flow Diagram's.
- **Prohibited misuse:** shares Flow Diagram's non-branching constraint.

### Attention Reset

- **Purpose:** a brief, text-free visual breath after a dense teaching scene.
- **Supported families:** all six.
- **Required inputs:** none (pure footage, no financial/topic content).
- **Visual behavior:** licensed stock footage, no captions, no graphic overlay.
- **Animation behavior:** natural footage motion only.
- **Typography:** none.
- **Color rules:** n/a (real footage, not generated).
- **Caption-safe zones:** n/a (no captions during this beat).
- **Quality checks:** `footage_text_agnostic_visual` (no visible foreign-language text, branding, or institution names).
- **Reusable parameters:** query pool (channel-specific, editorial only — never changes the module's behavior).
- **Prohibited misuse:** never carries any of the actual proof content — if a viewer skipped this scene entirely, they'd lose nothing factual.

### Brand Close

- **Purpose:** a restrained, standalone branded end card.
- **Supported families:** all six.
- **Required inputs:** `text` (brand name), `subtext` (channel positioning line).
- **Visual behavior:** centered wordmark + subtext, fade-in only.
- **Animation behavior:** a single fade-in, then a static hold — no other motion.
- **Typography:** wordmark large, subtext small.
- **Color rules:** Telemetry Gold wordmark on Void Black.
- **Caption-safe zones:** no captions underneath (`captions_stop_before_brand_card`).
- **Quality checks:** `captions_stop_before_brand_card`, `no_duplicated_end_card_messaging`.
- **Reusable parameters:** text/subtext strings only (channel-specific positioning line, e.g., Finance's "the systems behind money and wealth").
- **Prohibited misuse:** never affiliate/referral language; never a new visual event that competes with the payoff beat that precedes it.

---

## Two additional already-built modules (beyond the mission's 16)

Not required by this mission, but already implemented and worth noting so they aren't rebuilt by accident:

- **Decision-Condition Card** — a short "better when X" text card, used by Decision Comparison's payoff beat.
- **Payoff Card** — the escalating stacked-reveal used by every family's payoff beat (shared with the hook beat's reveal mechanism).
