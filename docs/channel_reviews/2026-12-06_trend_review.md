# Trend review: what changed, and when views moved (Dec 6, 2026)

Views are **lifetime public views** read from each channel's public Shorts tab on Dec 5, 11:55 PM CT
(raw snapshot: `2026-12-06_public_views_snapshot.txt`), joined to `pipeline_log.jsonl` and
`pending_ab_tests.json` by video id. Day-1 views are what the A/B tester recorded about 24 h after upload.

Caveats: Shorts made private in the Nov 22 cleanup (under 30 views, posted before Nov 15) aren't on the
public pages, so medians before Nov 15 run high. Day-1 views before Oct 9 were not tracked (all 0).
Cells hold 3 to 13 videos, so single hits move them.

## 1. Day-1 views understate the slow risers

The rotation report uses day-1 views. Several Shorts kept climbing long after day 1:

| Short | Channel | Day 1 | Now |
|---|---|---|---|
| QR Code Scams: Check Before You Tap | Tech | 0 | 236 |
| Erase Photo Location Data Before Posting | Tech | 26 | 203 |
| Why Long-Lasting Buyers Check the Repairs | Tech | 197 | 620 |
| How to Wipe a Phone Before You Sell It | Finance | 283 | 617 |

Most of the late risers are on Tech. Judging Tech on day 1 alone made it look dead. **Fix:** report 7-day views.

## 2. Change timeline against channel medians

Weekly median views per Short, by the channel it was posted to:

| Week of | Finance | Tech | Luxury | Changes that shipped |
|---|---|---|---|---|
| Aug 31 to Sep 14 | (privated) | (privated) | 52 to 88 | old luxury formula: "billionaire / wealthy / secret" voyeur topics, evergreen repeats, ~40 s |
| Oct 5 | 3 | 2 | 3 | **Oct 9 #18:** stop repeating topics and hooks, rotate formats. **Oct 10 #20:** synced captions, hook card, 2 s cuts, music bed |
| Oct 12 to 19 | 62 to 64 | 4 to 7 | 4 to 5 | **Oct 25:** hooks rewritten, "secret" hooks dropped, Tech narrowed to privacy/security, Luxury category 22 |
| Oct 26 to Nov 14 | — | — | — | uploads stopped (self-hosted runner) |
| Nov 9 to 16 | 34 to 162 | **62 to 205** | 6 | luxury Shorts posted to Tech by mistake (Nov 15 to 20) |
| Nov 23 | 54 | **1** | 4 | **Nov 22:** rotation starts; #32 ~30 s scripts plus editor pass; #36 per-channel point of view, "secret" banned in titles, editor softens claims; #35 scheduled publish |
| Nov 30 | 33 | 2 | 20 | Nov 25 #46: hook card, title test, footage in script order; Nov 30 automatic covers |
| Dec 5 (hours old) | 929 + 807 (teaser) | **976** | 5 + 20 (teaser) | too fresh to attribute; recheck Dec 8 |

## 3. What the timeline says

**Luxury broke on Oct 10, on topic, not production.** Up to Oct 9 its Shorts were wealth voyeurism
("Why Rich People Love Boring Houses" 796, "Inside a $50,000/Night Hotel Room" 751, "Things Poor
People Buy That the Wealthy Avoid" 841). Repeats of the same evergreen topics kept landing: the hotel-room
topic hit 499 to 751 more than once. On Oct 10 the generator stopped repeats and moved to "how luxury
things are made" (F1 budgets, cigars, cashmere, tailoring), and the channel fell to 0 to 13 overnight.
The new production is not the cause: the same build with status/money topics did 326 to 756 on Tech
(Nov 15 to 24). The Nov 22 rules then went further against the old formula: "secret" banned from titles,
and a point of view that says "admiring craft without flaunting wealth". The luxury titles since read like
lectures ("A Windfall Is a Planning Test, Not a Shopping Spree" 0, "Luxury Hotel Lighting: Calm by Design" 11).

**Tech's pickup is real, but it is driven by other niches' topics.** The Tech channel came alive the week
luxury Shorts landed there by mistake (median 62). Tech's own privacy topics on Tech have a median of 16.
Its hits are luxury or money topics: Repairs 620, Handbags 756, and today "Card Approved Doesn't Mean
Settled" (a finance topic) at 976 within hours.

**Finance is the steady base.** A median of 33 to 64 every week, plus most of the big hits from other
niches (USB 1,295, Private-Jet FBO 1,165, Wipe a Phone 617, Birkin 929 today).

**What the hits share, across every channel:** money or status, inside a concrete scene, with a hidden
rule (USB port, private terminal, Birkin access, card approved but not settled, handbags that appreciate).
Topics on how luxury things are made, or lessons that tell the viewer how to behave, do not travel.

**Nov 22 bundle.** Tech's weekly median fell from 62 to 1, and Finance's own-topic Shorts from about 64
(Oct) to about 38. That week the rotation started and #32, #35 and #36 shipped together, so the cause
can't be separated. The bundle is suspect, especially the shorter length and the softening editor.

## 4. Recommendations, one variable at a time

1. **Experiment report:** use 7-day views, keep day 1 as a secondary column.
2. **Luxury, change back first (clearest drop):** restore the wealth-contrast angle in the point of view
   and topic library. Bring back the proven evergreen subjects (rich vs. everyone, hidden spending rules,
   inside a $50k room, billionaire weekends, boring houses) as new angles, never re-uploads. Allow
   "secret" and "billionaire" in Luxury titles with a cap, such as 1 in 5. Run it on the Luxury channel
   only for 14 days.
3. **Length test after that:** Luxury at ~40 s (the old hits ran 0:40 to 0:42) against the current ~30 s.
4. **Tech stays on.** Feed it money and status topics from the hidden-risk lane, not pure settings tutorials.
5. **Finance stays as is.** It keeps the cross-niche hidden-risk topics.
6. **Fix:** a guard against double uploads (three Shorts posted twice on Dec 1). Make the two UK Shorts
   from Nov 24 private if they're still up.
7. **Recheck Dec 8** to see whether today's spike holds.
