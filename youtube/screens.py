"""On-screen graphics for long videos: show the menu path, the document or the list being described.

Gemini's Dec 30, 2026 review scored the footage of two long videos 4.3 and 3.5: whenever the
narration described a screen or a document, the picture was somebody at a laptop. A script can
now give a section up to two graphics:

    "graphics": [{"at": "<exact words from the narration>", "title": "ERASE AN IPHONE",
                  "rows": ["Settings", "General", "Transfer or Reset iPhone"], "kind": "path"}]

kind "path" numbers the rows as steps; "list" shows them plain; a row can be ["label", "value"].
Every number on a graphic must be spoken in that section, so a graphic can't add a claim.
"""
from __future__ import annotations

import re
from typing import Any

MAX_PER_SECTION = 2
MAX_ROWS, MAX_ROW_CHARS, MAX_TITLE_CHARS = 5, 40, 30
MIN_SECONDS, SECONDS_PER_ROW, LONGEST = 4.0, 1.1, 14.0


def _norm(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower().replace("’", "").replace("'", "").replace(",", ""))


def _cells(row: Any) -> list[str]:
    return [str(c).strip() for c in row] if isinstance(row, (list, tuple)) else [str(row).strip()]


def _find(needle: list[str], hay: list[str]) -> int:
    return next((i for i in range(len(hay) - len(needle) + 1) if hay[i:i + len(needle)] == needle), -1) if needle else -1


def problems(section: dict[str, Any]) -> list[str]:
    """Why a section's graphics can't be used (empty = fine)."""
    out, spoken = [], _norm(str(section.get("text", "")))
    graphics = section.get("graphics") or []
    if not isinstance(graphics, list):
        return ["graphics is not a list"]
    if len(graphics) > MAX_PER_SECTION:
        out.append(f"{len(graphics)} graphics, most is {MAX_PER_SECTION}")
    for g in graphics:
        if not isinstance(g, dict):
            out.append("a graphic is not an object")
            continue
        name, rows = str(g.get("title", "")).strip(), g.get("rows") or []
        if not name or len(name) > MAX_TITLE_CHARS:
            out.append(f"graphic title '{name}' must be 1 to {MAX_TITLE_CHARS} characters")
        if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_ROWS:
            out.append(f"'{name}' needs 1 to {MAX_ROWS} rows")
            continue
        cells = [_cells(r) for r in rows]
        if any(not 1 <= len(c) <= 2 or not all(c) or sum(map(len, c)) > MAX_ROW_CHARS for c in cells):
            out.append(f"'{name}' has an empty row, or one over {MAX_ROW_CHARS} characters")
        if _find(_norm(str(g.get("at", ""))), spoken) < 0:
            out.append(f"'{name}' starts at words the narration never says")
        told = [w for c in [[name]] + cells for x in c for w in _norm(x) if any(ch.isdigit() for ch in w)]
        if missing := sorted({w for w in told if w not in spoken}):
            out.append(f"'{name}' shows numbers nobody says: {', '.join(missing)}")
    return out


def usable(section: dict[str, Any]) -> list[dict[str, Any]]:
    """The section's graphics that pass, one at a time, so one bad one doesn't cost the others."""
    graphics = section.get("graphics")
    good = [g for g in graphics if not problems({**section, "graphics": [g]})] if isinstance(graphics, list) else []
    return good[:MAX_PER_SECTION]


def schedule(graphics: list[dict[str, Any]], words: list[dict[str, Any]], after: float, total: float) -> list[dict[str, Any]]:
    """When each graphic is on screen, from the timed words. One that can't be placed is left out."""
    hay, owner = [], []
    for i, w in enumerate(words):
        for part in _norm(w["word"]):
            hay.append(part)
            owner.append(i)
    out: list[dict[str, Any]] = []
    for g in graphics or []:
        k = _find(_norm(str(g["at"])), hay)
        if k < 0:
            print(f"[screens] '{g.get('title')}' left out: its words aren't in the voice timing")
            continue
        start = max(words[owner[k]]["start"] - 0.1, after)
        # Each row lands as it is said; one whose exact words aren't said follows the row before it.
        times, pos = [], k
        for n, row in enumerate(g["rows"]):
            hit = _find(_norm(_cells(row)[-1]), hay[pos:])
            at = words[owner[pos + hit]]["start"] - 0.05 if hit >= 0 else None
            if at is None or at > start + LONGEST - 2.0:
                at = times[-1] + SECONDS_PER_ROW if times else start
            else:
                pos += hit
            times.append(max(at, times[-1] + 0.25) if times else start)
        end = min(max(start + MIN_SECONDS, times[-1] + 1.8), start + LONGEST, total)
        if end - start >= 3.0:
            out.append({**g, "start": start, "end": end, "times": times})
    out.sort(key=lambda g: g["start"])
    return [g for i, g in enumerate(out) if i == 0 or g["start"] >= out[i - 1]["end"] + 0.5]


def panel(g: dict[str, Any], shown: int, brand: dict, lay: dict):
    """The card with its first `shown` rows, newest one lit. Premultiplied RGBA, like every other sprite."""
    from PIL import Image, ImageDraw
    from studio_render import _fit, _font, _premult

    cells = [_cells(r) for r in g["rows"]]
    w, pad, line, top = int(lay["w"] * 0.60), 64, 92, 150
    h = top + line * len(cells) + 44
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    accent, edge = brand["accent"][0], brand["accent"][1]
    bar = tuple(int(b * 0.78 + e * 0.22) for b, e in zip(brand["base"], edge))
    d.rounded_rectangle((2, 2, w - 3, h - 3), 26, fill=(*brand["base"], 238), outline=(*edge, 255), width=3)
    head = _fit(str(g["title"]).upper(), brand["display"], w - 2 * pad, 80, 58, min_size=30, max_lines=1)[1]
    d.text((pad, 40), str(g["title"]).upper(), font=head, features=head.feat, fill=(*accent, 255))
    d.line((pad, top - 22, w - pad, top - 22), fill=(*edge, 255), width=2)
    for i, row in enumerate(cells[:shown]):
        y, lit = top + line * i, i == shown - 1
        if lit:
            d.rounded_rectangle((pad - 24, y - 4, w - pad + 24, y + line - 14), 16, fill=(*bar, 238))
        ink = (*(accent if lit else (226, 226, 226)), 255)
        x = pad
        f = _font(("Montserrat-Variable.ttf", 700), 40)
        if g.get("kind") == "path":
            d.text((x, y + 14), f"{i + 1}", font=f, features=f.feat, fill=(*edge, 255))
            x += 62
        full = "  ".join(row)
        while f.size > 24 and x + f.getlength(full, features=f.feat) > w - pad:
            f = _font(("Montserrat-Variable.ttf", 700), f.size - 2)
        d.text((x, y + 14), row[0], font=f, features=f.feat, fill=ink if len(row) == 1 else (200, 200, 200, 255))
        if len(row) == 2:
            d.text((w - pad - f.getlength(row[1], features=f.feat), y + 14), row[1], font=f, features=f.feat, fill=ink)
    return _premult(img)


def rows_shown(g: dict[str, Any], t: float) -> int:
    """How many rows have been said by now; the first is there from the start."""
    return max(1, sum(1 for at in g["times"] if at <= t))
