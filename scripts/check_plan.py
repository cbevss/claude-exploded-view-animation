#!/usr/bin/env python3
"""Re-check a plan against a parts file: continuous collision test, and moves that end too late.

Use it after editing a plan by hand (changed vectors, starts or durations).

    python check_plan.py parts.json plan.json
Exit codes: 0 clean; 1 bad input; 2 collisions, or a move outside the explosion time.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import explode_core as core  # noqa: E402
import explode_motion as motion  # noqa: E402


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Collision-check an exploded-view plan over its whole motion.")
    parser.add_argument("parts")
    parser.add_argument("plan")
    parser.add_argument("--tolerance", type=float, help="allowed overlap; default is the plan's tolerance")
    parser.add_argument("--json", action="store_true", help="print the result as JSON")
    args = parser.parse_args(argv)
    try:
        parts = core.load_parts(json.loads(Path(args.parts).read_text(encoding="utf-8")))
        plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
        known = {p["name"] for p in parts}
        missing = {n for m in plan["moves"] for n in m["parts"]} - known
        if missing:
            raise core.PlanError(f"plan moves parts that are not in the parts file: {sorted(missing)}")
        if not plan["moves"]:
            raise core.PlanError("the plan has no moves; run plan_explode.py and resolve its errors first")
        tolerance = args.tolerance if args.tolerance is not None else plan["tolerance"]
        late = motion.late_moves(plan["moves"], plan["config"]["explode_seconds"])
        hits = motion.find_collisions(parts, plan["moves"], plan["config"]["easing"], tolerance)
    except (OSError, ValueError, KeyError, TypeError) as problem:
        print(f"check_plan: {problem}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps({"parts": len(parts), "moves": len(plan["moves"]), "collisions": hits,
                          "outside_explosion": late}))
    else:
        for h in hits:
            print(f"COLLISION {h['a']} / {h['b']} at t={h['time']}s")
        for unit in late:
            print(f"LATE {unit}: moves outside 0 to {plan['config']['explode_seconds']} s and would be cut off; "
                  "shorten it or raise explode_seconds in the plan's config")
        print(f"{len(hits)} collision(s) across {len(parts)} parts and {len(plan['moves'])} moves")
    return 2 if hits or late else 0


if __name__ == "__main__":
    sys.exit(main())
