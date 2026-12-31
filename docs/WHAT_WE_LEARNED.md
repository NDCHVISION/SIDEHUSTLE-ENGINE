# What the experiments taught us

One page, kept current. Each line is something we tested, what happened, and the rule it left behind. Details live in `docs/channel_reviews/`; dated changes live in `docs/CADENCE_AND_TREND_RULES.md`.

## Proven, now the rule

| We tried | What happened | The rule now |
| --- | --- | --- |
| Generic wealth and money topics, repeated for months (Mar to Sep) | 17 uploads of "assets that make money while you sleep", 19 of "the truth about getting rich"; most sat under 50 views | A topic goes out once per channel. New topics come from the lane files in `youtube/topics/` |
| "How it works" lessons (Oct to Dec) | Finance median about 40; Tech and Luxury near 5 | Open on a person with something at stake, never on a definition |
| Every topic on every channel (Nov 22 to Dec 6) | The channel mattered more than the topic. Luxury subjects traveled best | Each channel keeps to its own subject. Borrowed hits stay up if they passed 100 views |
| Luxury's earlier voice back (Dec 7) | 7-day median from about 5 to 127 | Kept: the view from inside wealth, one scene, one unwritten rule |
| Phone settings with something private at stake (Dec, Tech) | 971, 994 and 1,023 views, against a median near 15 | Tech's main lane: one screen, one risk, one fix |
| The number on paper against the number you keep (Finance) | 487, the best Finance subject of its own | Finance's main lane |
| Premium covers on plain videos | About 95% of Shorts views come from the feed, which never shows a cover; 59 to 67% swiped away | The video opens looking like its cover (Dec 24) |
| Leaving every upload public | Pages filled with near-copies: a dozen "$50K hotel room" Shorts | Retire on a rule, below |
| Stock clips by search order | A diabetes kit for "man testing phone", blood samples for "butler white gloves" | Clips are ranked by whether their own name matches; bad shoots are blocked whole |

## Still being tested

| Test | Where | Read it |
| --- | --- | --- |
| Opening: 3D object or first shot under the headline, two days each | all, `render.opening` | Jan 13 |
| One open loop in the middle of the script, every other day | Finance, `script_structure` | Jan 20 |
| About 40 seconds instead of 30 | Luxury | Jan 5 |
| Story-shaped long videos | Luxury | Feb 4 |
| Free voice or ElevenLabs | all, `docs/VOICE_REPORT.md` | weekly |

Too much changed on Dec 24 to credit any single part of the new look. Only the tests above are clean.

## Retiring videos

Once a month, after the weekly check:

1. Run the **Channel Pages** workflow with `propose`. It lists public Shorts at least 14 days old and under the bar: 50 views on Finance and Tech, 100 on Luxury.
2. Read the list. Take out anything worth keeping, and add near-copies of a stronger video.
3. Run it again with `retire` and the file's name. It sets them to private; nothing is ever deleted.

Long videos stay up whatever their views: watch hours from private videos do not count toward the YouTube Partner Program. Retiring tidies the page a visitor sees. It does not buy reach.

## Dec 26, 2026: why the first Luxury story failed

- The fact-checker labelled every soft line, so a thin brief became 23 disclaimers in nine minutes. Weak fact: cut it. Never hedge it on air.
- A story needs reported material: a place, a year, a price, a mistake. Research now asks for incidents, not standards.
- "$24,000 room" was three nights at $8,000. Covers use the real unit price.
- Two long videos close together used up the stock library's hourly limit. Build them one at a time.

## Dec 30, 2026: what keeps our long videos from a 9

Gemini scored two finished long videos 6.4 and 5.5 (script, cover and frames only). Details: `docs/channel_reviews/2026-12-30_gemini_longform_review.md`.

- Footage match was the weakest score both times (4.3 and 3.5). A clip that contradicts the line, or puns on it, costs more than a plain one.
- When the script describes a screen, a document or a list, put it on screen. Someone at a laptop shows nothing.
- A tip belongs to one section. Repeats were the trade-in video's biggest loss.
- The cover's number or question is answered in the first 15 seconds.
- The object the opening points at comes back in the last shots.
