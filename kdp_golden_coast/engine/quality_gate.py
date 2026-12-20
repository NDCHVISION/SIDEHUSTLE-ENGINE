"""Quality gate for every NDCH Golden Studios product.

Nothing is uploaded to KDP or listed on Etsy unless this passes. Each rule below exists because a
competitor lost reviews over it (see ../research/ETSY_COMPETITORS.md and ../QUALITY_RULES.md).

Usage:
    python quality_gate.py products/<product>.json        # one product
    python quality_gate.py --all                          # every manifest in products/

Exit code 0 = PASS, 1 = HOLD (do not publish). Warnings never block, holds always do.
"""
import glob, importlib, json, math, os, re, subprocess, sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from wordsearch import BANNED  # noqa: E402

DIRS8 = [(0, 1), (1, 0), (1, 1), (-1, 1), (0, -1), (-1, 0), (-1, -1), (1, -1)]
DIR_SETS = {
    "easy": {(0, 1), (1, 0), (1, 1), (-1, 1)},   # forward, down, both forward diagonals
    "kids": {(0, 1), (1, 0), (1, 1)},            # forward, down, down-right
    "all": set(DIRS8),
}
FORMATS = {
    # format: (min margin from trim edge in inches, max file MB, min image ppi to hold, ppi to warn)
    "kdp_paperback": (0.375, 650, 200, 300),
    "kdp_hardcover": (0.375, 650, 200, 300),
    "printable": (0.25, 20, 150, 200),
    "tablet": (0.15, 20, 100, 150),
}
EM_DASH = "—"

# Rules added after a product was published. A locked (already published) edition may list a rule
# under locked_edition.exempt only if it was published on or before the day the rule was added;
# then the rule reports a WARN for that edition instead of a HOLD. New editions can't be exempted.
RULE_ADDED = {
    "large_print_sizes": "2026-12-12",      # Dec 12, 2026 post-publication audit (QUALITY_RULES.md)
    "conventional_spelling": "2026-12-12",
    "copyright_year": "2026-12-12",
    "editorial_review": "2026-12-12",
}
# Large-print minimums in points (audit: grid 20, word list 16, answer key 14).
LP_MIN = {"grid": 20, "list": 16, "answers": 14}
# Names whose conventional spelling has a space or punctuation the grid drops. Display text must use
# the right side; the grid word is the same letters without spaces.
CONVENTIONAL = {"DUBOIS": "DU BOIS"}
REPEAT_WARN = 5   # warn when one word appears in more puzzles than this across a book


def rule_fail(m, rep, rule, msg):
    """HOLD for a failed rule unless this locked edition is validly exempt from it."""
    le = m.get("locked_edition") or {}
    if rule in le.get("exempt", []):
        if le.get("published", "9999") <= RULE_ADDED[rule]:
            rep.warn(f"{msg} (locked edition published {le['published']}, before this rule; fix in the next edition)")
            return
        rep.hold(f"{msg} (exemption not valid: edition published after the rule was added)")
        return
    rep.hold(msg)


class Report:
    def __init__(self, name):
        self.name, self.holds, self.warns, self.passes = name, [], [], []

    def hold(self, msg): self.holds.append(msg)
    def warn(self, msg): self.warns.append(msg)
    def ok(self, msg): self.passes.append(msg)

    def print(self):
        status = "HOLD" if self.holds else "PASS"
        print(f"\n=== {self.name}: {status} ===")
        for m in self.passes: print(f"  ok    {m}")
        for m in self.warns: print(f"  WARN  {m}")
        for m in self.holds: print(f"  HOLD  {m}")
        return not self.holds


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True).stdout


def page_sizes(pdf):
    sizes = []
    for line in run(["pdfinfo", "-f", "1", "-l", "9999", pdf]).splitlines():
        m = re.match(r"Page\s+\d+ size:\s+([\d.]+) x ([\d.]+) pts", line)
        if m:
            sizes.append((float(m.group(1)) / 72, float(m.group(2)) / 72))
    return sizes


def bbox_pages(pdf):
    """Every word on every page with its box, from pdftotext -bbox."""
    html = run(["pdftotext", "-bbox", pdf, "-"])
    pages = []
    for chunk in html.split("<page ")[1:]:
        pw, ph = map(float, re.search(r'width="([\d.]+)" height="([\d.]+)"', chunk).groups())
        words = [(float(a), float(b), float(c), float(d), w) for a, b, c, d, w in
                 re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)</word>', chunk)]
        pages.append((pw, ph, words))
    return pages


