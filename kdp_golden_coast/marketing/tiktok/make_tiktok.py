"""Vertical TikTok promo (1080x1920, 30 fps) for the Black History word search books. Silent: add a trending sound in TikTok."""
import os, subprocess, shutil, math
from PIL import Image, ImageDraw, ImageFont
from wordsearch import generate
from themes_bh_kids import THEMES

W, H, FPS = 1080, 1920, 30
CX = W // 2
F = "/usr/share/fonts/truetype/google-fonts/ofl/"
HEAD = lambda s: ImageFont.truetype(F + "archivoblack/ArchivoBlack-Regular.ttf", s)
BODY = lambda s: ImageFont.truetype(F + "firasans/FiraSans-SemiBold.ttf", s)
NIGHT, NIGHT2, GOLD, WHITE, INK = (10, 14, 28), (26, 34, 70), (242, 193, 78), (255, 255, 255), (27, 31, 51)
POP = [(255, 122, 89), (62, 193, 211), (155, 225, 93), (242, 193, 78), (199, 125, 255)]
OUT = "/tmp/tt_frames"
LOGO = Image.open("assets/logo_gold.png").convert("RGBA")


def bg():
    im = Image.new("RGB", (W, H), NIGHT)
    d = ImageDraw.Draw(im)
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=tuple(int(NIGHT[i] + (NIGHT2[i] - NIGHT[i]) * t) for i in range(3)))
    import random
    rng = random.Random(5)
    for _ in range(140):
        x, y, r = rng.randrange(W), rng.randrange(H), rng.choice([1, 1, 2, 2, 3])
        v = rng.randint(120, 230)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(v, v, int(v * 0.9)))
    return im


BG = bg()


def text_c(d, y, s, font, fill=WHITE, w=W):
    d.text((CX, y), s, font=font, fill=fill, anchor="mm")


