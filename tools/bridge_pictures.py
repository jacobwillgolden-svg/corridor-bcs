"""Makes the arch at the end of the page out of design/break/bridge.webp, which was painted with blue light under a navy sky: the same picture
under the hall's green-black, with another light between its eleven blocks, and the blocks cut apart, for sections/arch.ts to move.

    python tools/bridge_pictures.py            the light that frontend/src/light.json names
    python tools/bridge_pictures.py green      another one, which is written there too: "amber" or "green"

Needs numpy and Pillow."""

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
FROM, OUT = ROOT / "design/break", ROOT / "frontend/src/stills"
WIDE, HIGH = 1792, 1008
BAND = (140, 240, 1740, 718)  # Where the arch is, with room to move: left, top, right, bottom.

# The corners of each block as they lie in the picture: the front from its upper left corner round to its lower left one, then the upper left
# corner of the side that glows, and what else shows: the far corner of the top, or the two far corners of the underside.
BLOCKS = [
    dict(front=[(237, 570), (361, 498), (419, 625), (297, 700)], side=(174, 547), top=(295, 478)),
    dict(front=[(405, 481), (529, 421), (571, 544), (451, 607)], side=(345, 461), top=(466, 405)),
    dict(front=[(569, 406), (686, 365), (717, 486), (602, 531)], side=(513, 397), top=(631, 358)),
    dict(front=[(721, 358), (833, 334), (853, 455), (742, 482)], side=(671, 353), top=(790, 329)),
    dict(front=[(867, 324), (977, 319), (988, 440), (882, 447)], side=(828, 332), under=[(851, 458), (964, 444)]),
    dict(front=[(1010, 321), (1114, 330), (1113, 446), (1008, 440)], side=(974, 328), under=[(964, 447), (1070, 455)]),
    dict(front=[(1150, 333), (1249, 352), (1236, 468), (1139, 450)], side=(1112, 340), under=[(1091, 456), (1190, 475)]),
    dict(front=[(1283, 360), (1375, 389), (1352, 502), (1261, 472)], side=(1244, 364), under=[(1209, 478), (1301, 508)]),
    dict(front=[(1407, 400), (1495, 441), (1465, 551), (1375, 510)], side=(1368, 403), under=[(1321, 513), (1408, 555)]),
    dict(front=[(1526, 456), (1606, 502), (1569, 609), (1487, 560)], side=(1486, 456), under=[(1426, 561), (1508, 612)]),
    dict(front=[(1634, 520), (1703, 577), (1655, 680), (1589, 622)], side=(1594, 517), under=[(1521, 616), (1592, 676)]),
]
# Where the light stands between two blocks.
JOINTS = [(400, 543), (562, 480), (713, 429), (855, 399), (991, 387), (1124, 394), (1251, 417), (1371, 458), (1482, 509), (1590, 571)]


