# Covers: where every cover lives

Every cover we have made or submitted is in this repo. Ready-to-upload files live with their book in `books/`; this folder holds the index, the exact files Amazon has now, and quick previews.

| Book | Format | Current print-ready cover (upload this) | What KDP has now | Art source | Builder |
|---|---|---|---|---|---|
| Black History Word Search, Large Print Vol 1 | Paperback 8.5x11 | `books/black-history-vol1/BlackHistoryWordSearch_Vol1_Cover_v2.pdf` | `covers/submitted/BlackHistory_Adult_Paperback_Cover_AS_SUBMITTED_2026-12-12.pdf` (NDCH Golden Studios) | `engine/assets/art_v2.jpg` (Canva AI) | `engine/build_cover2.py` |
| Black History Word Search, Large Print Vol 1 | Hardcover 8.25x11 | `books/black-history-vol1-hardcover/BlackHistoryWordSearch_Vol1_Hardcover_Cover.pdf` | `covers/submitted/BlackHistory_Adult_Hardcover_Cover_AS_SUBMITTED_2026-12-12.pdf` (NDCH Golden Studios) | `engine/assets/art_v2.jpg` (Canva AI) | `engine/build_cover_hc.py` |
| Black History Word Search for Kids Vol 1 | Paperback 8.5x11 | `books/black-history-kids-vol1/BlackHistoryWordSearchKids_Vol1_Cover.pdf` | not uploaded yet | `engine/assets/kids_art.jpg` (Canva AI) | `engine/build_cover_kids2.py` |
| Black History Coloring Book for Adults and Seniors | Paperback 8.5x11 | `books/black-history-coloring-adults/BlackHistoryColoring_Adults_Cover.pdf` | `covers/submitted/BlackHistory_Coloring_Adult_Paperback_Cover_AS_SUBMITTED_2026-12-13.pdf` (submitted Dec 13, in review) | `engine/assets/coloring/bhc_cover_art_v1.png` (ChatGPT) | `books/black-history-coloring-adults/build/build_cover.py` |
| Cozy Christmas Critters Coloring Book | Paperback | `books/cozy-christmas-critters/CozyChristmasCritters_Cover_v3.pdf` (NDCH Golden Studios; v2 said Golden Coast) | `covers/submitted/CozyChristmasCritters_Cover_AS_SUBMITTED_2026-12-12.pdf` (cover v3, author NDCH Golden Studios) | `engine/assets/coloring/cozy_critters_cover_art.jpg` | wrapped by hand (see STATUS.md) |

`previews/` has small PNGs of each current cover for a quick look.

The "current" and "as submitted" files differ only in the font fix (Dec 10): the current files embed every font. If Amazon flags a font, upload the current file.

Rule: when a cover changes, put the new print-ready PDF in its `books/` folder, update this table, and run `python quality_gate.py --all` from `engine/` before uploading.

The Dec 9 "AS_SUBMITTED" files are kept for the record; they carry the retired Golden Coast name.
