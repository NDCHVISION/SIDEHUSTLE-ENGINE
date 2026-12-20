# Quality rules: what we never ship

Every rule here comes from a real 1 to 3 star review on a competitor's listing (Dec 2026 research, see
`research/ETSY_COMPETITORS.md`). Rules marked **[gate]** are enforced in code by `engine/quality_gate.py`:
a product that fails one is on HOLD and must not be uploaded to KDP or listed on Etsy.

Run before every upload or listing:

```
cd engine
python quality_gate.py ../products/<product>.json    # one product
python quality_gate.py --all                         # everything
python -m pytest -q ../tests                         # the gate's own tests
```

Each product needs a manifest in `products/` (file paths, trim size, page range, promised counts, listing copy).

## Content

| Never ship | Because buyers said | Rule |
|---|---|---|
| A listed word that isn't in the grid, or is in it twice | "Althea Gibson is not there" | **[gate]** every word solved from the printed PDF, exactly once |
| Words running in directions we promised not to use | "too hard", "backwards words" | **[gate]** direction set per book (easy / kids) |
| Duplicate puzzles or repeated word lists | "multiple ones are duplicates", "same game 5 times" | **[gate]** unique grids, titles and word lists |
| Fewer puzzles than the title or listing promises | "not what was described" | **[gate]** promised count = themes = puzzle pages = listing number |
| A puzzle with no answer, or answers right after the puzzle | "takes the fun out of it" | **[gate]** answer key at the back covers every puzzle |
| Misspelled words | "many misspellings" | **[gate]** word lists spell-checked; names must be confirmed and added to `engine/proper_nouns.txt` |
| Rude words hiding in the filler letters | (classic word search embarrassment) | **[gate]** banned-word scan of every grid line, both directions |
| Bingo where the whole room wins at once | "only 30 pictures, entire room won" | **[gate]** `check_bingo`: unique cards, calling pool at least 2x the card size |
| Logic puzzles with more than one answer | "multiple solutions" | every logic puzzle solved by a solver that proves the answer is unique (add to the gate with the first logic product) |
| Content that feels like AI filler | "seems like AI-generated filler" | curated themes, a real fact or purpose on each page; honest AI disclosure, never hidden |

## Files

| Never ship | Because buyers said | Rule |
|---|---|---|
| Wrong page size or mixed sizes | "ran onto another page", "off center" | **[gate]** every page matches the trim |
| Landscape pages in a portrait product | "displays as landscape" | **[gate]** portrait only unless the manifest says otherwise |
| Fonts not embedded | grainy or substituted letters, KDP rejections | **[gate]** every font embedded |
| Low-resolution images | "fuzzy and low resolution", "text grainy" | **[gate]** hold under 200 ppi for print, warn under 300 |
| Text outside the safe area | cut-off words at the trim | **[gate]** KDP: 0.25 in edges, gutter 0.375 in up to 150 pages |
| Big, slow files | "too large to send to my Kindle Scribe" | **[gate]** printables and tablet files 20 MB or less |
| Broken hyperlinks in tablet files | "links broken throughout", "a scam" | **[gate]** every internal link must resolve; tablet files need index to puzzle to answer links |
| A file with no instructions | "too confusing, no instructions" | **[gate]** "HOW TO PLAY" page required |

## Listings

| Never list | Because buyers said | Rule |
|---|---|---|
| A printable that doesn't say it's a printable | "I had no idea I had to print it myself" | **[gate]** "digital download" in the title or description; first photo says so too |
| No AI disclosure when AI was used | Etsy rule and trust | **[gate]** disclosure in the description |
| A count that doesn't match the file | "not as described" | **[gate]** puzzle count in the listing matches the manifest |
| No difficulty or age | "too easy, for small children", "too hard" | **[gate]** difficulty, age or large print stated |
| No page size | printing trouble | **[gate]** US Letter (and A4 when included) stated |
| Fewer than 4 photos | "wish I could see the puzzle types before buying" | **[gate]** cover, real inside page, answer key, what-you-get |
| Photos showing items not in the file | "content shown in the description is not in the PDF" | photos are rendered from the actual file, never mockups of extras |
| No help after purchase | "could not download", "file corrupt" | order message explains where downloads live and how to print at 100%; reply within a day |

