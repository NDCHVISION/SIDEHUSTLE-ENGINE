# Weekly trend check, Dec 21, 2026 (Finance, Tech, Luxury)

Second weekly check under `docs/CADENCE_AND_TREND_RULES.md`. Report only: nothing was made public, private or rescheduled.

## How the numbers were read

- **Public lifetime views** from each channel's Shorts and Videos tabs, Dec 21 about 6:50 AM CT (Studio not used; the active channel was not switched). Not 7-day views: older Shorts have had more days, so the earlier window reads high. Counts of 1,000 and up show rounded (1K, 1.2K).
- Each Short is counted on the channel whose tab shows it; its date comes from `pipeline_log.jsonl`.
- Windows: Shorts aged 7 to 14 days = published Dec 7 to Dec 14. The 4 weeks before = Nov 9 to Dec 6 (uploads restarted Nov 15).
- Long-form dates from `docs/YOUTUBE_SCHEDULE.md` and `docs/longform_releases.md`.
- Stall not checked: subscriber history needs Studio.

## Shorts medians

| Channel | Dec 7 to 14 (n) | Median | Nov 9 to Dec 6 (n) | Median | Change | Under 7 days (n) | Median |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Finance | 7 | 40 | 22 | 48 | down 17% | 6 | 18 |
| Tech | 8 | 14.5 | 25 | 45 | **down 68%** | 6 | **483.5** |
| Luxury | 7 | 129 | 14 | 13.5 | **9.6x** | 5 | 22 |

No Shorts went out on Dec 14 (every run failed at script generation, same OpenAI credits error as last week). Luxury's Dec 15 Short was held by the polish gate.

## Triggers

| Trigger | Finance | Tech | Luxury |
| --- | --- | --- | --- |
| Drop | no | week 1 of 2 (down 68%; last week down 43%) | no |
| Rise | no | no (watch: under-7-day median 483.5) | **tripped, 2nd week running** |
| Outlier (5x the Nov 9 to Dec 14 median: 215, 165, 125) | 1 | 5 | 5 |
| Clash | at the line | at the line | ok |
| Stall | not checked | not checked | not checked |
| Long-form | **6 of 6, trips Dec 24** | 5 of 6 | 5 of 6 |

### Rise: Luxury

Dec 7 to 14 winners: How a $50,000 Suite Remembers Preferences 959, The Quiet Rule Behind Luxury Spending 854, Why Many Millionaires Skip the Mercedes Badge 194, The Deed Detail Behind Trusts and Probate 129. Since then: The Quiet Rule for Cash and Cards 1K.

What they share: a status rule seen from inside wealth, one concrete scene, no product pitch. Two "Quiet Rule" titles are the two biggest. This is the same pattern as Dec 14. The Dec 7 voice test is due to be read today (change log); it now has 2 weeks, so rule 4 (3 weeks) puts the verdict at Dec 28. The under-7-day median (22) is lower, so it is not settled.

### Tech: Drop watch and a likely Rise

Dec 7 to 14 sat at a median of 14.5, but the Shorts since Dec 15 run at 483.5: What Your Phone Passcode Leaves Exposed 971, Hide Lock Screen Text on iPhone and Android 997, Three Phone Privacy Mistakes to Fix Right Away 922. Next Monday's window (Dec 14 to 20) will almost surely clear the Drop line. The shared angle: a setting on your own phone you can check in 30 seconds, with something private at stake.

### Outliers (record the angle, feed it to the other channels as a new angle, never a re-upload)

