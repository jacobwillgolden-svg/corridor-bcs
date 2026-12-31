"""Makes the stand-ins for gold, silver and the brass weights, in frontend/src/metals/pictures/, and the list of them, manifest.json beside it.

    pip install bpy==5.3.1 pillow      # Blender as a Python module, for Python 3.13
    python tools/metal_pictures.py [names to make, such as weight-10g]

They are true to size: every length comes from the weight and the density. The camera is that of the hall's picture during a call (frontend/src/hall/pictures/dark-wide),
worked out from its lines: 1920 by 1080, a lens of 1343 pixels, 309 mm above the counter, looking 12.9 degrees down.

The finished renders replace the files one by one. Whatever has its own size or foot then gets its numbers in manifest.json, and no line of code changes."""

import json
import math
import random
import sys
import tempfile
from pathlib import Path

import bpy
import mathutils
from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "frontend/src/metals/pictures"
MANIFEST = ROOT / "frontend/src/metals/manifest.json"
FACE = str(ROOT / "design/fonts/Gloock.ttf")
WORK = Path(tempfile.mkdtemp())

LENS, HIGH, DOWN = 1343.0, 309.0, math.radians(12.9)
PAN = 25.0  # How high the pans hang above the counter, in mm.
LEFT, RIGHT = (894, 806), (1198, 806)  # The middle of each pan in the picture.
SHARP = 2  # Files hold so many pixels for one of the picture's.
DENSITY = {"gold": 0.01932, "silver": 0.01049, "brass": 0.0084}  # Grams in a cubic millimetre.
OUNCE = 31.1034768


# ---------- The place ----------

def on_plane(u: float, v: float, high: float) -> tuple[float, float]:
    """Where a point of the picture lies on a level plane so high above the counter."""
    x, y = (u - 960) / LENS, (v - 540) / LENS
    ahead, down = math.cos(DOWN) - y * math.sin(DOWN), math.sin(DOWN) + y * math.cos(DOWN)
    far = (HIGH - high) / down
    return x * far, ahead * far


def in_picture(point) -> tuple[float, float]:
    x, y, z = point
    down = HIGH - z
    deep = y * math.cos(DOWN) + down * math.sin(DOWN)
    return 960 + LENS * x / deep, 540 + LENS * (down * math.cos(DOWN) - y * math.sin(DOWN)) / deep


def clean() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    camera.data.sensor_width, camera.data.lens = 36, LENS / 1920 * 36
    camera.data.clip_start, camera.data.clip_end = 1, 20000
    camera.location, camera.rotation_euler = (0, 0, HIGH), (math.pi / 2 - DOWN, 0, 0)
    scene.collection.objects.link(camera)
    scene.camera = camera
    r = scene.render
    r.engine, r.film_transparent, r.use_border, r.use_crop_to_border = "CYCLES", True, True, True
    r.resolution_x, r.resolution_y, r.resolution_percentage = 1920, 1080, 100 * SHARP
    r.image_settings.file_format, r.image_settings.color_mode = "PNG", "RGBA"
    scene.view_settings.view_transform, scene.view_settings.look = "AgX", "AgX - Medium High Contrast"
    scene.cycles.samples, scene.cycles.use_denoising = 160, True
    scene.cycles.max_bounces = 6


