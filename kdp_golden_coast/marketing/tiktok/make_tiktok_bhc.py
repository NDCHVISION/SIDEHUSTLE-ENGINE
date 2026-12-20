"""Vertical TikTok promo (1080x1920, 30 fps) for the Black History Coloring Book for Adults and Seniors.

Same format as make_tiktok.py (word search video): satisfying hook, two product cards, call to action,
NDCH logo footer, text centred at x=540 (Dec 15: was 480, owner flagged it as off-center). Silent: add a
trending sound in TikTok before posting.

Run from kdp_golden_coast/:  python marketing/tiktok/make_tiktok_bhc.py
SCENE=coleman (default) or SCENE=drew picks the page; output name is in SCENES.
"""
import os, subprocess, random
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
F = "/usr/share/fonts/truetype/google-fonts/ofl/"
HEAD = lambda s: ImageFont.truetype(F + "archivoblack/ArchivoBlack-Regular.ttf", s)
BODY = lambda s: ImageFont.truetype(F + "firasans/FiraSans-SemiBold.ttf", s)
NIGHT, NIGHT2, GOLD, WHITE = (10, 14, 28), (26, 34, 70), (242, 193, 78), (255, 255, 255)
CX = 540
LOGO = Image.open("engine/assets/logo_gold.png").convert("RGBA")
PDF = "printables/Black History Coloring Book for Adults - 40 Printable Pages.pdf"
COVER = "books/black-history-coloring-adults/BlackHistoryColoring_Adults_Cover.pdf"


def bg():
    im = Image.new("RGB", (W, H), NIGHT)
    d = ImageDraw.Draw(im)
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=tuple(int(NIGHT[i] + (NIGHT2[i] - NIGHT[i]) * t) for i in range(3)))
    rng = random.Random(5)
    for _ in range(140):
        x, y, r = rng.randrange(W), rng.randrange(H), rng.choice([1, 1, 2, 2, 3])
        v = rng.randint(120, 230)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(v, v, int(v * 0.9)))
    return im


BG = bg()


def text_c(d, y, s, font, fill=WHITE):
    d.text((CX, y), s, font=font, fill=fill, anchor="mm")


