# Black History Activity Book for Kids, Vol. 1: build plan

Rank 9 in `../../PLAN.md`. Started Dec 14, 2026. Target: live on KDP and Etsy by **Jan 5, 2027**, before teachers and parents shop for Black History Month.

## Positioning

- **Who it's for:** ages 6 to 10. The live kids word search (ASIN B0HVWFNY3P) is ages 8 to 12 and word search only, so this book reaches younger kids and doesn't compete with it.
- **What's different from the competition** (Dec 14 search):
  - Most Black History activity books mix a few of each activity with little structure; one Etsy seller sells themed volumes (inventors, women, STEM) at $14.99, often on sale for $6.
  - Ours is built **one hero at a time**: each person gets a short, kid-level fact box and three activities about them, so a child learns who the person was while playing.
  - Every puzzle is machine-checked (the quality gate), every maze is proven solvable with exactly one route, and every activity has an answer key at the back.
- **Formats and prices (defaults, owner can change):** KDP paperback 8.5 x 11 at $9.99 (60% royalty band); Etsy printable "classroom pack" at $6.99, with home and classroom copies allowed.

## Contents (about 100 pages)

20 heroes, chosen from widely known national figures (owner rule: national US scope, well-known names). Each hero gets a unit:

1. **Meet the hero:** name, years, 2 to 3 short sentences at a 1st to 3rd grade reading level, plus one "Did you know?" fact.
2. **Coloring page:** a simple, bold-line scene of that person, made in the owner's UCBIS GPT and taken through `coloring/ROUTINE.md`. Kid version: thicker lines, bigger open spaces, fewer details than the adult book.
3. **One puzzle page**, rotating through four types so no two pages in a row are the same:
   - **Word search:** 10 x 10 grid, 6 to 8 words, right, down and diagonal-down only (no backwards words).
   - **Maze:** "Help Harriet follow the North Star", "Help Bessie fly to the airfield" and so on. Generated in code.
   - **Word scramble:** 6 words from the hero's page.
   - **Match it:** draw a line from 5 people to what they did.

Back of the book: answer keys for every puzzle, a "My Black History Hero" page where the child draws and writes about their favorite person, and a certificate of completion.

## Draft hero list (for owner approval)

All 20 have died, so the coloring pages never draw a living person's likeness. Puzzle type in brackets; mazes go where the story has a journey.

| # | Hero | Known for | Puzzle |
|---|---|---|---|
| 1 | Harriet Tubman | Underground Railroad | maze: follow the North Star |
| 2 | Frederick Douglass | taught himself to read, spoke against slavery | word search |
| 3 | Sojourner Truth | spoke for freedom and women's rights | scramble |
| 4 | Benjamin Banneker | built a wooden clock, almanacs | match it |
| 5 | George Washington Carver | peanuts, plants and soil | word search |
| 6 | Madam C. J. Walker | built a hair care business | scramble |
| 7 | Garrett Morgan | traffic signal, safety hood | maze: through the traffic lights |
| 8 | Matthew Henson | explorer on the 1909 North Pole expedition | maze: reach the North Pole |
| 9 | Bessie Coleman | first Black woman pilot's license | maze: fly to the airfield |
| 10 | The Tuskegee Airmen | first Black military pilots | word search |
| 11 | Jesse Owens | four gold medals, 1936 Olympics | maze: run to the finish |
| 12 | Jackie Robinson | broke baseball's color line, 1947 | scramble |
| 13 | Wilma Rudolph | overcame polio, three Olympic golds | match it |
| 14 | Louis Armstrong | jazz trumpet | word search |
| 15 | Langston Hughes | poet of the Harlem Renaissance | scramble |
| 16 | Thurgood Marshall | first Black Supreme Court justice | word search |
| 17 | Rosa Parks | Montgomery bus boycott | match it |
| 18 | Dr. Martin Luther King Jr. | "I Have a Dream," civil rights | word search |
| 19 | Katherine Johnson | NASA math | scramble |
| 20 | Ronald McNair | astronaut and saxophone player | maze: dock with the space shuttle |

Left out on purpose: Ruby Bridges and Dr. Mae Jemison are favorites for this age but are living, so a coloring page of either needs a different approach (a scene without their likeness). The best-known Ruby Bridges image is a Norman Rockwell painting, which must not be copied. Owner can swap either in for a puzzle-only spot.

## Quality gate additions (must exist before the book is built)

