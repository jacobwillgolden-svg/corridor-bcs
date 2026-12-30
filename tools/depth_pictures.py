"""Takes the hall's pictures apart for the scene (frontend/src/scene/): the telephone, its receiver and its cord, the tube, and what lies behind them.

    python tools/depth_pictures.py [--look FOLDER]

It reads the finished pictures in frontend/src/hall/pictures/, so it needs no renders. Run it again whenever one of them has changed: the scene's
own test (frontend/test/scene.test.ts) says so. The outlines below are traced by hand. They hold as long as the cameras and the telephone stay where they
are. Needs Pillow 11.3 or later, and numpy.

For each picture it writes a mask for each thing, which the page uses to cut the thing out of the picture that it has already, and a patch: the hall
as it would look behind them, only as far as it can come into sight."""

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HALL = Path(__file__).resolve().parent.parent / "frontend/src/hall/pictures"
OUT = HALL.parent.parent / "scene/pictures"
LOOK = Path(sys.argv[sys.argv.index("--look") + 1]) if "--look" in sys.argv else None


def smooth(points, closed=True, steps=8):
    """A curve through the points (Catmull-Rom)."""
    points = np.array(points, float)
    n, out = len(points), []
    for i in range(n if closed else n - 1):
        p = [points[(i + k) % n] if closed else points[min(max(i + k, 0), n - 1)] for k in (-1, 0, 1, 2)]
        for t in np.linspace(0, 1, steps, endpoint=False):
            out.append(0.5 * (2 * p[1] + (p[2] - p[0]) * t + (2 * p[0] - 5 * p[1] + 4 * p[2] - p[3]) * t**2 + (3 * p[1] - 3 * p[2] + p[3] - p[0]) * t**3))
    return [tuple(point) for point in out]


class Sheet:
    """A picture, and things traced on an enlarged part of it: `at` is that part's corner, `zoom` its size."""

    def __init__(self, name, at, zoom, wide):
        self.name, self.at, self.zoom, self.wide = name, at, zoom, wide  # `wide`: how wide the whole picture is in the page's own measure.
        self.path = HALL / f"{name}.webp"
        self.rgb = np.asarray(Image.open(self.path).convert("RGB"), float)
        self.height, self.width = self.rgb.shape[:2]

    def zone(self, at, zoom):
        """Another enlarged part of the same picture."""
        return Sheet(self.name, at, zoom, self.wide)

    def egg(self, x, y, rx, ry):
        return self.shape([(x + rx * np.cos(a), y + ry * np.sin(a)) for a in np.linspace(0, 2 * np.pi, 20, endpoint=False)])

    def place(self, points):
        return [((x / self.zoom + self.at[0]), (y / self.zoom + self.at[1])) for x, y in points]

    def shape(self, points, curve=True):
        big = Image.new("L", (self.width * 3, self.height * 3))
        ImageDraw.Draw(big).polygon([(x * 3, y * 3) for x, y in self.place(smooth(points) if curve else points)], fill=255)
        return np.asarray(big.resize((self.width, self.height), Image.Resampling.BOX), float) / 255

    def line(self, points, thick):
        big = Image.new("L", (self.width * 3, self.height * 3))
        draw = ImageDraw.Draw(big)
        r = thick / self.zoom * 1.5
        for x, y in self.place(smooth(points, closed=False, steps=24)):
            draw.ellipse([x * 3 - r, y * 3 - r, x * 3 + r, y * 3 + r], fill=255)
        return np.asarray(big.resize((self.width, self.height), Image.Resampling.BOX), float) / 255

    def ball(self, x, y, r):
        return self.shape([(x + r * np.cos(a), y + r * np.sin(a)) for a in np.linspace(0, 2 * np.pi, 16, endpoint=False)])

    def red(self, low=22, high=46):
        """How much a spot is of the telephone's red."""
        r, g, b = self.rgb[..., 0], self.rgb[..., 1], self.rgb[..., 2]
        return np.clip((r - 1.45 * np.maximum(g, b) - low + 12) / (high - low), 0, 1)


