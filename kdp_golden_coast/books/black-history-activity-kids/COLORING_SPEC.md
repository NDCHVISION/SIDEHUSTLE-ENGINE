# Coloring pages spec: Black History Activity Book for Kids, Vol. 1

The book-specific layer on top of the owner's UCBIS V1.0 (`coloring/UCBIS_V1.md`) and the page routine (`coloring/ROUTINE.md`). UCBIS already knows how to draw for each age group; this file decides what this book's 20 pages look like, so they stay consistent and every hero is recognizable. Written Dec 14, 2026.

Built from the competitor research (`RESEARCH.md`). The top complaint about Black History coloring books for kids is that the people all look alike, so every page below has its own face and hair notes, its own setting and a signature object.

## How to run it

1. In the owner's UCBIS GPT, start a **new conversation** for this book and paste **Message 1** (book setup).
2. Generate the master page (Bessie Coleman, hero 9), run the full routine (GPT review, `coloring_check.py --profile kids`, open-ends mark, eye audit). When it passes, send **LOCK STYLE** (from `ROUTINE.md`).
3. For every other hero, paste that hero's **page line** from the table. One hero per request.
4. Review, machine check, eye audit and ledger for every page, exactly as `ROUTINE.md` says. Machine check command for this book:
   ```
   cd kdp_golden_coast/engine
   python coloring_check.py PAGE.png --profile kids --placed-width 7.5 --mark
   ```
5. Log each page in `coloring/black-history-activity-kids/LEDGER.md`.

## Message 1: book setup (paste as the first message)

```
NEW BOOK CONFIGURATION

Book: Black History Activity Book for Kids, Vol. 1 (NDCH Golden Studios)
Audience: Children ages 6 to 10 (between UCBIS profiles B and C: bold and easy, with enough story to interest a 9 or 10 year old)
Difficulty: Easy to medium
Style: Warm, dignified, lightly stylized storybook realism. Real proportions (no chibi, no big-head cartoon), friendly expressions, faces that look like the specific person
Trim size: 8.5 x 11 inches, portrait
Artwork ratio: 2:3 portrait, fitted proportionally to the final page
Linework: Extra-bold outer contours, bold inner lines, one consistent weight across the book; no hatching, no shading, no solid black areas except pupils
Coloring regions: Large and medium only, every one fully enclosed; no tiny pockets in hair, fabric patterns or backgrounds
Composition: One hero, full body or three-quarter body, large in frame (about 70% of the height), plus one signature object and a simple setting of 3 to 5 big shapes. No crowds. At most one other person, only when the page line asks for it
Hands: The simplest pose that still tells the story. Prefer hands resting, holding one object with a clear grip, or behind the object. Five fingers on every visible hand
Faces: Each hero must be recognizable without a caption: follow the face, hair and clothing notes in each request. Never give two heroes the same face
Background: Pure white with a simple setting; leave the bottom 12% of the page empty (white) for a separately printed name banner
Text: Prohibited, including on signs, papers, chalkboards, uniforms, planes and newspapers (use blank surfaces)
Copying: Original compositions only. Never recreate a well-known photograph, painting or poster of the person
Research level: Check the period clothing, tools and setting for each historical figure before drawing

Generate the first illustration:

Bessie Coleman standing beside her biplane on a grassy airfield, early 1920s. She wears a leather aviator cap with goggles pushed up on her forehead, a fitted flying jacket with a belt, jodhpur-style trousers and tall laced boots. One hand rests on the lower wing, the other hangs relaxed at her side. Confident, warm smile. The biplane has two stacked wings with struts, a two-blade wooden propeller and a simple fixed landing gear, no markings or letters. Two small clouds in the sky.

Research the relevant historical and visual details before generation. Apply the Universal Coloring Book Intelligence System.
```

## Page lines (one per request, after LOCK STYLE)

Every line already names the face and hair, the setting, the signature object and what the hands do. Paste the line exactly.

