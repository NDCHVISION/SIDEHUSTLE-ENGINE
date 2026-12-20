"""Pinterest pins (1000x1500, 2:3) for the Black History listings.
Each pin: a headline in the words people search on Pinterest, the listing photo or a finished colored page,
a short benefit line, and the NDCH Golden Studios logo. Run from kdp_golden_coast/:
    python marketing/pinterest/make_pins.py
Writes marketing/pinterest/pins/*.png; titles, descriptions and links are in marketing/pinterest/PINS.md.
"""
import os
from PIL import Image, ImageDraw, ImageFont

W, H, CX = 1000, 1500, 500
F = "/usr/share/fonts/truetype/google-fonts/ofl/"
HEAD = lambda s: ImageFont.truetype(F + "archivoblack/ArchivoBlack-Regular.ttf", s)
BODY = lambda s: ImageFont.truetype(F + "firasans/FiraSans-SemiBold.ttf", s)
N1, N2, GOLD, WHITE = (10, 14, 28), (26, 34, 70), (242, 193, 78), (255, 255, 255)
LOGO = Image.open("engine/assets/logo_gold.png").convert("RGBA")
OUT = "marketing/pinterest/pins"
os.makedirs(OUT, exist_ok=True)


def wrap(d, text, font, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=font) <= width:
            cur = t
        else:
            lines.append(cur); cur = w
    return lines + [cur]


def pin(name, head, sub, img, foot="Instant download  |  Print at home or school"):
    im = Image.new("RGB", (W, H)); d = ImageDraw.Draw(im)
    for y in range(H):
        t = y / H; d.line([(0, y), (W, y)], fill=tuple(int(N1[i] + (N2[i] - N1[i]) * t) for i in range(3)))
    size = 78
    while True:
        f = HEAD(size); lines = wrap(d, head.upper(), f, 900)
        if len(lines) <= 3 or size <= 50:
            break
        size -= 4
    y = 70
    for k, ln in enumerate(lines):
        d.text((CX, y), ln, font=f, fill=GOLD if k == len(lines) - 1 else WHITE, anchor="mt"); y += int(size * 1.18)
    fs = BODY(40)
    for ln in wrap(d, sub, fs, 880):
        d.text((CX, y + 10), ln, font=fs, fill=WHITE, anchor="mt"); y += 50
    y += 40
    src = Image.open(img).convert("RGB")
    box_w, box_h = 920, 1500 - y - 230
    s = min(box_w / src.width, box_h / src.height)
    src = src.resize((int(src.width * s), int(src.height * s)), Image.LANCZOS)
    x0 = CX - src.width // 2
    y += (box_h - src.height) // 2                 # center wide photos in the free space
    d.rounded_rectangle((x0 - 10, y - 10, x0 + src.width + 10, y + src.height + 10), 16, fill=WHITE)
    im.paste(src, (x0, y))
    d.text((CX, H - 190), foot, font=BODY(34), fill=WHITE, anchor="mm")
    lg = LOGO.resize((84, int(84 * LOGO.height / LOGO.width)))
    im.paste(lg, (CX - lg.width // 2, H - 150), lg)
    d.text((CX, H - 40), "NDCH GOLDEN STUDIOS", font=HEAD(28), fill=WHITE, anchor="mm")
    im.save(f"{OUT}/{name}.png")
    print(name)


E = "marketing/etsy/"
pin("01-coloring-seniors", "Black History Month Activity for Seniors", "40 large print coloring pages with short biographies", E + "bhc_1.jpg")
pin("02-coloring-adults", "Black History Coloring Pages for Adults", "Bold lines, big spaces, one legacy scene per page", E + "bhc_2.jpg")
pin("03-largeprint-seniors", "Large Print Word Search for Seniors", "80 Black History puzzles with answer keys", E + "adult_1.jpg")
pin("04-largeprint-adults", "Black History Month Activities for Adults", "Printable large print word searches, inventors to artists", E + "adult_2.jpg")
pin("05-kids-activity", "Black History Month Activity for Kids", "40 word searches with a fun fact on every page, ages 8 to 12", E + "kids_1.jpg")
pin("06-kids-classroom", "Black History Classroom Printables", "Word searches with fun facts and answer keys", E + "kids_2.jpg")
pin("07-bundle", "Black History Month Printable Bundle", "212 pages: two word search books and 40 coloring pages", E + "bundle_1.jpg")
pin("08-bundle-classroom-seniors", "Black History Activities for Classrooms and Senior Centers", "3 PDFs, one download", E + "bundle_2.jpg")
pin("09-tubman-page", "Harriet Tubman Coloring Page for Adults", "From our 40-page large print Black History coloring book", "/tmp/tubman_done.png")
pin("10-morgan-page", "Garrett Morgan Coloring Page", "The inventor who patented a traffic signal in 1923", "/tmp/morgan_done.png")