def hall(sun: bool) -> None:
    """What the metal mirrors: the vault, the lamps in two rows, the window at the far end, and dark stone below. In the sun the window's own light besides."""
    world = bpy.data.worlds.new("hall")
    world.use_nodes = True
    wide, tall = 512, 256
    picture = bpy.data.images.new("hall", wide, tall, float_buffer=True)
    dots = []
    lamps = [(a, 7 + 3 * abs(i - 3)) for i in range(7) for a in (-26 - 14 * i, 40 + 14 * i)]
    for row in range(tall):
        up = (row + 0.5) / tall * 180 - 90
        for col in range(wide):
            side = (col + 0.5) / wide * 360 - 180  # 0 is ahead, into the hall.
            if up < 0:
                light = [0.17, 0.125, 0.06] if sun else [0.055, 0.046, 0.026]  # The marble in front of us, which the side of a weight mirrors.
            else:
                rise = up / 90
                light = [0.05 + 0.34 * rise**0.7, 0.035 + 0.225 * rise**0.7, 0.02 + 0.115 * rise**0.7]
                if abs(side - 7) < 11 and 3 < up < 17:
                    light = [3.6, 1.7, 0.55] if sun else [1.9, 0.86, 0.28]
                if 12 < up < 66 and abs(side) < 80:  # The vault, lit from the window: what a face that looks up mirrors to us.
                    glow = math.exp(-(((up - 33) / 12) ** 2 + ((side + 12) / 30) ** 2))
                    light = [one + glow * more for one, more in zip(light, (0.86, 0.6, 0.31) if sun else (0.62, 0.45, 0.27))]
                if 20 < up < 74 and 118 < abs(side) < 158:
                    light = [one + more for one, more in zip(light, (0.62, 0.45, 0.26))]
                for where, high in lamps:
                    if (side - where) ** 2 + (up - high) ** 2 < 5:
                        light = [7, 5.4, 3.4]
            dots += [*light, 1.0]
    picture.pixels = dots
    nodes, links = world.node_tree.nodes, world.node_tree.links
    image = nodes.new("ShaderNodeTexEnvironment")
    image.image = picture
    turn, where = nodes.new("ShaderNodeMapping"), nodes.new("ShaderNodeTexCoord")
    turn.inputs["Rotation"].default_value[2] = math.radians(-90)  # The middle of the map is straight ahead.
    links.new(where.outputs["Generated"], turn.inputs["Vector"])
    links.new(turn.outputs["Vector"], image.inputs["Vector"])
    links.new(image.outputs["Color"], nodes["Background"].inputs["Color"])
    nodes["Background"].inputs["Strength"].default_value = 0.9 if sun else 0.62
    bpy.context.scene.world = world
    if sun:
        lamp = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
        lamp.data.energy, lamp.data.color, lamp.data.angle = 1.7, (1, 0.7, 0.38), math.radians(2.2)
        # From the window at the far end, down on to the counter: shadows fall towards us and a little to the right.
        lamp.rotation_euler = mathutils.Vector((0.16, -1, -0.86)).to_track_quat("-Z", "Y").to_euler()
        bpy.context.scene.collection.objects.link(lamp)


def material(name: str, color, rough: float, metal: float = 1.0):
    one = bpy.data.materials.new(name)
    one.use_nodes = True
    shader = one.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Metallic"].default_value, shader.inputs["Roughness"].default_value = metal, rough
    return one


def metals() -> dict:
    return {
        "gold": material("gold", (1.0, 0.64, 0.155), 0.27), "silver": material("silver", (0.90, 0.88, 0.84), 0.27), "brass": material("brass", (0.86, 0.52, 0.15), 0.17), "dish": material("dish", (0.80, 0.42, 0.09), 0.34),
        "cut": material("cut", (0.035, 0.018, 0.006), 0.6, 0.0), "gold-cut": material("gold-cut", (0.10, 0.036, 0.004), 0.8, 0.0), "silver-cut": material("silver-cut", (0.030, 0.028, 0.025), 0.8, 0.0),
    }


# ---------- The things, their middle at 0, 0 and their foot at 0 ----------

def thing(name: str, points, faces, what, smooth: float = 40):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    mesh.validate()
    one = bpy.data.objects.new(name, mesh)
    mesh.materials.append(what)
    bpy.context.scene.collection.objects.link(one)
    bpy.context.view_layer.objects.active = one
    one.select_set(True)
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(smooth))
    one.select_set(False)
    return one


def lathe(name: str, outline, what, steps: int = 96):
    """Turned on a lathe: `outline` goes from the foot in the middle to the top in the middle, as radius and height."""
    points, faces = [], []
    for r, z in outline:
        points += [(r * math.cos(2 * math.pi * i / steps), r * math.sin(2 * math.pi * i / steps), z) for i in range(steps)]
    for k in range(len(outline) - 1):
        faces += [(k * steps + i, k * steps + (i + 1) % steps, (k + 1) * steps + (i + 1) % steps, (k + 1) * steps + i) for i in range(steps)]
    return thing(name, points, faces, what, 32)


