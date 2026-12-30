"""Draws the marble below the hall: frontend/src/sections/marble.svg, the counter's gold and grey veins as plain shapes.

    pip install numpy contourpy
    python tools/veins.py

A vein is the line where a slow, twisted noise passes through zero. A second noise says how thick it is there, so it swells, thins and ends."""

from pathlib import Path

import numpy as np
from contourpy import contour_generator

OUT = Path(__file__).resolve().parents[1] / "frontend/src/sections/marble.svg"
WIDTH, HEIGHT, CELL = 1600, 1000, 4


def noise(rng, x, y, size, octaves=4, rough=0.5):
    """Smooth random hills, `size` px from one to the next, with smaller ones on them."""
    total, loud = np.zeros_like(x), 1.0
    for _ in range(octaves):
        grid = rng.standard_normal((64, 64))
        u, v = (x / size) % 63, (y / size) % 63
        i, j = u.astype(int), v.astype(int)
        s, t = u - i, v - j
        s, t = s * s * (3 - 2 * s), t * t * (3 - 2 * t)
        total += loud * ((grid[j, i] * (1 - s) + grid[j, i + 1] * s) * (1 - t) + (grid[j + 1, i] * (1 - s) + grid[j + 1, i + 1] * s) * t)
        size, loud = size / 2.1, loud * rough
    return total


def simple(points, off):
    """The same line with fewer points: none is farther from it than `off` (Ramer, Douglas and Peucker)."""
    keep, todo = {0, len(points) - 1}, [(0, len(points) - 1)]
    while todo:
        a, b = todo.pop()
        if b - a < 2:
            continue
        way = points[b] - points[a]
        between = points[a + 1 : b] - points[a]
        far = np.abs(way[0] * between[:, 1] - way[1] * between[:, 0]) / np.hypot(*way) if np.hypot(*way) > 1e-6 else np.hypot(*between.T)
        at = int(far.argmax())
        if far[at] > off:
            keep.add(a + 1 + at)
            todo += [(a, a + 1 + at), (a + 1 + at, b)]
    return points[sorted(keep)]


def veins(seed, size, twist, widths, cover, off, shortest, flat=1.0, rough=0.62):
    """One path for each of `widths`. A line goes from one to the next where it swells or thins."""
    rng = np.random.default_rng(seed)
    x, y = np.meshgrid(np.arange(-CELL, WIDTH + 2 * CELL, CELL, dtype=float), np.arange(-CELL, HEIGHT + 2 * CELL, CELL, dtype=float))
    a, b = noise(rng, x, y, size * 0.8, 3), noise(rng, x, y, size * 0.8, 3)
    u, v = x * 0.92 + y * 0.38, (y * 0.92 - x * 0.38) * flat  # They run a little uphill.
    hills = noise(rng, u + 400 + a * twist, v + 700 + b * twist, size, 5, rough)
    swell = noise(rng, x, y, size * 0.55, 3)
    paths = [[] for _ in widths]
    for line in contour_generator(x=x, y=y, z=hills).lines(0.0):
        line = simple(line, off)
        if np.hypot(*np.diff(line, axis=0).T).sum() < shortest:
            continue
        i, j = (np.clip((line[:, k] + CELL) / CELL, 0, n - 1).astype(int) for k, n in ((0, x.shape[1]), (1, x.shape[0])))
        thick = np.floor((swell[j, i] - cover) * 1.6 * len(widths) / 2).astype(int).clip(-1, len(widths) - 1)  # -1: it's gone.
        line, now = np.round(line).astype(int), -1
        for n in range(1, len(line)):
            if thick[n] < 0:
                now = -1
                continue
            step = line[n] - line[n - 1]
            if not step.any():
                continue
            if thick[n] != now:
                now = thick[n]
                paths[now].append(f"M{line[n - 1][0]} {line[n - 1][1]}")
                paths[now].append("l")
            else:
                paths[now].append(" ")
            paths[now].append(f"{step[0]} {step[1]}".replace(" -", "-"))
    return "".join(
        f'<path stroke-width="{width}" d="{"".join(path).replace(" -", "-")}"/>' for width, path in zip(widths, paths) if path
    )


gold = veins(29, 400, 260, (0.5, 0.8, 1.3, 2.1), -0.5, 0.8, 150, 1.5)
fine = veins(41, 260, 190, (0.4, 0.7), 0.4, 0.9, 110, 1.6)
grey = veins(8, 480, 300, (2, 4, 8, 14), -0.4, 1.8, 200, 1.6)
OUT.write_text(
    f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" preserveAspectRatio="xMidYMid slice" fill="none" stroke-linecap="round" stroke-linejoin="round">'
    f'<filter id="soft"><feGaussianBlur stdDeviation="3.5"/></filter><g stroke="#6d8f7d" opacity=".34" filter="url(#soft)">{grey}</g>'
    f'<g stroke="#c48b40" opacity=".7">{gold}{fine}</g></svg>'
)
print(len(gold), len(fine), len(grey), OUT.stat().st_size)
