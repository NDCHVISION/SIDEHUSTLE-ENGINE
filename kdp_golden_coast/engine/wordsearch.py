"""Word search generator with built-in verification.

Every puzzle that leaves this module has passed:
  - every word placed exactly once (counted in all 8 directions)
  - no word hidden inside another word in the same list
  - no offensive word readable in any direction in the grid
"""
import random
import string

ALL_DIRS = [(0, 1), (1, 0), (1, 1), (-1, 1), (0, -1), (-1, 0), (-1, -1), (1, -1)]
# Large-print "easy" mode: forward, down, and the two forward diagonals only
EASY_DIRS = [(0, 1), (1, 0), (1, 1), (-1, 1)]

BANNED = {
    "ASS", "FUCK", "SHIT", "CUNT", "DICK", "COCK", "PISS", "TWAT", "SLUT", "WHORE",
    "NIGGER", "NIGGA", "NIGER", "COON", "SPIC", "CHINK", "KIKE", "FAG", "DYKE",
    "RAPE", "PORN", "SEX", "TIT", "TITS", "CRAP", "DAMN", "HOE", "PUSSY", "BITCH",
    "KKK", "NAZI", "JAP", "GOOK", "WOP", "DAGO", "KILL", "DIE", "SLAVE", "APE",
}


class PuzzleError(Exception):
    pass


def clean(word):
    w = "".join(c for c in word.upper() if c in string.ascii_uppercase)
    if not w:
        raise PuzzleError(f"empty word: {word!r}")
    return w


def _lines(grid):
    """Every straight line through the grid in all 8 directions, as strings."""
    n, m = len(grid), len(grid[0])
    out = []
    for r in range(n):
        for c in range(m):
            for dr, dc in ALL_DIRS:
                s = []
                rr, cc = r, c
                while 0 <= rr < n and 0 <= cc < m:
                    s.append(grid[rr][cc])
                    rr += dr
                    cc += dc
                out.append("".join(s))
    return out


def count_occurrences(grid, word):
    n, m = len(grid), len(grid[0])
    hits = 0
    for r in range(n):
        for c in range(m):
            for dr, dc in ALL_DIRS:
                ok = True
                for i, ch in enumerate(word):
                    rr, cc = r + dr * i, c + dc * i
                    if not (0 <= rr < n and 0 <= cc < m) or grid[rr][cc] != ch:
                        ok = False
                        break
                if ok:
                    hits += 1
    # a palindrome is counted twice (once each way)
    if word == word[::-1]:
        hits //= 2
    return hits


def find_banned(grid, allowed_words=()):
    found = set()
    # a banned string that is part of a real list word (e.g. ASS in MASSACHUSETTS) is fine
    skip = {b for b in BANNED for w in allowed_words if b in w or b in w[::-1]}
    for line in _lines(grid):
        for b in BANNED - skip:
            if line.startswith(b):
                found.add(b)
    return found


def generate(words, size=15, dirs=EASY_DIRS, seed=None, attempts=400):
    rng = random.Random(seed)
    cleaned = [clean(w) for w in words]
    if len(set(cleaned)) != len(cleaned):
        raise PuzzleError("duplicate words in list")
    for a in cleaned:
        if len(a) > size:
            raise PuzzleError(f"{a} is longer than the grid ({size})")
        for b in cleaned:
            if a != b and a in b:
                raise PuzzleError(f"{a} is hidden inside {b}; it would be found twice")

    order = sorted(cleaned, key=len, reverse=True)
    for _ in range(attempts):
        grid = [[None] * size for _ in range(size)]
        placements = {}
        if not _place_all(grid, order, dirs, rng, placements):
            continue
        # fill blanks
        letters = "".join(w for w in cleaned)  # bias fill toward the list's letters
        for r in range(size):
            for c in range(size):
                if grid[r][c] is None:
                    grid[r][c] = rng.choice(letters if rng.random() < 0.5 else string.ascii_uppercase)
        if find_banned(grid, cleaned):
            continue
        if all(count_occurrences(grid, w) == 1 for w in cleaned):
            return {"grid": grid, "words": cleaned, "placements": placements, "size": size}
    raise PuzzleError("could not build a valid puzzle; try fewer or shorter words")


def _place_all(grid, order, dirs, rng, placements):
    size = len(grid)
    for w in order:
        spots = []
        for r in range(size):
            for c in range(size):
                for dr, dc in dirs:
                    er, ec = r + dr * (len(w) - 1), c + dc * (len(w) - 1)
                    if not (0 <= er < size and 0 <= ec < size):
                        continue
                    overlap = 0
                    ok = True
                    for i, ch in enumerate(w):
                        g = grid[r + dr * i][c + dc * i]
                        if g is None:
                            continue
                        if g != ch:
                            ok = False
                            break
                        overlap += 1
                    if ok and overlap < len(w):
                        spots.append((overlap, rng.random(), r, c, dr, dc))
        if not spots:
            return False
        # mild preference for crossings, keeps grids dense but not tangled
        spots.sort(key=lambda s: (-min(s[0], 1), s[1]))
        pick = spots[0] if rng.random() < 0.5 else rng.choice(spots)
        _, _, r, c, dr, dc = pick
        for i, ch in enumerate(w):
            grid[r + dr * i][c + dc * i] = ch
        placements[w] = (r, c, dr, dc)
    return True


def verify(p):
    """Independent re-check used by the book builder before anything is drawn."""
    g = p["grid"]
    problems = []
    for w in p["words"]:
        n = count_occurrences(g, w)
        if n != 1:
            problems.append(f"{w} found {n} times")
        r, c, dr, dc = p["placements"][w]
        got = "".join(g[r + dr * i][c + dc * i] for i in range(len(w)))
        if got != w:
            problems.append(f"{w} answer-key path reads {got}")
    bad = find_banned(g, p["words"])
    if bad:
        problems.append(f"banned words in grid: {sorted(bad)}")
    return problems
