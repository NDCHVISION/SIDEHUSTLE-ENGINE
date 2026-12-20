# Page ledger: Black History Activity Book for Kids, Vol. 1

Spec: `books/black-history-activity-kids/COLORING_SPEC.md`. Machine check: `coloring_check.py --profile kids --placed-width 7.5 --mark`.

| # | Hero | File | GPT verdict | Machine | Eye audit | Date |
|---|---|---|---|---|---|---|
| 9 | Bessie Coleman (style master) | in ChatGPT chat, 3rd draft (1102x1427) | style LOCKED Dec 14, 2026 | pre-screen (`coloring/browser_precheck.js`, 7.5 in, 4% white border): gray 0.02%, margin ok, 17 tiny pockets (limit 15; 5 are goggle and eye slivers), 157 ppi, so upscale needed. **Page HOLD until a goggles FIX brings pockets to 15 or fewer.** | face, hands (5 fingers on the visible hand), boots, plane and wheels pass; goggle lenses too busy | Dec 14, 2026 |
| 1 | Harriet Tubman | in ChatGPT chat, 3rd draft (1102x1427) | LOCK Dec 14, 2026 (GPT's last FIX was only the bottom-12% rule, retired the same day) | pre-screen at 7.5 in: gray ok, margin ok (0 px), 11 tiny pockets (limit 15), 147 ppi, so upscale needed. Real `coloring_check.py` pending download | face, lantern grip, free hand, trees complete, star, boots pass | Dec 14, 2026 |
| 2 | Frederick Douglass | in ChatGPT chat, 4th draft (1102x1427) | LOCK Dec 14, 2026 (after curtain, hair and lectern FIXes) | pre-screen at 7.5 in: margin ok, 13 tiny pockets, 147 ppi, so upscale needed. Real check pending download | face, beard, open hand (5 fingers), hand on papers, curtains complete pass | Dec 14, 2026 |
| 3 | Sojourner Truth | in ChatGPT chat, A/B image 1 then FIX (1024x1536) | LOCK Dec 14, 2026 (GPT 9.5/10) | pre-screen at 7.5 in: margin ok, 7 tiny pockets, 137 ppi, so upscale needed. Real check pending download | face, cap, glasses, hands on needles, yarn, chair and table pass | Dec 14, 2026 |
| 4 | Benjamin Banneker | in ChatGPT chat, A/B image 1 then FIX (1024x1536) | LOCK Dec 14, 2026 (GPT 9.5/10). Drawn young, about 22, as when he built the clock (1753) | pre-screen at 7.5 in: margin ok, 11 tiny pockets (30 before the trim FIX), 137 ppi, so upscale needed | face, pointing hand, hand on table, clock, table legs pass | Dec 14, 2026 |
| 5 | George Washington Carver | in ChatGPT chat, 3rd draft (1024x1536) | LOCK Dec 14, 2026 (GPT 9.5/10) after the GPT caught a third hand on draft 2 | pre-screen at 7.5 in: margin ok, 9 tiny pockets, 137 ppi, so upscale needed | two hands only (one on the stem, one on the crate), face, flower, peanuts on the roots pass | Dec 14, 2026 |
| 6 | Madam C. J. Walker | in ChatGPT chat, 2nd draft (zoom-out FIX) | verdict asked, not yet read | pre-screen at 7.5 in: margin ok, 9 tiny pockets, 137 ppi | face, hair, brooch, hand on counter, hand at waist, tins pass | Dec 14, 2026 |

Page 6 (Walker): GPT LOCK on Dec 14, 2026.

**Dec 15, 2026, real files:** pages 1 to 6 downloaded (owner OK'd the download) to `pages/` and upscaled with `engine/upscale_lineart.py` to 2250 px wide (300 ppi at 7.5 in) in `pages/print/`. `coloring_check.py --profile kids --placed-width 7.5` gives **PASS on all 6**: Tubman 12 pockets, Douglass 13, Truth 7, Banneker 11, Carver 8, Walker 9; lines 3.4 to 4.1 pt; no gray, margins clear. Every open line end was checked on the `--mark` sheet: all are fold lines (skirt, curtain and coat creases) or the ends of roots, none an outline that should close.

Open: page 7 (Garrett Morgan) got a GPT FIX (open street outlines, margin, small pivot circles on the signal arms). Bessie Coleman (page 9) still needs its goggles FIX.

**Dec 19, 2026:** pages 7 to 9 were already locked in the GPT on Dec 15 (Morgan after the zoom-out FIX, Henson with one resting dog, Coleman after the closed-grass FIX, 9.5/10). Downloaded, upscaled to 2250 px, `coloring_check.py --profile kids` PASS (Morgan 11 pockets, Henson 11, Coleman 10), and every open line end checked by eye (fold, knuckle, fur and snow lines). Pages 10 to 20 (owner approved Dec 17) also PASS; 17 to 20 crossed the 6% margin and were inset at layout (Parks 0.964, King 0.951, Johnson 0.948, McNair 0.92). All 20 pages are in the interior.
