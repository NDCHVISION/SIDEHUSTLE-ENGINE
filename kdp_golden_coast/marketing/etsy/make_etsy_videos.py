"""Etsy listing videos (silent, 1600x1280 = the listing photos' 5:4 shape, ~13 s, H.264 CRF 18).

Etsy rules (help.etsy.com "How to Add a Listing Video", checked Dec 16, 2026): 3-15 s (listing guide says 5-15),
no audio (stripped on upload), 1080 px+ recommended, under 100 MB, one video per listing.

Each video: a motion opener (a page coloring itself in, a grid being solved, or a slow push-in on a listing
photo), a look inside, then an end card. Motion clips are cropped from the TikTok renders in ../tiktok/,
which are centered at x=540 (Dec 15 fix) and never show the flagged Dr. Drew page.
Run from this folder: python make_etsy_videos.py [coloring|kids|largeprint|bundle ...]
"""
import os, sys, random, subprocess
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__)); KGC = os.path.dirname(os.path.dirname(HERE))
TT = os.path.join(KGC, "marketing", "tiktok")
LOGO = os.path.join(KGC, "engine", "assets", "logo_gold.png")
F = "/usr/share/fonts/truetype/google-fonts/ofl/"
HEAD = lambda s: ImageFont.truetype(F + "archivoblack/ArchivoBlack-Regular.ttf", s)
BODY = lambda s: ImageFont.truetype(F + "firasans/FiraSans-Medium.ttf", s)
W, H, FPS = 1600, 1280, 30
N1, N2, GOLD, WHITE = (10, 14, 28), (26, 34, 70), (242, 193, 78), (255, 255, 255)
XF = 0.5                                     # crossfade seconds

CHISHOLM = (os.path.join(TT, "color-history-02-shirley-chisholm-tiktok.mp4"), (146, 396, 934, 1400))
GRID = (os.path.join(TT, "black-history-word-search-books-tiktok.mp4"), (110, 540, 970, 1540))


def background():
    im = Image.new("RGB", (W, H)); d = ImageDraw.Draw(im)
    for y in range(H):
        t = y / H; d.line([(0, y), (W, y)], fill=tuple(int(N1[i] + (N2[i] - N1[i]) * t) for i in range(3)))
    rng = random.Random(11)
    for _ in range(170):
        x, y, r = rng.randrange(W), rng.randrange(H), rng.choice([1, 1, 2, 2, 3])
        v = rng.randint(110, 220); d.ellipse((x - r, y - r, x + r, y + r), fill=(v, v, int(v * 0.9)))
    return im
BG = background()


def wrap(d, text, font, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=font) > width and cur:
            lines.append(cur); cur = w
        else:
            cur = t
    return lines + [cur]