def slab(name: str, length: float, width: float, high: float, what, taper: float = 1.0, corner: float = 0.12, edge: float = 0.1, dish: float = 0.0):
    """A bar with round corners. `taper`: how much smaller its top is than its foot. `dish`: how deep its face lies inside its rim."""
    points, faces, steps = [], [], 10
    def ring(scale: float, inset: float, z: float):
        l, w = length * scale / 2 - inset, width * scale / 2 - inset
        c = max(0.05, min(l, w) * 2 * corner)
        for k, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
            for i in range(steps + 1):
                a = math.pi / 2 * (k + i / steps)
                points.append((sx * (l - c) + c * math.cos(a), sy * (w - c) + c * math.sin(a), z))
    e = high * edge
    rings = [(1, e, 0), (1, 0, e), (taper, 0, high - e), (taper, e * 0.7, high)]
    if dish:
        rim = width * 0.055
        rings += [(taper, rim, high), (taper, rim + dish, high - dish)]
    for one in rings:
        ring(*one)
    n = 4 * (steps + 1)
    for k in range(len(rings) - 1):
        faces += [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for i in range(n)]
    faces += [tuple(range((len(rings) - 1) * n, len(rings) * n)), tuple(reversed(range(n)))]
    return thing(name, points, faces, what, 30)


def words(text: str, size: float, what, at=(0, 0, 0), around: float = 0.0, deep: float = 0.0, spread: float = 1.0, tall: float = 1.0):
    """Letters cut into a face that looks up, or round a cylinder of the radius `around`."""
    curve = bpy.data.curves.new("words", "FONT")
    curve.body, curve.size, curve.font = text, size, bpy.data.fonts.load(FACE, check_existing=True)
    curve.align_x, curve.align_y, curve.extrude, curve.space_character = "CENTER", "CENTER", deep, spread
    flat = bpy.data.objects.new("words", curve)
    bpy.context.scene.collection.objects.link(flat)
    mesh = bpy.data.meshes.new_from_object(flat.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(flat)
    one = bpy.data.objects.new("words", mesh)
    mesh.materials.clear()
    mesh.materials.append(what)
    if around:
        for vertex in mesh.vertices:
            x, y, z = vertex.co
            a, r = x / around, around + 0.02 + z
            vertex.co = (r * math.sin(a), -r * math.cos(a), at[2] + y)
    else:
        one.location, one.scale = at, (1, tall, 1)
    bpy.context.scene.collection.objects.link(one)
    return one


def weight(grams: float, stuff):
    r = (grams / DENSITY["brass"] / 8.5) ** (1 / 3)
    h, e = 2.35 * r, 0.07 * r
    outline = [(0, 0), (r - e, 0), (r, e), (r, h - e), (r - e, h), (0.46 * r, h + 0.03 * r), (0.27 * r, h + 0.12 * r), (0.24 * r, h + 0.27 * r)]
    outline += [((0.24 + 0.27 * math.sin(math.pi * t) ** 0.75) * r if t < 0.5 else 0.51 * math.sin(math.pi * t) ** 0.6 * r, h + (0.27 + 0.62 * t) * r) for t in [i / 14 for i in range(1, 14)]]
    outline += [(0, h + 0.89 * r)]
    made = [lathe("weight", outline, stuff["brass"])]
    if grams >= 5:
        made.append(words(f"{grams:g} g" if grams < 1000 else "1 kg", r * (0.82 if grams >= 100 else 0.98), stuff["cut"], (0, 0, h * 0.52), around=r))
    return made, (2 * r, 2 * r, h + 0.89 * r)


def plate(mg: int, stuff):
    thick = {500: 0.32, 200: 0.3, 100: 0.22, 50: 0.16, 20: 0.1, 10: 0.07, 5: 0.05, 2: 0.04, 1: 0.03}[mg]
    side = (mg / 1000 / DENSITY["brass"] / thick) ** 0.5
    fold, up = side * 0.26, side * 0.2  # One corner stands up, for the tweezers.
    s, t = side / 2, max(thick, 0.12)
    top = [(-s, -s), (s, -s), (s, s - fold), (s - fold, s), (-s, s)]
    points = [(x, y, 0) for x, y in top] + [(x, y, t) for x, y in top] + [(s - fold * 0.12, s - fold * 0.12, up), (s - fold * 0.12, s - fold * 0.12, up + t)]
    n = 5
    faces = [tuple(range(n, 2 * n)), tuple(reversed(range(n)))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)] + [(n + 2, 10, n + 3), (n + 3, 11, n + 2), (2, 10, 11, n + 2), (3, n + 3, 11, 10)]
    made = [thing("plate", points, faces, stuff["brass"], 20)]
    if mg >= 20:
        made.append(words(f"{mg}", side * 0.42, stuff["cut"], (-side * 0.04, -side * 0.05, t + 0.02)))
    for one in made:
        one.rotation_euler[2] = math.radians(11)
    return made, (side, side, up)


