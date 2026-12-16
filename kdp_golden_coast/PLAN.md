# NDCH Golden Studios: the master plan (books and printables)

**Read this first.** Any AI assistant or person working on the books (Amazon KDP) or printables (Etsy) starts here, whatever chatbot or tool you use.

**What this file is:**
- **The plan:** this file.
- **What's live and every past action:** `STATUS.md`.
- **The quality rules:** `QUALITY_RULES.md`.
- **The data behind the plan:** `research/` (the niche model, the forecast and the competitor research).
- **Every word search puzzle we sell, with its words:** `WORD_SEARCHES.md`. It is built by `engine/word_search_catalog.py`; check it before making a new volume so themes don't repeat.

The owner's live spreadsheet of the same model is "KDP puzzle niche model and sales forecast" on claude.ai: https://claude.ai/artifact/MaDmayarvvV2roZiK1jsbo. The CSV copies in `research/` were exported from it on Dec 12, 2026.

## How to keep this file honest

**Mark it done when it's done.**
- When a step is finished, change `[ ]` to `[x]`.
- Add the date and the proof: an ISBN, an ASIN, an Etsy listing number or a commit.
- Add one line to the log in `STATUS.md`.
- Commit and push in the same session. A step that isn't pushed didn't happen.

**Mark partial work.** Write `[~]` with a note saying what's left.

**Check before you suggest.**
- Read this file and `STATUS.md` before suggesting or starting work, so you never redo something already done.
- If the plan changes, edit it here and say why, with the date. Don't keep a second plan somewhere else.

**Quality gate.** Nothing goes to KDP or Etsy unless `engine/quality_gate.py` passes it (see `QUALITY_RULES.md`). Every coloring page also goes through `coloring/ROUTINE.md`: made in the UCBIS GPT, then the GPT review, `engine/coloring_check.py` and an independent eye audit.

## Fixed facts

- **Codename in public places:** "the B line". The public DreamForge hub only points here (`docs/LIBRARY.md`), and holds no B line files, brand names or listings, because anyone can download from a public repo.

