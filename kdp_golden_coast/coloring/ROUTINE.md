# Coloring page routine (every page, every book)

The standing routine for making NDCH Golden Studios coloring pages. Any assistant follows it start to finish. The master rules are in `UCBIS_V1.md`; this file is how we run them.

## Where pages are made

- **Generator:** the owner's ChatGPT project "NDCH Universal Prompt Architect", in the conversation where UCBIS V1.0 was written ("Design Coloring Book System"), since UCBIS is in that chat's context. On Dec 12, 2026 that chat made a cleaner Tubman than the separate review chat. Each book gets its own conversation once UCBIS is installed as project instructions.
- **Keep each page request tight:** say how many people, what each hand holds, at most 3 props, no crowds, minimal small details (few buttons, no fringe or grass tufts). Tight requests gave far fewer defects than loose ones.
- **The GPT never writes its review when it makes an image, and it redraws the whole picture when asked to edit one part.** Every redraw gets a full fresh audit.
- **Never generate interior pages in plain ChatGPT** without UCBIS loaded. The first Black History book did that, and 11 pages failed the owner's review (see `DEFECTS_LOG.md`).

## The routine for one page

1. **Start the book once.** Paste the book's NEW BOOK CONFIGURATION (below) as the first message of a new conversation in the GPT.
2. **Make the master page.** Generate page 1 and run steps 4 to 6 on it. When it passes, send LOCK STYLE (below). Every later page follows that look.
3. **Every later page: one short line.** For example, "George Washington Carver in his laboratory." The GPT applies the locked style.
4. **GPT self-review.** Ask the GPT: `REVIEW this page with the UCBIS rubric. List every defect zone by zone. Verdict LOCK, FIX or REGENERATE.` Only a LOCK moves on.
5. **Machine check.** Download the page and run:
   ```
   cd kdp_golden_coast/engine
   python coloring_check.py PAGE.png --profile seniors --placed-width 7.5
   ```
   It checks gray shading, the margin, line weight, resolution, solid black fills and tiny pockets. A HOLD means fix or regenerate.
   Add `--mark` to save `PAGE_ends.png` with every line that stops in open space circled in red. Each circle must be a fold or face line; a contour that should close (a path, a tree, a garment edge) goes back to the GPT as a FIX.
5b. **Close real gaps.** Run `python close_gaps.py PAGE.png --mark` and look at every blue circle in `PAGE_gaps.png`. It only bridges breaks where two line ends face each other and closing the break seals off two large coloring areas. Keep a bridge only if it closes a real outline; undo any that joins droplets, bubbles or fold lines (the original is kept as `PAGE.orig.png`).
6. **Independent eye audit (a second assistant or the owner, never the one that wrote the prompt).** Zoom to each fifth of the page (top left, top right, center, bottom left, bottom right) and tick every line of the checklist below. One miss fails the page.
7. **Log it** in the book's page ledger (`coloring/<book>/LEDGER.md`): page number, subject, file name, GPT verdict, machine verdict, audit verdict, and the date.
8. **Before layout,** upscale to at least 300 ppi at the placed size (2250 px wide for 7.5 in of art) and run `coloring_check.py` again on the upscaled file.

## Eye-audit checklist (from the owner's Dec 12, 2026 review)

Each line is a defect the owner actually caught. Check every page for every one.

- [ ] **People:** count heads, arms, hands, legs and feet for each person. Every foot belongs to a visible body. No extra foot under a group.
- [ ] **Legs and seated poses:** legs under tables, desks and skirts connect to the hips at a believable angle.
- [ ] **Hands:** five digits, thumb on the correct side, a real grip on whatever is held.
- [ ] **Animals:** correct leg count. Horse front knees bend forward and rear hocks bend back, and the hooves stand on the ground.
- [ ] **Objects never merge:** hats, books, cups and tools each have a complete outline, separate from the desk, wall or person behind them.
- [ ] **Tools and machines work:** a screwdriver has a tip, a clock has a coherent movement, a locomotive is symmetric with a level top, a bulb has one believable filament.
- [ ] **Furniture:** beds, chairs and tables have the right number of legs and frames that connect.
- [ ] **Architecture:** windows and doors are straight and aligned. No door inside a window, and no frame that ends in mid-air.
- [ ] **Maps and globes:** real continents in the correct shape and place, or a plain globe with no landmasses.
- [ ] **Plants:** leaves and stems attach. Roots, pods and vines grow from the plant, not from a hand.
- [ ] **Faces:** dignified, realistic proportions, never caricatured.
- [ ] **History:** clothing, tools and setting match the person and the era.
- [ ] **Cords, wires and cables go somewhere:** to a device, a wall or out of frame. Never a loop back to where it started, never vanishing into a coat edge.
- [ ] **Print:** no text, letters, numbers or signatures. Pure black lines, no gray, art clear of the margin.

