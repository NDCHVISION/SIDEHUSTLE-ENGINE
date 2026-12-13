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
