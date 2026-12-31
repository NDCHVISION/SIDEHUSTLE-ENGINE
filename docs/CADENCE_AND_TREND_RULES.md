# Cadence and trend rules: NDCH Finance, Tech, Luxury (hard rules, Dec 10, 2026)

The NDCH reels, FREQ, REALMS and the other hub series follow the same rules in NDCH-DREAMFORGE-ENGINE `docs/CADENCE_AND_TREND_RULES.md`.

## What the data says (read Dec 10, 2026)

- **Shorts are already steady.** One a day per channel since Nov 15 (Finance 27, Tech 28, Luxury 27 in 26 days), from the 7:23 AM CT run. That is the predictable rhythm the outside research favours, so the Shorts cadence stays as it is.
- **Gaps did not sink the channels.** Uploads stopped Oct 26 to Nov 14 (runner outage). Tech's best stretch started the week uploads came back (see `channel_reviews/2026-12-06_trend_review.md`).
- **What moves views is topic and channel, not volume.** Money or status inside a concrete scene with a hidden rule travels; how-things-are-made and lecture-style topics don't (Dec 6 trend review, Dec 8 rotation report).
- **Long-form is not landing yet.** Public long-forms sit at 0 to 9 views while Shorts on the same channels reach 30 to 1,200. Up to 2 a week per channel is kept for now, but the long-form trigger below watches it.
- **Christmas week is stacked.** Dec 24, 5:00 PM CT has a long-form on all three channels, and Luxury has Dec 24 and Dec 26. Each channel's long-form schedule is independent, so this is allowed; it is flagged so its numbers are read with the holiday in mind.

## Hard rules

1. **Fixed slots beat volume.** Shorts stay at one a day per channel. Long-form keeps a fixed weekday and time per channel. Never add volume to chase views.
2. **No repeats.** The polish gate already holds a repeated topic or title. A double upload of the same Short (as on Dec 1) is a bug to fix in the pipeline, not a post.
3. **No dead air.** If the daily run fails 2 days in a row on a channel, Discord gets an alert and the owner is told.
4. **Judge on 7-day views** (owner decision, Dec 2026). Day-1 views stay a secondary column. No cadence or format decision on fewer than 10 Shorts or 3 weeks of data.
5. **One change at a time, dated.** Every change to topics, voice, length, hook, cover or schedule gets a line in the change log below on the day it ships. Changes that ship together can't be told apart (the Nov 22 bundle).
6. **Monitoring reports, the owner decides.** The weekly check flags; it never makes a video public, private or reschedules one on its own.

## Weekly trend check (every Monday)

Compare each channel's 7-day median views for Shorts aged 7 to 14 days with the 4 weeks before, and save the result to `docs/channel_reviews/YYYY-MM-DD_trend_check.md`.

| Trigger | Threshold | What happens |
| --- | --- | --- |
| Drop | 7-day median down 50% or more, two weeks running | Find the change-log entry before the drop; propose undoing that one change |
| Rise | 7-day median up 2x or more | Name what the winners share; propose it as a topic-library or generator rule |
| Outlier | Any Short at 5x its channel median or more | Record topic, hook and length; feed the angle to the other channels as a new angle, never a re-upload |
| Clash | Two long-forms on one channel within 2 days, or a channel with no long-form for 14 days while long-form is on | List it and the proposed date |
| Stall | 0 net subscribers on a channel for 3 weeks | Review that channel's topic mix |
| Long-form | 6 long-forms in a row on a channel under that channel's Short median at 7 days | Propose putting long-form on hold there (owner decides) |

