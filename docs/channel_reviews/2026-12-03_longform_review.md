# Long-form review, Dec 3, 2026

Three long-forms reviewed: the one the owner rated best, and the next release picked for
each of the other two channels. Lessons from this review are now rules in
`youtube/handmade_longform/README.md` and the long-form script prompt.

## Luxury Handbags vs. Cars: Which Holds Value? (Luxury, gxc8Ukp4vxo)

Public since Dec 2, 2026, 7:03 PM CT. 7:37 long, 1,221 words, 8 sections.

- **Worked:** the title is one plain question about two things everyone can picture. The
  cover asks the same question in two words ("BAG OR CAR?") over one hero object, with the
  NDCH logo. Short, tight sections, one of them spent explaining the headline number
  ("What 282% Really Means"), and a practical buying test before the takeaways.
- **Weaker:** it runs under 8:00, so it has no mid-roll ads (newer builds are held to
  8:00+). Two of its three cover-text options were vague ("Value After Five Years").
  Too early for retention data.

## High-Yield Savings vs Money Market Account vs Money Market Fund (Finance, b1fBU2UCXas)

11:05, 1,764 words, 9 sections. Audio -1.6 dBTP. Cover 9.47 with logo ("$50K CASH / $250 LESS/YR").

- **Worked:** the opening puts two $50,000 accounts side by side at the same rate, one
  insured and one that can lose value. Clear worked math on $10,000 and $50,000.
- **Improve:** title A lists three product names and reads dry; title B ("Where to Park
  $50,000 in Cash: The Math on 3 Options") matches the cover and is the stronger hook.
  Studio shows the A/B title test as ineligible while the video is private. The script reads neutral; the dark
  edge is only in the closing line.

## How to Remove Your Personal Information From Data Brokers (Tech, WwLtwHiet8o)

10:37, 1,679 words, 9 sections. Cover 9.45 with logo ("YOUR ADDRESS FOR SALE"). Built before
the true-peak gate, so its peak runs hot (YouTube re-encodes it; the owner chose to ship as built).

- **Worked:** strong stake, a practical audit, free steps first, and a math check on paid services.
- **Improve:** the opening line is a California statistic; the viewer's own address for
  sale is the stronger first picture. Title B ("Your Address Is for Sale Online") matches
  the cover; title A is the plain search title; both are loaded as the A/B pair.

## Fixed in the pipeline

- True peak over -1 dBTP now fails the build after a limiter and up to two lower-level
  retries (`youtube/final_qa.py`), instead of only warning.
- The long-form prompt asked for 3 hashtags; it now asks for 7 with the channel tag first,
  plus the copy rules above.