def grow(mask, r):
    """Wider by r pixels, or narrower if r is below zero."""
    if not r:
        return mask
    image = Image.fromarray((mask * 255).astype("uint8"))
    size = 2 * abs(r) + 1
    return np.asarray(image.filter(ImageFilter.MaxFilter(size) if r > 0 else ImageFilter.MinFilter(size)), float) / 255


def soft(mask, r):
    return np.asarray(Image.fromarray((np.clip(mask, 0, 1) * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(r)), float) / 255


def straight(out, rgb, hole, where):
    """Fills it along lines, from what is on both sides."""
    for x in np.where((where > 0.5).any(0))[0]:
        rows = np.where(hole[:, x] >= 0.02)[0]
        for run in np.split(rows, np.where(np.diff(rows) > 1)[0] + 1):
            if not len(run) or not (where[run, x] > 0.5).any() or run[0] < 3 or run[-1] > out.shape[0] - 4:
                continue
            before, after = rgb[run[0] - 3 : run[0], x].mean(0), rgb[run[-1] + 1 : run[-1] + 4, x].mean(0)
            t = ((run - run[0] + 1) / (len(run) + 1))[:, None]
            t = t * t * (3 - 2 * t)
            part = where[run, x][:, None]
            out[run, x] = out[run, x] * (1 - part) + (before * (1 - t) + after * t) * part


def behind(rgb, hole, down=None, across=None):
    """Fills the hole from its edges inwards. Where `down` is set, from straight above and below: behind the receiver stand upright things. Where `across`
    is, from the left and the right: the tiles of the floor lie that way."""
    known, out = hole < 0.02, rgb.copy()
    levels, h, w = [], *known.shape
    color, weight = rgb * known[..., None], known.astype(float)
    while min(h, w) > 2:  # Smaller and smaller, so that far edges reach the middle,
        levels.append((color, weight))
        h, w = (h + 1) // 2, (w + 1) // 2
        pad = lambda a: np.pad(a, [(0, a.shape[0] % 2), (0, a.shape[1] % 2)] + [(0, 0)] * (a.ndim - 2))
        c, k = pad(color), pad(weight)
        c = c[::2, ::2] + c[1::2, ::2] + c[::2, 1::2] + c[1::2, 1::2]
        k = k[::2, ::2] + k[1::2, ::2] + k[::2, 1::2] + k[1::2, 1::2]
        full = np.maximum(k, 1e-6)
        color, weight = c / full[..., None] * np.minimum(k, 1)[..., None], np.minimum(k, 1)
    filled = color / np.maximum(weight, 1e-6)[..., None]
    for color, weight in reversed(levels):  # and back up, with what is known on each size.
        shape = weight.shape
        up = np.stack([np.asarray(Image.fromarray(filled[..., i].astype("float32")).resize((shape[1], shape[0]), Image.Resampling.BILINEAR)) for i in range(3)], -1)
        filled = color + up * (1 - weight[..., None])
    out[~known] = filled[~known]
    if across is not None:
        turned = lambda a: np.swapaxes(a, 0, 1)
        straight(turned(out), turned(rgb), turned(hole), turned(across))
    if down is not None:
        straight(out, rgb, hole, down)
    return out


places = {"from": {}, "at": {}, "telephone": {}}


def box(mask, pad=2):
    ys, xs = np.where(mask > 0.004)
    h, w = mask.shape
    return max(0, int(xs.min()) - pad) // 2 * 2, max(0, int(ys.min()) - pad) // 2 * 2, min(w, int(xs.max()) + 1 + pad), min(h, int(ys.max()) + 1 + pad)


def note(sheet, name, at):
    """Where it goes, in the measure of the whole picture: 1920 wide, and 720 for a phone's first screen."""
    k = sheet.wide / sheet.width
    places["at"][name] = [round(v * k, 2) for v in (at[0], at[1], at[2] - at[0], at[3] - at[1])]


def cut(sheet, name, mask, half=True):
    """A mask to cut a thing out of the picture with. At half its size it's as good: the page draws it soft."""
    at = box(mask)
    part = Image.fromarray((np.clip(mask, 0, 1) * 255).astype("uint8")).crop(at)
    if half:
        part = part.resize((part.width // 2, part.height // 2), Image.Resampling.BOX)
    image = Image.merge("RGBA", [Image.new("L", part.size, 0)] * 3 + [part])
    image.save(OUT / f"{name}.webp", quality=1, alpha_quality=70, method=6)
    note(sheet, name, at)


def paint(sheet, name, rgb, alpha, quality=52):
    at = box(alpha)
    image = Image.fromarray(np.dstack([np.clip(rgb, 0, 255), np.clip(alpha, 0, 1) * 255]).astype("uint8"), "RGBA").crop(at)
    image.save(OUT / f"{name}.webp", quality=quality + 8, alpha_quality=70, method=6)  # With soft edges as small as AVIF, and every browser takes it.
    note(sheet, name, at)


def look(sheet, name, rgb, *masks):
    if not LOOK:
        return
    LOOK.mkdir(parents=True, exist_ok=True)
    out = rgb.copy()
    for mask, color in zip(masks, ((0, 255, 120), (80, 160, 255), (255, 230, 0), (255, 0, 255))):
        edge = np.clip(grow(mask, 1) - grow(mask, -1), 0, 1)[..., None]
        out = out * (1 - edge * 0.8) + np.array(color) * edge * 0.8
    Image.fromarray(np.clip(out, 0, 255).astype("uint8")).save(LOOK / f"{name}.jpg", quality=90)


def telephone(sheet, prefix, *, points, receiver, prongs, body, cord, cord_thick, counter, beside=None, held=None, stands_on=True, reach=9):
    """`points`: the middle of the dial, both ends of its foot, the middle of each cup of the receiver, and where the cord begins and ends.
    `beside`: what else stands on the counter. `held`: what is in front of the receiver. `stands_on`: the counter goes with them. Where it doesn't, it's a
    layer of its own, and what stands beside is too."""
    k = sheet.wide / sheet.width
    places["from"][sheet.path.name] = hashlib.sha256(sheet.path.read_bytes()).hexdigest()[:16]
    places["telephone"][prefix] = {name: [round(x * k, 1), round(y * k, 1)] for name, (x, y) in zip(points, sheet.place(points.values()))}
    either = lambda ones: np.maximum.reduce([sheet.shape(one) if isinstance(one, list) else sheet.ball(*one) for one in ones])
    red, traced = sheet.red(), sheet.shape(receiver)
    # The traced line may be off by a pixel or two. Near it the red decides.
    hand = np.maximum(grow(traced, -3), np.minimum(grow(traced, 1), np.maximum(red, grow(traced, -1) * 0.6)))
    stands = np.maximum(either(prongs), sheet.shape(body))
    wire = np.minimum(sheet.line(cord, cord_thick), np.clip(red * 1.6, 0, 1))
    wire = np.maximum(wire, soft(grow(wire, 1), 0.6) * 0.9) * (1 - np.clip(hand * 1.2, 0, 1)) * (1 - np.clip(grow(sheet.shape(body), -2) * 1.2, 0, 1))
    other = np.zeros_like(red) if beside is None else beside
    near = grow(stands, 1)
    if stands_on:
        near = np.maximum(near, other)
        near[counter:] = 1
    # What nobody sees any more once these are on their own, so the hall has to be there.
    hole = np.maximum.reduce([grow(traced, 3), grow(stands, 6), grow((wire > 0.05).astype(float), 2), grow(other, 2)])
    rgb = sheet.rgb.copy()
    rgb[counter - 3 :] = rgb[counter - 7 : counter - 3].mean(0)  # The hall goes on under the counter's edge, for a few lines.
    hole[counter:] = hole[counter - 9 : counter - 3].max(0)
    lies = np.maximum(grow(stands, 6), grow((wire > 0.05).astype(float), 2))
    lies[: round(sheet.height * 0.42 if stands_on else 0)] = 0
    filled = behind(rgb, hole, down=grow(traced, 3), across=soft(lies, 1.5))
    seen = np.clip(soft(grow(hole, 1), 0.8) - grow(stands, -reach * 3) - grow(other, -reach), 0, 1)
    if not stands_on:  # What stands on it is taken off the counter too. Its marble is there again when it moves by a hair.
        below = np.maximum(grow(stands, 3), np.maximum(grow((wire > 0.05).astype(float), 2), grow(other, 2)))
        below[:counter] = 0
        marble = behind(sheet.rgb, below)
        ring = np.clip(soft(grow(below, 1), 0.8) - grow(stands, -reach) - grow(other, -reach), 0, 1)
        ring[:counter] = 0
        paint(sheet, f"{prefix}-marble", marble, ring)
    # The hall goes on a little under the counter all along, or its edge would be seen twice when the counter moves down.
    seen[counter - 3 : counter + 16] = np.maximum(seen[counter - 3 : counter + 16], 1)
    seen[counter + 16 :] = 0
    paint(sheet, f"{prefix}-behind", filled, seen)
    cut(sheet, f"{prefix}-near", near)
    if not stands_on:
        cut(sheet, f"{prefix}-beside", other)
    cut(sheet, f"{prefix}-cord", wire, half=False)
    whole = sheet.rgb.copy()
    if held:  # They leave marks on the receiver. It gets its own red there.
        marks = grow(np.minimum(either(held), grow(traced, 2)), 2)
        for y in np.where((marks > 0.05).any(1))[0]:
            xs = np.where(marks[y] > 0.05)[0]
            for run in np.split(xs, np.where(np.diff(xs) > 1)[0] + 1):
                left, right = whole[y, max(0, run[0] - 5) : run[0]].mean(0), whole[y, run[-1] + 1 : run[-1] + 6].mean(0)
                t = ((run - run[0] + 1) / (len(run) + 1))[:, None]
                whole[y, run] = left * (1 - t) + right * t
        hand = np.maximum(hand, np.minimum(marks, traced))
        cut(sheet, f"{prefix}-prongs", either(held), half=False)
    paint(sheet, f"{prefix}-receiver", whole, hand, quality=58)
    look(sheet, f"{prefix}-traced", sheet.rgb, hand, near, wire, other)
    if LOOK:
        over = sheet.rgb.copy()
        for picture, part in [(filled, seen)] + ([] if stands_on else [(marble, ring)]):
            over = over * (1 - part[..., None]) + picture * part[..., None]
        Image.fromarray(np.clip(over, 0, 255).astype("uint8")).save(LOOK / f"{prefix}-behind.jpg", quality=90)


def column(sheet, glass, collars, gates):
    """A tube: its glass with what is seen through it, its collars, and the gates with their lenses."""
    flat = [sheet.shape(glass, curve=False)] + [sheet.shape(one) for one in collars]
    for band, lens in gates:
        flat += [sheet.shape(band, curve=False), sheet.egg(*lens)]
    return np.maximum.reduce(flat)


def tube_first(sheet):
    low = lambda points, by: [(x, y + by) for x, y in points]
    return column(
        sheet, [(90, -10), (90, 4110), (395, 4110), (395, -10)],
        [
            [(65, 240), (80, 120), (130, 50), (220, 8), (320, -2), (400, 30), (422, 110), (405, 220), (380, 260), (300, 310), (210, 326), (130, 316), (100, 292), (84, 286)],
            [(68, 1330), (80, 1260), (140, 1215), (250, 1187), (340, 1187), (400, 1215), (420, 1270), (412, 1345), (340, 1395), (220, 1423), (130, 1416), (85, 1396)],
            low([(65, 580), (110, 545), (230, 517), (340, 514), (410, 540), (419, 600), (420, 640), (240, 670), (100, 670), (72, 640)], 1600),
        ],
        [
            (low([(47, 760), (60, 720), (240, 677), (300, 655), (300, 877), (150, 880), (55, 850), (47, 810)], 1600), (360, 2338, 121, 132)),
            (low([(47, 1225), (70, 1200), (240, 1180), (300, 1148), (300, 1342), (60, 1328)], 1600), (360, 2838, 121, 132)),
            (low([(48, 1545), (240, 1527), (300, 1505), (300, 1657), (60, 1652)], 1600), (360, 3185, 121, 132)),
            (low([(43, 285), (60, 269), (240, 264), (290, 245), (290, 402), (60, 388)], 3200), (357, 3534, 123, 131)),
            (low([(43, 595), (240, 613), (290, 575), (290, 742), (60, 727)], 3200), (357, 3880, 123, 130)),
            (low([(95, 889), (442, 889), (446, 1010), (98, 1010)], 3200), (270, 4100, 60, 8)),
        ],
    )


def tube_call(sheet):
    low = lambda points: [(x, y + 1480) for x, y in points]
    return column(
        sheet, [(485, -10), (478, 210), (455, 350), (432, 650), (405, 1080), (378, 1280), (355, 1480), (333, 1710), (310, 1930), (290, 2150), (280, 2340), (630, 2340), (642, 2230), (692, 1810), (732, 1400), (782, 1080), (832, 700), (882, 350), (897, 200), (909, -10)],
        [
            [(445, 225), (480, 221), (700, 211), (900, 214), (913, 235), (911, 320), (890, 331), (700, 343), (520, 345), (440, 336), (436, 300)],
            low([(58, 1250), (100, 1205), (190, 1180), (400, 1200), (640, 1240), (700, 1268), (746, 1318), (743, 1360), (690, 1401), (560, 1422), (450, 1424), (330, 1407), (200, 1372), (110, 1322), (61, 1280)]),
        ],
        [
            ([(394, 460), (440, 444), (650, 438), (690, 400), (690, 640), (560, 612), (391, 611)], (799, 518, 162, 171)),
            ([(338, 1115), (560, 1103), (640, 1060), (640, 1300), (430, 1272), (328, 1256), (324, 1200)], (720, 1205, 151, 162)),
            (low([(293, 50), (340, 41), (560, 38), (600, 30), (600, 300), (420, 227), (284, 206), (284, 120)]), (668, 1652, 146, 155)),
            (low([(253, 450), (330, 434), (520, 431), (560, 445), (560, 715), (420, 652), (249, 606), (244, 540)]), (615, 2078, 148, 149)),
            (low([(218, 850), (260, 834), (330, 878), (480, 900), (500, 870), (500, 1120), (300, 1012), (209, 972), (206, 900)]), (567, 2480, 143, 144)),
            (low([(250, 1000), (500, 1000), (500, 1110), (250, 1110)]), (567, 2480, 140, 142)),
            (low([(189, 1085), (260, 1068), (620, 1068), (650, 1110), (642, 1250), (640, 1340), (188, 1330)]), (567, 2480, 140, 142)),
        ],
    )


OUT.mkdir(parents=True, exist_ok=True)

wide = Sheet("first-wide", (850, 430), 2, 1920)
LEFT_PRONG = [(617, 196), (617, 215), (624, 262), (632, 292), (652, 312), (678, 322), (672, 345), (658, 366), (728, 366), (716, 340), (712, 306), (698, 290), (680, 289), (664, 290), (652, 268), (646, 235), (646, 200), (632, 190)]
RIGHT_PRONG = [(1101, 192), (1103, 235), (1096, 268), (1086, 290), (1060, 306), (1046, 318), (1044, 345), (1030, 366), (1106, 366), (1096, 340), (1092, 322), (1112, 308), (1126, 285), (1133, 240), (1134, 195), (1118, 188)]
telephone(
    wide, "wide",
    points={"dial": (843, 675), "foot": (330, 900), "toe": (1440, 900), "left": (425, 360), "right": (1370, 365), "plug": (1440, 436), "socket": (1375, 797)},
    receiver=[(320, 374), (323, 397), (346, 415), (400, 432), (465, 446), (512, 446), (523, 432), (524, 380), (524, 335), (514, 308), (512, 300), (545, 279), (600, 264), (680, 251), (760, 247), (850, 246), (960, 248), (1050, 253), (1130, 262), (1200, 276), (1245, 294), (1276, 310), (1262, 335), (1256, 380), (1257, 420), (1256, 452), (1285, 461), (1345, 455), (1420, 440), (1470, 422), (1488, 402), (1486, 378), (1475, 366), (1460, 322), (1435, 287), (1400, 268), (1368, 270), (1348, 250), (1300, 226), (1240, 205), (1180, 191), (1100, 181), (1000, 175), (900, 173), (780, 175), (680, 181), (610, 191), (560, 204), (500, 226), (455, 252), (428, 276), (400, 268), (370, 285), (346, 315), (332, 348)],
    prongs=[LEFT_PRONG, (630, 193, 18), RIGHT_PRONG, (1117, 190, 20)],
    held=[LEFT_PRONG, (630, 193, 18), RIGHT_PRONG, (1117, 190, 20)],
    body=[(588, 374), (600, 363), (700, 361), (880, 359), (1060, 361), (1160, 364), (1172, 376), (1166, 402), (1168, 470), (1180, 530), (1205, 600), (1240, 660), (1290, 730), (1350, 800), (1400, 850), (1438, 905), (1400, 1000), (1000, 1000), (400, 950), (328, 880), (370, 820), (420, 782), (480, 712), (530, 640), (570, 560), (590, 480), (597, 415)],
    cord=[(1438, 436), (1445, 470), (1465, 515), (1486, 560), (1500, 610), (1510, 660), (1508, 705), (1490, 745), (1460, 770), (1420, 787), (1385, 797), (1362, 795)], cord_thick=78,
    counter=825,
)

phone = Sheet("first-phone", (130, 780), 2.5, 720)
P_LEFT = [(322, 128), (328, 175), (336, 205), (352, 226), (382, 243), (386, 262), (374, 292), (436, 292), (426, 262), (424, 236), (400, 232), (376, 226), (356, 205), (350, 170), (352, 128), (336, 118)]
P_RIGHT = [(748, 126), (752, 175), (742, 205), (722, 224), (712, 238), (718, 262), (704, 292), (770, 292), (762, 262), (760, 246), (778, 224), (786, 200), (784, 170), (780, 126), (764, 116)]
telephone(
    phone, "tall",
    points={"dial": (476, 580), "foot": (40, 765), "toe": (1032, 740), "left": (172, 284), "right": (1000, 290), "plug": (1050, 350), "socket": (1003, 690)},
    receiver=[(76, 295), (80, 318), (105, 336), (150, 350), (200, 361), (242, 363), (260, 350), (262, 310), (262, 270), (252, 240), (248, 232), (290, 212), (345, 197), (420, 189), (520, 184), (620, 184), (720, 188), (800, 195), (850, 206), (890, 222), (914, 236), (904, 262), (900, 300), (903, 335), (900, 352), (915, 372), (950, 374), (1010, 362), (1070, 346), (1096, 328), (1102, 308), (1092, 280), (1075, 240), (1050, 215), (1020, 206), (992, 206), (975, 190), (930, 162), (880, 142), (820, 128), (750, 120), (650, 114), (550, 113), (450, 117), (360, 126), (290, 140), (230, 160), (190, 182), (168, 204), (140, 208), (112, 228), (92, 262)],
    prongs=[P_LEFT, (337, 130, 17), P_RIGHT, (764, 128, 17)],
    held=[P_LEFT, (337, 130, 17), P_RIGHT, (764, 128, 17)],
    body=[(306, 296), (316, 288), (420, 285), (560, 283), (700, 286), (820, 288), (832, 298), (828, 330), (826, 400), (840, 460), (870, 530), (915, 600), (970, 660), (1015, 695), (1032, 740), (1000, 850), (600, 860), (100, 820), (40, 765), (60, 735), (120, 690), (180, 620), (240, 540), (285, 460), (306, 390), (310, 330)],
    cord=[(1048, 350), (1064, 385), (1086, 430), (1106, 480), (1124, 530), (1140, 580), (1136, 625), (1112, 660), (1075, 680), (1030, 690), (995, 690)], cord_thick=74,
    counter=1050,
    beside=tube_first(phone.zone((570, 0), 4)),
)

call = Sheet("dark-wide", (1030, 200), 3, 1920)
telephone(
    call, "call",
    points={"dial": (556, 1266), "foot": (105, 1395), "toe": (1088, 1400), "left": (150, 195), "right": (980, 612), "plug": (1010, 710), "socket": (1060, 1288)},
    receiver=[(45, 200), (50, 226), (75, 262), (120, 286), (160, 300), (200, 304), (228, 290), (240, 250), (252, 215), (258, 184), (275, 176), (330, 181), (400, 199), (480, 227), (560, 263), (640, 304), (720, 353), (790, 403), (850, 451), (895, 496), (922, 532), (905, 560), (885, 590), (872, 625), (872, 652), (890, 677), (925, 696), (975, 706), (1030, 705), (1070, 691), (1090, 665), (1093, 630), (1088, 580), (1070, 540), (1042, 514), (1030, 490), (1000, 440), (950, 389), (880, 334), (800, 284), (720, 244), (640, 204), (560, 164), (480, 129), (400, 104), (320, 88), (250, 84), (190, 91), (140, 91), (100, 110), (70, 140), (55, 165)],
    prongs=[(427, 736, 17), [(413, 742), (415, 800), (416, 850), (441, 856), (441, 800), (441, 742)], (385, 774, 20), [(371, 780), (376, 830), (387, 865), (415, 884), (423, 905), (424, 918), (474, 918), (471, 880), (473, 860), (455, 842), (440, 848), (415, 856), (405, 838), (400, 780)], (858, 758, 19), [(845, 770), (841, 830), (832, 880), (852, 890), (862, 850), (871, 770)], (837, 798, 19), [(822, 805), (820, 850), (800, 862), (778, 872), (776, 895), (778, 932), (826, 936), (826, 905), (840, 895), (848, 860), (853, 805)]],
    body=[(343, 940), (351, 917), (375, 895), (420, 882), (470, 879), (600, 881), (740, 883), (830, 894), (875, 911), (896, 935), (891, 970), (883, 1010), (896, 1070), (921, 1130), (961, 1190), (1011, 1250), (1051, 1300), (1079, 1350), (1089, 1400), (1081, 1440), (1062, 1475), (1000, 1525), (900, 1556), (750, 1562), (600, 1555), (400, 1527), (250, 1496), (150, 1462), (108, 1425), (103, 1395), (109, 1360), (139, 1320), (189, 1270), (239, 1215), (279, 1150), (314, 1080), (338, 1000), (348, 965)],
    cord=[(1008, 712), (1030, 745), (1052, 795), (1082, 840), (1114, 885), (1140, 935), (1160, 990), (1176, 1050), (1184, 1110), (1194, 1170), (1193, 1230), (1172, 1270), (1135, 1290), (1090, 1292), (1050, 1288)], cord_thick=84,
    counter=611, beside=tube_call(call.zone((1490, 0), 4)), stands_on=False,
)

# The lens of each gate, as an egg in the whole picture: its middle, its two halves and how it leans. The shutters swing inside it (src/scene/Way.tsx).
tube = json.loads((HALL.parent / "places.json").read_text())["at"]
places["lenses"] = []
for i in range(1, 6):
    glass = np.asarray(Image.open(HALL / f"tube/gate-{i}.webp").convert("RGBA"), float)
    ys, xs = np.where((glass[..., 0] > 205) & (glass[..., 1] > 160) & (glass[..., 2] > 110) & (glass[..., 3] > 200))
    near = np.hypot(xs - np.median(xs), ys - np.median(ys)) < 40
    xs, ys = xs[near], ys[near]
    (small, large), turns = np.linalg.eigh(np.cov(np.stack([xs, ys])))
    lean = (np.degrees(np.arctan2(turns[1, 0], turns[0, 0])) + 90) % 180 - 90
    left, top, *_ = tube[f"gate-{i}"]
    places["lenses"].append([round(float(v), 1) for v in (left + xs.mean() + 0.5, top + ys.mean() + 0.5, 2 * small**0.5 + 0.6, 2 * large**0.5 + 0.6, lean)])
(OUT.parent / "places.json").write_text(json.dumps(places) + "\n", encoding="utf-8", newline="\n")
for path in sorted(OUT.iterdir()):
    print(f"{path.name:24} {path.stat().st_size:7,}")