def read_grid(words, n):
    """Rebuild an n x n letter grid from single-letter words, by position. None if it isn't there."""
    letters = [w for w in words if len(w[4]) == 1 and w[4].isalpha() and w[4].isupper()]
    if len(letters) < n * n:
        return None
    heights = Counter(round(w[3] - w[1], 1) for w in letters)
    h = heights.most_common(1)[0][0]
    letters = [w for w in letters if abs((w[3] - w[1]) - h) < 0.6]
    rows = defaultdict(list)
    for w in letters:
        rows[round((w[1] + w[3]) / 2 / 3)].append(w)
    rowkeys = sorted(rows, key=lambda k: -len(rows[k]))[:n]
    if len(rowkeys) != n or any(len(rows[k]) != n for k in rowkeys):
        return None
    return ["".join(w[4] for w in sorted(rows[k], key=lambda w: w[0])) for k in sorted(rowkeys)]


def count_hits(grid, word):
    n, hits = len(grid), []
    for r in range(n):
        for c in range(n):
            for dr, dc in DIRS8:
                if all(0 <= r + dr * i < n and 0 <= c + dc * i < n and grid[r + dr * i][c + dc * i] == word[i]
                       for i in range(len(word))):
                    hits.append((dr, dc))
    if word == word[::-1]:
        hits = hits[: len(hits) // 2]
    return hits


def grid_lines(grid):
    n = len(grid)
    out = list(grid) + ["".join(grid[r][c] for r in range(n)) for c in range(n)]
    for k in range(-n + 1, n):
        out.append("".join(grid[r][r - k] for r in range(n) if 0 <= r - k < n))
        out.append("".join(grid[r][n - 1 - r + k] for r in range(n) if 0 <= n - 1 - r + k < n))
    return out + [s[::-1] for s in out]


# ---------------------------------------------------------------- checks

def check_pdf_basics(pdf, m, rep, fmt):
    if not os.path.exists(pdf):
        rep.hold(f"file missing: {pdf}"); return False
    mb = os.path.getsize(pdf) / 1e6
    limit = FORMATS[fmt][1]
    (rep.hold if mb > limit else rep.ok)(f"file size {mb:.1f} MB (limit {limit} MB)")
    sizes = page_sizes(pdf)
    if not sizes:
        rep.hold("PDF has no readable pages (corrupt?)"); return False
    want = m.get("trim_in")
    if want:
        bad = [i + 1 for i, (w, h) in enumerate(sizes) if abs(w - want[0]) > 0.02 or abs(h - want[1]) > 0.02]
        (rep.hold if bad else rep.ok)(
            f"page size {want[0]} x {want[1]} in" + (f": wrong on pages {bad[:10]}" if bad else " on every page"))
    land = [i + 1 for i, (w, h) in enumerate(sizes) if w > h]
    if land and not m.get("landscape_ok"):
        rep.hold(f"landscape pages {land[:10]} (buyers complain about wrong orientation)")
    lo, hi = m.get("pages", [1, 9999])
    (rep.hold if not lo <= len(sizes) <= hi else rep.ok)(f"{len(sizes)} pages (expected {lo} to {hi})")
    fonts = run(["pdffonts", pdf]).splitlines()[2:]
    not_emb = [l.split()[0] for l in fonts if l.split() and len(l.split()) >= 5 and l.split()[-5] == "no"]
    (rep.hold if not_emb else rep.ok)("fonts embedded" + (f": NOT embedded {not_emb}" if not_emb else ""))
    return True


def check_images(pdf, rep, fmt, label):
    hold_ppi, warn_ppi = FORMATS[fmt][2], FORMATS[fmt][3]
    lines = run(["pdfimages", "-list", pdf]).splitlines()[2:]
    low_h, low_w = [], []
    for l in lines:
        p = l.split()
        if len(p) < 14 or p[2] in ("smask", "mask"):
            continue
        ppi = min(int(p[12]), int(p[13]))
        if ppi < hold_ppi: low_h.append((p[0], ppi))
        elif ppi < warn_ppi: low_w.append((p[0], ppi))
    if low_h: rep.hold(f"{label}: images below {hold_ppi} ppi (grainy print): {low_h[:5]}")
    elif low_w: rep.warn(f"{label}: images at {low_w[0][1]} ppi, below the {warn_ppi} ppi ideal")
    else: rep.ok(f"{label}: image resolution fine ({len(lines)} images)")


def check_hidden_text(pages, rep):
    """Two different words drawn on the same spot mean old text was covered instead of removed (white boxes over
    an earlier draft). Printers and KDP treat hidden objects as a defect, and text search finds both versions.
    Added Dec 19, 2026 after the second-check audit of the Black History Activity Book (QUALITY_RULES.md)."""
    hits = []
    for i, (_, _, words) in enumerate(pages, 1):
        ws = sorted(words, key=lambda w: (w[1], w[0]))
        for a in range(len(ws)):
            ax0, ay0, ax1, ay1, at = ws[a]
            for b in range(a + 1, len(ws)):
                bx0, by0, bx1, by1, bt = ws[b]
                if by0 > ay1:
                    break
                ix = min(ax1, bx1) - max(ax0, bx0)
                iy = min(ay1, by1) - max(ay0, by0)
                if ix <= 0 or iy <= 0 or at == bt:
                    continue
                small = min((ax1 - ax0) * (ay1 - ay0), (bx1 - bx0) * (by1 - by0)) or 1
                if ix * iy / small > 0.5:
                    hits.append(f"p{i} '{at}' under '{bt}'")
    (rep.hold if hits else rep.ok)("no hidden or overlapping text" + (": " + "; ".join(hits[:6]) if hits else ""))


def check_margins(pages, rep, fmt, skip_pages=()):
    """KDP minimums: 0.25 in on the outside, top and bottom; the inside (gutter) needs more as pages grow.
    Printables and tablet files use one margin all round."""
    outside = FORMATS[fmt][0] * 72
    n = len(pages)
    gutter = (0.375 if n <= 150 else 0.5 if n <= 300 else 0.625) * 72 if fmt.startswith("kdp") else outside
    if fmt.startswith("kdp"):
        outside = 0.25 * 72
    bad = []
    for i, (pw, ph, words) in enumerate(pages, 1):
        if i in skip_pages:
            continue
        left, right = (gutter, outside) if i % 2 == 1 else (outside, gutter)
        for x0, y0, x1, y1, w in words:
            if x0 < left - 0.5 or y0 < outside - 0.5 or x1 > pw - right + 0.5 or y1 > ph - outside + 0.5:
                bad.append((i, w)); break
    (rep.hold if bad else rep.ok)(
        f"all text inside the safe area (gutter {gutter / 72:.3f} in, edges {outside / 72:.3f} in)"
        + (f": outside on {bad[:6]}" if bad else ""))


def check_text_rules(pages, m, rep):
    text = "\n".join(" ".join(w[4] for w in words) for _, _, words in pages)
    for need in m.get("must_contain", []):
        (rep.ok if need.lower() in text.lower() else rep.hold)(f'contains "{need}"')
    for bad in m.get("must_not_contain", []):
        if bad.lower() in text.lower():
            rep.hold(f'contains "{bad}" (wrong brand or banned phrase)')
    if m.get("no_em_dash") and EM_DASH in text:
        rep.hold("contains an em dash")


def check_word_search(pages, m, rep):
    ws = m["word_search"]
    mod = importlib.import_module(ws["themes_module"])
    themes = mod.THEMES
    n, dirs = ws["grid"], DIR_SETS[ws.get("directions", "easy")]
    expected = ws.get("puzzles", len(themes))
    (rep.ok if len(themes) == expected else rep.hold)(f"{len(themes)} themes for {expected} promised puzzles")

    titles = [t[0] for t in themes]
    dup_t = [t for t, c in Counter(titles).items() if c > 1]
    (rep.hold if dup_t else rep.ok)("theme titles unique" + (f": repeated {dup_t}" if dup_t else ""))
    sets = Counter(frozenset(w for w, _ in t[1]) for t in themes)
    (rep.hold if any(c > 1 for c in sets.values()) else rep.ok)("no two puzzles share the same word list")

    found_pages, grids, problems, words_checked = {}, [], [], 0
    for idx, (pw, ph, words) in enumerate(pages, 1):
        txt = " ".join(w[4] for w in words)
        mm = re.search(r"PUZZLE (\d+)\b", txt)
        if not mm or re.search(r"ANSWER|SOLUTION", txt.upper()[:200]):
            continue
        num = int(mm.group(1))
        if num in found_pages:
            continue
        grid = read_grid(words, n)
        if grid is None:
            continue
        found_pages[num] = idx
        grids.append(tuple(grid))
        theme = themes[num - 1]
        flat = re.sub(r"[^A-Z]", "", txt.upper())
        for disp, _ in theme[1]:
            w = re.sub(r"[^A-Z]", "", disp.upper())
            words_checked += 1
            hits = count_hits(grid, w)
            if len(hits) != 1:
                problems.append(f"puzzle {num} '{disp}': in the grid {len(hits)} times")
            elif hits[0] not in dirs:
                problems.append(f"puzzle {num} '{disp}': runs in a direction this book promises not to use")
            if w not in flat:
                problems.append(f"puzzle {num} '{disp}': missing from the printed word list")
        lines = grid_lines(grid)
        allowed = {re.sub(r'[^A-Z]', '', d.upper()) for d, _ in theme[1]}
        for b in BANNED:
            if any(b in l for l in lines) and not any(b in a or b in a[::-1] for a in allowed):
                problems.append(f"puzzle {num}: banned word '{b}' appears in the grid")
    missing = sorted(set(range(1, expected + 1)) - set(found_pages))
    (rep.hold if missing else rep.ok)(
        f"{len(found_pages)} puzzle pages read from the PDF" + (f": missing puzzles {missing[:10]}" if missing else ""))
    (rep.hold if problems else rep.ok)(
        f"{words_checked} words solved from the printed grids" + (": " + "; ".join(problems[:8]) if problems else ", each exactly once"))
    dupg = len(grids) - len(set(grids))
    (rep.hold if dupg else rep.ok)("no duplicate grids" + (f": {dupg} repeated" if dupg else ""))
    first_ans = next((i for i, (_, _, words) in enumerate(pages) if re.search(r"ANSWER|SOLUTION", " ".join(w[4] for w in words).upper())), None)
    if first_ans is None:
        rep.hold("no answer key found")
    else:
        ans_text = " ".join(" ".join(w[4] for w in words) for _, _, words in pages[first_ans:])
        keyed = {int(x) for x in re.findall(r"\b(\d{1,3})\.\s", ans_text + " ")}
        miss = [k for k in range(1, expected + 1) if k not in keyed]
        (rep.hold if miss else rep.ok)("answer key covers every puzzle" + (f": missing {miss[:10]}" if miss else ""))
    check_spelling(themes, rep)


def check_large_print(pdf, m, rep):
    """Large-print books: measured type sizes on puzzle pages and in the answer key."""
    try:
        import pdfplumber
    except ImportError:
        rule_fail(m, rep, "large_print_sizes", "pdfplumber not installed; large-print sizes not measured"); return
    n = m["word_search"]["grid"]
    grid_min, list_sizes, ans_sizes, in_answers = None, [], [], False
    with pdfplumber.open(pdf) as doc:
        for page in doc.pages:
            chars = [c for c in page.chars if c["text"].strip()]
            text = "".join(c["text"] for c in chars).upper()
            if re.match(r"(SOLUTIONS|ANSWERS|ANSWERKEY)", text.replace(" ", "")):
                in_answers = True
            sizes = Counter(round(c["size"], 1) for c in chars)
            if in_answers:
                caps = Counter(round(c["size"], 1) for c in chars if c["text"].isalpha() and c["text"].isupper())
                if caps:
                    ans_sizes.append(caps.most_common(1)[0][0])
                continue
            if not re.search(r"PUZZLE\d+", text.replace(" ", "")):
                continue
            big = [sz for sz, k in sizes.items() if k >= n * n * 0.9]
            if not big:
                continue
            g = max(big)
            grid_min = g if grid_min is None else min(grid_min, g)
            rest = Counter({sz: k for sz, k in sizes.items() if sz != g and sz < g})
            if rest:
                list_sizes.append(rest.most_common(1)[0][0])
    found = {"grid": grid_min, "list": min(list_sizes) if list_sizes else None,
             "answers": min(ans_sizes) if ans_sizes else None}
    for part, need in LP_MIN.items():
        got = found[part]
        if got is None:
            rule_fail(m, rep, "large_print_sizes", f"large print: could not measure {part} size"); continue
        if got + 0.05 < need:
            rule_fail(m, rep, "large_print_sizes", f"large print: {part} letters {got} pt, needs {need} pt or more")
        else:
            rep.ok(f"large print: {part} letters {got} pt (min {need})")


def check_vocabulary(themes, m, rep):
    """Conventional name spellings (hold) and words repeated across many puzzles (warn)."""
    bad = []
    for i, t in enumerate(themes, 1):
        for disp, _ in t[1]:
            key = re.sub(r"[^A-Z]", "", disp.upper())
            if key in CONVENTIONAL and disp.upper().strip() != CONVENTIONAL[key]:
                bad.append(f"puzzle {i} lists '{disp}', write '{CONVENTIONAL[key]}'")
    if bad:
        rule_fail(m, rep, "conventional_spelling", "conventional spelling: " + "; ".join(bad[:6]))
    else:
        rep.ok("names use their conventional spelling")
    use = Counter()
    for t in themes:
        for w in {re.sub(r"[^A-Z]", "", d.upper()) for d, _ in t[1]}:
            use[w] += 1
    heavy = [f"{w} x{k}" for w, k in use.most_common() if k > REPEAT_WARN]
    if heavy:
        rep.warn(f"words in more than {REPEAT_WARN} puzzles (vary them in the next volume): " + ", ".join(heavy[:8]))
    else:
        rep.ok(f"no word repeats in more than {REPEAT_WARN} puzzles")


def check_front_matter(pages, m, rep):
    """Copyright year matches the year the edition is first published; an editorial review is on record."""
    year = str(m.get("first_published", ""))[:4]
    txt = " ".join(" ".join(w[4] for w in words) for _, _, words in pages[:4])
    mm = re.search(r"Copyright\s+(?:\u00a9\s*|\(c\)\s*)?(\d{4})", txt)
    if not year:
        rule_fail(m, rep, "copyright_year", "manifest has no first_published date to check the copyright year against")
    elif not mm:
        rule_fail(m, rep, "copyright_year", "no copyright year found in the front matter")
    elif mm.group(1) != year:
        rule_fail(m, rep, "copyright_year", f"copyright says {mm.group(1)} but the edition is first published in {year}")
    else:
        rep.ok(f"copyright year {year} matches first publication")
    er = m.get("editorial_review") or {}
    if er.get("by") and er.get("date"):
        rep.ok(f"editorial review on record ({er['by']}, {er['date']})")
    else:
        rule_fail(m, rep, "editorial_review",
                  "no editorial review on record: an independent pass must fact-check names and dates and check each "
                  "word fits its puzzle's topic (manifest editorial_review: by, date, notes)")


def check_spelling(themes, rep):
    try:
        from spellchecker import SpellChecker
    except ImportError:
        rep.warn("pyspellchecker not installed; word lists not spell-checked"); return
    sp = SpellChecker()
    allow = set()
    path = os.path.join(HERE, "proper_nouns.txt")
    if os.path.exists(path):
        allow = {l.strip().lower() for l in open(path) if l.strip() and not l.startswith("#")}
    unknown = set()
    for t in themes:
        for disp, _ in t[1]:
            for tok in re.findall(r"[A-Za-z]+", disp):
                tl = tok.lower()
                if tl not in allow and sp.unknown([tl]):
                    unknown.add(tok)
    if unknown:
        rep.warn(f"{len(unknown)} words not in the dictionary or proper_nouns.txt; confirm spelling, then add them: "
                 + ", ".join(sorted(unknown)[:40]))
    else:
        rep.ok("every word list entry spell-checked")


def check_links(pdf, m, rep):
    from pypdf import PdfReader
    r = PdfReader(pdf)
    total, broken, external = 0, [], []
    page_ids = {p.indirect_reference.idnum: i for i, p in enumerate(r.pages) if p.indirect_reference}
    for i, page in enumerate(r.pages, 1):
        for a in page.get("/Annots") or []:
            a = a.get_object()
            if a.get("/Subtype") != "/Link":
                continue
            total += 1
            act = a.get("/A")
            dest = a.get("/Dest") or (act.get_object().get("/D") if act else None)
            if act and act.get_object().get("/S") == "/URI":
                external.append(i); continue
            try:
                if isinstance(dest, str) or hasattr(dest, "startswith"):
                    ok = dest in (r.named_destinations or {})
                else:
                    target = dest[0].idnum if dest else None
                    ok = target in page_ids
            except Exception:
                ok = False
            if not ok:
                broken.append(i)
    want = m.get("min_links", 0)
    if total < want:
        rep.hold(f"only {total} links, expected at least {want} (index to puzzle to answer and back)")
    (rep.hold if broken else rep.ok)(f"{total} internal links checked" + (f": broken on pages {broken[:10]}" if broken else ", all resolve"))
    if external:
        rep.warn(f"external links on pages {external[:5]}")


def check_listing(m, rep):
    L = m.get("listing")
    if not L:
        return
    text = (L.get("title", "") + "\n" + L.get("description", "")).lower()
    rules = [
        ("digital download" in text or m.get("format", "").startswith("kdp"), 'says "digital download" so buyers know they print it'),
        ((not m.get("uses_ai")) or ("ai" in re.findall(r"\b\w+\b", text)), "discloses AI use"),
        (str(m.get("word_search", {}).get("puzzles", "")) in text if m.get("word_search") else True, "puzzle count in the listing matches the file"),
        (any(k in text for k in ("easy", "medium", "hard", "ages", "large print", "difficulty")), "states difficulty or age"),
        (any(k in text for k in ("letter", "a4", "8.5 x 11", "8.25 x 11")), "states the page size"),
        (len(L.get("photos", [])) >= 4, "at least 4 photos (cover, inside page, answer key, what you get)"),
    ]
    for ok, msg in rules:
        (rep.ok if ok else rep.hold)(f"listing {msg}")
    if EM_DASH in L.get("title", "") + L.get("description", ""):
        rep.warn("listing copy contains an em dash")


def check_bingo(cards, pool, rep, cells=24):
    """For bingo products: every card unique, pool big enough that a coverall does not end in a room-wide tie."""
    sigs = [frozenset(c) for c in cards]
    (rep.hold if len(set(sigs)) != len(sigs) else rep.ok)(f"{len(cards)} bingo cards, all unique")
    (rep.hold if len(pool) < 2 * cells else rep.ok)(f"calling pool of {len(pool)} items (need at least {2 * cells})")


def page_ink(pdf, page, dpi=72):
    """Share of dark pixels on one page, rendered small with pdftoppm (text, art and lines all count)."""
    out = subprocess.run(["pdftoppm", "-gray", "-r", str(dpi), "-f", str(page), "-l", str(page), pdf],
                         capture_output=True).stdout
    # pdftoppm writes PGM (P5): header, width, height, maxval, then bytes
    parts = out.split(b"\n", 3)
    if len(parts) < 4 or not parts[0].startswith(b"P5"):
        return None
    data = parts[3]
    return sum(1 for b in data if b < 128) / max(1, len(data))


def check_activity_book(pdf, m, rep, fmt):
    """Kids activity books (QUALITY_RULES.md, "Kids activity books"): every fact box at grade 6 or below
    and sourced, every maze proved to have exactly one route, every scramble and match-it valid, and in
    print every coloring page with a blank back so markers can't ruin another activity."""
    from activities import (ActivityError, make_good_maze, verify_maze, make_scramble, verify_scramble,
                            make_match, verify_match, verify_fact_box)
    ab = m["activity_book"]
    mod = importlib.import_module(ab["themes_module"])
    heroes = mod.HEROES
    want = ab.get("units")
    if want is not None:
        (rep.ok if len(heroes) == want else rep.hold)(f"{len(heroes)} hero units (manifest says {want})")
    bad = []
    for i, h in enumerate(heroes):
        try:
            verify_fact_box(h["meet"] + " " + h["did_you_know"])
            if not h.get("sources"):
                raise ActivityError("no sources logged")
            if EM_DASH in h["meet"] + h["did_you_know"]:
                raise ActivityError("em dash in copy")
            kind = h["puzzle"]
            if kind == "maze":
                rows, cols = ab.get("maze_size", [12, 10])
                verify_maze(make_good_maze(rows, cols, ab.get("seed", 1) * 100 + i))
            elif kind == "scramble":
                verify_scramble(make_scramble(h["words"].split("|"), ab.get("seed", 1) * 100 + i))
            elif kind == "match":
                pairs = mod.MATCHES[h["match"]]
                verify_match(pairs, make_match(pairs, ab.get("seed", 1) * 100 + i))
            elif kind != "wordsearch":
                raise ActivityError(f"unknown puzzle type {kind}")
        except (ActivityError, KeyError) as e:
            bad.append(f"{h.get('name', i)}: {e}")
    (rep.hold if bad else rep.ok)("fact boxes, sources and puzzles" + (": " + "; ".join(bad[:5]) if bad else " all valid"))
    if fmt in ("kdp_paperback", "kdp_hardcover"):
        backs = []
        for pg in ab.get("coloring_pages", []):
            ink = page_ink(pdf, pg + 1)
            if ink is None or ink > 0:
                backs.append(pg)
        (rep.hold if backs else rep.ok)(
            f"{len(ab.get('coloring_pages', []))} coloring pages with blank backs" +
            (f" (not blank behind pages {backs[:8]})" if backs else ""))


# ---------------------------------------------------------------- driver

def gate(manifest_path):
    m = json.load(open(manifest_path))
    base = os.path.dirname(os.path.abspath(manifest_path))
    if m["format"] == "bundle":
        return gate_bundle(m, base)
    rep = Report(m["name"])
    fmt = m["format"]
    pdf = os.path.normpath(os.path.join(base, m["interior"]))
    if check_pdf_basics(pdf, m, rep, fmt):
        pages = bbox_pages(pdf)
        check_images(pdf, rep, fmt, "interior")
        check_margins(pages, rep, fmt, skip_pages=set(m.get("margin_skip_pages", [])))
        check_hidden_text(pages, rep)
        check_text_rules(pages, m, rep)
        if "word_search" in m:
            check_word_search(pages, m, rep)
            check_vocabulary(importlib.import_module(m["word_search"]["themes_module"]).THEMES, m, rep)
            if m.get("large_print"):
                check_large_print(pdf, m, rep)
        if "activity_book" in m:
            check_activity_book(pdf, m, rep, fmt)
        if fmt in ("kdp_paperback", "kdp_hardcover", "printable"):
            check_front_matter(pages, m, rep)
        if fmt == "tablet" or m.get("min_links"):
            check_links(pdf, m, rep)
    if m.get("cover"):
        cov = os.path.normpath(os.path.join(base, m["cover"]))
        if os.path.exists(cov):
            sz = page_sizes(cov)
            want = m.get("cover_in")
            if want and sz:
                w, h = sz[0]
                (rep.hold if abs(w - want[0]) > 0.02 or abs(h - want[1]) > 0.02 else rep.ok)(
                    f"cover {w:.3f} x {h:.3f} in (needs {want[0]} x {want[1]})")
            check_images(cov, rep, fmt, "cover")
            ctext = run(["pdftotext", cov, "-"])
            for bad in m.get("must_not_contain", []):
                if bad.lower() in ctext.lower():
                    rep.hold(f'cover contains "{bad}"')
        else:
            rep.hold(f"cover missing: {cov}")
    check_listing(m, rep)
    return rep.print()


def gate_bundle(m, base):
    """A bundle sells files that each have their own manifest. It passes only
    if every component passes the full gate on its own, every component file
    is listed in the bundle, the page count it states matches, and the bundle
    listing passes the listing checks."""
    comps = m.get("components", [])
    results = [gate(os.path.normpath(os.path.join(base, c))) for c in comps]
    rep = Report(m["name"])
    if len(comps) < 2:
        rep.hold("a bundle needs at least 2 component manifests")
    for c, ok in zip(comps, results):
        (rep.ok if ok else rep.hold)(f"component {os.path.basename(c)} {'passes' if ok else 'is held'}")
    total = 0
    for c in comps:
        cm = json.load(open(os.path.normpath(os.path.join(base, c))))
        pdf = os.path.normpath(os.path.join(base, os.path.dirname(c), cm["interior"]))
        info = run(["pdfinfo", pdf])
        mm = re.search(r"Pages:\s+(\d+)", info)
        total += int(mm.group(1)) if mm else 0
    want = m.get("total_pages")
    if want is not None:
        (rep.ok if want == total else rep.hold)(f"bundle page total {total} (listing says {want})")
    check_listing(m, rep)
    return rep.print()


if __name__ == "__main__":
    paths = sorted(glob.glob(os.path.join(HERE, "..", "products", "*.json"))) if sys.argv[1:] == ["--all"] else sys.argv[1:]
    results = [gate(p) for p in paths]
    print(f"\n{sum(results)}/{len(results)} products PASS")
    sys.exit(0 if all(results) else 1)