def logo(im, cx, y, w=86, label=True, size=26):
    lg = Image.open(LOGO).convert("RGBA"); lg = lg.resize((w, int(w * lg.height / lg.width)))
    im.paste(lg, (cx - w // 2, y), lg)
    if label:
        ImageDraw.Draw(im).text((cx, y + lg.height + 26), "NDCH GOLDEN STUDIOS", font=HEAD(size), fill=WHITE, anchor="mm")


def side_card(l1, l2, small, media_box):
    """Background with a text column to the right of the media box."""
    im = BG.copy(); d = ImageDraw.Draw(im)
    x0 = media_box[2] + 40; cx = (x0 + W - 40) // 2; colw = W - 40 - x0 - 40
    f1 = HEAD(84)
    while max(d.textlength(l1, font=f1), d.textlength(l2, font=f1)) > colw:
        f1 = HEAD(f1.size - 2)
    d.text((cx, 470), l1, font=f1, fill=WHITE, anchor="mm")
    d.text((cx, 470 + f1.size + 18), l2, font=f1, fill=GOLD, anchor="mm")
    y = 470 + 2 * f1.size + 90
    for line in (small.split("|") if "|" in small else wrap(d, small, BODY(42), colw)):
        d.text((cx, y), line, font=BODY(42), fill=(222, 226, 238), anchor="mm"); y += 56
    logo(im, cx, H - 230)
    return np.array(im)[:, :, ::-1].copy()


def end_card(name, extra):
    im = BG.copy(); d = ImageDraw.Draw(im)
    d.text((W // 2, 400), "INSTANT DOWNLOAD", font=HEAD(104), fill=WHITE, anchor="mm")
    d.text((W // 2, 530), "Print at home or school tonight", font=BODY(58), fill=GOLD, anchor="mm")
    f = HEAD(50)
    while d.textlength(name, font=f) > W - 200:
        f = HEAD(f.size - 2)
    d.text((W // 2, 680), name, font=f, fill=WHITE, anchor="mm")
    d.text((W // 2, 760), extra, font=BODY(42), fill=(222, 226, 238), anchor="mm")
    logo(im, W // 2, 880, w=120, size=32)
    return np.array(im)[:, :, ::-1].copy()


def clip_frames(src, t0, secs):
    path, (x0, y0, x1, y1) = src
    cap = cv2.VideoCapture(path); cap.set(cv2.CAP_PROP_POS_MSEC, t0 * 1000)
    out = []
    for _ in range(int(secs * FPS)):
        ok, fr = cap.read()
        if not ok:
            fr = out[-1]
        else:
            fr = fr[y0:y1, x0:x1]
        out.append(fr)
    return out


def anim_segment(src, t0, secs, l1, l2, small):
    """Motion clip on the left (1000 px tall, white page panel), text column on the right."""
    frames = clip_frames(src, t0, secs)
    h = 1000; w = int(frames[0].shape[1] * h / frames[0].shape[0]); x, y = 110, (H - h) // 2
    bg = side_card(l1, l2, small, (x, y, x + w, y + h))
    sh = bg.copy(); cv2.rectangle(sh, (x + 16, y + 16), (x + w + 16, y + h + 16), (0, 0, 0), -1)
    bg = cv2.addWeighted(bg, 0.55, sh, 0.45, 0)              # soft drop shadow
    res = []
    for fr in frames:
        f = bg.copy(); f[y:y + h, x:x + w] = cv2.resize(fr, (w, h), interpolation=cv2.INTER_AREA); res.append(f)
    return res


LP_PDF = os.path.join(KGC, "printables", "Black History Word Search Large Print - 80 Puzzles.pdf")
POP = [(89, 122, 255), (211, 193, 62), (93, 225, 155), (78, 193, 242), (255, 125, 199)]   # BGR


def solve_page(pdf, page):
    """Letters and their boxes from the PDF text layer; returns grid, cell boxes (pt) and word placements."""
    import re
    html = subprocess.run(["pdftotext", "-f", str(page), "-l", str(page), "-bbox", pdf, "-"], capture_output=True, text=True).stdout
    ws = [(float(a), float(b), float(c), float(d), t) for a, b, c, d, t in
          re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">([^<]*)</word>', html)]
    letters = [w for w in ws if len(w[4]) == 1 and w[4].isalpha()]
    rows = sorted({round(w[1]) for w in letters}); n = len(rows)
    y0, step = rows[0], (rows[-1] - rows[0]) / (n - 1)
    x0 = min((w[0] + w[2]) / 2 for w in letters)
    grid = [[""] * n for _ in range(n)]; centers = {}
    for a, b, c, d, t in letters:
        r = round((b - y0) / step); cc = round(((a + c) / 2 - x0) / step)
        grid[r][cc] = t; centers[(r, cc)] = ((a + c) / 2, (b + d) / 2)
    below = [w for w in ws if w[1] > rows[-1] + step and w[4].isupper() and len(w[4]) > 1]
    names, line = [], None                                   # rebuild multi-word names on one line ("TRAFFIC LIGHT")
    for w in sorted(below, key=lambda w: (round(w[1]), w[0])):
        if names and line and round(w[1]) == round(line[1]) and w[0] - line[2] < 12:
            names[-1] += w[4]; line = w
        else:
            names.append(w[4]); line = w
    found = []
    for word in names:
        hit = None
        for r in range(n):
            for c in range(n):
                for dr, dc in ((0, 1), (1, 0), (1, 1), (-1, 1)):
                    rr, cc2 = r + dr * (len(word) - 1), c + dc * (len(word) - 1)
                    if 0 <= rr < n and 0 <= cc2 < n and all(grid[r + dr * i][c + dc * i] == word[i] for i in range(len(word))):
                        hit = (word, (r, c), (rr, cc2))
        assert hit, f"{word} not found on page {page}"
        found.append(hit)
    return centers, step, found


def solve_segment(pdf, page, secs, l1, l2, small, dpi=150, crop_pt=(40, 25, 572, 725)):
    """A real puzzle page from the PDF, its words highlighted one by one, text column on the right."""
    subprocess.run(["pdftoppm", "-r", str(dpi), "-f", str(page), "-l", str(page), "-png", "-singlefile", pdf, "/tmp/etsy_pg"], check=True)
    pg = cv2.imread("/tmp/etsy_pg.png"); k = dpi / 72
    centers, step, found = solve_page(pdf, page)
    x0, y0, x1, y1 = [int(v * k) for v in crop_pt]
    h = 1000; w = int((x1 - x0) * h / (y1 - y0)); s = h / (y1 - y0)
    px, py = 110, (H - h) // 2
    bg = side_card(l1, l2, small, (px, py, px + w, py + h))
    sh = bg.copy(); cv2.rectangle(sh, (px + 16, py + 16), (px + w + 16, py + h + 16), (0, 0, 0), -1)
    bg = cv2.addWeighted(bg, 0.55, sh, 0.45, 0)
    to = lambda pt: (int((pt[0] * k - x0) * s), int((pt[1] * k - y0) * s))
    n = int(secs * FPS); start, per = int(0.5 * FPS), max(4, int((secs - 1.4) * FPS / len(found)))
    res = []
    for i in range(n):
        page_img = cv2.resize(pg[y0:y1, x0:x1], (w, h), interpolation=cv2.INTER_AREA)
        over = page_img.copy()
        for j, (word, a, b) in enumerate(found):
            p = (i - start - j * per) / per
            if p <= 0:
                continue
            p = min(1.0, p); A, B = to(centers[a]), to(centers[b])
            E = (int(A[0] + (B[0] - A[0]) * p), int(A[1] + (B[1] - A[1]) * p))
            cv2.line(over, A, E, POP[j % len(POP)], int(step * k * s * 0.8), cv2.LINE_AA)
        page_img = cv2.addWeighted(over, 0.55, page_img, 0.45, 0)
        f = bg.copy(); f[py:py + h, px:px + w] = page_img; res.append(f)
    return res


def kenburns(photo, secs, z0=1.0, z1=1.04):
    im = cv2.imread(os.path.join(HERE, photo)); ph, pw = im.shape[:2]
    n = int(secs * FPS); res = []
    for i in range(n):
        z = z0 + (z1 - z0) * (i / max(1, n - 1))
        cw, ch = pw / z, ph / z; cx, cy = pw / 2, ph / 2 + (ph * 0.02) * (i / n)
        M = np.float32([[W / cw, 0, -(cx - cw / 2) * W / cw], [0, H / ch, -(cy - ch / 2) * H / ch]])
        res.append(cv2.warpAffine(im, M, (W, H), flags=cv2.INTER_AREA, borderMode=cv2.BORDER_REPLICATE))
    return res


def still(img, secs):
    return [img] * int(secs * FPS)


def join(segs):
    out = list(segs[0]); k = int(XF * FPS)
    for s in segs[1:]:
        for i in range(k):
            a = (i + 1) / (k + 1); out[-k + i] = cv2.addWeighted(out[-k + i], 1 - a, s[i], a, 0)
        out.extend(s[k:])
    return out


def write(frames, name):
    path = os.path.join(HERE, "video", name); os.makedirs(os.path.dirname(path), exist_ok=True)
    p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                          "-pix_fmt", "yuv420p", "-movflags", "+faststart", path], stdin=subprocess.PIPE)
    for f in frames:
        p.stdin.write(f.tobytes())
    p.stdin.close(); p.wait()
    print(name, f"{len(frames) / FPS:.1f}s", f"{os.path.getsize(path) / 1e6:.1f} MB")


VIDEOS = {
    "coloring": ("black-history-coloring-pages-adults-seniors-etsy-video.mp4", lambda: join([
        anim_segment(CHISHOLM, 1.0, 6.8, "WATCH IT", "COME TO LIFE", "40 large print|Black history scenes|for adults and seniors"),
        kenburns("bhc_1.jpg", 4.2),
        still(end_card("Black History Coloring Pages", "40 pages, US Letter PDF, short biography of every person"), 3.0)])),
    "kids": ("black-history-word-search-for-kids-etsy-video.mp4", lambda: join([
        anim_segment(GRID, 0.3, 6.6, "CAN YOU FIND", "ALL 9 WORDS?", "40 puzzles with|a fun fact on every|page, ages 8 to 12"),
        kenburns("kids_1.jpg", 4.0),
        still(end_card("Black History Word Search for Kids", "40 puzzles, answer keys, US Letter PDF"), 3.0)])),
    "largeprint": ("large-print-black-history-word-search-etsy-video.mp4", lambda: join([
        solve_segment(LP_PDF, 4, 6.6, "FIND ALL", "14 WORDS", "Big 20 point letters,|made for adults|and seniors"),
        kenburns("adult_1.jpg", 4.0),
        still(end_card("Large Print Black History Word Search", "80 puzzles, 20 point letters, answer keys"), 3.0)])),
    "bundle": ("black-history-printable-bundle-etsy-video.mp4", lambda: join([
        kenburns("bundle_1.jpg", 3.6),
        anim_segment(CHISHOLM, 3.9, 3.8, "40 SCENES", "TO COLOR", "Bold lines and a|short biography|of every person"),
        anim_segment(GRID, 2.6, 3.8, "120 WORD", "SEARCHES", "Kids and large print|editions, answer|keys included"),
        still(end_card("Black History Printable Bundle", "3 PDFs, 212 pages, one download"), 3.0)])),
}

if __name__ == "__main__":
    for key in (sys.argv[1:] or VIDEOS):
        name, build = VIDEOS[key]
        write(build(), name)
