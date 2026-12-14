# Etsy printables (digital downloads)

These are the files buyers download from the NDCHGoldenStudios Etsy shop. They are the same verified interiors as the KDP books, rebuilt Dec 12, 2026 with the NDCH Golden Studios name and embedded fonts.

| File | Etsy listing | Puzzles |
|---|---|---|
| Black History Word Search Large Print - 80 Puzzles.pdf | Black History word search, adults | 80, answers in back |
| Black History Word Search for Kids - 40 Puzzles.pdf | Black History word search, kids 8 to 12 | 40, answers in back |
| Black History Coloring Book for Adults - 40 Printable Pages.pdf | Black History coloring pages, adults and seniors ($6.99) | 40 coloring pages, 56 pages total, no blank backs |

The Etsy listings still hold the Dec 9 copies, which carry the old "Golden Coast" name. Swap in these files the next time the listings are edited (see `PLAN.md`). Listing photos are in `marketing/etsy/`. Every puzzle and its words are listed in `WORD_SEARCHES.md`.

The coloring printable is built from the KDP book with `BHC_PRINTABLE=1 python3 build_interior.py <out.pdf>` in `books/black-history-coloring-adults/build/` (no blank backs, home-use license, Etsy review line). Listing copy, tags and price are in `products/etsy-bhc-adult-printable.json` and `marketing/etsy/bhc_listing.txt`; photos are `marketing/etsy/bhc_1.jpg` to `bhc_5.jpg` (`make_imgs_bhc.py`).
