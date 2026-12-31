"""Makes the pictures of the cube in frontend/src/stills/, which stand in its place with less motion, on a poor line, without WebGL and on
a device that is too slow for it. (The arch at the end of the page: tools/bridge_pictures.py.)

    python tools/stills.py

design/break/cube-closed-wide.webp and -phone.webp are photographs of the scene itself (frontend/src/cube), once it has closed: the box .five
without its words, in a window of 1440 x 900 and of 390 x 844, at twice the size. After a change of frontend/src/light.json take them again.

Needs Pillow 11.3 or later, which writes AVIF."""

from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
FROM, OUT = ROOT / "design/break", ROOT / "frontend/src/stills"

for name, width in (("phone", 780), ("wide", 1440)):
    whole = Image.open(FROM / f"cube-closed-{name}.webp").convert("RGB")
    picture = whole.resize((width, round(whole.height * width / whole.width)), Image.Resampling.LANCZOS)
    picture.save(OUT / f"cube-{name}.avif", quality=48, speed=2)
    picture.save(OUT / f"cube-{name}.webp", quality=68, method=6)
