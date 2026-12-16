"""TikTok cover for a Color History video: series number, name, the finished colored page, NDCH logo.
Everything sits inside the 3:4 band TikTok's profile grid shows (y 240..1680 of 1920).
Usage (from kdp_golden_coast/): python marketing/tiktok/make_cover.py VIDEO.mp4 NUMBER "NAME" OUT.png
Other videos: set TOP (gold line, replaces "COLOR HISTORY #N"), AT (frame time, s), CROP ("x0,y0,x1,y1") and PW (page width).
Word search: AT=0.3 CROP=46,536,886,1376 PW=780 TOP="WORD SEARCH CHALLENGE" ... 0 "FIND ALL 9 WORDS" OUT.png
"""
import os, sys, random, subprocess
from PIL import Image, ImageDraw, ImageFont
video, num, name, out = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", os.environ.get("AT", "8"), "-i", video, "-frames:v", "1", "/tmp/_hold.png"], check=True)
fr = Image.open("/tmp/_hold.png").convert("RGB")
W, H, CX = 1080, 1920, 540
F = "/usr/share/fonts/truetype/google-fonts/ofl/"
HEAD = lambda s: ImageFont.truetype(F + "archivoblack/ArchivoBlack-Regular.ttf", s)
GOLD, WHITE, N1, N2 = (242, 193, 78), (255, 255, 255), (10, 14, 28), (26, 34, 70)
cv = Image.new("RGB", (W, H)); d = ImageDraw.Draw(cv)
for y in range(H):
    t = y / H; d.line([(0, y), (W, y)], fill=tuple(int(N1[i] + (N2[i] - N1[i]) * t) for i in range(3)))
page = fr.crop(tuple(int(v) for v in os.environ.get("CROP", "96,406,864,1400").split(","))); pw = int(os.environ.get("PW", 620)); ph = int(page.height * pw / page.width); y0 = 480
keep = [(CX - 470, 250, CX + 470, 470), (CX - pw // 2 - 30, y0 - 30, CX + pw // 2 + 30, y0 + ph + 170)]
rng = random.Random(5)
for _ in range(150):
    x, y, r = rng.randrange(W), rng.randrange(H), rng.choice([1, 1, 2, 2, 3])
    if any(a <= x <= c and b <= y <= e for a, b, c, e in keep):
        continue
    v = rng.randint(120, 230); d.ellipse((x - r, y - r, x + r, y + r), fill=(v, v, int(v * 0.9)))
cv.paste(page.resize((pw, ph), Image.LANCZOS), (CX - pw // 2, y0))
top = os.environ.get("TOP", f"COLOR HISTORY #{num}"); ft = HEAD(76)
while d.textlength(top, font=ft) > 960:
    ft = HEAD(ft.size - 2)
d.text((CX, 320), top, font=ft, fill=GOLD, anchor="mm")
f = HEAD(88)
while d.textlength(name, font=f) > 960:
    f = HEAD(f.size - 2)
d.text((CX, 415), name, font=f, fill=WHITE, anchor="mm")
logo = Image.open("engine/assets/logo_gold.png").convert("RGBA"); lw = 90
lg = logo.resize((lw, int(lw * logo.height / logo.width))); ly = y0 + ph + 30
cv.paste(lg, (CX - lw // 2, ly), lg)
d.text((CX, ly + lg.height + 28), "NDCH GOLDEN STUDIOS", font=HEAD(28), fill=WHITE, anchor="mm")
cv.save(out)
