"""Kids activity generators and their proofs: mazes, word scrambles, match-it.

Every generator has a matching verify_* that the quality gate calls on the
finished data. A verify_* raises ActivityError with a plain reason.
"""
import random
from collections import deque


class ActivityError(Exception):
    pass


# ---------------------------------------------------------------- mazes
# A maze is a grid of cells (rows x cols). walls[(r, c)] holds the sides of
# that cell that are closed: any of "N", "S", "E", "W". Start is the top-left
# cell's west side, finish is the bottom-right cell's east side.

DIRS = {"N": (-1, 0), "S": (1, 0), "E": (0, 1), "W": (0, -1)}
OPP = {"N": "S", "S": "N", "E": "W", "W": "E"}


def make_maze(rows, cols, seed):
    """Perfect maze (exactly one route between any two cells) by depth-first carving."""
    rng = random.Random(seed)
    walls = {(r, c): set("NSEW") for r in range(rows) for c in range(cols)}
    seen = {(0, 0)}
    stack = [(0, 0)]
    while stack:
        r, c = stack[-1]
        opts = [(d, (r + dr, c + dc)) for d, (dr, dc) in DIRS.items()
                if 0 <= r + dr < rows and 0 <= c + dc < cols and (r + dr, c + dc) not in seen]
        if not opts:
            stack.pop(); continue
        d, nxt = rng.choice(opts)
        walls[(r, c)].discard(d); walls[nxt].discard(OPP[d])
        seen.add(nxt); stack.append(nxt)
    return {"rows": rows, "cols": cols, "walls": walls,
            "start": (0, 0), "finish": (rows - 1, cols - 1)}


def make_good_maze(rows, cols, seed, min_route_share=0.25, tries=200):
    """First maze from seed, seed+1, ... that passes verify_maze."""
    for k in range(tries):
        m = make_maze(rows, cols, seed * 1000 + k)
        try:
            verify_maze(m, min_route_share)
            return m
        except ActivityError:
            continue
    raise ActivityError("no maze with a long enough route")


def _neighbours(m, cell):
    r, c = cell
    for d, (dr, dc) in DIRS.items():
        n = (r + dr, c + dc)
        if d not in m["walls"][cell] and n in m["walls"]:
            yield n


def solve_maze(m):
    """Shortest route start -> finish (in a perfect maze, the only route)."""
    prev = {m["start"]: None}
    q = deque([m["start"]])
    while q:
        cell = q.popleft()
        if cell == m["finish"]:
            break
        for n in _neighbours(m, cell):
            if n not in prev:
                prev[n] = cell; q.append(n)
    if m["finish"] not in prev:
        return None
    path, cell = [], m["finish"]
    while cell is not None:
        path.append(cell); cell = prev[cell]
    return path[::-1]


def verify_maze(m, min_route_share=0.25):
    """Hold unless: walls agree on both sides, every cell is reachable, there are
    no loops (so the route is unique), and the route is long enough to be a real maze."""
    rows, cols, walls = m["rows"], m["cols"], m["walls"]
    openings = 0
    for (r, c), ws in walls.items():
        for d, (dr, dc) in DIRS.items():
            n = (r + dr, c + dc)
            if n not in walls:
                if d not in ws:
                    raise ActivityError(f"cell {(r, c)} is open to the outside on {d}")
                continue
            if (d in ws) != (OPP[d] in walls[n]):
                raise ActivityError(f"wall between {(r, c)} and {n} only on one side")
            if d not in ws:
                openings += 1
    passages = openings // 2
    seen, q = {m["start"]}, deque([m["start"]])
    while q:
        for n in _neighbours(m, q.popleft()):
            if n not in seen:
                seen.add(n); q.append(n)
    if len(seen) != rows * cols:
        raise ActivityError(f"{rows * cols - len(seen)} cells can't be reached")
    if passages != rows * cols - 1:
        raise ActivityError("maze has loops, so more than one route")
    path = solve_maze(m)
    if not path:
        raise ActivityError("no route from start to finish")
    if len(path) < min_route_share * rows * cols:
        raise ActivityError(f"route too short ({len(path)} of {rows * cols} cells)")
    return path


# ---------------------------------------------------------------- scrambles

def make_scramble(words, seed):
    rng = random.Random(seed)
    clean = [w.upper().replace(" ", "") for w in words]
    out = []
    for w in clean:
        for _ in range(200):
            s = "".join(rng.sample(w, len(w)))
            if s != w and s not in clean and s[::-1] != w:
                break
        else:
            raise ActivityError(f"can't scramble {w}")
        out.append((s, w))
    return out


def verify_scramble(pairs):
    answers = [a for _, a in pairs]
    if len(set(answers)) != len(answers):
        raise ActivityError("an answer appears twice")
    for s, a in pairs:
        if sorted(s) != sorted(a):
            raise ActivityError(f"{s} is not an anagram of {a}")
        if s == a or s in answers:
            raise ActivityError(f"scramble {s} gives away a word")
        if len(a) < 3:
            raise ActivityError(f"{a} is too short to scramble")


# ---------------------------------------------------------------- match it

def make_match(pairs, seed):
    """pairs: [(person, achievement)]. Returns the shuffled right column."""
    rng = random.Random(seed)
    right = [a for _, a in pairs]
    for _ in range(200):
        rng.shuffle(right)
        if all(r != a for r, (_, a) in zip(right, pairs)):
            return right
    raise ActivityError("can't shuffle the match so no line is straight across")


def verify_match(pairs, right):
    lefts = [p for p, _ in pairs]
    if len(set(lefts)) != len(lefts) or len(set(right)) != len(right):
        raise ActivityError("a person or answer appears twice")
    if sorted(right) != sorted(a for _, a in pairs):
        raise ActivityError("right column doesn't hold exactly the answers")
    if any(r == a for r, (_, a) in zip(right, pairs)):
        raise ActivityError("an answer sits straight across from its person")
    if not 3 <= len(pairs) <= 6:
        raise ActivityError("match-it needs 3 to 6 pairs for this age")
