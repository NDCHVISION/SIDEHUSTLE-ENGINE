# NDCH Finance — Master Template V1 (Locked)

**Status: `NDCH_FINANCE_MASTER_TEMPLATE_V1_LOCKED`**
**Reference render:** `compound_100mo_20yr` (NDCHCOMPOUNDINTERESTIV), rendered on branch `validation/scene-level-hybrid-sourcing`.
**Machine-readable config:** [`youtube/v2/templates/finance_master_v1.py`](../../../youtube/v2/templates/finance_master_v1.py)

This document defines the reusable NDCH Finance visual grammar — what every future Finance video inherits, what stays topic-specific, and what is prohibited. It is derived from, and stays consistent with, the compound-interest reel that proved the approach. It does not describe a new rendering system; it documents and encodes the system already built in `youtube/v2/finance_graphics.py`, `youtube/v2/visual_director.py`, `youtube/v2/captions.py`, `youtube/v2/compositor.py`, and `youtube/v2/quality_gate.py`.

---

## 1. Channel Promise

> NDCH Finance explains **the systems behind money and wealth** — not just calculations.

The channel's job is to make a financial mechanism visually undeniable in under 35 seconds: what it is, why it matters, and what changes once you understand it. The compound-interest reel is one instance of this promise (a **CALCULATION** mode video), not the whole promise. See §7 for the other five modes the grammar must support.

**Never let the CTA or the visual identity narrow the channel to "the math channel."** The CTA text is deliberately broad: *"Follow NDCH Finance for the systems behind money and wealth."*

---

## 2. Scene Rhythm

Default seven-beat structure:

1. **Immediate premise** — the hook. States the tension/question/contradiction in 1–2 seconds, mutable.
2. **Mechanism or tension** — what's really going on beneath the premise.
3. **Evidence or demonstration** — the proof beat. Teaches the actual relationship.
4. **Attention reset** — a real visual and cognitive breath before the payoff.
5. **Explanation or implication** — what the evidence *means* for the viewer.
6. **Payoff** — the argument's conclusion, restated with maximum hierarchy.
7. **Brand close** — restrained, standalone identity card.

**Not every video needs all seven.** A simpler idea (e.g. a single behavioral-finance insight) can run hook → evidence → payoff → brand close in four beats. Every scene that *is* used must have one specific job — no decorative scenes.

---

## 3. Hook

The first 1–2 seconds must communicate the question, tension, contradiction, or result **while muted**. The compound-interest reel's hook ($100/MONTH → 20 YEARS → $52,093) is **one hook family — numeric contradiction — not the whole brand.**

Other hook families the grammar supports (choose based on topic, see §7):
- Numeric contradiction (`$X → Y years → $Z`)
- Decision comparison (`rent $X/mo vs. buy $Y/mo`)
- Price gap / hidden cost (`sticker price vs. real cost`)
- Mechanism reveal (`here's what actually happens when...`)
- Ownership contrast (`renting vs. owning the asset`)
- Risk exposure (`one uninsured event costs...`)
- Surprising incentive (`why your bank wants you to...`)

**Locked:** the hook is graphics-first (or hybrid), states real numbers/facts, never a fabricated placeholder.
**Flexible:** which hook family, the literal copy, the supporting atmosphere footage.

---

## 4. Proof Type

**The proof determines the visuals — never the reverse.** Do not generate the script first and decorate it with unrelated stock footage after. `visual_director.py`'s `direct_scene_visual_source()` already enforces graphics-primary sourcing for proof/hook/payoff beats in the pilot topic; any new topic's proof beat must have a real template behind it (`counter_spec_for_topic`-equivalent) before it is scheduled, or it must honestly fall back to `licensed_stock` and get flagged for review — never a silent substitution.

Proof types by content mode (see §7 for which topics use which):

| Proof type | Use for |
|---|---|
| Calculation (counter/equation reveal) | compound interest, debt payoff, mortgage cost, tax comparison |
| Chart / comparison bars | rent vs. buy, salary vs. equity, cash vs. financing |
| Timeline | contribution schedules, career economics, debt payoff schedules |
| Flow diagram | how a system works (banking, credit, insurance claims) |
| System map | market structure, asset classes, ownership structures |
| Screen demonstration | app walkthroughs (Tech-adjacent Finance topics only) |
| Historical evidence | inflation, market cycles |
| Receipt / cost breakdown | hidden fees, true cost of ownership |
| Scenario simulation | risk tolerance, insurance payout scenarios |

### The Locked Proof Pattern (calculation mode)

