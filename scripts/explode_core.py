#!/usr/bin/env python3
"""Assembly analysis and explode-distance solving on axis-aligned boxes. Pure Python, no Blender.

A part is a union of axis-aligned boxes ("collision proxies") in the assembled pose, in world
coordinates. One box is enough for a solid block; a tray, a bracket or a drilled board needs
several, otherwise everything seated in it looks trapped. This module is a library; the command
line front end is plan_explode.py.
"""
from __future__ import annotations

import math

EPS = 1e-9
AXES = "XYZ"
DIRECTIONS = ("+Z", "-Z", "+X", "-X", "+Y", "-Y")


class PlanError(ValueError):
    """Input that cannot be planned, with a message saying what to fix."""


def parse_direction(text: str) -> tuple[int, int]:
    """'+Z' -> (2, 1); '-x' -> (0, -1)."""
    t = str(text).strip().upper()
    if len(t) == 1:
        t = "+" + t
    if len(t) != 2 or t[0] not in "+-" or t[1] not in AXES:
        raise PlanError(f"direction {text!r} must be one of {', '.join(DIRECTIONS)}")
    return AXES.index(t[1]), 1 if t[0] == "+" else -1


def check_box(box, where: str) -> tuple:
    if len(box) != 6 or not all(isinstance(v, (int, float)) and math.isfinite(v) for v in box):
        raise PlanError(f"{where}: a box is [minx, miny, minz, maxx, maxy, maxz], got {box!r}")
    if any(box[i + 3] - box[i] <= 0 for i in range(3)):
        raise PlanError(f"{where}: box {box!r} has zero or negative size")
    return tuple(float(v) for v in box)


def shift(box, vector):
    return tuple(box[i] + vector[i % 3] for i in range(6))


def hull(boxes):
    boxes = list(boxes)
    return tuple(min(b[i] for b in boxes) for i in range(3)) + tuple(max(b[i + 3] for b in boxes) for i in range(3))


def volume(box) -> float:
    return (box[3] - box[0]) * (box[4] - box[1]) * (box[5] - box[2])


def diagonal(box) -> float:
    return math.dist(box[:3], box[3:])


def overlap_1d(a, b, axis: int) -> float:
    return min(a[axis + 3], b[axis + 3]) - max(a[axis], b[axis])


def penetration(a, b) -> float:
    """Depth of interpenetration: the smallest of the three axis overlaps (<= 0 means apart or touching)."""
    return min(overlap_1d(a, b, i) for i in range(3))


def subtract_box(box, hole):
    """Box minus hole as up to six boxes. Use it to build proxies for drilled boards, slots and trays."""
    if penetration(box, hole) <= EPS:
        return [tuple(box)]
    pieces, rest = [], list(box)
    for axis in range(3):
        if hole[axis] > rest[axis] + EPS:
            piece = list(rest)
            piece[axis + 3] = hole[axis]
            pieces.append(tuple(piece))
            rest[axis] = hole[axis]
        if hole[axis + 3] < rest[axis + 3] - EPS:
            piece = list(rest)
            piece[axis] = hole[axis + 3]
            pieces.append(tuple(piece))
            rest[axis + 3] = hole[axis + 3]
    return pieces


def load_parts(data: dict) -> list[dict]:
    """Validate a parts document and return normalised part dictionaries, sorted by name."""
    raw = data.get("parts")
    if not isinstance(raw, list) or not raw:
        raise PlanError("the parts file needs a non-empty 'parts' list")
    parts, seen = [], set()
    for item in raw:
        name = item.get("name")
        if not isinstance(name, str) or not name or name in seen:
            raise PlanError(f"every part needs a unique name; problem at {name!r}")
        seen.add(name)
        boxes = item.get("boxes") or ([item["bounds"]] if item.get("bounds") else None)
        if not boxes:
            raise PlanError(f"part {name!r} has neither 'boxes' nor 'bounds'")
        boxes = [check_box(b, f"part {name!r}") for b in boxes]
        bounds = check_box(item["bounds"], f"part {name!r} bounds") if item.get("bounds") else hull(boxes)
        axis = item.get("axis")
        if axis:
            parse_direction(axis)
        parts.append({
            "name": name, "boxes": boxes, "bounds": bounds,
            "path": [s for s in str(item.get("assembly") or "").split("/") if s],
            "group": item.get("group") or None, "anchor": bool(item.get("anchor")),
            "axis": axis or None, "ignore": set(item.get("ignore") or ()),
            "gap_scale": float(item.get("gap_scale", 1.0)),
        })
    for part in parts:
        unknown = part["ignore"] - seen
        if unknown:
            raise PlanError(f"part {part['name']!r} ignores unknown parts {sorted(unknown)}")
    return sorted(parts, key=lambda p: p["name"])