## Kids activity books (from the Dec 14, 2026 research in `books/black-history-activity-kids/RESEARCH.md`)

| Never ship | Because buyers said | Rule |
|---|---|---|
| Coloring pages where the people all look alike | "the pictures all pretty much looked the same" | eye audit: each hero recognizable without the caption (face, hair, signature object or setting) |
| A maze with no way through, or a shortcut that skips the maze | (standard maze complaint) | **[gate]** solver proves one route, start to finish |
| A scramble that is already the word, or spells another listed word | (standard scramble complaint) | **[gate]** scramble differs from the word and from every other word in the list |
| Coloring on the back of another activity | "markers bleed through", ink transfer | **[gate]** in print books, every coloring page has a blank back |
| Wrong dates in kid facts | "incorrect information ... Tuskegee" | every fact sourced and logged before layout |
| Everything at one difficulty | "too basic for my 6 year old" | difficulty labelled per page, rising through the book |

## Coloring pages

Every coloring page goes through `coloring/ROUTINE.md`. The defects behind these rules are in `coloring/DEFECTS_LOG.md` (the owner's own review, Dec 12, 2026).

| Never ship | Because | Rule |
|---|---|---|
| Gray shading, gradients or fills where buyers should color | not a coloring page | **[check]** `coloring_check.py`: loose gray under 2% of ink |
| Art touching the page edge | trimmed or cut-off art | **[check]** clear margin on every side |
| Lines too thin to print | faint or broken lines in print | **[check]** median line weight at the placed size: 0.75 pt minimum, 1.5 pt for seniors and kids |
| Fuzzy art | "fuzzy and low resolution" | **[check]** hold under 200 ppi, warn under 300 at the placed size |
| Too many tiny spaces for the audience | frustrating to color, worst for seniors | **[check]** tiny-pocket limit per audience profile |
| Extra limbs, feet or fingers; wrong animal legs | "weird AI drawings" | eye audit, zone by zone (`ROUTINE.md` checklist) |
| Objects merged together, tools that can't work, impossible furniture or buildings, invented maps | owner's review | eye audit, zone by zone |

`coloring_check.py` only checks what a machine can. A PASS from it never replaces the eye audit.

## Brand

- One name everywhere once decided (shop, books, covers, TikTok). Until then, covers, interiors and listings must match whatever is on the KDP author field for that book.
- Every cover carries the arch-and-Y logo.
- No em dashes in captions or listing copy.

## Lessons from the Dec 12, 2026 post-publication audit

An independent review (ChatGPT, in the owner's crossword production project) checked the published adult book. It found 80 of 80 puzzles and 1,124 of 1,124 words valid, scored it 9.25 out of 10, and said to keep it published. Its findings became rules for every future edition. The quality target for a new edition is 9.5 or better.

| Finding | Rule now |
|---|---|
| Answer key letters were 10 pt (4 solutions a page), weak for seniors | **[gate]** large-print books (`"large_print": true`): grid letters 20 pt or more, word lists 16 pt or more, answer key 14 pt or more, measured from the PDF. `build_book.py` now prints 2 solutions a page at about 15 pt. |
| DUBOIS instead of DU BOIS | **[gate]** conventional spellings in word lists (`CONVENTIONAL` in `quality_gate.py`; add names as they come up) |
| Copyright 2027 on a book published in 2026 | **[gate]** the copyright year matches `first_published` in the manifest. The builders default to the current year. |
| JACKSON in 12 puzzles, JOHNSON in 10, and WALKER, TUSKEGEE and ROBINSON in 6 each | **[gate, warn]** flags any word in more than 5 puzzles. Vary them, or use full names (MAHALIA JACKSON, KATHERINE JOHNSON) so a surname isn't ambiguous. |
| Words off-topic for their puzzle (traffic lights and gas masks in "Inventions Around the House"; general vocabulary in "STEM Careers") | **[gate]** an editorial review must be on record before upload (`editorial_review`: by, date, notes). See the checklist below. |
| Book titles abbreviated without explanation | Same editorial pass: use full titles, or say they're shortened. |

**Editorial checklist.** Someone other than the builder does this before every upload, and the manifest records it:
1. Every name and date is fact-checked against a reliable source, and names use their conventional spelling.
2. Every word fits its puzzle's title. A household-inventions puzzle holds household items, and a careers puzzle holds job titles.
3. Surnames shared by several famous people are written in full, or the puzzle's theme makes clear who is meant.
4. No abbreviation without a note.
5. Words repeated across the book are deliberate.

**Editions already out.** A rule added after a book was published can't fail that edition. Its manifest lists the rule under `locked_edition.exempt`, and the gate reports a WARN instead of a HOLD, but only if the edition was published on or before the day the rule was added. Fix those items in the next volume or a revised edition. Don't republish a working book for minor items.

**Cost of the bigger answer key, and pricing (owner's decision, Dec 12, 2026).** Two solutions a page adds about 20 pages: the 80-puzzle book grows from 103 to 123 pages. Over 110 pages the 8.5x11 print cost rises from $2.84 to about $3.09.

| Option | Pages | Royalty a copy |
|---|---|---|
| 80 puzzles, $9.99, small answer key (Vol 1 as published) | 103 | $3.15 |
| **80 puzzles, $9.99, large answer key (default for new editions)** | 123 | **$2.90** |
| 80 puzzles, $10.99, large answer key | 123 | $3.50 |
| 70 puzzles, $9.99, large answer key | about 110 | $3.15 |

- **Keep $9.99 by default.** Large-print buyers are price-sensitive and $9.99 is a threshold. 80 puzzles sells better than 70. A readable answer key is worth 25 cents a copy, because it earns reviews.
- **Test $10.99 only with data:** once a title has steady sales and good reviews, raise one new volume (for example Vol 2) to $10.99 for a few weeks. Compare units and royalties against the $9.99 title, and keep the price that earns more. Log the test and its result in `STATUS.md`.
- Never raise the price of a live title without that test.

## Lessons from the Dec 19, 2026 second-check audit (Black History Activity Book for Kids, Vol. 1)

The owner's "NDCH Publication Quality Inspection" GPT (hub rule 40, `docs/SECOND_CHECK_GPT.md` in NDCH-DREAMFORGE-ENGINE) audited the complete 98-page review proof. Puzzles scored 10/10 (93 of 93 answers, every maze unique). Overall 8.7/10, verdict FIX. Every finding was fixed in the proof the same day. These rules make the next book start where this one ended.

| Finding | Rule now |
|---|---|
| Old text (six-scene index, old page numbers, "6 coloring pages") hidden under white boxes, still in the PDF | **[gate]** `check_hidden_text`: two different words drawn on the same spot HOLD the upload. Change a page by removing the old objects and re-placing text, never by covering. |
| Tuskegee Airmen described as pilots only | Group profiles name who the group included (pilots, mechanics, nurses), checked against NPS. |
| "First Black player in modern big league baseball" | No bare "first" claims. Check every first against recognized history (MLB counts the 1920 to 1948 Negro Leagues as major leagues), and prefer the precise event: "broke the color line". |
| 1954 ruling stated as "schools" | Rulings and laws keep their real scope (public schools). |
| Bessie Coleman "turned away" with no reason | When a barrier explains the achievement, name it in kid words (because she was Black and a woman), still at grade 6 or below. |
| No copyright or publisher line | Copyright and publisher line in the first four pages from the first draft (`check_front_matter`), year = the planned publication year. |
| No sources for grown-ups | Every fact-based kids book ends with a sources page for parents and teachers, built from the themes module's `sources`. |
| Plates 1 and 2 in a different image shape from the rest | All coloring plates share one image ratio (2:3) and one placement box from the first plate. Plate faces stay in one consistent style across the book (the audit found Louis Armstrong more cartoonish than the others). |
| Advanced level reused the scramble and match formats | Plan a new activity type for the hardest level, and room for one comprehension question per hero, in the layout before the interior is built. |
| Proof built outside the repo, so fixes had to be patched onto the PDF | The builder for every interior lives in this repo. Art and private proofs stay out of the public repo until published. |

**Release checklist for kids activity books:** second-check GPT audit on the complete proof, every finding triaged, an archival-photo likeness check of the plates, a physical proof copy, then the final file (no proof label, copyright line, clean metadata) through `quality_gate.py`.
