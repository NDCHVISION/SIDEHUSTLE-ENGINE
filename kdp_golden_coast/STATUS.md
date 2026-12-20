# NDCH Golden Studios: books and printables

Running log of what is done, what is live, and what is waiting. Update it every time something ships.
Imprint and author name on every title: **NDCH Golden Studios** (arch-and-Y logo). Owner's final decision, Dec 12, 2026: "Golden Coast" is retired everywhere.

## Catalog

| Book | Format | KDP status (checked Dec 12, 2026, 11:30 PM CT) | Price | Royalty/copy | ISBN | ASIN / Amazon link |
|---|---|---|---|---|---|---|
| Black History Word Search, Large Print Vol 1 (80 puzzles) | Paperback 8.5x11, 103 pp | Live, author NDCH Golden Studios | $9.99 | $3.15 | 9798150824201 | [B0HVSTH3W7](https://www.amazon.com/dp/B0HVSTH3W7) |
| Black History Word Search, Large Print Vol 1 | Hardcover 8.25x11, 104 pp | Live, author NDCH Golden Studios | $19.99 | $4.50 | 9798150838338 | [B0HVS6BJW3](https://www.amazon.com/dp/B0HVS6BJW3) |
| Black History Word Search for Kids Vol 1 (40 puzzles, ages 8-12) | Paperback 8.5x11, 53 pp, glossy | Live (submitted Dec 12, live Dec 13, 2026) | $9.99 | $3.15 | 9798151663007 | [B0HVWFNY3P](https://www.amazon.com/dp/B0HVWFNY3P) |
| Cozy Christmas Critters coloring book | Paperback 8.5x11, 82 pp | Live; author NDCH Golden Studios with cover v3 (update cleared by Dec 13) | $9.99 | $3.15 | 9798150797215 | [B0HVVPK6HG](https://www.amazon.com/dp/B0HVVPK6HG) |
| Black History Coloring Book for Adults and Seniors (40 scenes) | Paperback 8.5x11, 96 pp | Submitted Dec 13, 2026, in review (activity books can take 3-4 weeks); files, build and listing record in `books/black-history-coloring-adults/` | $9.99 (UK £7.99, EU €9.99, SE 110 kr for 60%) | $3.15 | 9798151682619 | not assigned until live |

ASINs come from the KDP Bookshelf. The Amazon pages could not be opened from Claude's tools on Dec 12 (Amazon blocks them), so cover, Look Inside and author on the live pages still need a check by eye (Dec 17 scheduled check).

KDP title ID for the Black History paperback and hardcover: A4RZGTDF4NW.

## Pending

- **Dec 12, 2026, done:** kids' edition submitted to KDP (title ID P4QMJ5B208F, free ISBN 9798151663007), author NDCH Golden Studios, $9.99, glossy, no Expanded Distribution. Categories: Children's > Activities, Crafts & Games > Games > Word Games and > Puzzles; Children's > History > United States > General (KDP has no Word Search or African American node under Children's). Keywords: black history activity book for kids; african american history for kids; word search for kids ages 8-12; black history month activities; famous inventors and heroes for children; civil rights puzzle book for kids; homeschool history activity workbook. AI disclosure: texts entire work minimal editing (Claude); images one or a few minimal editing (Canva AI). Previewer: no issues. Second paperback slot this week: open.
- **Dec 13, 2026:** kids' edition passed review and is Publishing on KDP: ASIN B0HVWFNY3P, $9.99. Not Live yet; Hardcover and Kindle not created.
- **Dec 12, 2026, done:** all three live titles switched to author NDCH Golden Studios inside KDP's 72-hour window, with matching covers (and the Black History interiors' title and copyright pages). Builders now print NDCH Golden Studios; the kids' edition files were rebuilt with it (puzzles unchanged).
- **Check by Dec 15:** KDP approves the three updates (Bookshelf shows plain Live, no "Updates in review"); the Amazon pages show the new author and covers.
- **Etsy (shop NDCHGoldenStudios):** About, announcement and buyer messages done Dec 10. Add a plain photo of one printed page to each listing before Etsy starts enforcing its photo rule in early 2027 (digital listings may only need the page previews they already have; check then).
- **TikTok:** separate account for the books and printables line (not the NDCH accounts). First video and caption ready in `marketing/tiktok/`; add a trending sound in the app before posting.
- **Sept 2027:** add a Cozy Christmas Critters hardcover gift edition once the author name is fixed.
- **Ideas parked:** Black History Vol 2; a Kindle reader-style kids' fact book (puzzle books stay print and printable only, no Kindle ebook).

## Quality gate

Every product must pass `engine/quality_gate.py` (rules in `QUALITY_RULES.md`). Dec 10: all 5 current products pass.
The gate found that every PDF carried an unembedded Helvetica font from the PDF library's default; all builders now start pages with an embedded font, and every book file was rebuilt (puzzles unchanged). The copies already submitted to KDP still carry it; if KDP flags fonts, upload the rebuilt files from `books/`.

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
| Black History Coloring Pages for Adults and Seniors, 40 printable scenes ([4639809569](https://www.etsy.com/listing/4639809569)) | $6.99 |
| Black History Printable Bundle: large print word search, kids word search, coloring pages ([4640424820](https://www.etsy.com/listing/4640424820)) | $12.99 |

## Log

- **Dec 14, 2026:** Black History Coloring Book printable live on Etsy at $6.99 (listing 4639809569, AI use disclosed generically). Shop-wide digital buyer note fixed: "Puzzle books include answer keys at the back" instead of claiming every file has them. Coloring book TikTok made (`marketing/tiktok/make_tiktok_bhc.py`), same format as the word search video. Shop announcement now leads with the coloring book.
- **Dec 13, 2026:** Black History Coloring Book submitted to KDP: all 40 pages locked (`coloring/black_history_adults/LEDGER.md`), 96-page interior and cover rebuilt, previewer clean, AI disclosure images only (ChatGPT, minimal editing), $9.99 with 60% royalty in every marketplace. No Kindle eBook: coloring books don't work on Kindle.
- **Dec 12, 2026:** Black History Coloring Book (adults and seniors): KDP paperback draft created with details, categories and a free ISBN (9798151682619). Upload stopped after the owner found defects on 11 pages. Coloring system added: `coloring/UCBIS_V1.md`, `coloring/ROUTINE.md`, `coloring/DEFECTS_LOG.md` and `engine/coloring_check.py`.
- **Dec 9, 2026:** KDP account set up. Cozy Christmas Critters paperback submitted. Black History Word Search large print paperback built (80 puzzles, verified) and submitted. Cover art via Canva AI.
- **Dec 9, 2026:** Coloring cover v2 made with NDCH Golden Coast Studios branding (waits for the book to go live).
- **Dec 9, 2026:** Black History hardcover built at 8.25x11 (puzzles re-verified from the hardcover PDF) and submitted at $19.99.
- **Dec 9, 2026:** Kids' edition built: 40 puzzles, 336 words, all verified; cover drawn in code.
- **Dec 14, 2026:** Black History printable bundle live on Etsy at $12.99, listing 4640424820: large print word search + kids word search + adult coloring pages (3 PDFs, 212 pages), 6 photos, 13 tags, AI use disclosed generically. Made as a copy of the adult word search listing, so category and attributes match.
- **Dec 14, 2026:** Word search listing photos replaced (adult 4636762860, kids 4636762659): photos 1 and 4 still showed "NDCH Golden Coast Studios" (cover footer and What You Get footer). Rebuilt from repo files with `make_imgs.py`, all 4 re-uploaded in order. Christmas listing 4636699714 photo 1 still shows the old name on the cover; its photo files and PDFs are not in the repo. Bundle listing built (`products/etsy-bh-bundle-printable.json`, photos `marketing/etsy/bundle_*.jpg`), gate PASS, waiting on the owner's OK to publish at $12.99. The gate now checks bundles (every component must pass on its own, page total must match).
- **Dec 14, 2026:** Etsy word search downloads swapped for the rebuilt files (NDCH Golden Studios name, embedded fonts): adult listing 4636762860, kids listing 4636762659. Quality gate 7/7 PASS and 21 tests passed first. Both descriptions now say the cover art "was also made with AI tools" instead of naming the tool. Coloring (4639809569) and Christmas (4636699714) descriptions already generic; the Christmas PDFs are not in the repo, so their inside name is unchecked.
- **Dec 14, 2026:** New Etsy shop banner (ChatGPT 9.4) and shop icon (9.3) live on NDCHGoldenStudios, replacing the old "Golden Coast Studios" icon; TikTok profile updated to match. Templates and the exact published files in `marketing/etsy/brand/`.
- **Dec 10, 2026:** Etsy About, announcement and order messages filled in; TikTok end card and caption point to NDCHGoldenStudios.
- **Dec 13, 2026:** Kids' word search is Live, ASIN B0HVWFNY3P. All ASINs saved in the catalog table with Amazon links.
- **Dec 12, 2026:** Pricing rule: large-print books stay at $9.99 (about $2.90 royalty at 123 pages); test $10.99 only on a new volume once there's sales data.
- **Dec 12, 2026:** Post-publication audit of the adult book (ChatGPT): 80/80 puzzles and 1,124/1,124 words valid, 9.25/10, keep published. New gate rules from it: large-print sizes (answer key 14 pt), conventional spellings, copyright year, word repetition warning, editorial review on record. Builders now print 2 answers a page and the current year. Published editions are locked and exempt (WARN), and rebuild exactly with the old settings.
- **Dec 12, 2026:** Hub pointer opened as DreamForge PR #490 (`docs/LIBRARY.md`, codename "the B line"); files stay in this private repo.
- **Dec 12, 2026:** Word searches catalogued in `WORD_SEARCHES.md` (all 120 puzzles and their words); Etsy download files stored in `printables/`.
- **Dec 12, 2026:** Master plan put in `PLAN.md` (niche model, forecast, Etsy lines), with done or pending marks; AGENTS.md, GEMINI.md and the Copilot file point every AI assistant to it.
- **Dec 12, 2026:** Kids' edition submitted to KDP (in review).
- **Dec 12, 2026:** All covers indexed in `covers/README.md`, with the exact files KDP has (`covers/submitted/`), previews, and the coloring book art.
- **Dec 10, 2026:** Kids' cover redone with painted Canva AI art to match the adult book; Etsy kids listing photos and the TikTok updated.
- **Dec 9, 2026:** Both Black History printables listed on Etsy; AI disclosure added to the Christmas listing; first TikTok video made.

## How to rebuild

From `engine/`:

```
python build_book.py out.pdf                       # adult large print, 8.5x11 (new editions: 2 answers a page, copyright = this year)
SOLUTIONS_PER_PAGE=4 COPYRIGHT_YEAR=2027 python build_book.py out.pdf   # rebuilds the published Vol 1 exactly (same for build_kids.py)
TRIM_W=8.25 python build_book.py out.pdf           # adult hardcover interior
python build_cover2.py assets/art_v2.jpg cover.pdf # adult paperback cover
python build_cover_hc.py assets/art_v2.jpg hc.pdf  # adult hardcover cover
python build_kids.py kids.pdf                      # kids interior
python build_cover_kids2.py assets/kids_art.jpg kids_cover.pdf  # kids cover (painted art; build_cover_kids.py is the older code-drawn version)
```
- **Dec 16, 2026:** Etsy listing videos made for the 4 Black History listings without one (coloring 4639809569, kids word search 4636762659, large print word search 4636762860, bundle 4640424820) via `marketing/etsy/make_etsy_videos.py`: silent, 1600x1280 (photos' 5:4), 12.6-13 s, under 5 MB. Christmas listing 4636699714 already had a video. Upload pending (owner, Etsy listing editor > Photos and video).
- **Dec 16, 2026:** Dr. Drew page regenerated (owner flag Dec 14) and swapped into the KDP interior and Etsy coloring PDF; only that page changed; gate 8/8 PASS. Re-upload pending: Etsy listing 4639809569 (digital file + photo 3) and KDP draft PADZ0894J38 interior.
- **Dec 16, 2026:** Etsy listing 4639809569 updated: corrected PDF (new Drew page, 7.55 MB; old 7.56 MB file removed) and listing video added. Still pending: photo 3 (bhc_3.jpg), KDP interior re-upload, videos on the other 3 listings.
- **Dec 16, 2026:** All 4 Black History Etsy listings now have listing videos (verified on the public pages). Coloring listing photo 3 replaced with the corrected 40-scenes sheet. Bundle 4640424820 coloring PDF also swapped for the corrected file (old one had the flagged Drew page). Still pending: KDP interior re-upload (draft PADZ0894J38).
- **Dec 16, 2026:** KDP paperback B0HVZJRXZP (PADZ0894J38) interior replaced with the corrected file (new Drew page 51, verified in the previewer, no issues flagged); price and territories unchanged; status Live, updates in review. Drew fix now on every sales channel once KDP approves.
- **Dec 19, 2026:** KDP approved the corrected coloring interior (B0HVZJRXZP back to plain Live). Etsy last 7 days: 10 visits, 0 orders, 0 from Etsy Search, 1 from social; TikTok has no clickable path to Etsy yet (no bio link until Business account / EIN).