| # | Hero | Page line |
|---|---|---|
| 1 | Harriet Tubman | Harriet Tubman walking forward through a quiet forest at night, a small woman in a long skirt, a shawl over her shoulders and a head wrap. She holds a lantern up in one hand; the other hand is at her side. A large bright North Star with a few simple rays above the treetops. Determined, calm face. No other people. |
| 2 | Frederick Douglass | Frederick Douglass standing at a wooden speaker's stand, about 1850s, with his full head of wavy hair swept back and a short beard, in a dark frock coat, vest and bow tie. One hand rests on a stack of blank papers on the stand, the other is lifted, palm open, mid-speech. Simple curtain behind him. Strong, serious, hopeful face. |
| 3 | Sojourner Truth | Sojourner Truth seated in a simple chair, 1860s, a tall older woman with a white cap, a wide white shawl over a dark dress and small round eyeglasses. Her hands rest in her lap holding knitting needles with a ball of yarn on her knee. A small side table with a plain book. Calm, wise expression. |
| 4 | Benjamin Banneker | Benjamin Banneker at a wooden worktable in the 1750s, a man with short gray hair in a plain colonial coat, vest and white neck cloth. He looks up at a tall wooden clock he built standing beside the table, one hand resting on the table, the other pointing up at the clock face (a plain round face with simple hands and no numbers). A few simple carving tools on the table. |
| 5 | George Washington Carver | George Washington Carver standing in a garden beside rows of peanut plants, about 1920s, a thin man with a short mustache, wearing a suit jacket with a flower on the lapel, short hair and no hat. He holds one peanut plant up by the stem in one hand, showing the peanuts on its roots; the other hand rests on a small wooden crate. Curious, gentle face. |
| 6 | Madam C. J. Walker | Madam C. J. Walker standing proudly behind a shop counter, about 1910s, with her hair in a neat upswept style, wearing a high-necked blouse with a brooch and a long skirt. One hand rests on the counter next to three round tins of her hair products (plain lids, no labels); the other hand rests at her waist. Simple shelves with a few more plain tins behind her. Confident smile. |
| 7 | Garrett Morgan | Garrett Morgan standing on a city street corner, 1920s, a man with a neat mustache, a fedora hat and a three-piece suit. Beside him on a pole is a tall early traffic signal shaped like a T, with arms that could raise and lower (blank arms, no words) and a small lamp on top. One hand rests on the pole, the other holds his hat brim. An old-fashioned car at the edge of the page. |
| 8 | Matthew Henson | Matthew Henson standing on snow and ice in the Arctic, 1909, wearing a thick fur parka with the hood down showing his face and short hair, fur mittens and fur boots. He plants a long wooden pole with a plain blank flag in the snow with both mittened hands. A dog sled and two sled dogs resting behind him. Proud, determined expression. |
| 9 | Bessie Coleman | (master page: see Message 1) |
| 10 | The Tuskegee Airmen | One Tuskegee Airman pilot standing in front of the nose of his World War II single-engine fighter plane with a painted tail (plain, no letters or numbers). He wears a leather flight jacket with a fur collar, a soft pilot's cap and goggles around his neck, and holds his leather gloves in one hand; the other hand rests on the propeller blade. Proud, steady face. |
| 11 | Jesse Owens | Jesse Owens running on a stadium track in 1936, a lean athlete in a simple sleeveless running top and shorts with running shoes, mid-stride with arms bent in a natural running motion, eyes forward. A plain lane line at his feet and a simple stadium wall behind him. No numbers on his top. Focused, joyful face. |
| 12 | Jackie Robinson | Jackie Robinson in a plain old-style baseball uniform and cap with no letters, numbers or logos, about 1947, crouched in a ready stance near a base, glove on one hand, the other hand on his knee, eyes on the ball. A simple base at his feet and a plain outfield fence behind. Focused, brave face. |
| 13 | Wilma Rudolph | Wilma Rudolph crossing a finish line in 1960, a tall, slim runner with short hair, in a simple running top and shorts, arms raised in joy as she breaks a plain finish tape. Simple track lanes under her feet. Big, happy smile. No numbers on her top. |
| 14 | Louis Armstrong | Louis Armstrong standing on a small stage, playing his trumpet with both hands on it, cheeks full, eyes bright, wearing a suit with a bow tie and a folded white handkerchief in his other hand against the trumpet. A few simple music notes floating above (shapes only). A simple stage curtain behind him. |
| 15 | Langston Hughes | Langston Hughes sitting at a small desk by a window in Harlem, 1920s, a young man with short neat hair and a small mustache, wearing a sweater over a collared shirt. He writes in an open notebook with a pencil in one hand, the other hand rests on the desk. Through the window: simple city rooftops and a crescent moon. Thoughtful face. Blank pages. |
| 16 | Thurgood Marshall | Thurgood Marshall standing on the steps of a grand courthouse with tall columns, wearing a judge's robe (outlined only, left open for coloring), with short hair and a thin mustache. He holds a closed book against his chest with one hand; the other hand rests on the railing. Calm, determined face. |
| 17 | Rosa Parks | Rosa Parks sitting calmly by the window in a 1950s city bus, a woman with her hair pinned back, small round eyeglasses, a neat coat with buttons and a small hat. Her hands rest folded on her purse in her lap. Empty seats around her; the bus window shows simple buildings outside. Quiet, strong face. Original composition, not based on any photograph. |
| 18 | Dr. Martin Luther King Jr. | Dr. Martin Luther King Jr. speaking at an outdoor microphone stand in front of a large monument with tall columns, 1960s, a man with short hair and a short mustache in a dark suit and tie. One hand rests on the microphone stand, the other is raised, palm open. Simple trees and sky. Hopeful, inspiring expression. Original composition, not based on any photograph. |
| 19 | Katherine Johnson | Katherine Johnson standing at a large blackboard, 1960s, a woman with short curled hair, cat-eye glasses and a buttoned cardigan over a dress. She holds a piece of chalk to the board, drawing a large curved path around a round Earth with a small spacecraft on it (shapes only, no numbers or letters). The other hand holds a notebook. Smart, focused face. |
| 20 | Ronald McNair | Dr. Ronald McNair in a 1980s astronaut flight suit with mission patches (plain, no letters), floating gently inside a space shuttle cabin while playing a saxophone with both hands. A round window behind him shows Earth. Joyful, peaceful face. |