## Prompts to paste into the GPT

### New book: adults and seniors (historical)

```
NEW BOOK CONFIGURATION

Book: Black History Coloring Book
Audience: Adults and seniors
Difficulty: Bold and easy
Style: Dignified, historically accurate, realistic line art
Trim size: 8.5 x 11 inches
Artwork ratio: 2:3 portrait, fitted proportionally to the final page
Linework: Bold, even black outlines
Background: Pure white with simplified historical environments
Reserved white space: Bottom 15% for separately formatted biographies
Text: Prohibited
Research level: Extensive for historical figures
Coloring regions: Large, accessible and completely enclosed

Generate the first illustration:

Harriet Tubman guiding freedom seekers through a forest at night, holding a lantern.

Research the relevant historical and visual details before generation. Apply the Universal Coloring Book Intelligence System.
```

### New book: children

```
NEW BOOK CONFIGURATION

Book: Christmas Coloring Book
Audience: Children ages 4 to 8
Difficulty: Easy
Style: Cute original cartoon characters
Trim size: 8.5 x 11 inches
Orientation: Portrait
Linework: Extra-bold, smooth, consistent black outlines
Background: Pure white, simple environmental details
Margins: Approximately 6% clear white space
Text: Prohibited
Coloring regions: Large and completely enclosed

Generate the first illustration:

A friendly polar bear wearing a Santa hat, decorating a Christmas tree with a large star.

Apply the Universal Coloring Book Intelligence System.
```

### Lock the style (after the master page passes)

```
LOCK STYLE.

Establish this approved illustration as the permanent visual benchmark for the current book.

Preserve its line weight, anatomy, facial design, detail density, coloring-region size, composition standards, margin treatment and overall visual language for every subsequent illustration.

Change only the subject and scene as requested.
```

### Later pages (one line each)

```
George Washington Carver in his laboratory.
Bessie Coleman standing beside her aircraft.
Dr. Charles Drew working with blood preservation equipment.
Katherine Johnson calculating orbital trajectories.
```

### Review a page

```
REVIEW this page with the UCBIS rubric. Inspect it zone by zone (top left, top right, center, bottom left, bottom right). List every defect, including people and animal anatomy, merged objects, tools that could not work, furniture, architecture, maps and historical details. Give the weighted score and the verdict: LOCK, FIX or REGENERATE.
```

### Fix one defect

```
FIX: [the defect, for example "the screwdriver has no tip"]. Change only that element. Keep everything else in the page exactly as it is, then REVIEW the result.
```

## Change log

- **Dec 12, 2026:** Owner caught a probe cable that went nowhere (Bath). Added the cords checklist line, fixed it by hand (the cable now runs out of frame), found and fixed the same problem on Woods (a wire loop), and added `engine/close_gaps.py`. 13 of 33 proposed bridges kept after review.
- **Dec 12, 2026:** Open-line check added (`--mark`) after the owner caught unclosed path lines on the Tubman master. The owner then had the GPT lock a closed-contour standard for all future pages. Tubman master approved (the owner-fixed version from the architect chat).
- **Dec 12, 2026:** Routine written. The UCBIS V1.0 master prompt came from the owner's GPT. The eye-audit checklist comes from the owner's review of the first Black History book. `engine/coloring_check.py` added as the machine check.
- 2026-12-13: All 22 older Black History pages regenerated in the locked style (owner delegated the call; senior pocket limit stays 40). New hand-fix tools: `engine/fill_pockets.py` (fill tiny pockets in hair, chains, music notation; never faces) and `engine/thicken_lines.py` (bring thin pages up to the book's line weight; always `--keep` the face box, since eyes fill in). Banner years and captions raised to 16 pt or more for the large-print claim.