| Channel | Short | Date | Views | Angle |
| --- | --- | --- | --- | --- |
| Finance | A $5,000 Salary Is Not $5,000 to Spend | Dec 13 | 487 | the number on paper vs the number you keep |
| Tech | Hide Lock Screen Text on iPhone and Android | Dec 19 | 997 | one phone setting, private info at stake |
| Tech | What Your Phone Passcode Leaves Exposed | Dec 16 | 971 | same |
| Tech | Three Phone Privacy Mistakes to Fix Right Away | Dec 20 | 922 | same, three-mistakes format |
| Tech | How to Verify an Emergency Call | Dec 9 | 859 | a scam inside one concrete moment |
| Tech | Browser Passwords or a Dedicated Manager? | Dec 10 | 167 | one choice, one risk |
| Luxury | The Quiet Rule for Cash and Cards | Dec 17 | 1K | status rule from inside wealth |
| Luxury | How a $50,000 Suite Remembers Preferences | Dec 13 | 959 | what staff notice |
| Luxury | The Quiet Rule Behind Luxury Spending | Dec 8 | 854 | status rule from inside wealth |
| Luxury | Why Many Millionaires Skip the Mercedes Badge | Dec 7 | 194 | old vs new money |
| Luxury | The Deed Detail Behind Trusts and Probate | Dec 10 | 129 | the paperwork the rich get right |

### Clash: long-forms, next 14 days (Dec 21 to Jan 4)

| Channel | Long-forms (CT) | Gap |
| --- | --- | --- |
| Finance | Dec 22, Dec 24, Dec 29 (5:00 PM) | 48 h, at the line |
| Tech | Dec 22, Dec 24, Dec 29 (5:00 PM) | 48 h, at the line |
| Luxury | Dec 24 5:00 PM, Dec 27 10:00 AM, Jan 3 10:00 AM | 65 h, ok |

Early warning: Finance and Tech have nothing booked after Dec 29, so they reach 14 days without a long-form on Jan 12. Dec 24 still has a long-form on all three channels (holiday, read its numbers with that in mind).

### Long-form trigger

| Channel | Short median | Public long-forms, newest first (views) | In a row under |
| --- | --- | --- | --- |
| Finance | 43 | Debt payoff (Dec 17) 1, Deductibles (Dec 15) 5, Credit card interest 3, RSU taxes 5, Savings vs money market 8, Private jet 13 | 6; the last two reach day 7 on Dec 22 and Dec 24 |
| Tech | 33 | USB chargers (Dec 17) 0, Stop apps tracking 5, Bank spoofing 11, Data brokers 12, Passkeys 2 | 5; the 6th is Dec 22 |
| Luxury | 25 | Michelin (Dec 20) 11, Forbes hotels (Dec 17) 14, Concierges 16, Art and watches 3, Handbags vs cars 8 | 5; the 6th is Dec 24 |

## Other findings

- **Public titles differ from the release chart** on four long-forms (title tests or Studio edits): Finance Dec 17 shows "How to Pay Off $10,000 in Debt Faster and With Less Interest", Tech Dec 17 "Are Public USB Chargers Safe? What Your Phone Can Expose", Luxury Dec 12 "How Hotel Concierges Get Tables When the App Says No", Luxury Dec 20 "What One Michelin Star Really Costs a Restaurant".
- **On the channels but not in `pipeline_log.jsonl`** (still open from Dec 14): `reVvspn-gqI` (Finance), `WdOwiSSIZ8Q` (Tech), `MP0_h00IOvo` (Luxury), plus `b_WFBIQ4Ej4` (Luxury, 75 views, date unknown).

## Proposed fixes (owner decides)

1. Long-form on Finance: if the Dec 15 and Dec 17 long-forms are still under 43 views at day 7, put Finance long-form on hold and keep Dec 22, 24 and 29 private?
2. Tech: add "one phone setting with private info at stake" to the Tech topic library as a generator rule, once next Monday confirms the Rise?
3. Luxury: read the Dec 7 voice test on Dec 28 (3 weeks) and decide then whether "a status rule seen from inside wealth" becomes the Luxury generator rule?
4. Finance and Tech: book a long-form for the week of Jan 5 so neither goes 14 days without one, or let them lapse if 1 is a yes?
5. Log the four uploads above so the catalog and the repeat check see them?
6. OpenAI credits: is the Dec 14 failure fixed for good (all runs since Dec 15 posted), or does it need a top-up alert?
