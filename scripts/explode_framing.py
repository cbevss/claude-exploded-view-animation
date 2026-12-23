#!/usr/bin/env python3
"""Exact perspective framing and box visibility maths. Pure Python. Library for fit_camera.py.

World is Z up. Azimuth 0 looks along +Y (Blender front view), positive azimuth moves the camera
towards +X. Elevation is the camera's height angle above the horizontal.
"""
from __future__ import annotations

import math

from explode_core import PlanError, hull


def basis(azimuth: float, elevation: float):
    """(right, up, forward) unit vectors for a camera looking at a target, angles in degrees."""
    a, e = math.radians(azimuth), math.radians(elevation)
    right = (math.cos(a), math.sin(a), 0.0)
    forward = (-math.cos(e) * math.sin(a), math.cos(e) * math.cos(a), -math.sin(e))
    up = (right[1] * forward[2] - right[2] * forward[1],
          right[2] * forward[0] - right[0] * forward[2],
          right[0] * forward[1] - right[1] * forward[0])
    return right, up, forward


def half_tangents(lens: float, sensor: float, width: int, height: int) -> tuple[float, float]:
    """(tan half horizontal FOV, tan half vertical FOV) for Blender's sensor_fit AUTO, square pixels.

    AUTO applies the sensor size to whichever image side is longer.
    """
    if min(lens, sensor, width, height) <= 0:
        raise PlanError("lens, sensor, width and height must be positive")
    long_tan = sensor / (2 * lens)
    longest = max(width, height)
    return long_tan * width / longest, long_tan * height / longest


def corners(boxes):
    return [(b[i], b[j], b[k]) for b in boxes for i in (0, 3) for j in (1, 4) for k in (2, 5)]


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def fit(points, axes, tan_h: float, tan_v: float, margin: float = 0.08):
    """Closest camera (position, depth to the world-origin plane) that keeps every point inside the margin.

    For camera-space coordinates (x, y, z) a point is inside when |x - px| <= (z + d) * th, so the
    smallest distance is d = (max(x - z*th) - min(x + z*th)) / (2*th), taken per screen axis.
    """
    if not points or not 0 <= margin < 0.5:
        raise PlanError("fit needs points and a margin in [0, 0.5)")
    right, up, forward = axes
    th, tv = tan_h * (1 - 2 * margin), tan_v * (1 - 2 * margin)
    cam = [(_dot(p, right), _dot(p, up), _dot(p, forward)) for p in points]
    ranges, needed = [], []
    for index, tan in ((0, th), (1, tv)):
        high = max(c[index] - c[2] * tan for c in cam)
        low = min(c[index] + c[2] * tan for c in cam)
        ranges.append((high, low, tan))
        needed.append((high - low) / (2 * tan))
    distance = max(needed)
    pan = [((high - distance * tan) + (low + distance * tan)) / 2 for high, low, tan in ranges]
    position = tuple(pan[0] * right[i] + pan[1] * up[i] - distance * forward[i] for i in range(3))
    return position, distance


def distance_to_target(points, target, axes, tan_h, tan_v, margin: float = 0.08) -> float:
    """Smallest camera-to-target distance that frames every point when the camera aims at `target`."""
    right, up, forward = axes
    th, tv = tan_h * (1 - 2 * margin), tan_v * (1 - 2 * margin)
    best = 0.0
    for p in points:
        q = (p[0] - target[0], p[1] - target[1], p[2] - target[2])
        z = _dot(q, forward)
        best = max(best, abs(_dot(q, right)) / th - z, abs(_dot(q, up)) / tv - z)
    return best


def project(point, position, axes, tan_h, tan_v) -> tuple[float, float, float]:
    """Normalised frame coordinates (0..1, origin bottom left) and depth, like world_to_camera_view."""
    right, up, forward = axes
    q = (point[0] - position[0], point[1] - position[1], point[2] - position[2])
    z = _dot(q, forward)
    if z <= 0:
        raise PlanError("point is behind the camera")
    return 0.5 + _dot(q, right) / (2 * z * tan_h), 0.5 + _dot(q, up) / (2 * z * tan_v), z


def _index(j: int, n: int, loop: bool) -> int:
    return j % n if loop else min(n - 1, max(0, j))