The compound-interest reel's proof scene is the **reference implementation** for calculation-mode proof. Its structure is locked as the default for any future calculation-mode topic:

- **Phase A — Contributions accumulate.** One number, alone. Nothing else on screen.
- **Phase B — Growth begins separating.** Contributions hold settled (small, bone/white); growth counts up, emphasized (brighter/larger) while animating, labeled with a "SO FAR" qualifier as its own separate line — never folded into the wrapped value text (a real, confirmed wrap-collision bug from doing so).
- **Phase C — Growth overtakes total contributions.** A real, mathematically genuine crossover — marked with a distinct brighter tone the instant growth's own live value passes the final contributions figure. Not a separate animation phase; a color escalation within Phase B.
- **Phase D — Final equation locks into place.** Contributed + growth + **FINAL BALANCE** (the largest, most dominant element) all visible together, bordered, held for **at least 1.5–2 seconds** — never rushed.

**Numerical integrity is non-negotiable:** every displayed number is derived from one canonical calculation. The final balance is *never* independently animated once contributions and growth have already settled — it either doesn't exist yet, or it is the exact final value (fading in via alpha, never counting through wrong intermediate numbers). This was a real, confirmed bug (a balance showing $39,753 next to an already-settled $24,000 + $28,093) and is now a **quality-gate reject**, not just a style note (`_check_final_equation_matches_canonical_source`).

**Visual hierarchy (locked):**
- Primary / largest: **Final balance**
- Secondary: **Growth**
- Tertiary / smallest: **Contributions**

---

## 5. Footage Role

Footage provides **atmosphere, context, transition, human relevance, scale, time, environment, or an emotional reset.** Footage must never pretend to be evidence — that is the graphic's job.

| Layer | Provides |
|---|---|
| Graphics | Evidence |
| Footage | Context |
| Captions | Comprehension |
| Narration | Argument |

**Confirmed weak patterns (do not repeat):**
1. Generic phone-scrolling / banking-app stock footage. It reads as decoration standing in for proof, exactly what footage must never do.
2. Its first replacement — "handwritten ledger notebook" footage — surfaced real footage with visible Arabic writing. Not a footage-quality problem; a **category** problem (see §5.1). Both are fixed in `_RESET_EXPLANATION_QUERIES` in `visual_director.py`.

**Avoid:** generic smartphone scrolling, finance-influencer imagery, stacks of cash, luxury-lifestyle filler, random trading screens, meme-like footage, unrelated banking-app shots.

**Prefer:** elegant account/timeline imagery, calendar progression, contribution schedules, restrained planning-desk footage, financial dashboards, ledger/allocation graphics, subtle economic time-lapses.

### 5.1 Text-Agnostic Supporting Visuals (permanent rule)

**Supporting visuals must communicate concepts rather than literal information.** The viewer should understand the visual regardless of language, country, culture, or financial-literacy level.

This was a real, confirmed defect, not a hypothetical: a footage query written in English ("handwritten ledger notebook close up") returned real stock footage of a notebook with visible **Arabic** writing — culturally/linguistically specific content that has no place in a channel built on universal financial concepts, regardless of which language happened to appear.

Supporting footage should communicate: time, planning, discipline, systems, ownership, organization, progression, growth, patience, long-term thinking, strategic decision-making.

**Approved examples:** blank notebooks, minimalist planners, geometric sketches, contribution timelines, financial diagrams without language, calendar planning, clocks, hourglasses, architectural drafting, elegant desk layouts, account-growth graphics, timeline animations, organizational systems, restrained economic imagery.

**Prohibited examples:** visible Arabic writing, visible English writing, visible Mandarin writing, newspaper headlines, tax forms, brokerage interfaces, CNBC-style graphics, stock tickers, recognizable apps, visible institution names, bank branding, financial influencers, baked-in informational text, culturally specific writing systems unless explicitly required by the topic.

**Enforcement:** query pools are written to only plausibly resolve to text-agnostic imagery (never "handwritten," "writing," or similar), and `FINANCE_GROWTH_EXCLUDED_TERMS` in `visual_director.py` filters candidates by metadata as defense-in-depth (`handwriting`, `handwritten text`, `written text`, `calligraphy`, `newspaper`, `tax form`, `brokerage interface`, `financial influencer`, `bank branding`). Neither mechanism can inspect pixels directly — a human frame-check before publishing remains the final safeguard.

If a designed motion graphic is stronger than available stock for a given beat, use the designed graphic — footage is not mandatory for reset/explanation, it's the default.

---

## 6. Typography, Color, and Motion

