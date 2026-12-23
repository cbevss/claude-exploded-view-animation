#!/usr/bin/env python3
"""Frame the exploded extent and rank camera angles by how much of every part stays visible.

    python fit_camera.py parts.json plan.json --azimuth 35 --elevation 25 --lens 85
    python fit_camera.py parts.json plan.json --search

Exit codes: 0 ok; 1 bad input; 2 (with --min-visible) some unit is hidden more than allowed.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import explode_core as core  # noqa: E402
import explode_framing as framing  # noqa: E402
import explode_motion as motion  # noqa: E402

AZIMUTHS = (-75, -60, -45, -35, -25, 25, 35, 45, 60, 75)
ELEVATIONS = (10, 18, 25, 35, 45)


def unit_boxes(parts, offsets):
    """Boxes of every part or group at its exploded position. A group name used in two sub-assemblies
    is two groups, reported with the sub-assembly path in front."""
    paths = {}
    for p in parts:
        if p["group"]:
            paths.setdefault(p["group"], set()).add(tuple(p["path"]))
    out = {}
    for p in parts:
        key = p["group"] or p["name"]
        if len(paths.get(p["group"], ())) > 1:
            key = "/".join([*p["path"], key])
        out.setdefault(key, []).extend(core.shift(b, offsets[p["name"]]) for b in p["boxes"])
    return out


def evaluate(parts, plan, azimuth, elevation, lens, sensor, width, height, margin, columns=96):
    tan_h, tan_v = framing.half_tangents(lens, sensor, width, height)
    axes = framing.basis(azimuth, elevation)
    offsets = motion.final_offsets([p["name"] for p in parts], plan["moves"])
    points = framing.corners([core.shift(p["bounds"], offsets[p["name"]]) for p in parts])
    position, distance = framing.fit(points, axes, tan_h, tan_v, margin)
    rows = max(1, round(columns * height / width))
    seen = framing.visibility(unit_boxes(parts, offsets), position, axes, tan_h, tan_v, columns, rows)
    values = [v["visible"] for v in seen.values()]
    return {"azimuth": azimuth, "elevation": elevation, "lens": lens, "position": list(position),
            "distance": distance, "worst": min(values), "mean": sum(values) / len(values),
            "units": {k: round(v["visible"], 3) for k, v in sorted(seen.items())}}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Fit a camera to an exploded view and score readability.")
    parser.add_argument("parts")
    parser.add_argument("plan")
    parser.add_argument("--azimuth", type=float, default=35)
    parser.add_argument("--elevation", type=float, default=25)
    parser.add_argument("--lens", type=float, default=85, help="focal length in mm")
    parser.add_argument("--sensor", type=float, default=36, help="sensor size on the longer image side, mm")
    parser.add_argument("--width", type=int, default=1920)
    parser.add_argument("--height", type=int, default=1080)
    parser.add_argument("--margin", type=float, default=0.08, help="empty share of the frame on each side")
    parser.add_argument("--search", action="store_true", help="try a grid of angles, best worst-part first")
    parser.add_argument("--min-visible", type=float, help="fail if any unit shows less than this share")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        parts = core.load_parts(json.loads(Path(args.parts).read_text(encoding="utf-8")))
        plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
        angles = ([(a, e) for a in AZIMUTHS for e in ELEVATIONS] if args.search
                  else [(args.azimuth, args.elevation)])
        results = [evaluate(parts, plan, a, e, args.lens, args.sensor, args.width, args.height, args.margin,
                            64 if args.search else 160) for a, e in angles]
    except (OSError, ValueError, KeyError, TypeError) as problem:
        print(f"fit_camera: {problem}", file=sys.stderr)
        return 1
    results.sort(key=lambda r: (-round(r["worst"], 3), -r["mean"], r["distance"]))
    shown = results[:5]
    if args.json:
        print(json.dumps(shown, indent=1))
    else:
        for r in shown:
            worst = min(r["units"], key=r["units"].get)
            print(f"azimuth {r['azimuth']:>4.0f}  elevation {r['elevation']:>3.0f}  distance {r['distance']:.4g}  "
                  f"mean visible {r['mean']:.2f}  worst {r['worst']:.2f} ({worst})")
        if not args.search:
            for name, value in shown[0]["units"].items():
                print(f"  {name:<18}{value:.2f}")
    if args.min_visible is not None and results[0]["worst"] < args.min_visible:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
