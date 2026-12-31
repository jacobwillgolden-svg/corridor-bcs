"""Makes the hall's pictures for frontend/src/hall/pictures/ out of the renders:

    python tools/hall_pictures.py FOLDER

FOLDER holds first-wide.jpg (2880 px wide or more) and first-phone.jpg (1290), and in layers/ the call's layers as PNG, with their places in layers.json.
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
for name, width, quality, large, low in (("first-wide", 1760, 45, 2880, 40), ("first-phone", 720, 33, 1290, 36)):
    first = Image.open(FROM / f"{name}.jpg").convert("RGB")
    save(sized(first, width), name, quality, 62 if "wide" in name else 44)
    # For a screen that shows two or three dots where others show one (src/hall/first.ts).
    sized(first, large).save(OUT / f"{name}-large.avif", quality=low, speed=2)
    print(f"{name}-large {(OUT / f'{name}-large.avif').stat().st_size:,}")
    sized(first, 32).save(SOFT / f"soft-{name.split('-')[1]}.webp", quality=60, method=6)

# In layers/ too: the clocks' pendulums. Their cases are part of the pictures, and src/hall/Clocks.tsx draws the hands.
clocks = json.loads((LAYERS / "layers.json").read_text())["points"]["clocks"]
(OUT / "clocks").mkdir(exist_ok=True)
for path in sorted(LAYERS.glob("pendulum-*-*.png")):
    Image.open(path).save(OUT / "clocks" / f"{path.stem}.webp", quality=70, alpha_quality=70, method=6)
(FRONTEND / "hall/clocks.json").write_text(json.dumps(clocks) + "\n", encoding="utf-8", newline="\n")

for name in ("dark", "lit"):
    layer = Image.open(LAYERS / f"layer-{name}.png").convert("RGB")
    save(layer, f"{name}-wide", 44, 60)
    save(sized(layer.crop((PHONE[0], 0, PHONE[1], layer.height)), 976), f"{name}-phone", 42, 56)

listed = json.loads((LAYERS / "layers.json").read_text())
places, points = listed["files"], listed["points"]
for name in ("dollars", "rate", "pesos"):
    mask = Image.open(LAYERS / f"mask-{name}.png")
    # Every browser takes a mask as WebP. Half the size is enough: its edges are soft.
    mask.resize((mask.width // 2, mask.height // 2), Image.Resampling.LANCZOS).save(OUT / f"sun-{name}.webp", quality=1, alpha_quality=30, method=6)
    print(f"sun-{name:8} at {places[f'mask-{name}']['at']}", f"webp {(OUT / f'sun-{name}.webp').stat().st_size:,}")

NAMES = {"capsule": "capsule-usdt"}
UNUSED = ("pan-left-gold", "pan-left-silver", "weights-small", "capsule-gold", "capsule-silver")  # Nothing in the page shows them.


def cut_outs(folder: str, wanted) -> None:
    """Pictures of single things, on nothing, each at the size it has in the whole picture."""
    out = OUT / folder
    out.mkdir(exist_ok=True)
    total = 0
    for path in sorted(LAYERS.glob("*.png")):
        if not wanted(path.stem) or path.stem.startswith(UNUSED):
            continue
        thing, name = Image.open(path), NAMES.get(path.stem, path.stem)
        thing.save(out / f"{name}.avif", quality=50, speed=2)
        thing.save(out / f"{name}.webp", quality=60, alpha_quality=60, method=6)
        total += (out / f"{name}.avif").stat().st_size
    print(f"{folder}: {len(list(out.glob('*.avif')))} pictures, {total:,} bytes together as AVIF")


TUBE = ("gate", "capsule", "tube")
BALANCE = ("stand", "beam", "pan-left", "pan-right", "coin", "weights")
cut_outs("tube", lambda name: name.startswith(TUBE))
cut_outs("balance", lambda name: name.startswith(BALANCE))
# Where they go, for src/hall/Tube.tsx and Balance.tsx: other renders need no other code.
(FRONTEND / "hall/places.json").write_text(json.dumps({
    "at": {NAMES.get(name, name): one["at"] for name, one in sorted(places.items()) if (name.startswith(TUBE + BALANCE) or name.endswith("-right")) and not name.endswith("-sun") and not name.startswith(UNUSED)},
    "gates": [y for _, y in points["gates"]],
    "way": points["capsule_up"],  # x, y, turn, size and how much of the way is done, from the foot of the tube to its end.
    "drawn": points["capsule_waits_at"],  # Where on it the capsule was when its picture was made.
    "pivot": points["beam_pivot"],
    "hooks": points["beam_hooks"],
}) + "\n", encoding="utf-8", newline="\n")
# The old notes, each in the shade and in the sun. Where each comes from: design/notes.md.
cut_outs("notes", lambda name: name[:4] in {"usd-", "ars-", "aud-", "brl-", "cad-", "chf-", "cop-", "eur-", "gbp-", "idr-", "inr-", "jpy-", "php-", "pln-", "uah-"})
