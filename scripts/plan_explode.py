#!/usr/bin/env python3
"""Turn a parts file into an exploded-view plan: order, directions, distances and a stagger schedule.

    python plan_explode.py parts.json --out plan.json
    python plan_explode.py parts.json --config explode-config.json --report

Exit codes: 0 plan is clean; 1 bad input; 2 parts are interlocked, interfere or collide in motion.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import explode_core as core  # noqa: E402
import explode_motion as motion  # noqa: E402

DEFAULTS = {
    "directions": list(core.DIRECTIONS),
    "axes": {},              # forced direction per unit name, e.g. {"display": "+Z"}; works on sub-assemblies
    "gap": None,             # scene units between separated parts; null = gap_ratio * model diagonal
    "gap_ratio": 0.12,
    "view_elevation": None,  # degrees; with reveal, sizes the gap so layers read from this camera height
    "reveal": 0.5,
    "tolerance": None,       # contact tolerance; null = diagonal / 10000
    "easing": "smootherstep",
    "overlap": 0.6,
    "explode_seconds": 2.0,
    "hold_start_seconds": 0.5,
    "hold_seconds": 1.0,
    "reassemble_seconds": 1.5,
    "tail_seconds": 0.5,
}


def load_config(path: str | None, overrides: dict) -> dict:
    config = dict(DEFAULTS)
    if path:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        unknown = {k for k in data if not k.startswith("$")} - set(DEFAULTS)
        if unknown:
            raise core.PlanError(f"unknown config keys {sorted(unknown)}; known: {sorted(DEFAULTS)}")
        config.update({k: v for k, v in data.items() if not k.startswith("$")})
    config.update({k: v for k, v in overrides.items() if v is not None})
    for d in config["directions"]:
        core.parse_direction(d)
    for d in config["axes"].values():
        core.parse_direction(d)
    motion.ease(config["easing"], 0)
    if not 0 <= config["overlap"] <= 1 or config["explode_seconds"] <= 0:
        raise core.PlanError("overlap must be in [0, 1] and explode_seconds positive")
    return config


def build_plan(document: dict, config: dict) -> dict:
    parts = core.load_parts(document)
    units = {n for p in parts for n in (p["name"], p["group"], *p["path"])}
    if set(config["axes"]) - units:
        raise core.PlanError(f"axes names unknown units {sorted(set(config['axes']) - units)}")
    axes = {name: "%s%s" % ("-" if core.parse_direction(d)[1] < 0 else "+", core.AXES[core.parse_direction(d)[0]])
            for name, d in config["axes"].items()}
    whole = core.hull(p["bounds"] for p in parts)
    size = core.diagonal(whole)
    tolerance = config["tolerance"] if config["tolerance"] is not None else size / 10000
    if config["gap"] is not None:
        gap = config["gap"]
    elif config["view_elevation"] is not None:
        footprint = max(whole[3] - whole[0], whole[4] - whole[1])
        gap = core.view_gap(footprint, config["view_elevation"], config["reveal"])
    else:
        gap = config["gap_ratio"] * size
    overlaps = core.interferences(parts, tolerance)
    solved = core.plan_offsets(parts, tuple(config["directions"]), gap, tolerance, axes=axes)
    moves, hits, delays = [], [], {}
    if not solved["stuck"] and not overlaps:
        moves, hits, delays = motion.scheduled_without_collisions(
            parts, solved["moves"], config["explode_seconds"], config["overlap"], config["easing"], tolerance)
    exploded = core.hull(core.shift(p["bounds"], solved["part_offsets"][p["name"]]) for p in parts)
    return {
        "version": 1,
        "config": config,
        "gap": gap,
        "tolerance": tolerance,
        "ok": not (solved["stuck"] or overlaps or hits),
        "moves": moves,
        "part_offsets": {k: list(v) for k, v in solved["part_offsets"].items()},
        "interlocked": solved["stuck"],
        "interferences": [{"a": a, "b": b, "depth": d} for a, b, d in overlaps],
        "collisions": hits,
        "delayed_units": delays,
        "notes": solved["notes"],
        "assembled_bounds": list(whole),
        "exploded_bounds": list(exploded),
        "growth": core.diagonal(exploded) / size,
    }


def report(plan: dict) -> str:
    lines = [f"gap {plan['gap']:.5g}  tolerance {plan['tolerance']:.3g}  extent grows x{plan['growth']:.2f}"]
    if plan["moves"]:
        lines.append(f"{'unit':<18}{'level':>5}{'wave':>5} {'dir':<4}{'travel':>10}{'start':>8}{'ends':>8}  after")
        for m in sorted(plan["moves"], key=lambda m: (m["start"], m["depth"], m["rank"])):
            travel = sum(abs(v) for v in m["vector"])
            lines.append(f"{m['unit']:<18}{m['depth']:>5}{m['wave']:>5} {m['direction']:<4}{travel:>10.4g}"
                         f"{m['start']:>8.2f}{m['start'] + m['duration']:>8.2f}  {', '.join(m['after']) or '-'}")
    for item in plan["interferences"]:
        lines.append(f"INTERFERENCE {item['a']} / {item['b']}: {item['depth']:.4g} deep. Refine the proxy boxes "
                     "or add 'ignore' for a deliberate press fit or thread.")
    for unit, table in plan["interlocked"].items():
        why = "; ".join(f"{d} by {', '.join(n)}" for d, n in table.items() if n)
        lines.append(f"INTERLOCKED {unit}: blocked {why}")
    for hit in plan["collisions"]:
        lines.append(f"COLLISION {hit['a']} / {hit['b']} at t={hit['time']}s")
    lines += [f"note: {n}" for n in plan["notes"]]
    lines.append("OK" if plan["ok"] else "NOT OK")
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Plan an exploded view from a parts JSON file.")
    parser.add_argument("parts", help="parts JSON (see templates/parts.schema.json)")
    parser.add_argument("--config", help="JSON file overriding the defaults")
    parser.add_argument("--out", help="write the plan JSON here")
    parser.add_argument("--report", action="store_true", help="print the table (default when --out is absent)")
    parser.add_argument("--gap", type=float, help="clear distance between separated parts, scene units")
    parser.add_argument("--view-elevation", type=float, dest="view_elevation",
                        help="camera elevation in degrees used to size the gap")
    parser.add_argument("--reveal", type=float, help="share of each layer's depth to reveal (with elevation)")
    parser.add_argument("--overlap", type=float, help="stagger overlap, 0 sequential to 1 simultaneous")
    parser.add_argument("--seconds", type=float, dest="explode_seconds", help="length of the explosion")
    parser.add_argument("--easing", help=", ".join(sorted(motion.EASINGS)))
    args = parser.parse_args(argv)
    try:
        overrides = {k: getattr(args, k) for k in
                     ("gap", "view_elevation", "reveal", "overlap", "explode_seconds", "easing")}
        config = load_config(args.config, overrides)
        document = json.loads(Path(args.parts).read_text(encoding="utf-8"))
        plan = build_plan(document, config)
    except (OSError, ValueError, KeyError, TypeError) as problem:
        print(f"plan_explode: {problem}", file=sys.stderr)
        return 1
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(plan, indent=1) + "\n", encoding="utf-8")
    if args.report or not args.out:
        print(report(plan))
    elif not plan["ok"]:
        print(report(plan), file=sys.stderr)
    return 0 if plan["ok"] else 2


if __name__ == "__main__":
    sys.exit(main())