- **Mazes:** a solver proves every maze has a route from start to finish and that it is the only one (a "perfect" maze); the key draws that route.
- **Scrambles:** no scramble equals the word or another real word from the list; every answer is in the key.
- **Match it:** each person matches exactly one item; the key lists every pair.
- **Reading level:** fact boxes checked with a grade-level formula; hold above grade 4.
- **Facts:** every name, date and claim checked against museum, government or university sources and logged, as for the adult books. Reuse already-verified facts from Vol. 1 kids where the person repeats, but reworded for younger readers.
- Existing rules still apply: fonts embedded, safe area, page size, answer keys, listing checks, AI disclosure.

## Schedule

| Dates | Step | Who |
|---|---|---|
| Dec 15 to 16 | Pick the 20 heroes, write and fact-check the fact boxes | Claude, owner approves the list |
| Dec 15 to 17 | Build the maze, scramble and match generators plus their gate checks and tests | Claude |
| Dec 17 to 23 | 20 coloring pages in the UCBIS GPT, each through the routine (GPT review, `coloring_check.py`, eye audit) | Claude drives the GPT; owner signs off |
| Dec 24 to 27 | Lay out the interior, answer keys, extra pages; gate PASS | Claude |
| Dec 24 to 28 | Cover through the ChatGPT rating loop to 9.3 or better, with the NDCH logo | Claude, owner uploads the logo |
| Dec 29 to Jan 1 | Submit the paperback to KDP (uses one of the 2 weekly paperback slots) | Owner |
| Jan 2 | Etsy classroom pack listing, photos rendered from the real file | Claude, owner OKs the $0.20 fee |
| Jan 5 | Live on both | |

The long pole is the coloring pages. If they slip, the fallback is to ship on time with 20 heroes and 10 coloring pages, and add the rest in a revised edition.

## Status

- [x] Plan written, Dec 14, 2026.
- [x] Hero list approved (owner, Dec 14, 2026). Ages 6 to 10, $9.99 paperback, $6.99 Etsy.
- [x] Competitor research and new quality rules (`RESEARCH.md`, `QUALITY_RULES.md`), Dec 14, 2026.
- [x] Generators and gate checks: mazes, scrambles and match-it built with proofs and tests (`engine/activities.py`, `tests/test_activities.py`, 51 tests pass), sample maze page in `samples/`. Fact-box reading-level check added Dec 14, 2026. Wired into the gate Dec 14, 2026: an `activity_book` manifest key runs `check_activity_book` (fact boxes, sources, every maze, scramble and match rebuilt and proved, blank back behind every coloring page in print), tests in `tests/test_activity_gate.py`, 104 tests pass.
- [x] Fact boxes verified, Dec 14, 2026: all 20 checked against NPS, NASA, Smithsonian, Library of Congress, National Archives, Nobel Prize, MLB and similar sources (`FACTS.md`; copy in `engine/themes_bh_activity.py`). Every box reads at grade 6 or below, checked by `verify_fact_box` in `tests/test_bh_activity_content.py`.
- [x] Coloring pages, all 20 done Dec 19, 2026 (see ledger). Earlier note: book spec written Dec 14, 2026 (`COLORING_SPEC.md`: book setup message, 20 page lines with face, setting and signature object, kids audit additions); ledger started. Next: master page (Bessie Coleman) in the UCBIS GPT.
- [x] Interior, Dec 19, 2026: 100 pages with all 20 coloring plates (07 to 09 were locked in the UCBIS GPT on Dec 15, upscaled and checked; 17 to 20 inset at layout), sources page, copyright line. Second-check GPT audit fixes applied (hidden old text removed; Tuskegee, Robinson, Marshall and Coleman fact boxes corrected, PR #135). Final file (Copyright © 2027, first publication planned Jan 5, 2027; interior frozen Dec 19, 2026 per the second-check re-audit, 9.2/10) passes `quality_gate.py`. File kept private until published.
- [x] Cover, Dec 19, 2026: front art made in the ChatGPT project NDCH COVERS, chat "Create Cover Art" (https://chatgpt.com/g/g-p-6a7e43fa3e8c81919a520ce4f6329c4f-ndch-covers/c/6b273d0a-c69c-83e9-a84e-30aee3f98880), rating loop 8.90, 9.20, then FRONT ART V3.0 locked at 9.44 (bar 9.3); same two children as the Word Search for Kids cover. Wrap built by `engine/build_cover_activity.py` (17.475 x 11.25 in, 100 pages white paper, spine 0.2252 in, no spine text, barcode area clear, NDCH logo front and back). Interior plus cover pass `quality_gate.py`. Files stay private until published.
- [ ] KDP submitted.
- [ ] Etsy listed.
