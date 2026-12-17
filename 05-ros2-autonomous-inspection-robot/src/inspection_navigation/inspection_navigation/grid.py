"""Occupancy grid: map loading, coordinate conversion, distance field and ray casting.

Convention: occ[j, i] is the cell whose centre is at x = ox + (i + 0.5) * res, y = oy + (j + 0.5) * res,
so row 0 is the lowest y (the PGM file stores the highest row first).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import yaml


def read_pgm(path: Path) -> np.ndarray:
    """Binary (P5) 8-bit PGM as an array in file order (first row = top of the image)."""
    data = Path(path).read_bytes()
    tokens, pos = [], 0
    while len(tokens) < 4:
        while data[pos:pos + 1].isspace():
            pos += 1
        if data[pos:pos + 1] == b'#':
            pos = data.index(b'\n', pos) + 1
            continue
        end = pos
        while not data[end:end + 1].isspace():
            end += 1
        tokens.append(data[pos:end])
        pos = end
    if tokens[0] != b'P5' or int(tokens[3]) > 255:
        raise ValueError(f'{path}: only 8-bit binary PGM (P5) is supported')
    width, height = int(tokens[1]), int(tokens[2])
    pixels = np.frombuffer(data, dtype=np.uint8, count=width * height, offset=pos + 1)
    return pixels.reshape(height, width)


class Grid:
    """Static occupancy grid with metric helpers."""

    def __init__(self, occ: np.ndarray, resolution: float, origin_x: float, origin_y: float):
        self.occ = np.asarray(occ, dtype=bool)
        self.res = float(resolution)
        self.ox, self.oy = float(origin_x), float(origin_y)
        self.ny, self.nx = self.occ.shape

    @classmethod
    def from_map_yaml(cls, path: str | Path) -> Grid:
        path = Path(path)
        meta = yaml.safe_load(path.read_text())
        img = read_pgm(path.parent / meta['image'])[::-1]          # row 0 = lowest y
        occupied = (255 - img.astype(float)) / 255.0 if not meta.get('negate', 0) else img / 255.0
        occ = occupied > meta.get('occupied_thresh', 0.65)
        return cls(occ, meta['resolution'], meta['origin'][0], meta['origin'][1])

    # ---- coordinates
    def world_to_cell(self, x, y):
        i = np.floor((np.asarray(x) - self.ox) / self.res).astype(int)
        j = np.floor((np.asarray(y) - self.oy) / self.res).astype(int)
        return i, j

    def cell_to_world(self, i, j):
        return self.ox + (np.asarray(i) + 0.5) * self.res, self.oy + (np.asarray(j) + 0.5) * self.res

    def in_bounds(self, i, j):
        return (i >= 0) & (i < self.nx) & (j >= 0) & (j < self.ny)

    def occupied_at(self, x, y) -> np.ndarray:
        """True for occupied cells and for points outside the map."""
        i, j = self.world_to_cell(x, y)
        inside = self.in_bounds(i, j)
        out = np.ones(np.shape(i), dtype=bool)
        out[inside] = self.occ[j[inside], i[inside]]
        return out


def distance_field(occ: np.ndarray, resolution: float, max_dist: float) -> np.ndarray:
    """Euclidean distance (m) from each cell centre to the nearest occupied cell centre, capped at max_dist.

    Exact up to the cap: the minimum over every offset inside the cap radius. Cost grows with the cap squared,
    which is fine for caps of a few tens of cells.
    """
    occ = np.asarray(occ, dtype=bool)
    ny, nx = occ.shape
    r = int(np.ceil(max_dist / resolution))
    best = np.full(occ.shape, max_dist, dtype=float)
    padded = np.zeros((ny + 2 * r, nx + 2 * r), dtype=bool)
    padded[r:r + ny, r:r + nx] = occ
    offsets = sorted(((dx * dx + dy * dy) ** 0.5, dx, dy)
                     for dx in range(-r, r + 1) for dy in range(-r, r + 1))
    for dist_cells, dx, dy in offsets:
        d = dist_cells * resolution
        if d >= max_dist:
            break
        shifted = padded[r + dy:r + dy + ny, r + dx:r + dx + nx]
        np.minimum(best, np.where(shifted, d, max_dist), out=best)
    return best


def raycast(grid: Grid, x: float, y: float, angles: np.ndarray, max_range: float,
            step: float | None = None) -> np.ndarray:
    """Range to the first occupied cell along each ray (max_range if none); used to simulate scans in tests."""
    step = step or grid.res / 2
    s = np.arange(0.0, max_range, step)
    xs = x + np.cos(angles)[:, None] * s[None, :]
    ys = y + np.sin(angles)[:, None] * s[None, :]
    hit = grid.occupied_at(xs, ys)
    first = np.where(hit.any(axis=1), hit.argmax(axis=1), len(s))
    return np.where(first < len(s), s[np.minimum(first, len(s) - 1)], max_range)
