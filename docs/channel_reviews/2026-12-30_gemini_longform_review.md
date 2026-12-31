# Gemini review of two long videos (Dec 30, 2026)

Reviewer: Gemini (Neon). It got the script, the cover and one frame about every 5 seconds. It did not see motion or hear the voice, music or sound, so none of that is scored. One pass per video.

| | Billionaire check-in (7azu-gatiRo, Luxury, Jan 14) | Phone trade-in (l1_vO-QWv6k, Tech, Jan 5) |
| --- | --- | --- |
| **Overall** | **6.4** | **5.5** |
| Hook | 7.2 | 6.5 |
| Script: story and pacing | 8.1 | 4.8 |
| Accuracy and usefulness | not asked | 8.2 |
| Footage match | 4.3 | 3.5 |
| Variety and look | 5.2 | 5.8 |
| Cover and title | 7.4 | 5.2 |
| Payoff and ending | 6.8 | 4.5 |

## What would raise each to a 9 (Gemini's estimate)

**Billionaire:** swap about 20 mismatched clips (+1.2); on-screen graphics for the luggage tag, the hotel software, the court vote and the Sony names (+0.7); a tighter hook and shorter room list (+0.4); a cover that shows a real luxury place (+0.3).

**Trade-in:** cut the repeats, 9:46 to about 6:00 (+1.2); swap the pun clips and show the real menu paths (+1.1); a cover that says trade-in or wipe (+0.6); a faster hook and real Android steps (+0.6).

## Checked against the build

- **Wrong:** "Part 5 and 6 title cards are missing" (every part has one; the 5-second samples missed them), "opens on a static card" (the object moves), "no color grade" (every clip is graded, though bright daytime shots still stand out).
- **Right:** daytime clips under night lines, old phones in a modern hotel, moving boxes under "transfer", a skyline where the luggage tag should be. In the trade-in script, part 7 repeats part 6, and the opening never says the cover's "2,400".
- **Not adopted:** six minutes. Long videos stay at 8 minutes or more (owner's floor), so the fix is new material in place of repeats.

## What changed in the engine

| Lesson | Where it lives now |
| --- | --- |
| Show the menu, document or list | `youtube/screens.py`: a script can put up to two graphics in a section, timed to the words. Every number on one must be spoken |
| Say it once | Writer and editor prompts, plus `craft_problems()`: a section that repeats another goes back for a rewrite |
| Pay the cover off in the opening | Prompt, plus a check that the cover's number is spoken there |
| No pun clips, right time of day and era | `youtube/clip_rules.py` checks every search and every clip's own name, plus both prompts |
| The planted object returns at the end | `STORY_RULES`, "SHOW THE OBJECT" |
| Let Gemini watch the real thing | Each build saves small `review/part_N.mp4` clips with its run |

A draft that breaks a rule is rewritten, then repaired up to twice. What is left shows in Discord as "Fix before scheduling". The checks never cancel a video. Run against the two reviewed videos, `clip_rules.py` rejects eight of the clips they used, including the calculator, fence, boxes and rotary phone Gemini named.

The trade-in cover changed to "3 CHECKS FIRST" with a warning on the 3D phone (Dec 30).

**Status, Dec 31, 2026:** everything is live, on-screen graphics included. Prompt lines: Astra 6.3, Dec 31, 2026, 7.8 overall before edits (opening 7.5, last section 8, say it once 6.5, footage searches 9, graphics 6.5, planted object 8.5). Its version replaced every line under 9; the replacements were not re-scored.

## Next read

Run the next long video through Gemini with the review clips and compare footage match first (4.3 and 3.5 now). Same prompt, new chat, one video per chat. AI scores move between runs, so a change under about half a point means nothing.
