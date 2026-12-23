#!/usr/bin/env python3
"""Stagger scheduling, easing, timeline sampling and continuous collision checking. Pure Python.

A move is {"parts": [...], "vector": [x, y, z], "start": seconds, "duration": seconds}. A part's
offset at time t is the sum of vector * ease((t - start) / duration) over the moves that contain it.
Library only; use plan_explode.py and check_plan.py from the command line.
"""
from __future__ import annotations

from explode_core import PlanError, overlap_1d


def smootherstep(x: float) -> float:
    return x * x * x * (x * (x * 6 - 15) + 10)


def smoothstep(x: float) -> float:
    return x * x * (3 - 2 * x)


def cubic_in_out(x: float) -> float:
    return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2


# Every curve is monotonic and stays inside [0, 1]: no overshoot. The collision check depends on it.
EASINGS = {"linear": lambda x: x, "smoothstep": smoothstep, "smootherstep": smootherstep,
           "cubic": cubic_in_out}


def ease(name: str, x: float) -> float:
    if name not in EASINGS:
        raise PlanError(f"unknown easing {name!r}; choose from {', '.join(sorted(EASINGS))}")
    return EASINGS[name](min(1.0, max(0.0, x)))


def stagger(slots: int, total: float, overlap: float) -> tuple[float, float]:
    """(duration of one move, delay between slot starts) so that `slots` moves end exactly at `total`.

    overlap 0 = one after another, 1 = all at once.  total = d + (slots - 1) * d * (1 - overlap).
    """
    if slots < 1 or total <= 0 or not 0 <= overlap <= 1:
        raise PlanError("stagger needs slots >= 1, total > 0 and overlap in [0, 1]")
    duration = total / (1 + (slots - 1) * (1 - overlap))
    return duration, duration * (1 - overlap)


def slot_keys(moves) -> list[tuple[int, int]]:
    """Outer hierarchy levels first, and within a level by blocking-graph depth."""
    return sorted({(m["depth"], m["wave"]) for m in moves})


def schedule(moves, total: float, overlap: float, extra: dict | None = None) -> list[dict]:
    """Assign start and duration. `extra[unit]` delays that unit, and every later slot, in move durations."""
    if not moves:
        return []
    extra = extra or {}
    step = 1 - overlap
    positions, lag = {}, 0.0
    for index, key in enumerate(slot_keys(moves)):
        members = {m["unit"] for m in moves if (m["depth"], m["wave"]) == key}
        for unit in members:
            positions[key, unit] = index * step + lag + extra.get(unit, 0.0)
        lag += max(extra.get(unit, 0.0) for unit in members)
    duration = total / (1 + max(positions.values()))
    return [dict(m, start=positions[(m["depth"], m["wave"]), m["unit"]] * duration, duration=duration)
            for m in moves]


def offsets_at(moves, t: float, easing: str) -> dict[str, list[float]]:
    out: dict[str, list[float]] = {}
    for move in moves:
        k = ease(easing, (t - move["start"]) / move["duration"])
        for part in move["parts"]:
            acc = out.setdefault(part, [0.0, 0.0, 0.0])
            for i in range(3):
                acc[i] += move["vector"][i] * k
    return out


def final_offsets(names, moves) -> dict[str, list[float]]:
    """Fully open offset of every part, summed from the moves (so hand-edited vectors count)."""
    out = {n: [0.0, 0.0, 0.0] for n in names}
    for move in moves:
        for part in move["parts"]:
            out[part] = [a + b for a, b in zip(out[part], move["vector"])]
    return out


def late_moves(moves, total: float) -> list[str]:
    """Units still moving when the explosion ends. The shot timeline would cut them off."""
    return sorted({m["unit"] for m in moves if m["start"] < 0 or m["start"] + m["duration"] > total + 1e-6})


def _range(part: str, moves, t0: float, t1: float, easing: str):
    """Bounds of a part's offset over [t0, t1]; valid because every easing is monotonic."""
    lo, hi = [0.0] * 3, [0.0] * 3
    for move in moves:
        if part not in move["parts"]:
            continue
        k0 = ease(easing, (t0 - move["start"]) / move["duration"])
        k1 = ease(easing, (t1 - move["start"]) / move["duration"])
        for i in range(3):
            a, b = move["vector"][i] * k0, move["vector"][i] * k1
            lo[i] += min(a, b)
            hi[i] += max(a, b)
    return lo, hi