def bar(metal: str, grams: float, says: str, stuff):
    v = grams / DENSITY[metal]
    long = (v / (0.583 * 0.075) / 0.93) ** (1 / 3)
    wide, high = long * 0.583, long * 0.075
    made = [slab("bar", long, wide, high, stuff[metal], corner=0.1, edge=0.16, dish=high * 0.16)]
    face, cut = high - high * 0.16 + 0.02, stuff[f"{metal}-cut"]
    made.append(words(says, wide * 0.6, cut, (0, wide * 0.1, face), tall=1.25))
    made.append(words(f"FINE {metal.upper()}", wide * 0.135, cut, (0, -wide * 0.27, face), spread=1.12))
    for one in made:
        one.rotation_euler[2] = math.radians(9)
    return made, (long, wide, high)


def loaf(metal: str, grams: float, says: str, stuff):
    """Poured, and heavier: its sides lean, so that it left its mould."""
    v = grams / DENSITY[metal]
    long = (v / (0.6 * 0.235) / 0.84) ** (1 / 3)
    wide, high = long * 0.6, long * 0.235
    made = [slab("loaf", long, wide, high, stuff[metal], taper=0.86, corner=0.1, edge=0.09)]
    cut = stuff[f"{metal}-cut"]
    made.append(words(says, wide * 0.44, cut, (0, wide * 0.08, high + 0.02), tall=1.25))
    made.append(words(f"FINE {metal.upper()}", wide * 0.12, cut, (0, -wide * 0.22, high + 0.02), spread=1.12))
    for one in made:
        one.rotation_euler[2] = math.radians(9)
    return made, (long, wide, high)


def a_round(metal: str, grams: float, says: str, stuff):
    """A medal without a head, a crest or a country: its weight, and what it's made of."""
    v = grams / DENSITY[metal]
    r = (v / (math.pi * 0.165) / 0.95) ** (1 / 3)
    high = 0.165 * r
    e = high * 0.14
    outline = [(0, 0), (r - e, 0), (r, e), (r, high - e), (r - e, high), (r * 0.93, high), (r * 0.905, high - e * 1.3), (0, high - e * 1.3)]
    face, cut = high - e * 1.3 + 0.02, stuff[f"{metal}-cut"]
    made = [lathe("round", outline, stuff[metal], 128), words(says, r * (0.72 if len(says) < 5 else 0.5), cut, (0, r * 0.12, face), tall=1.3)]
    made.append(words(f"FINE {metal.upper()}", r * 0.17, cut, (0, -r * 0.42, face), spread=1.1))
    beads = [(r * 0.84 * math.cos(a), r * 0.84 * math.sin(a)) for a in [2 * math.pi * i / 64 for i in range(64)]]
    for x, y in beads:
        bpy.ops.mesh.primitive_uv_sphere_add(segments=8, ring_count=5, radius=r * 0.022, location=(x, y, face))
        bead = bpy.context.active_object
        bead.data.materials.append(stuff[metal])
        made.append(bead)
    for one in made:
        one.rotation_euler[2] = 0
    return made, (2 * r, 2 * r, high)