def ease(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def logo_footer(im):
    lg = LOGO.resize((70, int(70 * LOGO.height / LOGO.width)))
    im.paste(lg, (CX - lg.width // 2, H - 520), lg)
    ImageDraw.Draw(im).text((CX, H - 425), "NDCH GOLDEN STUDIOS", font=HEAD(26), fill=WHITE, anchor="mm")


# puzzle 3 (Dr. King) from the kids book, same seed as the printed page
title, entries, fact = THEMES[2]
words = [w for w, _ in entries]
P = generate(words, size=12, dirs=[(0, 1), (1, 0), (1, 1)], seed=4100 + 3)
order = sorted(P["placements"].items(), key=lambda kv: -len(kv[0]))


def grid_frame(found_progress, hook_alpha, caption):
    im = BG.copy()
    d = ImageDraw.Draw(im)
    cell, n = 60, 12
    gx, gy = CX - 60 * 12 // 2, 580
    d.rounded_rectangle((gx - 24, gy - 24, gx + cell * n + 24, gy + cell * n + 24), 30, fill=(255, 255, 255))
    over = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(over)
    for k, (w, (r, c, dr, dc)) in enumerate(order):
        p = found_progress - k
        if p <= 0:
            continue
        p = ease(p)
        x1, y1 = gx + c * cell + cell / 2, gy + r * cell + cell / 2
        x2 = gx + (c + dc * (len(w) - 1)) * cell + cell / 2
        y2 = gy + (r + dr * (len(w) - 1)) * cell + cell / 2
        xe, ye = x1 + (x2 - x1) * p, y1 + (y2 - y1) * p
        col = POP[k % len(POP)] + (170,)
        od.line((x1, y1, xe, ye), fill=col, width=int(cell * 0.78))
        for (cx, cy) in [(x1, y1), (xe, ye)]:
            rr = cell * 0.39
            od.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=col)
    im = Image.alpha_composite(im.convert("RGBA"), over).convert("RGB")
    d = ImageDraw.Draw(im)
    f = HEAD(37)
    for r in range(n):
        for c in range(n):
            d.text((gx + c * cell + cell / 2, gy + r * cell + cell / 2), P["grid"][r][c], font=f, fill=INK, anchor="mm")
    text_c(d, 250, caption[0], HEAD(78), WHITE)
    text_c(d, 345, caption[1], HEAD(78), GOLD)
    # the 9 words, 3 x 3, struck through in their highlight color once found (pause-and-play needs the list on screen)
    fw = HEAD(38)
    for k, (w, _) in enumerate(order):
        cx = CX - 270 + (k % 3) * 270; cy = gy + cell * n + 82 + (k // 3) * 58
        done = found_progress - k >= 1
        d.text((cx, cy), w, font=fw, fill=(150, 156, 176) if done else WHITE, anchor="mm")
        if done:
            tw = d.textlength(w, font=fw)
            d.line((cx - tw / 2 - 6, cy, cx + tw / 2 + 6, cy), fill=POP[k % len(POP)], width=6)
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
            x = W // 2 - p.width // 2 + offs[k]
            yy = 700 + int((1 - a) * 600) + (40, 0, 40)[k % 3]
            im.paste(p, (x, yy), p)
    logo_footer(im)
    return im


def pdf_page(pdf, n, dpi=80):
    subprocess.run(["pdftoppm", "-r", str(dpi), "-f", str(n), "-l", str(n), "-png", "-singlefile", pdf, "/tmp/ttp"], check=True)
    return Image.open("/tmp/ttp.png").convert("RGB")


def cover_front(pdf, dpi=90):
    subprocess.run(["pdftoppm", "-r", str(dpi), "-png", "-singlefile", pdf, "/tmp/ttc"], check=True)
    im = Image.open("/tmp/ttc.png").convert("RGB")
    return im.crop((im.width // 2, 0, im.width, im.height))


R = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "books"))
KIDS = R + "/black-history-kids-vol1/BlackHistoryWordSearchKids_Vol1_Interior.pdf"
KIDS_C = R + "/black-history-kids-vol1/BlackHistoryWordSearchKids_Vol1_Cover.pdf"
ADULT_C = R + "/black-history-vol1/BlackHistoryWordSearch_Vol1_Cover_v2.pdf"
kid_pages = [pdf_page(KIDS, n) for n in (12, 4, 21)]
covers = [cover_front(KIDS_C), cover_front(ADULT_C)]

shutil.rmtree(OUT, ignore_errors=True); os.makedirs(OUT)
frames = []
# 0-6.5 s: hook + words being found
for i in range(int(6.5 * FPS)):
    t = i / FPS
    prog = max(0.0, (t - 0.6) * 1.45)
    frames.append(grid_frame(prog, 1, ("CAN YOU FIND", "ALL 9 WORDS?")))
# 6.5-8 s: hold finished grid
for i in range(int(1.5 * FPS)):
    frames.append(grid_frame(99, 1, ("THEY'RE ALL", "HERE.")))
# 8-12.5 s: kids edition pages
for i in range(int(4.5 * FPS)):
    frames.append(card_frame([("40 HEROES", 86, WHITE), ("A FUN FACT ON", 62, GOLD), ("EVERY PAGE", 62, GOLD)], i / (4.5 * FPS), kid_pages))
# 12.5-17 s: both books
for i in range(int(4.5 * FPS)):
    frames.append(card_frame([("FOR KIDS", 70, WHITE), ("AND LARGE PRINT", 64, GOLD), ("FOR GROWN-UPS", 64, GOLD)], i / (4.5 * FPS), covers))
# 17-21 s: call to action
for i in range(int(4 * FPS)):
    frames.append(card_frame([("PRINT IT TONIGHT", 72, WHITE), ("ETSY: NDCHGOLDENSTUDIOS", 44, GOLD), ("AND ON AMAZON NOW", 46, WHITE),
                              ("BLACK HISTORY MONTH", 50, GOLD), ("STARTS FEB 1", 50, GOLD)], i / (4 * FPS)))
for k, f in enumerate(frames):
    f.save(f"{OUT}/f{k:04d}.png")
print(len(frames), "frames")
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "black-history-word-search-books-tiktok.mp4")
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", f"{OUT}/f%04d.png", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", out], check=True)
print(out)
