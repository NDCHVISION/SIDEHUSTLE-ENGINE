import os, subprocess
KGC=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
J=lambda *a: os.path.join(KGC,*a)
from PIL import Image, ImageDraw, ImageFont
F="/usr/share/fonts/truetype/google-fonts/ofl/"
HEAD=lambda s: ImageFont.truetype(F+"archivoblack/ArchivoBlack-Regular.ttf", s)
BODY=lambda s: ImageFont.truetype(F+"firasans/FiraSans-Medium.ttf", s)
NIGHT=(14,19,38); GOLD=(242,193,78)
def page(pdf, n, dpi=110):
    subprocess.run(["pdftoppm","-r",str(dpi),"-f",str(n),"-l",str(n),"-png","-singlefile",pdf,"/tmp/pg"],check=True)
    return Image.open("/tmp/pg.png").convert("RGB")
def front(cover_pdf, dpi=130):
    subprocess.run(["pdftoppm","-r",str(dpi),"-png","-singlefile",cover_pdf,"/tmp/cv"],check=True)
    im=Image.open("/tmp/cv.png").convert("RGB"); w,h=im.size
    return im.crop((w//2,0,w,h))
def shadowed(canvas, im, xy):
    sh=Image.new("RGB",(im.width+24,im.height+24),(0,0,0)); 
    canvas.paste(Image.blend(canvas.crop((xy[0]+10,xy[1]+10,xy[0]+10+sh.width,xy[1]+10+sh.height)),sh,0.35),(xy[0]+10,xy[1]+10))
    canvas.paste(im,xy)
def banner(c, text, sub=None):
    d=ImageDraw.Draw(c); d.text((c.width//2,90),text,font=HEAD(78),fill=(255,255,255),anchor="mm")
    if sub: d.text((c.width//2,170),sub,font=BODY(44),fill=GOLD,anchor="mm")
def make(prefix, cover, interior, pages, title, sub, bullets):
    W,H=2000,1600
    # 1 hero: cover + two pages
    c=Image.new("RGB",(W,H),NIGHT); banner(c,title,sub)
    fr=front(cover); fr=fr.resize((int(fr.width*1150/fr.height),1150))
    p1=page(interior,pages[0]).resize((780,1010)); p2=page(interior,pages[1]).resize((780,1010))
    shadowed(c,p1,(1050,380)); shadowed(c,fr,(170,330))
    c.save(f"{prefix}_1.jpg",quality=92)
    # 2 sample page large
    c=Image.new("RGB",(W,H),NIGHT); banner(c,"A LOOK INSIDE",sub)
    p=page(interior,pages[0],140); p=p.resize((int(p.width*1330/p.height),1330)); shadowed(c,p,((W-p.width)//2,240)); c.save(f"{prefix}_2.jpg",quality=92)
    # 3 answer key
    c=Image.new("RGB",(W,H),NIGHT); banner(c,"FULL ANSWER KEYS","Every puzzle solved at the back")
    p=page(interior,pages[2],140); p=p.resize((int(p.width*1330/p.height),1330)); shadowed(c,p,((W-p.width)//2,240)); c.save(f"{prefix}_3.jpg",quality=92)
    # 4 what you get
    c=Image.new("RGB",(W,H),NIGHT); banner(c,"WHAT YOU GET"); d=ImageDraw.Draw(c); y=330
    for b in bullets:
        d.ellipse((260,y+14,290,y+44),fill=GOLD); d.text((330,y),b,font=BODY(56),fill=(255,255,255)); y+=130
    d.text((W//2,H-110),"Instant download  |  Print at home or school  |  NDCH Golden Studios",font=BODY(40),fill=GOLD,anchor="mm")
    c.save(f"{prefix}_4.jpg",quality=92)
make("kids",J("books","black-history-kids-vol1","BlackHistoryWordSearchKids_Vol1_Cover.pdf"),
     J("printables","Black History Word Search for Kids - 40 Puzzles.pdf"),[4,9,46],
     "BLACK HISTORY FOR KIDS","40 printable word searches, ages 8 to 12",
     ["40 word search puzzles (PDF, US Letter)","A \"Did you know?\" fact on every page","Easy 12 x 12 grids, no backwards words","Name line and word check boxes","Answer keys for every puzzle","OK to copy for your own classroom"])
make("adult",J("books","black-history-vol1","BlackHistoryWordSearch_Vol1_Cover_v2.pdf"),
     J("printables","Black History Word Search Large Print - 80 Puzzles.pdf"),[4,30,85],
     "BLACK HISTORY WORD SEARCH","80 large print printable puzzles",
     ["80 large print puzzles (PDF, US Letter)","Big 20 point letters on 15 x 15 grids","Inventors, leaders, music, HBCUs and more","No backwards words","Answer keys for every puzzle","Print one page or the whole book"])
print("ok")