def grains(metal: str, grams: float, stuff):
    """Poured grains, as many as the weight takes. They fall one by one, and each comes to rest on the ones that lie there."""
    chance, left, lie = random.Random(f"{metal} {grams}"), grams, []
    while left > 0.004:
        r = min(chance.uniform(0.85, 1.25), (left / DENSITY[metal] * 3 / 4 / math.pi) ** (1 / 3))
        left -= 4 / 3 * math.pi * r**3 * DENSITY[metal]
        best = None
        heap = (grams / DENSITY[metal]) ** (1 / 3) * 0.95
        for _ in range(70):
            a, far = chance.uniform(0, 2 * math.pi), heap * chance.random() ** 0.5 * (1.35 if chance.random() < 0.12 else 1)
            x, y = far * math.cos(a), far * math.sin(a) * 0.9
            z = r
            for px, py, pz, pr in lie:
                flat = (px - x) ** 2 + (py - y) ** 2
                if flat < (pr + r) ** 2 * 0.86:
                    z = max(z, pz + math.sqrt((pr + r) ** 2 * 0.9 - flat))
            if best is None or z < best[2]:
                best = (x, y, z)
        lie.append((*best, r))
    made = []
    for x, y, z, r in lie:
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=r, location=(x, y, z))
        one = bpy.context.active_object
        one.scale = [chance.uniform(0.84, 1.14) for _ in range(3)]
        one.rotation_euler = [chance.uniform(0, 3) for _ in range(3)]
        for vertex in one.data.vertices:
            vertex.co *= 1 + 0.05 * math.sin(vertex.co.x * 5 / r + x) * math.cos(vertex.co.y * 4 / r + y)
        one.data.materials.append(stuff[metal])
        bpy.ops.object.shade_smooth()
        made.append(one)
    reach = 2 * max(math.hypot(x, y) + r for x, y, _, r in lie)
    return made, (reach, reach, max(z + r for _, _, z, r in lie))


def scan(worth: int):
    """A note of the page's own, laid flat again: its picture is slanted, as it lies on the counter."""
    year = 1918 if worth == 50 else 1890
    picture = Image.open(ROOT / f"frontend/src/hall/pictures/notes/usd-{worth}-{year}-back-sun.webp").convert("RGBA")
    top_left, top_right, bottom_right, bottom_left = (33, 2), (328, 10), (330, 54), (4, 68)  # All of them lie on the same spot. Below is its shadow.
    flat = picture.convert("RGB").transform((748, 316), Image.Transform.QUAD, (*top_left, *bottom_left, *bottom_right, *top_right), Image.Resampling.BICUBIC)
    path = WORK / f"note-{worth}.png"
    flat.save(path)
    return bpy.data.images.load(str(path))


def wad(worth: int, many: int, stuff):
    """Notes folded once, one in the other. Paper doesn't lie flat: at the open side they stand up a little."""
    long, wide, thick = 187 * 0.72, 79 * 0.72, 0.16
    paper = bpy.data.materials.new("paper")
    paper.use_nodes = True
    nodes, links = paper.node_tree.nodes, paper.node_tree.links
    image = nodes.new("ShaderNodeTexImage")
    image.image = scan(worth)
    links.new(image.outputs["Color"], nodes["Principled BSDF"].inputs["Base Color"])
    nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.85
    made, chance = [], random.Random(worth * 100 + many)
    for n in range(many):
        bend = 0.9 + thick * (n + 0.5)  # The radius of its fold. The outermost comes last.
        profile = []
        for i in range(15):
            t = i / 14
            profile.append((long / 4 - t * long / 2, thick * (many - 1 - n), t * 0.5 - 0.0))
        base = thick * (many - 1 - n)
        for i in range(1, 10):
            a = math.pi * i / 10
            profile.append((-long / 4 - bend * math.sin(a), base + bend * (1 - math.cos(a)), 0.5))
        for i in range(15):
            t = i / 14
            profile.append((-long / 4 + t * long / 2, base + 2 * bend + (0.8 + 0.05 * many + 0.3 * chance.random()) * t**2.2 * 1.4, 0.5 + t * 0.5))
        off, turn = chance.uniform(-0.7, 0.7), chance.uniform(-0.014, 0.014)
        points, faces = [], []
        for x, z, _ in profile:
            for y in (-wide / 2, wide / 2):
                points.append((x * math.cos(turn) - y * math.sin(turn), y * math.cos(turn) + x * math.sin(turn) + off, z))
        for i in range(len(profile) - 1):
            faces.append((2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2))
        mesh = bpy.data.meshes.new("note")
        mesh.from_pydata(points, [], faces)
        along = [0.0]
        for i in range(1, len(profile)):
            along.append(along[-1] + math.dist(profile[i][:2], profile[i - 1][:2]))
        layer = mesh.uv_layers.new(name="flat")
        for loop in mesh.loops:
            i, side = divmod(loop.vertex_index, 2)
            layer.data[loop.index].uv = (along[i] / along[-1], side)
        for face in mesh.polygons:
            face.use_smooth = True
        mesh.materials.append(paper)
        one = bpy.data.objects.new("note", mesh)
        bpy.context.scene.collection.objects.link(one)
        one.rotation_euler[2] = math.radians(-9)
        made.append(one)
    return made, (long / 2, wide, max(z for one in made for z in [v.co.z for v in one.data.vertices]))


