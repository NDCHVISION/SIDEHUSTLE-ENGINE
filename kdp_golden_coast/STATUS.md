# NDCH Golden Coast Studios: books and printables

Running log of what is done, what is live, and what is waiting. Update it every time something ships.
Imprint and author name on every title: **NDCH Golden Coast Studios** (arch-and-Y logo).

## Catalog

| Book | Format | KDP status | Price | Royalty/copy | ISBN |
|---|---|---|---|---|---|
| Black History Word Search, Large Print Vol 1 (80 puzzles) | Paperback 8.5x11, 103 pp | In review (submitted Dec 9, 2026) | $9.99 | $3.15 | 9798150824201 |
| Black History Word Search, Large Print Vol 1 | Hardcover 8.25x11, 104 pp | In review (submitted Dec 9, 2026) | $19.99 | $4.50 | 9798150838338 |
| Cozy Christmas Critters coloring book | Paperback | In review (submitted Dec 9, 2026) under old author name "Golden Coast Studio" | $9.99 | | |
| Black History Word Search for Kids Vol 1 (40 puzzles, ages 8-12) | Paperback 8.5x11, 53 pp | Built and checked, NOT uploaded (waiting for a paperback slot) | $9.99 planned | $3.15 | KDP free ISBN at upload |

KDP title ID for the Black History paperback and hardcover: A4RZGTDF4NW.

## Pending

- **Sat Dec 12, 2026, 6 PM Central:** the weekly paperback slots reset (2 new paperbacks per week, Sunday 00:00 UTC). Upload the kids' edition from `books/black-history-kids-vol1/`. Categories: Children's Books > Activities > Word Search; Children's Books > History > United States; Children's Books > People & Places > United States > African American. Reading age 8 to 12. AI disclosure: texts, entire work, minimal editing (Claude); images, one or a few, minimal editing (Canva AI cover art). Second slot: open.
- **When Cozy Christmas Critters goes live:** within 72 hours of going live, change the author to NDCH Golden Coast Studios AND upload `books/cozy-christmas-critters/CozyChristmasCritters_Cover_v2.pdf` in the same edit (KDP requires the cover to match the author). Reminders set for Dec 12 7 PM and Dec 17 11:40 AM Central.
- **Brand name to settle:** the shop is NDCHGoldenStudios / "NDCH Golden Studios", but the Black History books (paperback and hardcover in review) and the kids' book files say NDCH Golden Coast Studios. Decide before the kids' upload on Dec 12.
- **Etsy (shop NDCHGoldenStudios):** About, announcement and buyer messages done Dec 10. Add a plain photo of one printed page to each listing before Etsy starts enforcing its photo rule in early 2027 (digital listings may only need the page previews they already have; check then).
- **TikTok:** separate account for the books and printables line (not the NDCH accounts). First video and caption ready in `marketing/tiktok/`; add a trending sound in the app before posting.
- **Sept 2027:** add a Cozy Christmas Critters hardcover gift edition once the author name is fixed.
- **Ideas parked:** Black History Vol 2; a Kindle reader-style kids' fact book (puzzle books stay print and printable only, no Kindle ebook).

## Quality gate

Every product must pass `engine/quality_gate.py` (rules in `QUALITY_RULES.md`). Dec 10: all 5 current products pass.
The gate found that every PDF carried an unembedded Helvetica font from the PDF library's default; all builders now start pages with an embedded font, and every book file was rebuilt (puzzles unchanged). The copies already submitted to KDP still carry it; if KDP flags fonts, upload the rebuilt files from `books/`. The two Etsy downloads also still use the earlier files; swap them in next time the listings are edited.

## Rules learned

- KDP: 2 new titles per format per week since Sep 21, 2026; hardcover has its own limit. Puzzle and coloring books are not low-content. Reviews can take 3-4 weeks.
- Title, subtitle and author can only change within 72 hours of first going live; after that it takes a new edition.
- Hardcover trims stop at 8.25x11 (no 8.5x11). Hardcover print cost for 104 pp was $7.49.
- Royalty is 60% at $9.99 and up, 50% below. At $7.99 the kids' book would earn only about $1.15; $9.99 earns $3.15.
- Expanded Distribution does not take puzzle or coloring books.
- Every puzzle book is checked by `engine/independent_check.py`, which solves every grid from the printed PDF's text alone:
  `python engine/independent_check.py <interior.pdf> <grid size> <easy|kids>`

## Etsy listings (live)

| Listing | Price |
|---|---|
| Christmas Coloring Pages for Kids, 40 printable (AI disclosure added Dec 9) | $4.99 |
| Black History Month Word Search for Kids, 40 printable puzzles | $4.99 |
| Large Print Black History Word Search, 80 printable puzzles | $6.99 |

## Log

- **Dec 9, 2026:** KDP account set up. Cozy Christmas Critters paperback submitted. Black History Word Search large print paperback built (80 puzzles, verified) and submitted. Cover art via Canva AI.
- **Dec 9, 2026:** Coloring cover v2 made with NDCH Golden Coast Studios branding (waits for the book to go live).
- **Dec 9, 2026:** Black History hardcover built at 8.25x11 (puzzles re-verified from the hardcover PDF) and submitted at $19.99.
- **Dec 9, 2026:** Kids' edition built: 40 puzzles, 336 words, all verified; cover drawn in code.
- **Dec 10, 2026:** Etsy About, announcement and order messages filled in; TikTok end card and caption point to NDCHGoldenStudios.
- **Dec 12, 2026:** All covers indexed in `covers/README.md`, with the exact files KDP has (`covers/submitted/`), previews, and the coloring book art.
- **Dec 10, 2026:** Kids' cover redone with painted Canva AI art to match the adult book; Etsy kids listing photos and the TikTok updated.
- **Dec 9, 2026:** Both Black History printables listed on Etsy; AI disclosure added to the Christmas listing; first TikTok video made.

## How to rebuild

From `engine/`:

```
python build_book.py out.pdf                       # adult large print, 8.5x11
TRIM_W=8.25 python build_book.py out.pdf           # adult hardcover interior
python build_cover2.py assets/art_v2.jpg cover.pdf # adult paperback cover
python build_cover_hc.py assets/art_v2.jpg hc.pdf  # adult hardcover cover
python build_kids.py kids.pdf                      # kids interior
python build_cover_kids2.py assets/kids_art.jpg kids_cover.pdf  # kids cover (painted art; build_cover_kids.py is the older code-drawn version)
```