def envelope(values, window: int, loop: bool = False):
    """Smooth a per-frame distance without ever dropping below it: max filter, then mean filter.

    With `loop` the windows wrap, so the last frame leads into the first without a jump.
    """
    n = len(values)
    if window <= 0 or n == 0:
        return list(values)
    peaks = [max(values[_index(j, n, loop)] for j in range(i - window, i + window + 1)) for i in range(n)]
    out = []
    for i in range(n):
        span = [peaks[_index(j, n, loop)] for j in range(i - window, i + window + 1)]
        out.append(sum(span) / len(span))
    return out


def smooth(values, window: int, loop: bool = False):
    n = len(values)
    if window <= 0:
        return list(values)
    return [sum(values[_index(j, n, loop)] for j in range(i - window, i + window + 1)) / (2 * window + 1)
            for i in range(n)]


def camera_track(frame_boxes, azimuths, elevations, tan_h, tan_v, margin=0.08, mode="follow", window=6,
                 loop=False):
    """Per-frame camera positions and aim axes.

    static: one distance and target that hold every frame (only the angles change).
    follow: the target and distance breathe with the assembly, smoothed, never cropping.
    loop: smooth across the seam between the last and the first frame.
    """
    if mode not in ("static", "follow"):
        raise PlanError("camera mode must be static or follow")
    hulls = [hull(b) for b in frame_boxes]
    if mode == "static":
        h = hull(hulls)
        hulls = [h] * len(frame_boxes)
    targets = [tuple((h[i] + h[i + 3]) / 2 for i in range(3)) for h in hulls]
    targets = list(zip(*(smooth([t[i] for t in targets], window, loop) for i in range(3))))
    axes = [basis(a, e) for a, e in zip(azimuths, elevations)]
    everything = corners([b for f in frame_boxes for b in f]) if mode == "static" else None
    distances = [distance_to_target(everything or corners(frame_boxes[i]), targets[i], axes[i],
                                    tan_h, tan_v, margin) for i in range(len(frame_boxes))]
    distances = [max(distances)] * len(distances) if mode == "static" else envelope(distances, window, loop)
    out = []
    for target, distance, ax in zip(targets, distances, axes):
        position = tuple(target[i] - distance * ax[2][i] for i in range(3))
        out.append({"position": position, "target": target, "distance": distance, "axes": ax})
    return out


def _ray_box(origin, inverse, box) -> float | None:
    near, far = 0.0, math.inf
    for i in range(3):
        a = (box[i] - origin[i]) * inverse[i]
        b = (box[i + 3] - origin[i]) * inverse[i]
        if a > b:
            a, b = b, a
        near, far = max(near, a), min(far, b)
        if near > far:
            return None
    return near


def visibility(unit_boxes: dict, position, axes, tan_h, tan_v, columns: int = 96, rows: int = 54) -> dict:
    """Ray-cast the proxy boxes: for each unit, the share of its silhouette that nothing else hides.

    Returns {unit: {"visible": fraction, "area": fraction of frame it actually shows}}.
    """
    right, up, forward = axes
    seen = {name: 0 for name in unit_boxes}
    first = {name: 0 for name in unit_boxes}
    flat = [(name, box) for name, boxes in unit_boxes.items() for box in boxes]
    rects = []
    for name, box in flat:
        pts = [project(c, position, axes, tan_h, tan_v) for c in corners([box])]
        rects.append((min(p[0] for p in pts), max(p[0] for p in pts),
                      min(p[1] for p in pts), max(p[1] for p in pts), name, box))
    for row in range(rows):
        v = (row + 0.5) / rows
        line = [r for r in rects if r[2] <= v <= r[3]]
        for col in range(columns):
            u = (col + 0.5) / columns
            direction = [forward[i] + right[i] * (2 * u - 1) * tan_h + up[i] * (2 * v - 1) * tan_v
                         for i in range(3)]
            inverse = [1 / d if abs(d) > 1e-12 else 1e12 for d in direction]
            hits = {}
            for r in line:
                if r[0] <= u <= r[1]:
                    t = _ray_box(position, inverse, r[5])
                    if t is not None and t < hits.get(r[4], math.inf):
                        hits[r[4]] = t
            if hits:
                first[min(hits, key=hits.get)] += 1
                for name in hits:
                    seen[name] += 1
    total = columns * rows
    return {n: {"visible": first[n] / seen[n] if seen[n] else 0.0, "area": first[n] / total} for n in unit_boxes}
