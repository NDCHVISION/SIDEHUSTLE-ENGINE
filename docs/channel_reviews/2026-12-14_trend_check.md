# Weekly trend check, Dec 14, 2026 (Finance, Tech, Luxury)

First weekly check under `docs/CADENCE_AND_TREND_RULES.md`. Report only: nothing was made public, private or rescheduled.

## How the numbers were read

- **Public lifetime views** from each channel's Shorts and Videos tabs on Dec 14, about 2 PM CT (Studio not used; the active channel was not switched). These are not 7-day views: older Shorts have had more days, so the earlier window reads high.
- Windows: Shorts aged 7 to 14 days = published Nov 30 to Dec 7. The 4 weeks before = Nov 2 to Nov 29 (uploads only restarted Nov 15).
- Long-form dates come from `docs/YOUTUBE_SCHEDULE.md` and `docs/longform_releases.md`.
- Stall not checked: subscriber history needs Studio.

## Shorts medians

| Channel | Nov 30 to Dec 7 (n) | Median | Nov 2 to Nov 29 (n) | Median | Change | Under 7 days median |
| --- | --- | --- | --- | --- | --- | --- |
| Finance | 9 | 60 | 15 | 38 | 1.6x | 50 |
| Tech | 11 | 25 | 20 | 44 | down 43% | 12 |
| Luxury | 9 | 68 | 8 | 4.5 | **15x** | 106 |

## Triggers

| Trigger | Finance | Tech | Luxury |
| --- | --- | --- | --- |
| Drop | no | no (down 43%, needs 50% two weeks running) | no |
| Rise | no | no | **tripped** |
| Outlier (5x the Nov 2 to Dec 7 median: 48, 32, 14) | 7 | 10 | 8 |
| Clash | at the line | at the line | **2 pairs** |
| Stall | not checked | not checked | not checked |
| Long-form | 4 of 6 | 4 of 6 | 3 of 6 |

### Rise: Luxury

Winners in the window: Can a Bag Reveal Old Money? 262, Why Many Millionaires Skip the Mercedes Badge 193, What Uninstalling an App Leaves Behind 111, plus `MP0_h00IOvo` 514 (not in the pipeline log, see below). The week after keeps it up: The Quiet Rule Behind Luxury Spending 853, How a $50,000 Suite Remembers Preferences 886.

What they share: a status rule seen from inside wealth (old vs new money, what the rich do not say, what staff notice). The Dec 7 voice test (change log) covers only one Short in this window, so the rise started before it (Dec 2 to 5). The Dec 14 Luxury week-1 review reads the same pattern.

### Outliers (record the angle, feed it to the other channels as a new angle)

| Channel | Short | Niche | Views |
| --- | --- | --- | --- |
| Finance | What to Do at a Public USB Port | tech | 1,296 |
| Finance | What Happens to Your Data in a Phone Trade-In? | tech | 1,201 |
| Finance | Private Terminal, Same Security Rules | luxury | 1,165 |
| Finance | `reVvspn-gqI` (not in the pipeline log) | ? | 1,071 |
| Finance | A Birkin Sellout Doesn't Prove Rarity | luxury | 1,035 |
| Finance | Factory Reset vs. Deleting Files Before a Sale | tech | 618 |
| Finance | A $5,000 Salary Is Not $5,000 to Spend | finance | 470 |
| Tech | Card Approved Doesn't Mean Settled | finance | 1,233 |
| Tech | How to Verify an Emergency Call | tech | 857 |
| Tech | That QR Code Sticker Could Be a Trap | tech | 830 |
| Tech | Luxury Handbags vs. Cars: Value Growth Explained | luxury | 756 |
| Tech | Why Long-Lasting Buyers Check the Repairs | luxury | 620 |
| Tech | The Old-Money Blazer Rule: Fit Beats Logos | luxury | 546 |
| Luxury | How a $50,000 Suite Remembers Preferences | luxury | 886 |
| Luxury | The Quiet Rule Behind Luxury Spending | luxury | 853 |
| Luxury | `MP0_h00IOvo` (not in the pipeline log) | ? | 514 |

Left out: smaller Tech outliers (166 to 378) and Luxury's 89 to 262 group (bag and old money, Mercedes badge, trusts, app data). Common thread: money or status at risk inside one concrete scene, often a niche posted on another channel by the rotation.

### Tech: watch item

Down 43% in the window, and Shorts under 7 days old sit at a median of 12. Not a Drop yet. If next Monday's 7 to 14 day median (Dec 7 to 13 Shorts) is also down 50% or more, the Drop trigger fires; the changes to check first are Dec 7 (money-risk topics added) and Dec 11 (cover judge and script fallback model move).

### Clash: long-forms on one channel within 2 days (Dec 14 to Dec 28)

| Channel | Long-forms (CT) | Gap |
| --- | --- | --- |
| Luxury | Dec 17 5:00 PM, Dec 19 10:00 AM | **41 h** |
| Luxury | Dec 24 5:00 PM, Dec 26 10:00 AM | **41 h** |
| Finance | Dec 15 and 17, Dec 22 and 24 (5:00 PM) | 48 h, at the line |
| Tech | Dec 22 and 24 (5:00 PM) | 48 h, at the line |

No channel goes 14 days without a long-form.

### Long-form trigger

Every public long-form sits under its channel's Short median at the time of reading: Finance 1 to 12 views (Short median 60), Tech 2 to 10 (25), Luxury 3 to 8 (68). Counts in a row: Finance 4, Tech 4, Luxury 3. At the current pace Finance and Tech reach 6 by about Dec 17 and Dec 22.

## Other findings

- **Dec 14 Shorts did not post** on any channel: every Daily Upload run today failed at script generation (OpenAI out of credits, already logged in `2026-12-14_luxury_week1.md`). Rule 3 alert fires if Dec 15 also fails.
- **On the channels but not in `pipeline_log.jsonl`**: `reVvspn-gqI` (Finance, Dec 5), `MP0_h00IOvo` (Luxury, Dec 5), `WdOwiSSIZ8Q` (Tech, Dec 5). The catalog and the repeat check can't see them (CLAUDE.md: anything uploaded outside the pipeline must be logged).

## Proposed fixes (owner decides)

1. Luxury Rise: make "a status rule seen from inside wealth" a Luxury generator rule, after the Dec 21 voice-test verdict (rule 4: no decision on under 3 weeks)?
2. Luxury clash: move Dec 19 to Sat Dec 20 10:00 AM and Dec 26 to Sun Dec 27 10:00 AM, so each pair has 48 h or more?
3. Long-form: if Finance and Tech hit 6 in a row, put long-form on hold on those channels?
4. Log the three Dec 5 uploads above so the catalog and repeat check see them?
5. Top up the OpenAI credits so the Dec 15 runs post?
