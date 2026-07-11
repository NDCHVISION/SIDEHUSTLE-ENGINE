# Channel Strategies

Builds on [`docs/audits/CHANNEL_VISUAL_IDENTITIES.md`](../audits/CHANNEL_VISUAL_IDENTITIES.md) from the prior audit, refined into the exact format taxonomy V2's Topic & Format Engine ([V2_SYSTEM_DESIGN.md](V2_SYSTEM_DESIGN.md)) scores against. `format_id` values here are what `VideoRecord.format_id` ([DATA_MODEL.md](DATA_MODEL.md)) actually stores — this doc is a live input to code, not just a style guide.

**Guardrail #12 in force**: Luxury is not being changed because Finance and Tech failed. Its section below documents what to *preserve*, not what to fix.

---

## NDCH Finance

**Audience promise**: "See exactly what the money is doing." **Cognitive signature**: *"Oh. That number finally makes sense."*

### Formats
| `format_id` | Name | Structure |
|---|---|---|
| `finance.math_behind` | The Math Behind... | Show the actual calculation, step by step, on screen |
| `finance.hidden_cost` | The Hidden Cost of... | Reveal a cost most people don't account for, with real numbers |
| `finance.x_vs_x` | $X vs. $X | Direct side-by-side comparison, running totals |
| `finance.paycheck_breakdown` | Where Your Paycheck Goes | Receipt/ledger visual, real proportions |
| `finance.after_y_years` | What Happens After Y Years | Timeline, compounding shown visually |
| `finance.real_cost` | The Real Cost of... | Total-cost-of-ownership style breakdown |

### Proof requirements (feeds the Evidence Engine, [EVIDENCE_ENGINE_SPEC.md](EVIDENCE_ENGINE_SPEC.md))
Real calculations, side-by-side comparisons, timelines, account balances, receipts, debt schedules, interest mechanics, tax examples, mortgage examples, investing examples. **Every number on screen must trace back to an actual computed value stored as the video's `proof_asset`** — no "roughly," no invented statistics.

### Visual language ([VISUAL_ENGINE_SPEC.md](VISUAL_ENGINE_SPEC.md) media-mixer default: **motion graphics primary, stock rare**)
Animated numbers, running totals, comparisons, timelines, charts, tables, receipts, ledgers, decision trees, app UI only when the script names a specific app.

### Prohibited
Generic cash footage, random businessmen, handshakes, skylines, generic stock tickers, empty "millionaire mindset" content with no computation behind it, unsupported financial claims (enforced by the Evidence Engine, not just this list).

### Voice/pacing
Fast — hooks are curiosity-gap one-liners; the visual should resolve within 2-3 seconds. Preserves the channel's existing ElevenLabs voice settings (`stability: 0.65`, confident/measured) from `generate_voice.py`.

---

## NDCH Tech

**Audience promise**: "Watch the tool actually work." **Cognitive signature**: *"I did not know you could do that."*

### Formats
| `format_id` | Name | Structure |
|---|---|---|
| `tech.one_prompt` | One Prompt | Show the exact prompt, then the exact output |
| `tech.watch_this_tool` | Watch This Tool Do... | Real-time screen recording of the task completing |
| `tech.before_vs_after` | Before vs. After | Split screen, same task, two methods |
| `tech.replace_this` | Replace This With That | Expensive tool vs. free/cheap alternative, both shown working |
| `tech.60_second_workflow` | 60-Second Workflow | On-screen timer, full workflow start to finish |
| `tech.i_gave_this_ai` | I Gave This AI... | A specific, verifiable task given and completed on screen |

### Proof requirements
Screen recordings, actual input, actual output, visible prompts, timers, workflow comparisons, cost comparisons. **The Evidence Engine must confirm the tool can actually perform the demonstrated task before the script is written** — see [EVIDENCE_ENGINE_SPEC.md](EVIDENCE_ENGINE_SPEC.md) Tech section. This directly targets the audit's finding that 66% of the current catalog uses an identical "AI tool does X" framing with no visible proof.

### Visual language (media-mixer default: **screen recording primary, generic AI footage prohibited by default**)
Real interfaces, cursor movement, split screens, input-output transformations, workflow diagrams, timed demonstrations.

### Prohibited
Glowing robots, holograms, generic fake coding footage, abstract server rooms, futuristic filler, any claim without an accompanying demonstration.

### Voice/pacing
Demonstration-paced — 2-4 seconds to let a UI actually be read, then fast for the reveal. Preserves existing voice settings (`stability: 0.55`, energetic/enthusiastic).

---

## NDCH Luxury — preserve, don't overhaul

**Audience promise**: "Understand why it costs that much." **Cognitive signature**: *"So that is why."*

Per guardrail #12 and the confirmed ~60x performance advantage over Finance/Tech on identical infrastructure ([docs/audits/YOUTUBE_PERFORMANCE_AUDIT.md](../audits/YOUTUBE_PERFORMANCE_AUDIT.md)), **this section changes the least**. The one specific, evidence-backed fix carried over from the audit: cool down the "$50k hotel room" premise (reused ≥9 times) — rotate the *specific object*, keep the *format*.

### Formats
| `format_id` | Name | Structure |
|---|---|---|
| `luxury.why_it_costs` | Why It Costs... | Price justified through specific, verifiable factors |
| `luxury.price_breakdown` | The Price Breakdown | Itemized composition of a price |
| `luxury.what_makes_different` | What Makes This Different? | Direct comparison against a cheaper alternative |
| `luxury.old_vs_new_money` | Old Money vs. New Money | Signaling comparison, two specific objects |
| `luxury.inside_the_craft` | Inside the Craft | Manufacturing/material process |
| `luxury.engineering_behind` | The Engineering Behind... | Technical explanation of why something works/costs what it does |

### Proof requirements
Materials, craftsmanship, construction, scarcity, design, engineering, brand economics, historical significance, price composition — validated by the Evidence Engine's Luxury section (prices, materials, engineering, production, scarcity, and historical claims must be checkable, not invented).

### Visual language (media-mixer default: **object/material detail primary; AI generation permitted when it adds specificity, not as decoration**)
Material close-ups, object detail, architecture, manufacturing, controlled/deliberate pacing, specific price-and-object pairing. The audit's pixel-sampling found the channel's top performer held a static opening frame for ~8 seconds before a real cut — **this pacing is a feature, not a defect; do not "fix" it with faster editing.**

### Prohibited
Endless mansion footage, generic jets, watches unrelated to the specific narration, random sports cars, gold-lit filler, and — the one real change — repeating the identical premise (same object, same price point, same angle) without a genuinely new object or explanation.

### Voice/pacing
Deliberate, unhurried. Faster pacing would work against the "quiet wealth" tone already established and already working. Preserves existing voice settings (`stability: 0.68`, smooth/aspirational).

---

## Cross-channel rules (enforced, not just documented)

- **No shared scoring model across channels** (guardrail #14, [MIGRATION_RISK_REGISTER.md](MIGRATION_RISK_REGISTER.md) risk #9). Topic/hook/visual scoring in [V2_SYSTEM_DESIGN.md](V2_SYSTEM_DESIGN.md) takes this document's per-channel weights as input; Luxury's success does not raise Finance's or Tech's scores for similar-shaped content.
- Every `format_id` above is a valid value for `VideoRecord.format_id` — the Quality Gate ([QUALITY_GATE_SPEC.md](QUALITY_GATE_SPEC.md)) includes a "channel identity match" check that verifies the generated video's format/proof/visual choices actually match this document for its channel.