def said(grams: float) -> str:
    return f"{grams:g}g".replace(".", "_")


THINGS = {}
for g in (1000, 500, 200, 100, 50, 20, 10, 5, 2, 1):
    THINGS[f"weight-{g}g"] = {"kind": "weight", "grams": g, "stands": "right pan", "make": lambda stuff, g=g: weight(g, stuff)}
for mg in (500, 200, 100, 50, 20, 10, 5, 2, 1):
    THINGS[f"plate-{mg}mg"] = {"kind": "weight", "grams": mg / 1000, "stands": "right pan", "make": lambda stuff, mg=mg: plate(mg, stuff)}
for of in ("gold", "silver"):
    for g in (100, 50, 20, 10, 5):
        THINGS[f"{of}-bar-{g}g"] = {"kind": "bar", "metal": of, "grams": g, "stamp": f"{g} g", "stands": "left pan, counter", "make": lambda stuff, of=of, g=g: bar(of, g, f"{g} g", stuff)}
    for part, stamp, name in ((1, "1 oz", "1oz"), (0.5, "1/2 oz", "1-2oz"), (0.25, "1/4 oz", "1-4oz"), (0.1, "1/10 oz", "1-10oz")):
        THINGS[f"{of}-round-{name}"] = {"kind": "round", "metal": of, "ounces": part, "stamp": stamp, "stands": "left pan, counter", "make": lambda stuff, of=of, p=part, s=stamp: a_round(of, p * OUNCE, s, stuff)}
    THINGS[f"{of}-loaf-10oz"] = {"kind": "loaf", "metal": of, "ounces": 10, "stamp": "10 oz", "stands": "left pan, counter", "make": lambda stuff, of=of: loaf(of, 10 * OUNCE, "10 oz", stuff)}
    for g in (0.2, 0.5, 1, 2, 3, 4, 5):
        THINGS[f"{of}-grains-{said(g)}"] = {"kind": "grains", "metal": of, "grams": g, "stands": "left pan, counter", "make": lambda stuff, of=of, g=g: grains(of, g, stuff)}
for worth, amounts in ((100, (1, 5, 14)), (50, (1, 5)), (20, (1, 5)), (10, (1, 5)), (1, (1, 5))):
    for many, called in zip(amounts, ("few", "some", "many")):
        THINGS[f"wad-{worth}-{called}"] = {"kind": "wad", "notes": many, "stands": "left pan", "make": lambda stuff, worth=worth, many=many: wad(worth, many, stuff)}


# ---------- The pictures ----------

def render(name: str, box) -> Image.Image:
    left, top, right, bottom = box
    r = bpy.context.scene.render
    r.border_min_x, r.border_max_x = left / 1920, right / 1920
    r.border_min_y, r.border_max_y = 1 - bottom / 1080, 1 - top / 1080
    r.filepath = str(WORK / f"{name}.png")
    bpy.ops.render.render(write_still=True)
    return Image.open(r.filepath).convert("RGBA")


GLEAM = {False: (1.05, 0.98, 0.60), True: (1.0, 0.91, 0.50)}  # Gold stays gold where the light is strong. The renderer's film would let it go white.


def golden(picture: Image.Image, sun: bool) -> Image.Image:
    *colors, alpha = picture.split()
    return Image.merge("RGBA", [band.point(lambda v, k=k: min(255, round(v * k))) for band, k in zip(colors, GLEAM[sun])] + [alpha])


