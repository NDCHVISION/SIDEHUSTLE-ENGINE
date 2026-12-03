# Brand outreach

Spec ads made for brands, and who they were sent to. This folder lives in this private repo on purpose: it holds contact routes, replies and other brands' trademarks, so none of it belongs in the public DreamForge hub.

## Files

- `tracker.csv`: one row per brand pitched. Opens in Excel, Numbers or Google Sheets.
- `spec-ads/<brand>-<product>/README.md`: the concept, beats, versions and known limits for each spec ad.
- Videos are never committed. Each finished spec ad goes on a private GitHub release named `spec-<brand>-<product>-v<N>`, linked from its README.

## Tracker columns

| Column | What goes in it |
|---|---|
| id | 001, 002 … in the order the spec ads were made |
| status | idea, in production, ready, sent, followed up, replied, pilot, paid, passed, closed |
| first_sent | Date the first pitch went out (YYYY-MM-DD) |
| follow_up_due | About 7 days after first_sent |
| follow_ups_sent | Stop at 1 per channel, then move on |
| portfolio_ok | `yes` only once the brand has said in writing that the work can be shown publicly |

## Outreach rules

- One pitch per channel, spaced out. One short follow-up about a week later, ideally with something new. Then stop.
- Say plainly that the ad is AI-made.
- Before accepting any paid work: get UTHealth outside-activity approval (HOOP 20) first.

## Showing spec work to other brands

- **Private pitches (OK):** sending a spec ad privately to another prospect, labeled as spec work.
- **Public (website, social, reels):** only when `portfolio_ok` is `yes`. Until then, show public examples made for an invented brand, or show the work without the real bottle, logo or name.
- Any public spec piece carries a visible line: "Spec work. Not commissioned by or affiliated with <brand>."
- Never post a spec ad in a way that could pass for the brand's own ad, and never run it as a paid ad.
