# Weekly trend check, Dec 28, 2026 (Finance, Tech, Luxury)

Third weekly check under `docs/CADENCE_AND_TREND_RULES.md`. Report only: nothing was made public, private or rescheduled.

## How the numbers were read

- **Public lifetime views** from each channel's Shorts and Videos tabs, Dec 28 around midday CT (Studio not used; the active channel was not switched). Not 7-day views. Counts of 1,000 and up show rounded.
- Dates from `pipeline_log.jsonl`; long-form dates from `docs/longform_releases.md` and `docs/YOUTUBE_SCHEDULE.md`.
- Windows: Shorts aged 7 to 14 days = published Dec 14 to Dec 21. The 4 weeks before = Nov 16 to Dec 13.
- **The "before" window is skewed this week.** On Dec 24 and 25 the weaker older Shorts were made private (Finance 17, Tech 22, Luxury 75; change log Dec 24). Only the survivors are on the public tabs, so the Nov 16 to Dec 13 medians read high. The Dec 21 report's "before" medians (full catalog, Nov 9 to Dec 6) are shown beside them for a fair comparison.
- Stall: public subscriber counts read as a baseline (Finance 37, Tech 6, Luxury 6). No history yet, so not judged.

## Shorts medians

| Channel | Dec 14 to 21 (n) | Median | Survivors Nov 16 to Dec 13 (n) | Median | Dec 21 "before" median | Change vs Dec 21 baseline | Under 7 days (n) | Median |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Finance | 6 | 19 | 13 | 150 | 48 | **down 60%** | 5 | 34 |
| Tech | 6 | 515 | 15 | 203 | 45 | **up 11x** (2.5x vs survivors) | 5 | 64 |
| Luxury | 5 | 15 | 8 | 162 | 13.5 | up 11% (down 91% vs survivors) | 3 | 9 |

No Shorts went out on Dec 14 (OpenAI credits) or on Dec 21 and Dec 22 (every run failed with ElevenLabs 401: credits ran out). That is 2 days in a row on all three channels (rule 3). Runs resumed Dec 23 on the free Kokoro voice (change log Dec 23).

## Triggers

| Trigger | Finance | Tech | Luxury |
| --- | --- | --- | --- |
| Drop | week 1 of 2 (down 60%; last week down 17%) | cleared (last week down 68%) | no |
| Rise | no | **tripped** | no (last week's Rise did not hold) |
| Outlier (5x the Nov 16 to Dec 21 median) | none new | none new (already recorded Dec 21) | none new (already recorded Dec 21) |
| Clash | **Finance goes 14 days without a long-form on Jan 12** | ok | ok |
| Stall | baseline only | baseline only | baseline only |
| Long-form | **tripped (6 of 6 under)** | **tripped on the 6 before Dec 24** | not tripped (2 of the last 2 above) |

### Rise: Tech

Dec 14 to 21 winners: Three Phone Privacy Mistakes to Fix Right Away 1K, Hide Lock Screen Text on iPhone and Android 996, What Your Phone Passcode Leaves Exposed 972. The losers in the same week: Why Memorizing Passwords Can Backfire 3, How to Fact-Check an AI Citation 16, Block External Images in Gmail 58.

What the winners share: one setting on your own phone, checkable in 30 seconds, with something private at stake. This is the angle named on Dec 21, and the Dec 23 Tech topic batch ("one phone, something private at stake") already follows it. Since Dec 23 the same angle runs at a median of 64 (n = 5, under 7 days, free voice plus the Dec 23 new look), so the shape is not yet repeating at the 900+ level.

### Finance: Drop watch

Dec 14 to 21 sat at 19 against a full-catalog 48. Change log before the dip: Dec 16 cover bar re-anchored (all channels) is the only change that shipped before Dec 15. The Dec 23 bundle (new look, Finance topics, free voice) came after the window, so it is not the cause; it starts showing in next week's window. Since Dec 23 Finance runs at 34 (n = 5).

### Luxury: the Rise faded

Dec 14 to 21: The Quiet Rule for Cash and Cards 1K, then 73, 15, 8, 3. Since Dec 23: 5, 9, 15. Two Luxury Shorts logged as uploaded (Dec 23 `5rIbsrJk07w` "Why Wealthy Homes Can Look Plain", Dec 25 `oYlgrCaeX3I` "A Logo or an Invitation?") are not on the public Shorts tab. The Dec 22 length test (~40 s scripts) and the Dec 23 bundle overlap, so this window cannot separate them (rule 5).

### Clash: long-forms, next 14 days (Dec 28 to Jan 11)

| Channel | Long-forms (CT) | Gap |
| --- | --- | --- |
| Finance | Tue Dec 29, 5:00 PM | nothing after; 14 days without one on Jan 12 |
| Tech | Tue Dec 29, 5:00 PM; Tue Jan 5, 5:00 PM | 7 days, ok |
| Luxury | Sun Jan 3, 10:00 AM; Thu Jan 7, 5:00 PM; Sun Jan 10, 10:00 AM | 65 h minimum, ok |

### Long-form trigger

| Channel | Short median | Public long-forms, newest first (views, age) | In a row under |
| --- | --- | --- | --- |
| Finance | 19 to 48 | Tax credit vs deduction 1 (3 d), FDIC 7 (5 d), Debt payoff 3, Deductibles 5, Credit card interest 3, RSU taxes 5 | 6 of 6 |
| Tech | 203 (survivors) | Router security 214 (3 d), GPS in photos 11 (5 d), USB chargers 5, Stop apps tracking 5, Bank spoofing 11, Data brokers 12, Passkeys 2 | 6 in a row before Dec 24; the router video is the first near the Short median |
| Luxury | 111 (survivors) | Private island 2 (1 d), Plain watches 118 (3 d), Michelin 148 (8 d), Forbes hotels 21, Concierges 33, Art and watches 5 | not tripped |

Luxury's last two long-forms are its best so far (Michelin 148, plain watches 118 by day 3), both before the Dec 23 story pilot's first release.

## Other findings

- **Not in `pipeline_log.jsonl`** (still open from Dec 14): `reVvspn-gqI` (Finance, 1K) and `MP0_h00IOvo` (Luxury, 514). `WdOwiSSIZ8Q` (Tech) and `b_WFBIQ4Ej4` (Luxury) are no longer on the public tabs.
- Tech's Dec 24 router long-form (214 by day 3) is the first Tech long-form near its Short median; read it again at day 7 (Dec 31).

## Proposed fixes (owner decides)

1. Finance long-form: 6 of 6 under the Short median. Put Finance long-form on hold after Dec 29 (keep it private), which also settles the Jan 12 gap?
2. Tech long-form: wait for the router video's day-7 number (Dec 31) before deciding on a hold, since it is the first one near the Short median?
3. Tech: write "one setting on your own phone, checkable in 30 seconds, something private at stake" into the Tech generator as a rule (Rise, second week)?
4. Alerts: Shorts failed on all channels Dec 21 and 22 (ElevenLabs 401). Did Discord alert as rule 3 asks, and should a credits check run before the daily job?
5. Luxury: check why the Dec 23 and Dec 25 Shorts are not public (held, private, or removed) and log the result?
6. Log `reVvspn-gqI` and `MP0_h00IOvo` so the catalog and repeat check see them (third week open)?
