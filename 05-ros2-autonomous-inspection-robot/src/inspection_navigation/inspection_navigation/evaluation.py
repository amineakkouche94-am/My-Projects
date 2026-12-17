"""Evaluation helpers (ROS-free): robot footprint clearance against the true world boxes, scan geometry, PNG."""
from __future__ import annotations

import math
import struct
import zlib
from pathlib import Path

import numpy as np
import yaml

ROBOT_LENGTH = 0.42      # chassis, m
ROBOT_WIDTH = 0.40       # across the wheels, m


def world_boxes(world_yaml: str | Path, variant: str) -> list[tuple[float, float, float, float]]:
    """All boxes of a Gazebo world variant as (xmin, ymin, xmax, ymax), boundary walls included."""
    spec = yaml.safe_load(Path(world_yaml).read_text())
    w, h = spec['size']
    t = spec['wall_thickness']
    walls = [((w / 2, -t / 2), (w + 2 * t, t)), ((w / 2, h + t / 2), (w + 2 * t, t)),
             ((-t / 2, h / 2), (t, h)), ((w + t / 2, h / 2), (t, h))]
    items = [(tuple(b['center']), tuple(b['size'])) for b in spec['known'] + spec['variants'][variant]]
    return [(cx - sx / 2, cy - sy / 2, cx + sx / 2, cy + sy / 2) for (cx, cy), (sx, sy) in walls + items]


def footprint_points(x: float, y: float, yaw: float, n: int = 12) -> np.ndarray:
    """Points on the boundary of the rectangular footprint, shape (4n, 2)."""
    hl, hw = ROBOT_LENGTH / 2, ROBOT_WIDTH / 2
    t = np.linspace(-1.0, 1.0, n, endpoint=False)
    local = np.concatenate([np.stack([np.full(n, hl), t * hw], 1), np.stack([-t * hl, np.full(n, hw)], 1),
                            np.stack([np.full(n, -hl), -t * hw], 1), np.stack([t * hl, np.full(n, -hw)], 1)])
    c, s = math.cos(yaw), math.sin(yaw)
    return np.stack([x + c * local[:, 0] - s * local[:, 1], y + s * local[:, 0] + c * local[:, 1]], 1)


def clearance(x: float, y: float, yaw: float, boxes) -> float:
    """Smallest distance from the footprint boundary to any box (0.0 when touching or overlapping)."""
    pts = footprint_points(x, y, yaw)
    best = math.inf
    for x0, y0, x1, y1 in boxes:
        dx = np.maximum(np.maximum(x0 - pts[:, 0], 0.0), pts[:, 0] - x1)
        dy = np.maximum(np.maximum(y0 - pts[:, 1], 0.0), pts[:, 1] - y1)
        best = min(best, float(np.min(np.hypot(dx, dy))))
        # a box entirely inside the footprint would not touch the boundary points: check its centre
        cx, cy = (x0 + x1) / 2 - x, (y0 + y1) / 2 - y
        lx, ly = math.cos(yaw) * cx + math.sin(yaw) * cy, -math.sin(yaw) * cx + math.cos(yaw) * cy
        if abs(lx) <= ROBOT_LENGTH / 2 and abs(ly) <= ROBOT_WIDTH / 2:
            best = 0.0
    return best


def scan_points(ranges, angle_min: float, angle_inc: float, pose, sensor_xy=(0.08, 0.0),
                max_range: float = 8.0):
    """World coordinates of the valid returns of a scan taken at pose (x, y, yaw)."""
    r = np.asarray(ranges, dtype=float)
    a = angle_min + angle_inc * np.arange(r.size)
    ok = np.isfinite(r) & (r > 0.0) & (r < max_range - 0.05)
    x, y, yaw = pose
    sx = x + math.cos(yaw) * sensor_xy[0] - math.sin(yaw) * sensor_xy[1]
    sy = y + math.sin(yaw) * sensor_xy[0] + math.cos(yaw) * sensor_xy[1]
    return sx + r[ok] * np.cos(yaw + a[ok]), sy + r[ok] * np.sin(yaw + a[ok]), r[ok], a[ok]


def front_min(ranges, angle_min: float, angle_inc: float, half_angle: float = math.radians(40)) -> float:
    r = np.asarray(ranges, dtype=float)
    a = angle_min + angle_inc * np.arange(r.size)
    sel = (np.abs(np.arctan2(np.sin(a), np.cos(a))) <= half_angle) & np.isfinite(r) & (r > 0.0)
    return float(r[sel].min()) if sel.any() else math.inf


def write_png(path: str | Path, rgb: np.ndarray) -> None:
    """Minimal 8-bit RGB PNG writer (no image library needed)."""
    rgb = np.ascontiguousarray(rgb, dtype=np.uint8)
    h, w, _ = rgb.shape
    raw = b''.join(b'\x00' + rgb[j].tobytes() for j in range(h))

    def chunk(tag, data):
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xFFFFFFFF)
    png = (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
           + chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b''))
    Path(path).write_bytes(png)


def image_to_rgb(msg) -> np.ndarray | None:
    """sensor_msgs/Image (rgb8 / bgr8) to an RGB array."""
    if msg is None or msg.encoding not in ('rgb8', 'bgr8'):
        return None
    arr = np.frombuffer(bytes(msg.data), dtype=np.uint8).reshape(msg.height, msg.step)[:, :msg.width * 3]
    arr = arr.reshape(msg.height, msg.width, 3)
    return arr[:, :, ::-1] if msg.encoding == 'bgr8' else arr