### Typography
- Strong hierarchy, restrained word count, mobile-safe (readable at arm's length on a phone).
- Deep near-black background (`(10, 12, 18)`) — never a lighter or textured background for financial-data scenes.
- Consistent spacing, safe margins (`0.85` max-width fraction, matching `_draw_centered_wrapped`).
- **Avoid:** crowded screens, excessive font changes, giant paragraphs, decorative text, cheap outlines, excessive glow, repetitive centered layouts.

### Color system (locked)
| Color | Hex-ish (RGB) | Use |
|---|---|---|
| Void Black | `(10, 12, 18)` | Foundation background for every generated graphic |
| Bone White | `(220, 222, 232)` | Labels, premises, contributed/lesser amounts |
| Telemetry Gold | `(230, 190, 110)` normal / `(255, 225, 140)` emphasized / `(255, 250, 210)` crossover | Growth **and** final payoff — distinguished by *size*, not a different hue |
| Crimson | reserved, not yet assigned a specific value | **Only** for risk, loss, warning, debt pressure, danger, negative cash flow — never generic decoration |

### Motion
Motion must communicate accumulation, comparison, flow, progression, separation, risk, transfer, growth, decay, compounding, or time. **Never animate merely to keep the screen moving.**

---

## 7. Content Modes

The Finance channel is not only calculations. Every new topic is classified into one of these six modes, which determines its proof type (§4) and hook family (§3) — **do not force every topic into a calculator animation.**

| Mode | Use for | Typical proof type |
|---|---|---|
| **A. Calculation** | Compound interest, debt payoff, mortgage cost, tax comparisons, investment scenarios | Counter/equation reveal |
| **B. System Explanation** | Banking, credit, inflation, insurance, market structure, business ownership, taxation, asset classes | Flow diagram, system map |
| **C. Decision Comparison** | Rent vs. buy, lease vs. own, debt vs. investing, salary vs. equity, cash vs. financing | Chart / comparison bars |
| **D. Behavioral Finance** | Loss aversion, lifestyle inflation, sunk-cost fallacy, status spending, risk tolerance | Scenario simulation |
| **E. Ownership & Wealth** | Equity, cash flow, business ownership, intellectual property, asset accumulation, leverage | Timeline, ownership structure |
| **F. Risk & Protection** | Insurance, emergency funds, diversification, fraud, scams, legal/financial exposure | Scenario simulation, receipt/cost breakdown |

Every mode inherits the same visual identity (§6), scene rhythm (§2), caption rules (§8), and end-card grammar (§9) — only the proof type and hook family change.

**This document defines the modes; it does not implement them.** Only mode A (`compound_100mo_20yr`) has a real, tested implementation as of this lock. Building out B–F is separate, future work — not performed in this pass (see this pass's own stop condition).

---

## 8. Caption Rules

- Phrase-level segmentation (`_split_into_phrases` in `captions.py`), balanced rather than greedy — a greedy fixed-size split reliably produces an orphan fragment ("is too" / "make it") whenever the word count doesn't divide evenly; a balanced split avoids that without changing the word cap itself.
- Secondary to proof graphics: `_SAFE_ZONE_FONT_SCALE` renders lower-zone captions at `0.8x` scale during dense graphic scenes.
- Move to the lower safe zone during hook/proof/payoff/brand_close (any `motion_graphic` scene) so captions never cover key values.
- **Stop entirely before the brand card begins** (`caption_end_time` param to `build_v2_captions`) — a real, confirmed defect: captions used to run straight through `brand_close`, literally repeating its own subtext underneath it.
- Never cover key values; never repeat large on-screen text simultaneously.
- Avoid orphaned prepositions/auxiliaries and one- or two-word fragments unless intentional (`MIN_WORDS_PER_CHUNK`).

---

## 9. End-Card Rules

Standard end card:

```
NDCH FINANCE

THE SYSTEMS BEHIND
MONEY AND WEALTH
```

- **No captions underneath** — the card stands alone (see §8).
- No referral links, no affiliate language, no duplicated slogan.
- Restrained duration, clear brand presence, no desperate call to action.
- Optional spoken CTA: *"Follow NDCH Finance for the systems behind money and wealth."* — only when it fits the script naturally.

---

## 10. Variation Rules and Cooldowns

The template must be **recognizable without becoming repetitive.**

**Preserve across every video:** pacing discipline, typographic hierarchy, color language, proof-first logic, caption behavior, end-card grammar, visual seriousness.

**Vary across every video:** footage, hook type, graphic type, transitions, scene count, proof method, texture, camera movement, visual metaphor, duration.

**Never reuse (cooldown-enforced):** identical opening assets, identical background footage, identical scene sequences, identical hooks, identical payoff compositions, identical title phrases, or the same visual archetype too frequently.

**Cooldown rules (locked, per asset/composition type):**
| Item | Rule |
|---|---|
| Background footage asset | Max 2 reuses within 30 days (`AssetRecord.record_reuse`, already enforced by the asset cache) |
| Same file across scenes in one video | Max 2 scenes may share one file as a documented fallback; 3+ is a quality-gate warning (`background_asset_repetition`) |
| Opening composition (hook family) | Do not reuse the identical hook family for the same topic cluster back-to-back |
| Graphic template | Reuse across topics *within a content mode* is expected and correct (that's the point of the template); reuse of the exact same numbers/topic is not |
| Payoff composition | Do not reuse the identical stacked-reveal wording pattern for two consecutive uploads |
| Metaphor | Rotate visual metaphors for "time passage" (calendar, clock, sunlight, shadow) rather than defaulting to one every time |

---

## 11. Quality Thresholds (Quality Gate)

Checks added specifically to enforce this locked template (`youtube/v2/quality_gate.py`), all optional-field-gated so non-compositor/non-finance callers are unaffected:

| Check | Severity | What it catches |
|---|---|---|
| `captions_stop_before_brand_card` | warn | A caption chunk running into the brand card's window |
| `no_duplicated_end_card_messaging` | warn | A caption overlapping the brand card literally repeating its subtext |
| `no_orphaned_caption_fragments` | warn | Any single-word caption chunk (defense-in-depth on top of `captions.py`'s own merge logic) |
| `final_equation_matches_canonical_source` | **reject** | Contributions + growth ≠ balance — the one defect this whole pass exists to prevent |
| `background_asset_repetition` (pre-existing) | warn | A single asset dominating 3+ scenes |
| `proof_scene_shows_relationship` (pre-existing) | warn | A pilot-topic proof scene not backed by a real graphic |

**Explicitly not implemented** (would require a new QA subsystem, not "the minimum checks needed"):
- *"proof type matches topic"* — would require a topic → proof-type registry and per-mode validation logic that doesn't exist yet (only mode A has any real implementation). Revisit once modes B–F have real templates.
- *"footage is not treated as evidence"* — subjective/semantic; not mechanically checkable from structured scene-plan data without a much larger classification system.

---

## 12. Prohibited Patterns

- Fabricated or placeholder numbers (`counter_spec_for_topic`-style functions must return `None` for topics they don't have a real template for — never a guessed number).
- A displayed final total inconsistent with its own contributed + growth components, at *any* frame, not just the final one.
- Generic phone-scrolling / banking-app / meme-finance / cash-stack / luxury-lifestyle footage standing in for evidence.
- Supporting footage with visible writing in any language, newspaper headlines, tax forms, brokerage interfaces, or institution branding (§5.1 — a confirmed real defect, not hypothetical).
- Captions repeating on-screen graphic text simultaneously, or running into the brand card.
- A return presented as guaranteed (`"assume a 7% annual return"`, never `"you'll get 7%"`).
- Affiliate or referral language of any kind.
- Crimson used as generic decoration rather than risk/loss/warning signaling.
- Forcing a System Explanation / Decision Comparison / Behavioral Finance / Ownership / Risk topic into a calculator-style counter animation because that's the only proof type built so far.

## Examples

**Good:** Proof scene builds contributed → growth (crossover-marked) → final equation (held 1.5–2s+, bordered, mathematically exact at every visible frame). Reset shows a genuinely different environment (planning desk, not the clock). Brand card stands alone, no caption underneath.

**Bad:** Proof scene shows "YOU CONTRIBUTED $24,000" next to a still-counting "FINAL BALANCE $39,412" that doesn't match — a real, confirmed contradiction. Reset reuses proof's own clock footage. Captions repeat "the systems behind money and wealth" while the brand card shows the same words.

---

## Locked vs. Flexible Characteristics

| Locked (never change without a new major version) | Flexible (vary intentionally per video) |
|---|---|
| Void Black background, Bone White / Telemetry Gold color roles | Which specific hook family / proof type per topic |
| Proof-first logic (proof determines visuals, not the reverse) | Footage source, texture, camera movement |
| Numerical-integrity guarantee (canonical source, never contradictory) | Scene count / whether all 7 beats are used |
| Caption safe-zone + stop-before-brand-card behavior | Exact script wording, title phrasing |
| End-card grammar (standalone, no duplicate messaging) | Visual metaphor for time/passage |
| Broad channel positioning (CTA never narrows to calculations) | Specific numbers, specific topic |