def soft(shadow: Image.Image, edge: int) -> Image.Image:
    """A shadow ends by itself, and never at the edge of its picture. It throws none on the thing it belongs to."""
    fade = Image.new("L", shadow.size, 0)
    wide, tall = shadow.size
    fade.putdata([round(255 * min(1, min(x, wide - 1 - x, tall - 1 - y) / edge)) for y in range(tall) for x in range(wide)])
    return ImageChops.multiply(shadow, fade)


def save(picture: Image.Image, name: str, quality: int = 62) -> None:
    picture.save(OUT / f"{name}.avif", quality=quality, speed=2)
    picture.save(OUT / f"{name}.webp", quality=quality + 10, alpha_quality=70, method=6)


def make(name: str) -> dict:
    one = THINGS[name]
    listed = {key: value for key, value in one.items() if key != "make"}
    for sun in (False, True):
        clean()
        hall(sun)
        stuff = metals()
        middle = on_plane(*(RIGHT if one["kind"] == "weight" else LEFT), PAN)
        made, (long, wide, high) = one["make"](stuff)
        holder = bpy.data.objects.new("holder", None)
        bpy.context.scene.collection.objects.link(holder)
        for part in made:
            part.parent = holder
        holder.location = (*middle, PAN)
        bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=46, depth=1, location=(*middle, PAN - 0.5))
        dish = bpy.context.active_object
        dish.data.materials.append(stuff["dish"])
        dish.visible_camera = False
        # Room on all sides, and at the front for its shadow.
        half = max(long, wide) / 2 * (1.2 if one["kind"] == "wad" else 1.08)
        corners = [in_picture((middle[0] + x, middle[1] + y, PAN + z)) for x in (-half, half) for y in (-half, half) for z in (0, high * 1.02)]
        us, vs = [c[0] for c in corners], [c[1] for c in corners]
        box = [math.floor(min(us)) - 2, math.floor(min(vs)) - 2, math.ceil(max(us)) + 2, math.ceil(max(vs)) + 2]
        foot = in_picture((*middle, PAN))
        lit = "-sun" if sun else ""
        seen = render(name, box)
        save(golden(seen, sun) if one.get("metal") == "gold" else seen, name + lit)
        # Its shadow alone. In the sun it reaches as far to the front as the thing is high.
        room = 5 + round(high * 0.45)
        reach = [box[0] - room, box[1], box[2] + room + round(high * 0.45), box[3] + 6 + round(high * 1.35)]
        for part in made:
            part.visible_camera = False
        dish.visible_camera, dish.is_shadow_catcher = True, True
        dark = render(f"{name}-shadow", reach)
        only = Image.new("RGBA", dark.size, (52, 24, 6, 0) if sun else (18, 9, 3, 0))
        only.putalpha(soft(dark.getchannel("A"), SHARP * (3 + round(high * 0.35))))
        save(only.resize((max(1, only.width // 2), max(1, only.height // 2)), Image.Resampling.LANCZOS), f"{name}-shadow{lit}", 46)
        listed |= {
            "mm": [round(v, 2) for v in (long, wide, high)], "size": [box[2] - box[0], box[3] - box[1]], "foot": [round(foot[0] - box[0], 1), round(foot[1] - box[1], 1)],
            "shadow": {"size": [reach[2] - reach[0], reach[3] - reach[1]], "foot": [round(foot[0] - reach[0], 1), round(foot[1] - reach[1], 1)]},
        }
    return listed


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    wanted = sys.argv[1:] or list(THINGS)
    whole = json.loads(MANIFEST.read_text()) if MANIFEST.exists() else {"things": {}}
    for name in wanted:
        whole["things"][name] = make(name)
        print("made", name, whole["things"][name], flush=True)
    whole["things"] = {name: whole["things"][name] for name in THINGS if name in whole["things"]}
    MANIFEST.write_text("{\n" + f' "perMm": 1.97,\n "shown": {whole.get("shown", 1.2)},\n "things": {{\n' + ",\n".join(f"  {json.dumps(name)}: {json.dumps(one)}" for name, one in whole["things"].items()) + "\n }\n}\n", encoding="utf-8")