def smooth(low, high, x):
    t = np.clip((x - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def ramp(t, stops):
    at, colors = [s for s, _ in stops], np.array([c for _, c in stops], float)
    return np.stack([np.interp(t, at, colors[:, i]) for i in range(3)], axis=-1)


# Night, shade and paper, by how bright a place is. No blue is left in any of them.
STONE = [(0, (5, 9, 7)), (12, (9, 15, 12)), (30, (18, 28, 23)), (60, (47, 59, 50)), (110, (101, 109, 98)), (170, (172, 174, 161)), (255, (250, 247, 235))]
# The light, from where it dies away to its core, and what it gives to the things around it.
LIGHTS = {
    "amber": ([(0, (44, 26, 10)), (0.3, (142, 78, 22)), (0.55, (222, 140, 48)), (0.78, (250, 198, 112)), (1, (255, 243, 212))], (0.95, 0.56, 0.20)),
    "green": ([(0, (12, 40, 26)), (0.3, (32, 98, 62)), (0.55, (84, 164, 112)), (0.78, (172, 224, 178)), (1, (242, 253, 234))], (0.36, 0.80, 0.50)),
}
SETTING = ROOT / "frontend/src/light.json"
if len(sys.argv) > 1:
    SETTING.write_text(json.dumps({"glow": sys.argv[1]}) + "\n", encoding="utf8")
LIGHT, GIVES = LIGHTS[json.loads(SETTING.read_text(encoding="utf8"))["glow"]]


def load(name):
    return np.asarray(Image.open(FROM / name).convert("RGB")).astype(float)


mask = np.asarray(Image.open(FROM / "bridge-mask.webp").convert("L").resize((WIDE, HIGH))).astype(float) / 255
depth = np.asarray(Image.open(FROM / "bridge-depth.webp").convert("L")).astype(float) / 255
ground = np.asarray(Image.fromarray((depth[: HIGH // 2] * 255).astype("uint8")).resize((WIDE, HIGH), Image.Resampling.BICUBIC)).astype(float) / 255
ground = smooth(0.1, 0.34, ground)
ys, xs = np.mgrid[0:HIGH, 0:WIDE].astype(float)


def pool(reach):
    """How much of the joints' light arrives at each place."""
    return sum(1 / (1 + ((xs - x) ** 2 + (ys - y) ** 2) / reach**2) ** 2 for x, y in JOINTS)


NEAR, FAR = np.clip(pool(46), 0, 1), np.clip(pool(150), 0, 1.5)


def recolored(picture, on_blocks):
    r, g, b = np.moveaxis(picture, -1, 0)
    bright = 0.3 * r + 0.52 * g + 0.18 * b
    out = ramp(bright, STONE)
    if on_blocks:
        lit = smooth(12, 62, b - r) * mask
        strength = np.clip(0.62 * b / 255 + 0.38 * g / 255 + 0.12 * r / 255 - 0.08, 0, 1)
        out += (ramp(strength, LIGHT) - out) * lit[..., None]
    # What the joints light up: the gravel below them, the blocks beside them, and a breath of the mist.
    tone = bright / 255
    glow = np.array(GIVES)
    out += (255 * tone * FAR * 0.62 * ground * (1 - mask * on_blocks))[..., None] * glow
    out += (30 * FAR * (1 - ground) * (1 - mask * on_blocks))[..., None] * glow * 0.55
    if on_blocks:
        out += (255 * tone * NEAR * 0.5 * mask * (1 - smooth(12, 62, b - r)))[..., None] * glow
    return out.clip(0, 255)


flat = recolored(load("bridge.webp"), 1)
back = recolored(load("bridge-back.webp"), 0)
picture = Image.fromarray(flat.round().astype("uint8"))
picture.save(FROM / "bridge-lit.webp", quality=86, method=6)
picture.resize((1200, 675), Image.Resampling.LANCZOS).save(OUT / "bridge.webp", quality=66, method=6)


def outline(block):
    a, b, c, d = block["front"]
    side = block["side"]
    if "top" in block:
        return [side, block["top"], b, c, d, (side[0] + d[0] - a[0], side[1] + d[1] - a[1])]
    left, far = block["under"]
    return [side, a, b, c, far, left]


def drawn(points, grow=0.0):
    """The shape, soft at its edge as the picture is."""
    big = Image.new("L", (WIDE * 2, HIGH * 2))
    ImageDraw.Draw(big).polygon([(x * 2 + 1, y * 2 + 1) for x, y in points], fill=255)
    if grow:
        big = big.filter(ImageFilter.MaxFilter(int(grow) * 2 + 1))
    return np.asarray(big.resize((WIDE, HIGH), Image.Resampling.BOX)).astype(float) / 255


shapes = [drawn(outline(block), 2) for block in BLOCKS]
left, top, right, bottom = BAND
# What was painted over behind the blocks is soft. So it is only taken where a block is, and right up to it where it stands in the gravel.
wider = np.asarray(Image.fromarray((mask * 255).astype("uint8")).filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.GaussianBlur(1))).astype(float) / 255
gravel = smooth(0.35, 0.6, ground) * smooth(560, 600, ys)
behind = np.maximum(wider * (1 - gravel), mask * 0.999)[..., None]
rows = [np.dstack([flat + (back - flat) * behind, np.full((HIGH, WIDE), 255.0)])]
layers = [np.zeros((HIGH, WIDE, 4)), np.zeros((HIGH, WIDE, 4))]
for i, shape in enumerate(shapes):
    before = shapes[i - 1] if i else np.zeros_like(shape)
    own = shape * np.where(before > 0, 1, mask)  # Where the block to its left lies over it, the mask says nothing about this one.
    (bx, by), (cx, cy) = BLOCKS[i]["front"][1:3]  # To the right of its front stands the next one's light.
    own = own * (1 - smooth(-1, 1, ((xs - bx) * (cy - by) - (ys - by) * (cx - bx)) / np.hypot(cx - bx, cy - by)))
    color = flat.copy()
    if i:
        # What lies under its neighbour isn't in the picture. It goes on there as if the neighbour's edge were a mirror.
        (bx, by), (cx, cy) = BLOCKS[i - 1]["front"][1:3]
        length = np.hypot(cx - bx, cy - by)
        nx, ny = (cy - by) / length, -(cx - bx) / length  # Points to the right, out of the neighbour.
        out = (xs - bx) * nx + (ys - by) * ny
        inside = out < 3.5
        mx = (xs + (7 - 2 * out) * nx).round().clip(0, WIDE - 1).astype(int)
        my = (ys + (7 - 2 * out) * ny).round().clip(0, HIGH - 1).astype(int)
        color = np.where(inside[..., None], flat[my, mx], flat)
        own = own * smooth(-44, -40, out)
    layer = layers[i % 2]
    keep = own > layer[..., 3] / 255
    layer[keep, :3], layer[keep, 3] = color[keep], own[keep] * 255
for layer in layers:
    # Colours run on a little past the edge, so that no dark seam is drawn with it.
    some = layer[..., 3] > 200
    image = Image.fromarray((layer[..., :3] * some[..., None]).astype("uint8"))
    weight = Image.fromarray((some * 255).astype("uint8"))
    for radius in (2, 5, 9):
        blurred = np.asarray(image.filter(ImageFilter.GaussianBlur(radius))).astype(float)
        much = np.asarray(weight.filter(ImageFilter.GaussianBlur(radius))).astype(float) / 255
        fill = ~some & (much > 0.03)
        layer[fill, :3] = (blurred[fill] / much[fill][:, None]).clip(0, 255)
        some = some | fill
        image, weight = Image.fromarray((layer[..., :3] * some[..., None]).astype("uint8")), Image.fromarray((some * 255).astype("uint8"))
    rows.append(layer)
pieces = np.concatenate([row[top:bottom, left:right] for row in rows])
Image.fromarray(pieces.round().clip(0, 255).astype("uint8"), "RGBA").save(FROM / "bridge-blocks.webp", quality=84, method=6, alpha_quality=90)

# What arch.ts needs of each block: its middle, and its three visible sides as planes, z = a + b x + c y round that middle. A block is a cube seen
# from far away, so the three edges that meet in its front corner say how it is turned.
shape = []
for block in BLOCKS:
    a, b, _, d = [np.array(p, float) for p in block["front"]]
    edges = np.array([b - a, d - a, np.array(block["side"], float) - a]).T  # Two rows, x and y, and one column for each edge.
    u, s, v = np.linalg.svd(edges, full_matrices=True)
    size = s.mean()
    turned = u @ np.eye(2, 3) @ v
    deep = np.cross(turned[0], turned[1])
    if deep[2] > 0:
        deep = -deep  # The side runs away from us.
    z = deep * size
    corners = np.array(outline(block), float)
    middle = (a + b + d + np.array(block["front"][2], float)) / 4 * 0.7 + corners.mean(0) * 0.3
    planes = []
    pairs = [(0, 1), (1, 2)] + ([(0, 2)] if "top" in block else [])
    for m, n in pairs:
        slope = np.linalg.solve(np.array([edges[:, m], edges[:, n]]), np.array([z[m], z[n]]))
        planes.append([round(float(one), 4) for one in (np.dot(middle - a, slope), *slope)])
    if "under" in block:  # The underside starts at the front's lower edge.
        slope = np.linalg.solve(np.array([edges[:, 0], edges[:, 2]]), np.array([z[0], z[2]]))
        planes.append([round(float(one), 4) for one in (z[1] + np.dot(middle - d, slope), *slope)])
    x0, y0 = corners.min(0) - 8
    x1, y1 = corners.max(0) + 8
    shape.append(dict(middle=[round(float(one), 1) for one in middle], box=[int(x0), int(y0), int(x1), int(y1)], sides=planes))
(ROOT / "frontend/src/sections/arch.json").write_text(json.dumps(dict(wide=WIDE, high=HIGH, band=BAND, joints=JOINTS, blocks=shape), separators=(",", ":")) + "\n", encoding="utf8")
for block in shape:
    print(block)
for name in ("bridge-lit.webp", "bridge-blocks.webp"):
    print(name, (FROM / name).stat().st_size)