def _pair_hit(a, b, moves, t0, t1, easing, tolerance, depth: int):
    """First time at which the two parts interpenetrate in [t0, t1], or None. Interval bisection."""
    alo, ahi = _range(a["name"], moves, t0, t1, easing)
    blo, bhi = _range(b["name"], moves, t0, t1, easing)
    near = []
    for x in a["boxes"]:
        swept_a = tuple(x[i] + alo[i] for i in range(3)) + tuple(x[i + 3] + ahi[i] for i in range(3))
        for y in b["boxes"]:
            swept_b = tuple(y[i] + blo[i] for i in range(3)) + tuple(y[i + 3] + bhi[i] for i in range(3))
            if all(overlap_1d(swept_a, swept_b, i) > tolerance for i in range(3)):
                near.append((x, y))
    if not near:
        return None
    mid = (t0 + t1) / 2
    pa, _ = _range(a["name"], moves, mid, mid, easing)
    pb, _ = _range(b["name"], moves, mid, mid, easing)
    for x, y in near:
        if all(min(x[i + 3] + pa[i], y[i + 3] + pb[i]) - max(x[i] + pa[i], y[i] + pb[i]) > tolerance
               for i in range(3)):
            return mid
    if depth <= 0:
        return None
    near_a = dict(a, boxes=list(dict.fromkeys(x for x, _ in near)))
    near_b = dict(b, boxes=list(dict.fromkeys(y for _, y in near)))
    hit = _pair_hit(near_a, near_b, moves, t0, mid, easing, tolerance, depth - 1)
    if hit is not None:
        return hit
    return _pair_hit(near_a, near_b, moves, mid, t1, easing, tolerance, depth - 1)


def find_collisions(parts, moves, easing: str, tolerance: float, depth: int = 24) -> list[dict]:
    """Every pair of parts that interpenetrates at some time during the explosion.

    Intervals are halved up to `depth` times, so an overlap shorter than 1 / 2**depth of the time
    between two schedule events is the only kind that can be missed.

    Reassembly is the same motion played backwards, so one pass covers both.
    """
    if not moves:
        return []
    times = sorted({0.0} | {m["start"] for m in moves} | {m["start"] + m["duration"] for m in moves})
    hits = []
    for i, a in enumerate(parts):
        for b in parts[i + 1:]:
            if b["name"] in a["ignore"] or a["name"] in b["ignore"]:
                continue
            for t0, t1 in zip(times, times[1:]):
                when = _pair_hit(a, b, moves, t0, t1, easing, tolerance, depth)
                if when is not None:
                    hits.append({"a": a["name"], "b": b["name"], "time": round(when, 4)})
                    break
    return hits


def scheduled_without_collisions(parts, moves, total, overlap, easing, tolerance, attempts: int = 40):
    """Schedule, then delay whichever unit of a colliding pair was removed later, until clean."""
    extra: dict[str, float] = {}
    rank = {p: (m["depth"], m["wave"], m["rank"]) for m in moves for p in m["parts"]}
    unit = {p: m["unit"] for m in sorted(moves, key=lambda m: -m["depth"]) for p in m["parts"]}
    for _ in range(attempts + 1):
        timed = schedule(moves, total, overlap, extra)
        hits = find_collisions(parts, timed, easing, tolerance)
        if not hits:
            return timed, [], extra
        later = max((rank.get(h[k], (-1, -1, -1)), h[k]) for h in hits for k in ("a", "b"))[1]
        if later not in unit:
            break
        extra[unit[later]] = extra.get(unit[later], 0.0) + 0.1
    return timed, hits, extra


def timeline(t: float, hold_start: float, explode: float, hold: float, reassemble: float) -> float:
    """Map shot time to explosion time: hold, explode, hold, play backwards, rest assembled."""
    if t <= hold_start:
        return 0.0
    t -= hold_start
    if t <= explode:
        return t
    t -= explode
    if t <= hold:
        return explode
    t -= hold
    if reassemble <= 0:
        return explode
    return explode * max(0.0, 1 - t / reassemble)


def shot_length(hold_start: float, explode: float, hold: float, reassemble: float, tail: float) -> float:
    return hold_start + explode + (hold + reassemble + tail if reassemble > 0 else hold)
