"""Makes the pictures in frontend/src/stills/ out of the ones in design/break/: the cube, which a visitor sees until its scene is there or
in its place on a poor connection, and the bridge at the end of the page.

    python tools/stills.py

Needs numpy and Pillow 11.3 or later, which writes AVIF."""

from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
FROM, OUT = ROOT / "design/break", ROOT / "frontend/src/stills"
GROUND = (10, 13, 12)  # --ground in first.css.


def sized(picture: Image.Image, width: int) -> Image.Image:
    return picture.resize((width, round(picture.height * width / picture.width)), Image.Resampling.LANCZOS)


# The cube was painted with blue light. The hall's is amber: the same light, with red for blue. The night behind it becomes the page's ground.
blue = Image.open(FROM / "cubes.webp").convert("RGB")
red, green, night = blue.split()
corner = blue.getpixel((4, 4))
amber = Image.merge("RGB", [
    night.point([round(GROUND[0] + max(0, one - corner[2]) * (255 - GROUND[0]) / (255 - corner[2])) for one in range(256)]),
    green.point([round(GROUND[1] + max(0, one - corner[1]) * (246 - GROUND[1]) / (255 - corner[1])) for one in range(256)]),
    red.point([round(GROUND[2] + max(0, one - corner[0]) * (228 - GROUND[2]) / (255 - corner[0])) for one in range(256)]),
])
for name, width in (("phone", 780), ("wide", 1440)):
    picture = sized(amber, width)
    picture.save(OUT / f"cube-{name}.avif", quality=48, speed=2)
    picture.save(OUT / f"cube-{name}.webp", quality=68, method=6)

# The bridge was painted with blue light between its blocks. The same light in amber: on the bridge alone, and only where it's clearly blue.
# The night and the dunes stay as they are, and so does bridge.webp.
painted = np.asarray(Image.open(FROM / "bridge.webp").convert("RGB")).astype(float)
bridge = np.asarray(Image.open(FROM / "bridge-mask.webp").convert("L").resize(painted.shape[1::-1])) / 255
r, g, b = np.moveaxis(painted, -1, 0)
lit = np.clip((b - r - 14) / 40, 0, 1) * bridge
warm = np.stack([b, g * 0.78 + b * 0.22, r], axis=-1)
bridge_amber = Image.fromarray((painted + (warm - painted) * lit[..., None]).round().clip(0, 255).astype("uint8"))
bridge_amber.save(FROM / "bridge-amber.webp", quality=88, method=6)
sized(bridge_amber, 1200).save(OUT / "bridge.webp", quality=66, method=6)
