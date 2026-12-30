"""Makes the hall's pictures for frontend/src/hall/pictures/ out of the renders:

    python tools/hall_pictures.py FOLDER

FOLDER holds first-wide.jpg and first-phone.jpg, and in layers/ the call's layers as PNG, with their places in layers.json.
Needs Pillow 11.3 or later, which writes AVIF."""

import json
import sys
from pathlib import Path

from PIL import Image

FROM = Path(sys.argv[1])
LAYERS = FROM / "layers"
FRONTEND = Path(__file__).resolve().parent.parent / "frontend/src"
OUT, SOFT = FRONTEND / "hall/pictures", FRONTEND / "stills"
PHONE = (660, 1880)  # What a phone can ever see of the call's picture, from left to right. As in src/hall/crop.ts.


def save(picture: Image.Image, name: str, avif: int, webp: int) -> None:
    picture.save(OUT / f"{name}.avif", quality=avif, speed=2)
    picture.save(OUT / f"{name}.webp", quality=webp, method=6)
    print(f"{name:12} {picture.width} x {picture.height}", *(f"{kind} {(OUT / f'{name}.{kind}').stat().st_size:,}" for kind in ("avif", "webp")))


def sized(picture: Image.Image, width: int) -> Image.Image:
    return picture.resize((width, round(picture.height * width / picture.width)), Image.Resampling.LANCZOS)


OUT.mkdir(exist_ok=True)
for name, width, quality in (("first-wide", 1600, 45), ("first-phone", 720, 39)):
    first = Image.open(FROM / f"{name}.jpg").convert("RGB")
    save(sized(first, width), name, quality, 62 if "wide" in name else 50)
    sized(first, 32).save(SOFT / f"soft-{name.split('-')[1]}.webp", quality=60, method=6)

for name in ("dark", "lit"):
    layer = Image.open(LAYERS / f"layer-{name}.png").convert("RGB")
    save(layer, f"{name}-wide", 44, 60)
    save(sized(layer.crop((PHONE[0], 0, PHONE[1], layer.height)), 976), f"{name}-phone", 42, 56)

places = json.loads((LAYERS / "layers.json").read_text())["files"]
for name in ("dollars", "rate", "pesos"):
    mask = Image.open(LAYERS / f"mask-{name}.png")
    # Every browser takes a mask as WebP. Half the size is enough: its edges are soft.
    mask.resize((mask.width // 2, mask.height // 2), Image.Resampling.LANCZOS).save(OUT / f"sun-{name}.webp", quality=1, alpha_quality=30, method=6)
    print(f"sun-{name:8} at {places[f'mask-{name}']['at']}", f"webp {(OUT / f'sun-{name}.webp').stat().st_size:,}")

# The old notes, each in the shade and in the sun. Where each comes from: design/notes.md.
NOTES = OUT / "notes"
NOTES.mkdir(exist_ok=True)
total = 0
for path in sorted(LAYERS.glob("*.png")):
    if path.stem.startswith(("layer", "mask", "usdt")):
        continue
    note = Image.open(path)
    note.save(NOTES / f"{path.stem}.avif", quality=50, speed=2)
    note.save(NOTES / f"{path.stem}.webp", quality=60, alpha_quality=60, method=6)
    total += (NOTES / f"{path.stem}.avif").stat().st_size
print(f"{len(list(NOTES.glob('*.avif')))} pictures of notes, {total:,} bytes together as AVIF")
