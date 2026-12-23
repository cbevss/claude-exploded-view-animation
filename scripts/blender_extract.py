#!/usr/bin/env python3
"""Blender: write a parts JSON from the mesh objects of the open .blend.

    blender -b model.blend -t 4 --python-exit-code 1 --python blender_extract.py -- --out parts.json

Proxy boxes for an object come from, in order: its `explode_boxes` custom property (JSON list in the
object's local space), child objects named COL_*, or its evaluated bounding box. Other custom
properties read: explode_assembly, explode_group, explode_anchor, explode_axis, explode_ignore
(comma separated), explode_gap_scale, explode_skip. Objects hidden from render are left out. All boxes are written in world space.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

try:
    import bpy
    from mathutils import Vector
except ImportError:  # --help outside Blender
    bpy = Vector = None


def world_box(matrix, box):
    points = [matrix @ Vector((box[i], box[j], box[k])) for i in (0, 3) for j in (1, 4) for k in (2, 5)]
    return ([min(p[i] for p in points) for i in range(3)] + [max(p[i] for p in points) for i in range(3)])


def local_bounds(obj, depsgraph):
    corners = [Vector(c) for c in obj.evaluated_get(depsgraph).bound_box]
    return [min(c[i] for c in corners) for i in range(3)] + [max(c[i] for c in corners) for i in range(3)]


def proxy_matrix(parent_matrix, child):
    """World matrix from the transform channels: matrix_world is stale for objects hidden in the viewport."""
    return parent_matrix @ child.matrix_parent_inverse @ child.matrix_basis


def misplaced(boxes, bounds) -> bool:
    """True if the proxies and the mesh disagree about the part's extent by over 5 % of its diagonal."""
    limit = 0.05 * sum((bounds[i + 3] - bounds[i]) ** 2 for i in range(3)) ** 0.5
    hull = [min(b[i] for b in boxes) for i in range(3)] + [max(b[i + 3] for b in boxes) for i in range(3)]
    return any(abs(hull[i] - bounds[i]) > limit for i in range(6))


def extract(collection_name: str | None = None) -> dict:
    scene = bpy.context.scene
    depsgraph = bpy.context.evaluated_depsgraph_get()
    pool = bpy.data.collections[collection_name].all_objects if collection_name else scene.objects
    parts, hidden, other = [], [], []
    for obj in sorted(pool, key=lambda o: o.name):
        if obj.type != "MESH" or obj.name.startswith("COL_") or obj.get("explode_skip"):
            if obj.type in ("CURVE", "SURFACE", "FONT", "META") and not obj.hide_render:
                other.append(obj.name)
            continue
        if obj.hide_render:  # boolean cutters, helpers
            hidden.append(obj.name)
            continue
        matrix = obj.evaluated_get(depsgraph).matrix_world.copy()
        bounds = world_box(matrix, local_bounds(obj, depsgraph))
        proxies = [c for c in obj.children if c.name.startswith("COL_")]
        if obj.get("explode_boxes"):
            boxes = [world_box(matrix, b) for b in json.loads(obj["explode_boxes"])]
        elif proxies:
            boxes = [world_box(proxy_matrix(matrix, c), local_bounds(c, depsgraph)) for c in proxies]
        else:
            boxes = [bounds]
        if misplaced(boxes, bounds):
            print(f"blender_extract: WARNING proxies of {obj.name} do not match the extent of its mesh; "
                  "check their position and scale")
        part = {"name": obj.name, "boxes": [[round(v, 7) for v in b] for b in boxes],
                "bounds": [round(v, 7) for v in bounds]}
        for key in ("assembly", "group", "axis"):
            if obj.get("explode_" + key):
                part[key] = str(obj["explode_" + key])
        if obj.get("explode_anchor"):
            part["anchor"] = True
        if obj.get("explode_ignore"):
            part["ignore"] = [s.strip() for s in str(obj["explode_ignore"]).split(",") if s.strip()]
        if "explode_gap_scale" in obj:
            part["gap_scale"] = float(obj["explode_gap_scale"])
        parts.append(part)
    names = {p["name"] for p in parts}
    for name in sorted(names):
        up = bpy.data.objects[name].parent
        while up and up.name not in names:
            up = up.parent
        if up:
            print(f"blender_extract: WARNING {name} is parented to part {up.name}; clear the parent keeping "
                  "transform before animating")
    if hidden:
        print(f"blender_extract: left out, hidden from render: {', '.join(hidden)}")
    if other:
        print(f"blender_extract: left out, not meshes (convert them if they should move): {', '.join(other)}")
    return {"units": "blender units", "parts": parts}


def main() -> None:
    parser = argparse.ArgumentParser(prog="blender_extract.py", description="Export parts JSON from a .blend.")
    parser.add_argument("--out", required=bpy is not None, help="output parts JSON")
    parser.add_argument("--collection", help="only objects of this collection")
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    args = parser.parse_args(argv)
    if bpy is None:
        parser.error("run inside Blender: blender -b file.blend --python blender_extract.py -- --out parts.json")
    document = extract(args.collection)
    if not document["parts"]:
        raise SystemExit("blender_extract: no mesh objects found")
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(document, indent=1) + "\n", encoding="utf-8")
    print(f"blender_extract: {len(document['parts'])} parts -> {out.name}")


if __name__ == "__main__":
    main()