## Kids additions to the eye-audit checklist (this book only)

On top of every line in `ROUTINE.md`:

- [ ] **Recognizable:** cover the caption. Could this page be any other hero in the book? If yes, it fails.
- [ ] **Signature object present and correct:** lantern and North Star, speaker's stand, knitting, wooden clock, peanut plant, product tins, T-shaped traffic signal, fur parka and flag, biplane, fighter plane, track, baseball glove, finish tape, trumpet, notebook, courthouse columns, bus seat, microphone, blackboard orbit, saxophone in space.
- [ ] **No text or numbers anywhere,** including uniforms, signs, planes, tins, papers, blackboards and clock faces.
- [ ] **Bottom 12% empty** for the name banner.
- [ ] **No copied photograph or painting** (check Rosa Parks, Dr. King, Ruby Bridges-style compositions especially).
- [ ] **Kids profile machine check passes** (`--profile kids`): no tiny pockets beyond the limit, lines thick enough.

## Fallback

If a page fails twice in the GPT, simplify the page line: drop the setting to 2 shapes, put both hands on the signature object, or switch to a three-quarter view. Log the change in the ledger.

## Change log

- Dec 14, 2026: retired the "bottom 12% blank" rule from Message 1. The name banner is placed below the art in layout instead, so the art keeps its full height. The 6% margin on every side still applies. Every page line now ends with "The whole scene complete inside the 6% margin, every outline closed, nothing cut by an edge." because the first Tubman draft ran its trees off the page.
