# Black History Coloring Book for Adults and Seniors

Status: **submitted to KDP Dec 13, 2026, in review** (coloring and puzzle books can take 3 to 4 weeks). Paperback only; no Kindle eBook (you can't color on a Kindle).

## Files

| File | What it is |
|---|---|
| `BlackHistoryColoring_Adults_Interior.pdf` | Interior exactly as uploaded to KDP (96 pages, 8.5 x 11 in, no bleed) |
| `BlackHistoryColoring_Adults_Cover.pdf` | Full wrap cover exactly as uploaded (17.466 x 11.25 in, spine 0.2162 in) |
| `contact_sheet_40_pages.png` | All 40 laid-out coloring pages on one sheet |
| `build/` | Scripts that rebuild both PDFs from the repo (verified identical to the uploads) |

Source art lives elsewhere in the repo:

- The 40 locked line-art pages: `coloring/black_history_adults/pages/` (status and notes in `LEDGER.md`)
- Front cover art: `engine/assets/coloring/bhc_cover_art_v1.png`
- Generation prompts: `coloring/black_history_adults/SCENES_V1.txt` (first build) and `REGEN_PROMPTS.md` (Dec 12 to 13 regeneration)
- The routine every page passed: `coloring/ROUTINE.md`

## Rebuild

```
cd build
python3 build_pages.py                      # lays out the 40 pages with name banners (300 dpi)
python3 build_interior.py ../BlackHistoryColoring_Adults_Interior.pdf
python3 build_cover.py ../../../engine/assets/coloring/bhc_cover_art_v1.png ../BlackHistoryColoring_Adults_Cover.pdf
cd ../../../engine && python3 quality_gate.py ../products/bhc-adult-paperback.json
```

Captions, bios and years are in `build/people.py`. Banner text must stay at 16 pt or more (large-print claim); `layout.py` asserts it. If the page count changes, update `PAGES` in `build_cover.py` (spine = pages x 0.002252 in).

## KDP listing (as submitted)

- **Title:** Black History Coloring Book for Adults and Seniors
- **Subtitle:** 40 Large Print Legacy Scenes of Inventors, Healers, Leaders and Artists. Single-Sided, Easy to Color, With Short Biographies
- **Author:** NDCH Golden Studios
- **Draft ID:** PADZ0894J38 · **ISBN:** 9798151682619 (free KDP ISBN, imprint Independently published)
- **Categories:**
  1. Books › Crafts, Hobbies & Home › Crafts & Hobbies › Coloring Books for Grown-Ups › General
  2. Books › History › Americas › United States › Black & African Americans
  3. Books › Biographies & Memoirs › Community & Culture › Black & African American
- **Keywords:** black history coloring book for adults; large print coloring book for seniors; african american history gifts; black history month activities; easy coloring book for elderly; juneteenth gifts for women grandma; inventors civil rights leaders coloring
- **Flags:** Large-print ON, Low-content OFF (KDP lists coloring books as not low-content), adult content No, reading age blank
- **Print:** black and white on white paper, 8.5 x 11 in, no bleed, matte; KDP adds the barcode
- **AI disclosure:** Texts none; Images "Many AI-generated images, with minimal or no editing" (ChatGPT); Translations none
- **Rights:** all territories
- **Prices:** $9.99 US, £7.99 UK, €9.99 eurozone, 110 kr SE (rounded up so every store pays 60%); CA, AU, JP, PL auto-converted from US
- **Printing cost:** $2.84 · **Royalty:** about $3.15 per US sale
- **Description:** entered by the owner in KDP; copy it here from the Amazon page once the book is live (KDP locks the form while in review).

## Pending

- [~] Live Dec 14 submission, paperback ASIN B0HVZJRXZP ($9.99). Copy the description in
- [x] Etsy printable PDF version: live Dec 14, 2026 at $6.99, listing 4639809569 (https://www.etsy.com/listing/4639809569)
- [x] Dr. Charles Drew page (scene 24) flagged by the owner Dec 14, 2026: regenerated Dec 16 through `coloring/ROUTINE.md` (LEDGER row 24). KDP interior (page 51) and Etsy PDF (page 28) rebuilt, only that page changed; quality gate 8/8 PASS; `contact_sheet_40_pages.png` and Etsy photo `bhc_3.jpg` updated. Etsy file, photo and bundle file re-uploaded Dec 16. KDP interior uploaded Dec 16 (previewer checked page 51, no issues), submitted; approved, plain Live by Dec 19
- [ ] TikTok promo made (`marketing/tiktok/black-history-coloring-book-adults-tiktok.mp4`); post it with a trending sound
- [ ] Hardcover edition (needs a hardcover cover wrap)
