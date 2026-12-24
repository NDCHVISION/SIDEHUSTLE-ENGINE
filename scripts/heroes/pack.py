"""Pack rendered PNG frames into assets/heroes as small WebP files: python scripts/heroes/pack.py /tmp/h"""
import sys
from pathlib import Path

from PIL import Image

src, dst = Path(sys.argv[1]), Path(__file__).resolve().parents[2] / "assets" / "heroes"
for d in sorted(p for p in src.iterdir() if (p / "026.png").exists()):
    out = dst / d.name
    out.mkdir(parents=True, exist_ok=True)
    for f in sorted(d.glob("*.png")):
        Image.open(f).convert("RGBA").resize((640, 640), Image.LANCZOS).save(out / f"{int(f.stem):02d}.webp", quality=84, method=6)
    print(d.name, sum(x.stat().st_size for x in out.iterdir()) // 1024, "KB")
