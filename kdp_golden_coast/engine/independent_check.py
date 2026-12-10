"""Independent check: reads the printed PDF text only (no generator data) and solves every puzzle."""
import re, sys, subprocess
PDF = sys.argv[1]; N = int(sys.argv[2]) if len(sys.argv) > 2 else 15
ALLOWED = sys.argv[3] if len(sys.argv) > 3 else "easy"
pages = subprocess.run(["pdftotext", "-layout", PDF, "-"], capture_output=True, text=True).stdout.split("\f")
DIRS8 = [(0,1),(1,0),(1,1),(-1,1),(0,-1),(-1,0),(-1,-1),(1,-1)]
EASY = {(0,1),(1,0),(1,1),(-1,1)} if ALLOWED == "easy" else {(0,1),(1,0),(1,1)}
results, problems = [], []
for p in pages:
    m = re.search(r"PUZZLE (\d+)", p)
    if not m:
        continue
    num = int(m.group(1))
    lines = [l.strip() for l in p.splitlines() if l.strip()]
    grid = [l.replace(" ", "") for l in lines if re.fullmatch(r"([A-Z] +){%d}[A-Z]" % (N - 1), l)]
    if len(grid) != N or any(len(r) != N for r in grid):
        problems.append(f"Puzzle {num}: could not read an NxN grid"); continue
    gi = lines.index(next(l for l in lines if re.fullmatch(r"([A-Z] +){%d}[A-Z]" % (N - 1), l)))
    after = lines[gi + N:]
    words = []
    for l in after:
        if re.fullmatch(r"\d+", l): continue
        words += [w.strip() for w in re.split(r"\s{2,}", l) if w.strip()]
    for disp in words:
        w = re.sub(r"[^A-Z]", "", disp)
        hits = []
        for r in range(N):
            for c in range(N):
                for dr, dc in DIRS8:
                    if all(0 <= r+dr*i < N and 0 <= c+dc*i < N and grid[r+dr*i][c+dc*i] == w[i] for i in range(len(w))):
                        hits.append((dr, dc))
        if w == w[::-1]: hits = hits[:len(hits)//2]
        if len(hits) != 1:
            problems.append(f"Puzzle {num}: {disp} found {len(hits)} times")
        elif hits[0] not in EASY:
            problems.append(f"Puzzle {num}: {disp} runs backwards")
    results.append((num, len(words)))
print(f"puzzles read from the PDF: {len(results)}; words checked: {sum(n for _, n in results)}")
print("problems:", problems or "none")