def interferences(parts, tolerance: float) -> list[tuple[str, str, float]]:
    """Pairs that overlap in the assembled pose by more than the tolerance."""
    found = []
    for i, a in enumerate(parts):
        for b in parts[i + 1:]:
            if b["name"] in a["ignore"] or a["name"] in b["ignore"]:
                continue
            depth = max(penetration(x, y) for x in a["boxes"] for y in b["boxes"])
            if depth > tolerance:
                found.append((a["name"], b["name"], depth))
    return found


def make_units(parts, depth: int = 0, axes: dict | None = None) -> list[dict]:
    """Group parts into the rigid units that move at this hierarchy level.

    `axes` forces a removal direction per unit name; it is the only way to steer a whole sub-assembly.
    """
    forced = axes or {}
    buckets: dict = {}
    for p in parts:
        if len(p["path"]) > depth:
            key = ("assembly", p["path"][depth])
        elif p["group"]:
            key = ("group", p["group"])
        else:
            key = ("part", p["name"])
        buckets.setdefault(key, []).append(p)
    units, names = [], set()
    for (kind, name), members in sorted(buckets.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        if name in names:
            raise PlanError(f"{name!r} is used both as a part name and as a group or assembly name")
        names.add(name)
        own = {p["axis"] for p in members if p["axis"]}
        if len(own) > 1 and kind == "group":
            raise PlanError(f"group {name!r} has conflicting axis overrides {sorted(own)}")
        units.append({
            "name": name, "kind": kind, "members": members,
            "boxes": [b for p in members for b in p["boxes"]],
            "axis": forced.get(name) or (own.pop() if kind != "assembly" and own else None),
            "anchor": any(p["anchor"] for p in members),
            "gap_scale": max(p["gap_scale"] for p in members),
        })
    return units


def _ignored(u, w) -> set:
    return {(a["name"], b["name"]) for a in u["members"] for b in w["members"]
            if b["name"] in a["ignore"] or a["name"] in b["ignore"]}


def blocks(u, w, direction: str, tolerance: float) -> bool:
    """True if unit w is in the way when unit u is pulled along the direction without limit."""
    axis, sign = parse_direction(direction)
    others = [i for i in range(3) if i != axis]
    skip = _ignored(u, w)
    for pa in u["members"]:
        for pb in w["members"]:
            if (pa["name"], pb["name"]) in skip:
                continue
            for a in pa["boxes"]:
                for b in pb["boxes"]:
                    if any(overlap_1d(a, b, i) <= tolerance for i in others):
                        continue
                    ahead = b[axis + 3] - a[axis] if sign > 0 else a[axis + 3] - b[axis]
                    if ahead > tolerance:
                        return True
    return False


def touches(u, w, tolerance: float) -> bool:
    """In contact, or nested with clearance (a driver in its baffle hole): bounds overlap in all axes."""
    if penetration(hull(u["boxes"]), hull(w["boxes"])) > tolerance:
        return True
    return any(penetration(a, b) >= -tolerance for a in u["boxes"] for b in w["boxes"])


def escape_distance(u_box, other_box, direction: str) -> float:
    """Travel needed for u_box to leave other_box's slab along the direction."""
    axis, sign = parse_direction(direction)
    d = other_box[axis + 3] - u_box[axis] if sign > 0 else u_box[axis + 3] - other_box[axis]
    return max(0.0, d)


def analyse(units, directions, tolerance: float) -> dict:
    """Disassembly order: repeatedly remove the free unit with the shortest escape.

    Returns anchor, order (first removed first) and, for interlocked input, who blocks whom.
    """
    # A part anchored inside a sub-assembly anchors that level; it only speaks for the outer level
    # when nothing there is anchored directly.
    anchors = [u for u in units if u["anchor"] and u["kind"] != "assembly"] or [u for u in units if u["anchor"]]
    if len(anchors) > 1:
        raise PlanError(f"more than one anchor at the same level: {[u['name'] for u in anchors]}")
    notes = []
    if anchors:
        anchor = anchors[0]
    else:
        anchor = max(units, key=lambda u: (volume(hull(u["boxes"])), u["name"]))
        if len(units) > 1:
            notes.append(f"no anchor declared; keeping {anchor['name']!r} (largest bounds) still")
    by_name = {u["name"]: u for u in units}
    table = {u["name"]: {d: {w["name"] for w in units if w is not u and blocks(u, w, d, tolerance)}
                         for d in directions} for u in units}
    for u in units:
        if u["axis"] and u["axis"] not in table[u["name"]]:
            table[u["name"]][u["axis"]] = {w["name"] for w in units
                                           if w is not u and blocks(u, w, u["axis"], tolerance)}
    active = {u["name"] for u in units}
    order = []
    while active - {anchor["name"]}:
        best = None
        for name in sorted(active - {anchor["name"]}):
            u = by_name[name]
            u_box = hull(u["boxes"])
            near = [by_name[n] for n in sorted(active) if n != name and touches(u, by_name[n], tolerance)]
            # A part resting on nothing (standoffs not modelled) is measured against the anchor.
            near = near or [anchor]
            options = [u["axis"]] if u["axis"] else list(directions)
            for rank, d in enumerate(options):
                if table[name][d] & active:
                    continue
                esc = escape_distance(u_box, hull(b for w in near for b in w["boxes"]), d)
                key = (round(esc, 7), rank, name)
                if best is None or key < best[0]:
                    best = (key, name, d, esc)
        if best is None:
            stuck = {n: {d: sorted(table[n][d] & active) for d in table[n]} for n in sorted(active - {anchor["name"]})}
            return {"anchor": anchor["name"], "order": order, "stuck": stuck, "notes": notes, "table": table}
        _, name, d, esc = best
        order.append({"unit": name, "direction": d, "escape": esc,
                      "after": sorted(n for n in table[name][d] if n not in active)})
        active.remove(name)
    return {"anchor": anchor["name"], "order": order, "stuck": {}, "notes": notes, "table": table}


def waves(order) -> dict[str, int]:
    """Depth in the blocking graph. Units of equal depth never block each other and may move together."""
    level: dict[str, int] = {}
    for step in order:
        level[step["unit"]] = 1 + max((level[n] for n in step["after"]), default=-1)
    return level


def _required_travel(u_boxes, placed_boxes, direction: str, gap: float, tolerance: float, start: float) -> float:
    """Smallest travel >= start at which no box of u is within `gap` (along the axis) of a placed box."""
    axis, sign = parse_direction(direction)
    others = [i for i in range(3) if i != axis]
    travel = start
    changed = True
    while changed:
        changed = False
        for a in u_boxes:
            for b in placed_boxes:
                if any(overlap_1d(a, b, i) <= tolerance for i in others):
                    continue
                # Travel interval in which the two boxes are closer than gap along the axis.
                if sign > 0:
                    lo, hi = b[axis] - a[axis + 3] - gap, b[axis + 3] - a[axis] + gap
                else:
                    lo, hi = a[axis] - b[axis + 3] - gap, a[axis + 3] - b[axis] + gap
                if lo + 1e-7 < travel < hi - 1e-7:
                    travel, changed = hi, True
    return travel


def solve_level(units, analysis, gap: float, tolerance: float) -> dict[str, tuple]:
    """Offset vector per unit. Innermost (last removed) is placed first, so travel is minimal."""
    by_name = {u["name"]: u for u in units}
    anchor = by_name[analysis["anchor"]]
    offsets = {anchor["name"]: (0.0, 0.0, 0.0)}
    final = {anchor["name"]: list(anchor["final"])}
    for step in reversed(analysis["order"]):
        u = by_name[step["unit"]]
        axis, sign = parse_direction(step["direction"])
        unit_gap = gap * u["gap_scale"]
        near = [n for n in final if touches(u, by_name[n], tolerance)] or [anchor["name"]]
        u_box = hull(u["final"])
        reach = hull(b for n in near for b in final[n])
        travel = escape_distance(u_box, reach, step["direction"]) + unit_gap
        # Stacking order: stay beyond every placed unit that this unit stood in front of.
        for name, boxes in final.items():
            if u["name"] in analysis["table"][name].get(step["direction"], ()):
                travel = max(travel, escape_distance(u_box, hull(boxes), step["direction"]) + unit_gap)
        travel = _required_travel(u["final"], [b for bs in final.values() for b in bs],
                                  step["direction"], unit_gap, tolerance, travel)
        vector = [0.0, 0.0, 0.0]
        vector[axis] = sign * travel
        offsets[u["name"]] = tuple(vector)
        final[u["name"]] = [shift(b, vector) for b in u["final"]]
    return offsets


def plan_offsets(parts, directions=DIRECTIONS, gap: float = 0.0, tolerance: float = 1e-5, depth: int = 0,
                 axes: dict | None = None) -> dict:
    """Recursive hierarchical solve. Sub-assemblies are solved first so parents leave room for them.

    Returns {"moves": [...], "part_offsets": {name: vector}, "stuck": {...}, "notes": [...]}.
    """
    units = make_units(parts, depth, axes)
    part_offsets = {p["name"]: (0.0, 0.0, 0.0) for p in parts}
    moves, stuck, notes = [], {}, []
    for u in units:
        u["final"] = list(u["boxes"])
        if u["kind"] == "assembly" and len(u["members"]) > 1:
            inner = plan_offsets(u["members"], directions, gap, tolerance, depth + 1, axes)
            moves += inner["moves"]
            stuck.update(inner["stuck"])
            notes += inner["notes"]
            part_offsets.update(inner["part_offsets"])
            u["final"] = [shift(b, inner["part_offsets"][p["name"]]) for p in u["members"] for b in p["boxes"]]
    analysis = analyse(units, directions, tolerance)
    if depth == 0:  # inside a sub-assembly, keeping the largest member still is the expected default
        notes += analysis["notes"]
    if analysis["stuck"]:
        stuck.update(analysis["stuck"])
        return {"moves": moves, "part_offsets": part_offsets, "stuck": stuck, "notes": notes}
    offsets = solve_level(units, analysis, gap, tolerance)
    level = waves(analysis["order"])
    by_name = {u["name"]: u for u in units}
    for index, step in enumerate(analysis["order"]):
        u = by_name[step["unit"]]
        names = [p["name"] for p in u["members"]]
        moves.append({"unit": u["name"], "parts": names, "depth": depth, "wave": level[u["name"]],
                      "rank": index, "direction": step["direction"], "vector": list(offsets[u["name"]]),
                      "after": step["after"]})
        for name in names:
            part_offsets[name] = tuple(a + b for a, b in zip(part_offsets[name], offsets[u["name"]]))
    return {"moves": moves, "part_offsets": part_offsets, "stuck": stuck, "notes": notes}


def view_gap(footprint_depth: float, elevation_deg: float, reveal: float) -> float:
    """Clear gap between stacked layers so that `reveal` of each layer's depth shows from that elevation.

    A layer of depth D seen from elevation e covers D*sin(e) of screen height; a vertical gap g
    covers g*cos(e). Orthographic approximation, good for long lenses.
    """
    if not 0 <= elevation_deg < 90:
        raise PlanError("elevation must be in [0, 90) degrees")
    return max(0.0, reveal) * footprint_depth * math.tan(math.radians(elevation_deg))