**Voice:** `docs/VOICE_REPORT.md` compares the free voice with ElevenLabs on 7-day views and percent watched (generated; don't edit). Read it in the weekly check while both voices are in use.

## Change log

| Date | Channel | Change | Read it again on |
| --- | --- | --- | --- |
| Nov 22, 2026 | all | rotation experiment, ~30 s scripts, per-channel point of view, scheduled publish (shipped together) | done (Dec 8 report) |
| Dec 7, 2026 | Luxury | earlier voice and wealth-contrast angle restored (test) | Dec 21 |
| Dec 9, 2026 | Tech | Instagram Trial Reels on | Dec 30 |
| Dec 10, 2026 | all | these cadence and trend rules adopted | Dec 31 |
| Dec 11, 2026 | all | cover judge and script fallback moved off OpenAI models being shut down (gpt-5 today, gpt-4o/gpt-4.1 Jan 14); same prompts, same calibrated bar | Dec 25 |
| Dec 12, 2026 | all | long-form API route gains a revision pass (fact audit against the Perplexity brief, first-15-seconds hook, open-loop payoff, retention rhythm, copy rules); ChatGPT-saved scripts unchanged | first API-written long-form + 7 days |
| Dec 14, 2026 | Luxury | Clash fix: Michelin long-form moved Sat Dec 19 to Sun Dec 20 10:00 CT, Private Island Sat Dec 26 to Sun Dec 27 10:00 CT (each pair now 65 h apart); teasers unchanged | Jan 3 |
| Dec 14, 2026 | all | Shorts cover heroes are written with no text on them (no labels, tags, prices); fix, not a test, after all 3 covers on Dec 15 missed the bar on stray text | Dec 21 |
| Dec 16, 2026 | all | Shorts cover bar re-anchored for the new judge model: it re-scores 8 covers already live and passes new covers that score like them (tolerance and floor clamped); Shorts given up under the old bar get fresh rounds | Dec 23 |
| Dec 22, 2026 | Luxury | Shorts length test: ~40 s scripts (100 to 120 words) vs the ~30 s default; voice unchanged (kept after the Dec 21 verdict) | Jan 5 |
| Dec 17, 2026 | all | Long-form: replenish briefs after Tech exhausted its list; screen saved and API picks against logged topics/titles and reviewed aliases. No change to release slots, voice or covers. | first new topic per channel + 7 days |
| Dec 23, 2026 | Luxury | Long-form pilot: inside-wealth packaging plus story-shaped scripts (`longform_style: story`), shipped together as one format; Shorts, Finance and Tech unchanged | Feb 4 |
| Dec 23, 2026 | all | Voice: when ElevenLabs can't be used (credits ran out Dec 21), videos use the free Kokoro voice instead of failing. Each log row has `voice_provider`; read free-voice videos apart from the rest, including in the Luxury length test and long-form pilot | first 10 free-voice Shorts + 7 days |
| Dec 24, 2026 | Finance | Shorts structure test: one specific open loop mid-script, every other day vs the usual structure (`script_structure` in each log row). Compare 7-day views and average percentage viewed between the two, free-voice videos only against free-voice | Jan 20 (10 Shorts each + 7 days) |
| Dec 23, 2026 | all | New look (`youtube/studio_render.py`): cover-style headline from the first frame, brand-graded footage, channel type for captions, counting numbers, one subscribe moment, free original music and effects. Ships with stronger hook and no-follow-line script rules, so read before/after as one package | Jan 6 |
| Dec 24, 2026 | all | Opening test: two days with the moving 3D object, two days with the headline over the first shot, so it does not line up with the Finance structure test, which switches daily (`render.opening` in the log; read with `python youtube/opening_report.py`, within a channel only) | Jan 13, or 8 Shorts per side with 7-day views |
| Dec 23, 2026 | Finance | Topics move from "how it works" to the number on paper versus the number you keep: 46 new topics go out first, and the point of view changes to match | Jan 6 |
| Dec 23, 2026 | Tech, Luxury | 23 Tech topics (one phone, something private at stake) and 17 Luxury topics (one room, one unwritten rule) added to the libraries | Jan 6 |
| Dec 23, 2026 | all | Long-form: designed covers in three layouts (`youtube/covers.py`), title cards for each part, free music. Release slots unchanged | first 3 long-forms per channel + 7 days |
| Dec 24, 2026 | Tech | Voice test: free voice every other day, ElevenLabs between (`voice_plan` in each log row). Counts from the first ElevenLabs Short after credits renew (due Dec 28). Replaces the before/after voice read, which the Dec 23 new look made unfair | Jan 29 (10 Shorts each + 11 days for percent watched) |
| Dec 24, 2026 | all | New channel pages live (banner, description, keywords, trailer, 11 playlists, two playlist rows on each home page). Older weak Shorts made private: Finance 17, Tech 22 (Dec 24), Luxury 75 (Dec 25) | Jan 24 |
| Dec 26, 2026 | Luxury | Story long-form: first script turned down (23 disclaimers, no conflict, thin research). Story research now asks for documented incidents, scripts over 2 disclaimers are rejected in code, cover prices must be the real unit price, and a cover never repeats the object on the last two. Billionaire check-in rewritten by hand | Feb 4 (pilot verdict) |
| Dec 28, 2026 | Finance | Long-form on hold (`longform_on_hold: true`): 6 of 6 long-forms under the Short median at 7 days (Dec 28 trend check). The weekly Monday run skips Finance; Shorts unchanged. Also: Discord warning when ElevenLabs credits run low or a channel has no Short for 2 days (rule 3, `youtube/credits_check.py`), report only | Jan 25 |
| Dec 30, 2026 | Tech, Luxury | Long-form craft rules from the Gemini review: on-screen graphics, say it once, cover paid off in the opening, no pun clips, planted object returns. Lands inside the Luxury pilot, so Jan 21 and 28 test the format and these rules together | Feb 4 |

### Long-form refill check

Run `python youtube/longform.py --topic-queue` during the weekly check (or add
`--channel tech`). It reads the local log and queues only. Missing history is
an error. The preview exits nonzero if any selected channel is empty.

At eight remaining, review another batch against this channel’s catalog, saved
scripts, and first-seven-day results. Keep one concrete decision per brief in
`youtube/longform_topics.yaml`, with a visible stake, a source the researcher can
check and a test viewers can run. Keep the opening question or the premise
before the colon stable. Remove duplicates rather than resetting the log.
Record known alternative phrasings under `_ALIASES` in `youtube/longform.py`;
novel paraphrases still need editorial review. The scheduler uses fresh saved
scripts first, then the listed briefs in order, and stops rather than recycling.
It does not generate or approve its own future topics.