def ease(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def logo_footer(im):
    lg = LOGO.resize((70, int(70 * LOGO.height / LOGO.width)))
    im.paste(lg, (CX - lg.width // 2, H - 520), lg)
    ImageDraw.Draw(im).text((CX, H - 425), "NDCH GOLDEN STUDIOS", font=HEAD(26), fill=WHITE, anchor="mm")


def pdf_page(n, dpi=80, pdf=PDF):
    subprocess.run(["pdftoppm", "-r", str(dpi), "-f", str(n), "-l", str(n), "-png", "-singlefile", pdf, "/tmp/ttp"], check=True)
    return Image.open("/tmp/ttp.png").convert("RGB")


def cover_front(dpi=90):
    subprocess.run(["pdftoppm", "-r", str(dpi), "-png", "-singlefile", COVER, "/tmp/ttc"], check=True)
    im = Image.open("/tmp/ttc.png").convert("RGB")
    return im.crop((im.width // 2, 0, im.width, im.height))


# ---- hook: one page colors itself in, region by region ----
# Each scene lists its page in the printable PDF and the color of each region (label ids from
# connectedComponents on the 860 px render), so the finished page looks carefully colored by hand.
SKIN, SKY, CLOUD = (141, 92, 62), (196, 224, 245), (236, 240, 248)
LEATHER, DARK, KHAKI, BOOT = (150, 96, 60), (92, 60, 40), (196, 176, 128), (110, 74, 48)
RED, CREAM, NAVY, WOOD = (176, 62, 50), (232, 214, 176), (70, 92, 130), (170, 118, 70)
BRASS, WALL, COAT, SHIRT = (214, 180, 90), (238, 226, 204), (212, 226, 238), (184, 206, 230)
SCENES = {
    "coleman": dict(
        page=32, bg=SKY, top_band=(0.17, CLOUD), default=CREAM, ground=(0.66, (150, 178, 104)),
        hook=("COLOR HISTORY", "ONE PAGE AT A TIME"), hold=("BESSIE COLEMAN", "PILOT'S LICENSE, 1921"),
        sub="1 of 40 legacy scenes", out="black-history-coloring-book-adults-tiktok.mp4",
        # Every shape that belongs to one object gets that object's color (owner flagged split colors
        # on Dec 15: half-beige engine, beige jacket panels). Ids from the 860 px label map.
        pick=[((18, 56, 57, 94, 113, 116, 119), SKIN), ((41,), (110, 58, 52)),
              ((11, 16, 19, 24, 15, 54), DARK), ((7, 8), (186, 212, 232)), ((5, 6, 10), (170, 174, 182)),
              ((49, 53, 55, 57, 59, 61, 62, 65, 79, 80, 83, 87, 98, 101, 102, 104, 107, 108, 95), LEATHER),
              ((89, 92, 97, 99, 103, 105, 106, 109, 110, 111, 114), DARK), ((90, 93), BRASS),
              ((121, 122), KHAKI), ((133, 134, 136, 138, 139, 140, 141, 142, 144, 145, 146, 151, 153, 161, 163), BOOT),
              ((4, 9, 123), RED), ((63, 64, 66, 70, 77, 112), NAVY), ((43, 88, 82, 85, 86), WOOD),
              ((129,), (72, 72, 78)), ((131,), CREAM), ((132,), BRASS),
              ((45, 47, 51, 124, 125, 126, 127, 73), SKY)]),
    "drew": dict(
        page=28, bg=WALL, top_band=None, default=(150, 160, 172),
        hook=("COLOR THE MAN", "BEHIND BLOOD BANKS"), hold=("DR. CHARLES DREW", "BLOOD BANK PIONEER"),
        sub="Color History #2", out="color-history-02-charles-drew-tiktok.mp4",
        pick=[((17, 63, 33, 39, 113), (120, 78, 52)), ((64, 65, 67, 68, 76, 77, 108), COAT), ((66, 69, 72, 73), SHIRT),
              ((71, 74), (128, 40, 48)), ((9, 30), (196, 132, 56)),
              ((3, 5, 7, 8, 75), (176, 124, 80)), ((54, 55), BRASS),
              ((79, 83, 87, 90, 110, 111, 112, 131), (60, 72, 96)),
              ((100, 96, 97, 98), (214, 232, 238)), ((116, 118, 120, 122), (178, 40, 40)),
              ((109, 114, 117, 119, 121, 124, 132, 138), (150, 100, 64)), ((139,), (120, 84, 56))]),
    "chisholm": dict(
        page=14, bg=(226, 232, 240), top_band=(0.24, (246, 238, 214)), default=(240, 232, 214),
        hook=("UNBOUGHT", "AND UNBOSSED"), hold=("SHIRLEY CHISHOLM", "FIRST BLACK CONGRESSWOMAN"),
        sub="Color History #2", out="color-history-02-shirley-chisholm-tiktok.mp4",
        pick=[((138, 112, 182, 180, 46, 60, 215), (126, 82, 56)),
              ((185, 199, 181, 191, 183, 184, 207, 201, 217), (58, 92, 160)), ((210, 214), BRASS),
              ((131, 133, 125, 130), (186, 212, 232)), ((202, 200), (236, 200, 150)),
              ((170,), (132, 62, 60)), ((179,), (250, 250, 248)), ((176, 178), BRASS),
              ((186, 187, 188, 189, 190, 192, 193, 194, 195, 196, 197), (238, 232, 216)),
              ((204, 205, 208, 212, 218), (70, 74, 84)),
              ((219, 226, 227, 228, 229, 230, 231), (150, 100, 64)),
              ((4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 36, 15, 17, 53), (246, 238, 214))],
        # the banner's background and the O touch the page background, so split the banner box off it
        bg_box=((165, 45, 700, 265), (246, 238, 214)), small_default=(62, 52, 50), letters=((165, 45, 700, 265), (176, 52, 52))),
    "tubman": dict(
        page=5, bg=(52, 66, 112), top_band=None, default=(214, 200, 170),
        hook=("SHE NEVER LOST", "A PASSENGER"), hold=("HARRIET TUBMAN", "UNDERGROUND RAILROAD"),
        sub="Color History #3", out="color-history-03-harriet-tubman-tiktok.mp4", close=True, ground=(0.47, (58, 82, 66)),
        trees=dict(boxes=[((150, 45, 425, 200), (46, 84, 64)), ((150, 195, 238, 525), (92, 66, 48)), ((585, 240, 715, 352), (46, 84, 64)), ((620, 345, 715, 530), (92, 66, 48))], canopy=(46, 84, 64)),
        small_default=(60, 50, 46),
        pick=[((3, 4, 11), (250, 212, 104)),                                     # North Star and stars
              ((12, 19, 20, 23, 34, 143, 146), SKIN),                                    # Tubman skin
              ((21, 22, 28, 37), (236, 226, 204)),                                 # head wrap
              ((24, 29, 39, 45, 91), (126, 148, 178)),                             # blouse
              ((54, 85, 90), (150, 82, 56)),                                       # shawl
              ((94, 96, 110), (78, 58, 46)),                                       # sash
              ((104, 106, 107, 112, 113, 157, 202), (84, 76, 98)),                 # skirt
              ((217, 219, 222, 223, 224, 225, 230), BOOT),
              ((165, 168, 196, 199), (74, 76, 86)), ((171, 178, 179, 185), (255, 210, 116)),   # lantern
              ((31, 44, 78), SKIN), ((25, 27), (112, 86, 60)),                    # man
              ((48, 52, 69, 75, 76, 80), (196, 182, 150)), ((77,), (82, 72, 64)),
              ((68, 87, 88, 102), (108, 120, 92)), ((70,), (176, 150, 104)), ((46, 50, 55), (96, 72, 52)),
              ((116,), (70, 52, 40)), ((119, 150), (88, 98, 124)), ((197, 198, 200, 203), BOOT),
              ((42, 74, 159, 166), SKIN), ((35, 40, 49), (88, 130, 126)),         # woman
              ((82, 83), (232, 226, 214)), ((84, 118, 131, 120, 124), (112, 90, 116)), ((114,), (74, 58, 84)),
              ((204, 205), BOOT),
              ((98, 161), SKIN), ((92, 93), (98, 98, 108)),                       # boy
              ((129, 130, 132, 135, 136, 141, 142, 145, 158), (204, 188, 152)), ((156, 182), (112, 86, 62)),
              ((209, 210, 212), BOOT)],),
    "morgan": dict(
        page=18, bg=(198, 222, 240), top_band=None, default=(214, 200, 170), close=True,
        hook=("HE TOLD TRAFFIC", "TO SLOW DOWN"), hold=("GARRETT MORGAN", "INVENTOR, 1923 SIGNAL PATENT"),
        sub="Color History #4", out="color-history-04-garrett-morgan-tiktok.mp4",
        ground=(0.575, (176, 172, 164)), small_default=(60, 52, 48),
        polys=[([(535, 108), (707, 62), (707, 352), (535, 352)], (206, 184, 150)),               # facade
               ([(588, 380), (708, 352), (708, 615), (588, 615)], (58, 76, 112))],                # car body
        pick=[((11,), (244, 190, 72)), ((14, 17), (178, 52, 48)), ((15, 18), (64, 132, 84)),           # lamp glass, STOP / GO arms
              ((2, 4, 6, 8, 12, 13, 19, 22, 41, 43, 45, 59, 62, 126, 188, 189, 193, 195, 196, 197, 198, 200, 201, 204), (48, 82, 66)),
              ((113, 114, 118, 124, 127), (200, 160, 80)),                                  # crank
              ((38, 54, 69, 115, 132), SKIN), ((31, 42), (42, 36, 34)),
              ((74, 75, 82, 83, 110), (238, 234, 226)), ((80, 85), (122, 40, 50)),
              ((72, 77, 79, 81, 86, 89, 90, 92, 122), (56, 62, 88)), ((98,), (198, 222, 240)),
              ((146, 142, 185), (72, 68, 64)),
              ((199, 203, 209, 216, 217, 220, 223), (46, 40, 38)),
              ((10, 21, 24, 29, 40, 46, 61, 67, 76, 84, 93, 95, 97, 103, 109, 111, 119), (164, 82, 62)),
              ((3, 5, 7), (214, 204, 186)), ((20, 23, 25, 27, 68, 94), (236, 228, 210)), ((26, 28, 44, 48, 70, 71), (78, 102, 128)),
              ((108, 106), (168, 198, 214)), ((120, 130), (58, 76, 112)), ((133,), (40, 38, 40)),
              ((167,), (150, 140, 128)), ((190, 191, 192, 194), (176, 172, 164)), ((221,), (150, 146, 140))],),
}
SC = SCENES[os.environ.get("SCENE", "coleman")]
if os.environ.get("SIGN") == "red" and SC.get("letters"):
    SC["bg_box"] = (SC["bg_box"][0], (176, 52, 52))
    SC["letters"] = (SC["letters"][0], (246, 238, 214))
OUT = "marketing/tiktok/" + SC["out"]
PW = 860
page = pdf_page(SC["page"], dpi=110).resize((PW, int(PW * 11 / 8.5)), Image.LANCZOS)
PH = page.height
g = np.array(page.convert("L"))
art_bottom = int(PH * 0.79)                       # stop above the name banner
free = (g > 200).astype(np.uint8)
free[art_bottom:] = 0
if SC.get("close"):
    # Hairline gaps in outlines (Tubman's tree canopies) let the background leak in. Find shapes on a copy
    # with lines 1 px thicker each side, then hand the 1 px slivers next to lines back to their neighbors.
    thick_lines = cv2.dilate((g <= 200).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    free2 = free.copy(); free2[thick_lines] = 0
    n_lab, lab, _st, _ = cv2.connectedComponentsWithStats(free2, connectivity=4)
    lab = lab.astype(np.int32)
    for _ in range(3):
        grown = cv2.dilate(lab.astype(np.float32), np.ones((3, 3), np.uint8)).astype(np.int32)
        hole = (lab == 0) & (free > 0)
        lab[hole] = grown[hole]
    stats = np.zeros((n_lab, 5), np.int64)
    for k in range(n_lab):
        ys_, xs_ = np.nonzero(lab == k)
        if len(ys_):
            stats[k] = [xs_.min(), ys_.min(), xs_.max() - xs_.min() + 1, ys_.max() - ys_.min() + 1, len(ys_)]
else:
    n_lab, lab, stats, _ = cv2.connectedComponentsWithStats(free, connectivity=4)
if SC.get("letters"):
    # Sign lettering: the outlines have hairline gaps (the O leaks into the background), so find the
    # letters on a copy with 1 px thicker lines, then give each letter a new label id. Other ids stay put.
    (x0, y0, x1, y1), lcol = SC["letters"]
    sub = free[y0:y1, x0:x1].copy()
    closed = (cv2.dilate((sub == 0).astype(np.uint8), np.ones((3, 3), np.uint8)) == 0).astype(np.uint8)
    m, sl, sst, _ = cv2.connectedComponentsWithStats(closed, connectivity=4)
    big = max(range(1, m), key=lambda i: sst[i, 4])               # the sign's own background
    LETTER_IDS = []
    for i in range(1, m):
        bx, by, bw, bh = sst[i, :4]
        if i == big or sst[i, 4] < 900:                           # skip grommets and specks
            continue
        if bx == 0 or by == 0 or bx + bw >= x1 - x0 or by + bh >= y1 - y0:
            continue                                              # wall outside the sign
        mask = np.zeros(free.shape, bool)
        grow = cv2.dilate((sl == i).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
        mask[y0:y1, x0:x1] = grow & (sub > 0)
        lab[mask] = n_lab
        stats = np.vstack([stats, [x0, y0, x1 - x0, y1 - y0, int(mask.sum())]])
        LETTER_IDS.append(n_lab)
        n_lab += 1
bg_label = lab[5, 5]
PICK = {k: c for ks, c in SC["pick"] for k in ks}
for k in (LETTER_IDS if SC.get("letters") else []):
    PICK[k] = SC["letters"][1]
if SC.get("bg_box"):
    (x0, y0, x1, y1), c = SC["bg_box"]
    box = np.zeros(lab.shape, bool); box[y0:y1, x0:x1] = True
    lab[(lab == bg_label) & box] = n_lab
    # keep only the sign's inside: pieces of wall caught in the box go back to the wall
    # (lines thickened by 1 px first, so a hairline gap in the frame can't join wall to sign)
    inbox = (lab == n_lab)
    thick = cv2.dilate((g <= 200).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    cm_n, cm_l, cm_s, _ = cv2.connectedComponentsWithStats((inbox & ~thick).astype(np.uint8), connectivity=4)
    if cm_n > 2:
        keep = 1 + int(np.argmax(cm_s[1:, 4]))
        kept = cv2.dilate((cm_l == keep).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
        lab[inbox & ~kept] = bg_label
    stats = np.vstack([stats, [x0, y0, x1 - x0, y1 - y0, int(((lab == n_lab)).sum())]])
    PICK[n_lab] = c
    n_lab += 1
regions = []
small = []
for k in range(1, n_lab):
    area = stats[k, cv2.CC_STAT_AREA]
    if area < 4:
        continue                                  # single-pixel specks inside lines
    ys = stats[k, cv2.CC_STAT_TOP] + stats[k, cv2.CC_STAT_HEIGHT] / 2
    if k == bg_label:
        col = SC["bg"]
    elif k in PICK:
        col = PICK[k]
    elif area < 260:
        small.append((k, area, ys))               # colored below from its surroundings
        continue
    elif SC["top_band"] and ys < PH * SC["top_band"][0]:
        col = SC["top_band"][1]
    else:
        col = SC["default"]
    regions.append((k, area, ys, col))
# Small shapes (hair highlights, gaps between fingers, bits of trim) were left white before, which read as
# unfinished. Each now takes the color of the big region that surrounds most of it, or the scene's
# small_default when nothing big is near (for example highlights inside solid black hair).
colmap = {k: c for k, _a, _y, c in regions}
kern = np.ones((9, 9), np.uint8)
for k, area, ys in small:
    m = (lab == k).astype(np.uint8)
    ring = (cv2.dilate(m, kern) > 0) & (m == 0)
    near = [l for l in lab[ring] if l in colmap and l != bg_label]
    if SC.get("small_default") is not None:
        col = SC["small_default"] if len(near) < ring.sum() * 0.25 else colmap[max(set(near), key=near.count)]
    else:
        col = colmap[max(set(near), key=near.count)] if near else SC["default"]
    regions.append((k, area, ys, col))
# background first, then top to bottom so it reads like someone coloring down the page
regions.sort(key=lambda r: (r[0] != bg_label, r[2]))
if SC.get("trees"):
    # Trees whose outlines are open to the sky: inside each tree's box, a big close of the line art gives a
    # solid silhouette; background pixels inside it become that tree (canopy above split_y, trunk below).
    for (x0, y0, x1, y1), col in SC["trees"]["boxes"]:
        ln = np.zeros(lab.shape, np.uint8); ln[y0:y1, x0:x1] = (g[y0:y1, x0:x1] <= 200)
        blob = cv2.morphologyEx(ln, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (41, 41))) > 0
        ff_ = blob.astype(np.uint8).copy(); msk = np.zeros((PH + 2, PW + 2), np.uint8)
        cv2.floodFill(ff_, msk, (0, 0), 2); blob = blob | (ff_ == 0)          # fill holes in the silhouette
        box = np.zeros(lab.shape, bool); box[y0:y1, x0:x1] = True
        sel = (lab == bg_label) & blob & box
        lab[sel] = n_lab
        regions.insert(1, (n_lab, int(sel.sum()), y0 + 1, col)); n_lab += 1
        if col == SC["trees"]["canopy"]:
            # closed foliage pieces inside the canopy (unpicked shapes whose center is in the box) go green too
            for j, (k, a, yy, c) in enumerate(regions):
                if k in PICK or k == bg_label or k >= len(stats):
                    continue
                cx_ = stats[k, 0] + stats[k, 2] / 2
                if x0 <= cx_ < x1 and y0 <= yy < y1:
                    regions[j] = (k, a, yy, col)
for pts, pcol in SC.get("polys", []):
    # background pixels inside a polygon (page px) become their own region, e.g. a facade or car body
    # whose outline is open to the sky
    pm = np.zeros(lab.shape, np.uint8); cv2.fillPoly(pm, [np.array(pts, np.int32)], 1)
    sel = (lab == bg_label) & (pm > 0)
    lab[sel] = n_lab; regions.insert(1, (n_lab, int(sel.sum()), min(y for _x, y in pts) + 1, pcol)); n_lab += 1
if SC.get("ground"):
    gy, gcol = SC["ground"]
    gl = n_lab
    sel = (lab == bg_label); sel[: int(gy * PH)] = False
    lab[sel] = gl
    regions.insert(1, (gl, int(sel.sum()), gy * PH + 1, gcol))   # right after the sky
    n_lab += 1
if os.environ.get("PROBE"):
    big = cv2.resize(np.array(page.convert("RGB")), (PW * 2, PH * 2), interpolation=cv2.INTER_NEAREST)
    rng = np.random.default_rng(1)
    tint = rng.integers(120, 255, (n_lab + 1, 3)).astype(np.uint8)
    lb = cv2.resize(lab.astype(np.int32).astype(np.float32), (PW * 2, PH * 2), interpolation=cv2.INTER_NEAREST).astype(int)
    over = tint[lb]; over[lb == bg_label] = 255
    big = np.where((np.array(page.convert("L")).repeat(2, 0).repeat(2, 1) < 140)[..., None], 0, over)
    for k in range(1, n_lab):
        if k >= len(stats) or stats[k, 4] < 60 or k == bg_label:
            continue
        ys_, xs_ = np.nonzero(lab == k)
        i = len(ys_) // 2
        cv2.putText(big, str(k), (int(xs_[i]) * 2 - 10, int(ys_[i]) * 2 + 6), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 2)
        cv2.putText(big, str(k), (int(xs_[i]) * 2 - 10, int(ys_[i]) * 2 + 6), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)
    cv2.imwrite("/tmp/probe.png", cv2.cvtColor(big.astype(np.uint8), cv2.COLOR_RGB2BGR))
    print("bg", bg_label, "labels", n_lab); raise SystemExit
base = np.array(page)
rank = np.full(lab.shape, 10**6, np.int32)        # fill order of each pixel's region
for i, (k, *_r) in enumerate(regions):
    rank[lab == k] = i
lut = np.array([c for *_r, c in regions] + [(0, 0, 0)], np.float32)
lines_mask = g < 140
N = len(regions)


# Soft shading: each shape is a little darker toward its bottom edge, so fills read as round,
# colored-pencil style rather than flat paint-bucket.
ys_idx = np.arange(PH)[:, None].repeat(PW, 1)
lab_r = lab.copy()
top = np.zeros(lab.max() + 1); hgt = np.ones(lab.max() + 1)
for k in np.unique(lab_r):
    rows = np.nonzero((lab_r == k).any(1))[0]
    if len(rows):
        top[k], hgt[k] = rows[0], max(1, rows[-1] - rows[0])
shade = (1 - 0.16 * np.clip((ys_idx - top[lab_r]) / hgt[lab_r], 0, 1))[..., None].astype(np.float32)
shade[lab_r == bg_label] = 1.0                     # flat sky / wall


def colored_page(progress):
    """progress = number of regions filled (float; the region being filled fades in)."""
    a = np.clip(progress - rank, 0, 1)[..., None]  # 1 for done, fraction for current, 0 later
    r = np.minimum(rank, N)
    out = base * (1 - a) + lut[r] * shade * a
    out = out.astype(np.uint8)
    out[lines_mask] = base[lines_mask]
    return Image.fromarray(out)


if os.environ.get("STILL"):
    colored_page(len(regions) + 1).save("/tmp/still.png")
    for q in os.environ.get("AT", "").split(";"):
        if q:
            x_, y_ = map(int, q.split(","))
            win = lab[y_ - 4:y_ + 5, x_ - 4:x_ + 5]
            print((x_, y_), "label", lab[y_, x_], "near", sorted(set(win.ravel().tolist())))
    raise SystemExit


def hook_frame(pg, caption, sub=None):
    im = BG.copy()
    d = ImageDraw.Draw(im)
    f1 = HEAD(76)
    while d.textlength(caption[0], font=f1) > 860:
        f1 = HEAD(f1.size - 2)
    text_c(d, 230, caption[0], f1, WHITE)
    f2 = HEAD(76)
    while d.textlength(caption[1], font=f2) > 860:
        f2 = HEAD(f2.size - 2)
    text_c(d, 325, caption[1], f2, GOLD)
    s = 0.86
    p = pg.resize((int(PW * s), int(PH * s)))
    x, y = CX - p.width // 2, 420
    d.rounded_rectangle((x - 14, y - 14, x + p.width + 14, y + p.height + 14), 18, fill=WHITE)
    im.paste(p, (x, y))
    if sub:
        text_c(d, y + p.height + 70, sub, BODY(48), WHITE)
    return im


def card_frame(lines, t, pages=None):
    im = BG.copy()
    d = ImageDraw.Draw(im)
    y = 330
    for k, (s, size, col) in enumerate(lines):
        a = ease(t * 3 - k * 0.4)
        if a <= 0:
            continue
        text_c(d, y + int((1 - a) * 40), s, HEAD(size), col)
        y += int(size * 1.35)
    if pages:
        for k, pg in enumerate(pages):
            a = ease(t * 2.2 - 0.5 - k * 0.25)
            if a <= 0:
                continue
            pw = 370
            p = pg.resize((pw, int(pw * pg.height / pg.width)))
            ang = ((-6, 6) if len(pages) == 2 else (-8, 0, 8))[k]
            p = p.convert("RGBA").rotate(ang, expand=True, resample=Image.BICUBIC)
            offs = (-215, 155) if len(pages) == 2 else (-280, -40, 200)
            x = CX - p.width // 2 + offs[k]
            yy = 700 + int((1 - a) * 600) + (40, 0, 40)[k % 3]
            im.paste(p, (x, yy), p)
    logo_footer(im)
    return im


scene_pages = [pdf_page(n) for n in ((14, 32, 43) if SC["page"] == 5 else (5, 32, 43))]   # Tubman/Chisholm, Coleman, Savage (Drew, p28, flagged Dec 14: never show)
cover_bio = [cover_front(), pdf_page(45)]

ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                       "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                       "-pix_fmt", "yuv420p", "-movflags", "+faststart", OUT], stdin=subprocess.PIPE)
emit = lambda im: ff.stdin.write(im.tobytes())
N = len(regions)
count = 0
done = colored_page(N + 1)
if os.environ.get("OPEN") == "payoff":
    # Dec 19 test (one variable: the opening). Coleman and the word search lost most viewers at 0:01 with a
    # near-blank page in frame 1, so frame 1 is now the finished page; the color drains fast, then fills back.
    for i in range(int(0.9 * FPS)):
        emit(hook_frame(done, SC["hook"])); count += 1
    for i in range(int(0.5 * FPS)):
        emit(hook_frame(colored_page(N * (1 - ease(i / (0.5 * FPS)))), SC["hook"])); count += 1
    for i in range(int(5.6 * FPS)):
        prog = (i / (5.6 * FPS)) ** 0.9 * N
        emit(hook_frame(colored_page(prog), SC["hook"])); count += 1
else:
    # 0-7 s: hook, the page colors itself in
    for i in range(int(7 * FPS)):
        t = i / FPS
        prog = max(0.0, (t - 0.5) / 6.0) ** 0.9 * N
        emit(hook_frame(colored_page(prog), SC["hook"])); count += 1
# 7-8.5 s: hold the finished page
for i in range(int(1.5 * FPS)):
    emit(hook_frame(done, SC["hold"], SC["sub"])); count += 1
# 8.5-13 s: scenes
for i in range(int(4.5 * FPS)):
    emit(card_frame([("40 LEGACY SCENES", 72, WHITE), ("INVENTORS, HEALERS", 58, GOLD), ("LEADERS AND ARTISTS", 58, GOLD)],
                    i / (4.5 * FPS), scene_pages)); count += 1
# 13-17.5 s: large print + biographies
for i in range(int(4.5 * FPS)):
    emit(card_frame([("LARGE PRINT", 80, WHITE), ("BOLD LINES, SHORT", 58, GOLD), ("BIOGRAPHIES", 58, GOLD)],
                    i / (4.5 * FPS), cover_bio)); count += 1
# 17.5-21.5 s: call to action
for i in range(int(4 * FPS)):
    emit(card_frame([("PRINT IT TONIGHT", 72, WHITE), ("ETSY: NDCHGOLDENSTUDIOS", 44, GOLD), ("PAPERBACK COMING TO AMAZON", 42, WHITE),
                     ("BLACK HISTORY MONTH", 50, GOLD), ("STARTS FEB 1", 50, GOLD)], i / (4 * FPS))); count += 1
ff.stdin.close(); ff.wait()
print(count, "frames,", N, "regions ->", OUT)