- **Author and imprint on every title:** NDCH Golden Studios. The owner decided this on Dec 12, 2026, and "Golden Coast" is retired. The repo folder is still named `kdp_golden_coast` and stays that way.
- **Etsy shop:** NDCHGoldenStudios.
- **Legal entity:** NDCH Enterprises LLC (Wyoming).
- **KDP upload limit:** 2 new paperbacks and 2 new hardcovers a week. The count resets Sunday 00:00 UTC, which is Saturday 6 PM Central.
- **Pricing:** $9.99 or more earns a 60% royalty, below that 50%. Large-print books stay at $9.99 even when the bigger answer key takes them over 110 pages. Test $10.99 only on a new volume once there's sales data (`QUALITY_RULES.md`). Printing an 8.5x11 black-ink book costs $2.84 up to 110 pages.
- **Puzzle and coloring books:**
  - no Expanded Distribution
  - no Kindle ebook (it doesn't suit puzzles)
  - an AI disclosure is required on every one

## Phase 0: launch (Dec 2026)

- [x] Cozy Christmas Critters coloring book, paperback. Live, ASIN B0HVVPK6HG. The author change to NDCH Golden Studios was in review on Dec 12.
- [x] Black History Word Search, Large Print Vol 1, paperback. Live, ISBN 9798150824201, ASIN B0HVSTH3W7, $9.99.
- [x] Black History Word Search, Large Print Vol 1, hardcover. Live, ISBN 9798150838338, ASIN B0HVS6BJW3, $19.99.
- [x] Black History Word Search for Kids Vol 1, paperback. Live Dec 13, 2026, ISBN 9798151663007, ASIN B0HVWFNY3P, $9.99.
- [x] Black History Coloring Book for Adults and Seniors, paperback. Submitted Dec 13, 2026 (in review; ISBN 9798151682619; 40/40 pages locked, previewer clean). History: KDP draft made Dec 12, 2026 (free ISBN 9798151682619, 8.5x11, no files uploaded). The owner's review failed 11 of the 40 pages (`coloring/DEFECTS_LOG.md`), so all 40 get rebuilt in the UCBIS GPT and go through `coloring/ROUTINE.md` before upload. Interior layout, cover (ChatGPT rated it 9.6 front, 9.4 back) and listing copy are done.
- [x] Black History Coloring Book, Etsy printable ($6.99). Live Dec 14, 2026, listing 4639809569 (https://www.etsy.com/listing/4639809569): 56-page PDF without blank backs, 5 photos, title, tags and description (`products/etsy-bhc-adult-printable.json`, gate PASS).
- [x] Coloring page system: UCBIS V1.0 master prompt (`coloring/UCBIS_V1.md`), the page routine and eye-audit checklist (`coloring/ROUTINE.md`), and the machine check `engine/coloring_check.py` with tests. Dec 12, 2026.
- [x] Quality gate built from the competitor reviews (`engine/quality_gate.py`). All products pass.
- [x] All covers stored in the repo (`covers/README.md`).
- [x] Etsy shop set up: About section, announcement and buyer messages. Two Black History printables listed (adult and kids).
- [x] Storefront brand kit: Etsy shop banner and shop icon (ChatGPT loop, banner 9.4, icon 9.3), uploaded Dec 14, 2026; TikTok profile switched to the new icon the same day. Files and template rules in `marketing/etsy/brand/README.md`.
- [x] Swap the two Etsy download files for the rebuilt versions in `printables/`, which have the new name and embedded fonts. Done Dec 14, 2026: listings 4636762860 (adult, 487.15 KB) and 4636762659 (kids, 235.64 KB) now deliver the rebuilt files; old files removed; gate 7/7 PASS first.
- [x] TikTok growth plan set Dec 14, 2026: `marketing/TIKTOK_PLAN.md` (buyers, formats, rules, timeline). Follow it for every post.
- [x] First three TikToks (Dec 15, 2026): Bessie Coleman posted Dec 15 7:20 PM CT; word search scheduled Dec 17 and Shirley Chisholm Dec 19, both 7:00 PM CT. Proof: TikTok Studio > Posts, `marketing/tiktok/CAPTION.md`.
- [x] Black History printable bundle on Etsy (3 PDFs, 212 pages, $12.99 vs $18.97 separately). Live Dec 14, 2026, listing 4640424820 (https://www.etsy.com/listing/4640424820), gate PASS (`products/etsy-bh-bundle-printable.json`).
- [ ] File the Wyoming annual report for NDCH Enterprises LLC (2025-001836000): due Dec 1, 2026, and the state dissolves the LLC if it isn't received within 60 days (about Jan 30, 2027). About $62.25 at wyobiz.wyo.gov. The owner plans it after the next paycheck, together with settling the business address. Reminders set for Jan 15 and Jan 26, 2027.
- [ ] Sort the ZenBusiness renewal (registered agent kept, Worry Free Compliance cancelled); ZenBusiness asked for a call time on Dec 9.
- [ ] Get an EIN for NDCH Enterprises LLC, then switch TikTok to Business and add the Etsy link to the bio.
- [ ] Dec 17 check: all four Amazon listings show NDCH Golden Studios, the correct covers, and a working Look Inside.

## Phase 1: Vol. 1 of the top 20 niches (Jan to Apr 2027, 5 new paperbacks a month)

The order follows the niche model's priority score: Year 1 base royalty × moat bonus ÷ build effort. The full data is in `research/kdp_niches_model.csv`.

- **Before building each title,** check the live bestseller rank of the niche's top 10 on Amazon. The demand and competition scores are judgment, not live Amazon data.
- **After building,** every title passes the quality gate.

| Rank | Niche | Year 1 base | Status |
|---|---|---|---|
| 1 | Medical terminology crossword for nursing and med students (physician-written clues) | $428 | [ ] |
| 2 | Extra-easy activity book for memory loss, bought by caregivers (no cure claims) | $378 | [ ] |
| 3 | Large-print Bible word search, KJV (public domain) | $299 | [ ] |
| 4 | Black History large-print word search for adults | $261 | [x] Vol 1 live, paperback and hardcover |
| 5 | Large-print themed word search for seniors (gardening, birds, decades) | $272 | [ ] |
| 6 | Christmas large-print word search, 2027 season (publish by September) | $272 | [ ] |
| 7 | Nurse-themed word search gift book | $227 | [ ] |
| 8 | Large-print criss-cross (fill-in) crosswords for seniors | $265 | [ ] |
| 9 | Black History Month kids activity book (word search, mazes, coloring) | $227 | [~] The word-search-only kids edition is Live (ASIN B0HVWFNY3P). Activity book Vol. 1 (ages 6 to 10, 20 heroes) started Dec 14, 2026, target live Jan 5, 2027: plan in `books/black-history-activity-kids/PLAN.md`. |
| 10 | Large-print kakuro and number puzzles | $219 | [ ] |
| 11 | African proverb cryptograms | $178 | [ ] |
| 12 | Pharmacology and drug-class word search (study aid) | $170 | [ ] |
| 13 | Teacher appreciation word search gift | $189 | [ ] |
| 14 | Dot-to-dot for adults (extreme) | $219 | [ ] |
| 15 | Sports trivia crossword (no team trademarks) | $219 | [ ] |
| 16 | Texas and Houston pride word search | $163 | [ ] |
| 17 | Logic grid puzzles for adults, 6x9 | $199 | [ ] |
| 18 | 90s R&B and hip-hop nostalgia word search (no lyrics) | $144 | [ ] |
| 19 | Number search for seniors | $147 | [ ] |
| 20 | Large-print word scramble for seniors | $129 | [ ] |

Ranks 21 to 27 (bilingual kids, Africa geography, road trip, senior sudoku, animal word search, preschool mazes, kids sudoku) are parked. Build them only if a slot would otherwise go unused.

## Phase 2: series (May to Jul 2027)

Every Vol. 2 (and any revised edition) must pass the Dec 12, 2026 audit rules in `QUALITY_RULES.md`:
- answer key at 14 pt or more
- conventional spellings
- copyright year = year of publication
- an independent editorial pass on record
- no word in more than 5 puzzles

The target is 9.5/10. For Black History Vol. 2, carry over the Vol. 1 fixes: DU BOIS, full names instead of bare JACKSON or JOHNSON, on-topic words for every puzzle, and full book titles.


- [ ] Vol. 2 of the top 10. The model assumes a Vol. 2 sells 80% as well as its Vol. 1.
- [ ] Vol. 3 of the top 5. The model assumes 65% of Vol. 1.
- [ ] Hardcover gift editions where the paperback sells. The Cozy Christmas Critters hardcover goes in September 2027.

## Etsy product lines (alongside the books, from `research/ETSY_COMPETITORS.md`)

- [ ] Seasonal party and classroom game bundles: bingo, word search, scramble and trivia for each holiday. Start with New Year's Eve, then Valentine's Day and Black History Month classroom packs.
- [ ] Large-print senior activity packs, for activity directors and families.
- [ ] E-ink tablet editions (Kindle Scribe, reMarkable, Boox), with hyperlinked PDFs.
- [ ] Custom word search for names, weddings, reunions and church anniversaries: $8 to $20 digital, posters later.
- [ ] Faith line: Bible and Sunday school word searches.
- [x] Black History pillar: adult and kids printables listed. Classroom posters are not made yet.

Price ladder for each theme: a single game at $1.49 to $2.99, a themed bundle at $5 to $9, and a mega bundle at $15 to $25.

## Targets (estimates in USD before ad spend; data in `research/kdp_12_month_forecast.csv`)

| Point | Live titles | Royalties a month (low / base / high) |
|---|---|---|
| Apr 2027 | 20 | $110 / $314 / $941 |
| Jul 2027 | 35 | $202 / $576 / $1,727 |
| 2027 total | 35 | $1,909 / $5,452 / $16,354 |

Each month, compare actual KDP royalties to the base column. Two months in a row under the low column means the niche picks need a rethink before more titles go up.

## Change log

- **Dec 12, 2026:** Audit lessons added to Phase 2 (quality rules for every new edition).
- **Dec 12, 2026:** Coloring pages now follow `coloring/ROUTINE.md` (UCBIS GPT, machine check, independent eye audit) after the owner caught 11 bad pages in the first Black History coloring build.
- **Dec 12, 2026:** Plan written into the repo from the owner's niche model spreadsheet and the Etsy competitor research. Phase 0 marked to date.
