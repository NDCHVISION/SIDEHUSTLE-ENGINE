# Coloring defects the owner caught

Every defect that reached the owner. Each one becomes a line in the eye-audit checklist in `ROUTINE.md`, so it can't slip through again.

## Black History Coloring Book for Adults and Seniors, first build (Dec 12, 2026)

The 40 pages were generated in plain ChatGPT, before UCBIS existed, and audited by one assistant for hands, faces and edges only. The owner's review found these on the first pass:

| Defect the owner saw | Kind |
|---|---|
| A hat fused with the background | merged objects |
| An odd door or window frame behind the drafting desk | architecture |
| An odd lamp filament | tool or machine |
| Odd fingers on the hand holding the peanut plant | hands |
| A screwdriver with no tip, working on the clock | tool or machine |
| Books merged with the desk | merged objects |
| A globe with an invented continent shape ("Pangea Africa") | maps and globes |
| An extra foot under Tubman's group | people anatomy |
| Wrong horse legs and hooves | animal anatomy |
| An uneven top on the locomotive | tool or machine |
| Odd bed frames in the hospital ward | furniture |
| Odd leg anatomy under Langston Hughes's table | people anatomy |

**What went wrong in the process:** the audit looked only at hands, faces and the page edge. It never checked objects, backgrounds, animals, furniture or feet. The KDP draft was stopped before upload, so nothing reached buyers.

**The fix:** all 40 pages get rebuilt in the UCBIS GPT and go through the full routine in `ROUTINE.md`.

## Same book, rebuilt pages (owner review, Dec 12, 2026)

| Defect the owner saw | Kind | Fix |
|---|---|---|
| Patricia Bath's probe cable runs into her coat edge and goes nowhere | cords and wires | cable redrawn by hand to run behind the coat and out of frame |
| (found in the follow-up audit) Granville Woods's key wires form a closed loop back to the key | cords and wires | regenerated with the wires running off the right edge |
| Small gaps in outlines | closed contours | `close_gaps.py` proposed 33 bridges; 13 kept after eye review |
