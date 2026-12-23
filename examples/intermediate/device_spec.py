#!/usr/bin/env python3
"""A fictional handheld device: dimensions and collision proxies, shared by the builder and the tests.

Dimensions are millimetres; document() converts to metres (Blender units). Pure Python.

    python device_spec.py out/parts.json     write the parts file without opening Blender
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from explode_core import subtract_box  # noqa: E402

WIDTH, LENGTH = 72.0, 150.0
FLOOR, WALL_TOP, WALL = 1.2, 7.0, 2.0
SCREW_XY = [(-28.0, 16.0), (28.0, 16.0), (-28.0, 66.0), (28.0, 66.0)]
SLOT = (33.0, 10.0, 3.0, 37.0, 30.0, 5.5)   # through slot in the right wall for the side button
BOSS, BOSS_TOP, BOSS_HOLE = 6.0, 3.2, 2.2
BOARD = (-31.0, 12.0, 3.2, 31.0, 70.0, 4.2)
BOARD_HOLE = 2.4
HEAD, HEAD_TOP, SHANK, SHANK_BOTTOM = 4.4, 5.0, 2.0, 1.8


def square(cx, cy, size, z0, z1):
    return (cx - size / 2, cy - size / 2, z0, cx + size / 2, cy + size / 2, z1)


def shell_boxes():
    hw, hl = WIDTH / 2, LENGTH / 2
    boxes = [(-hw, -hl, 0, hw, hl, FLOOR),
             (-hw, -hl, FLOOR, -hw + WALL, hl, WALL_TOP),
             (-hw + WALL, -hl, FLOOR, hw - WALL, -hl + WALL, WALL_TOP),
             (-hw + WALL, hl - WALL, FLOOR, hw - WALL, hl, WALL_TOP)]
    boxes += subtract_box((hw - WALL, -hl, FLOOR, hw, hl, WALL_TOP), SLOT)
    for x, y in SCREW_XY:
        boxes += subtract_box(square(x, y, BOSS, FLOOR, BOSS_TOP), square(x, y, BOSS_HOLE, 0, 10))
    return boxes


def board_boxes():
    boxes = [BOARD]
    for x, y in SCREW_XY:
        boxes = [piece for b in boxes for piece in subtract_box(b, square(x, y, BOARD_HOLE, 0, 10))]
    return boxes


def parts():
    """name -> {boxes (mm), and any of assembly, group, anchor, gap_scale}."""
    table = {
        "shell": {"boxes": shell_boxes(), "anchor": True},
        "battery": {"boxes": [(-26, -58, 1.2, 26, 8, 5.2)]},
        "speaker": {"boxes": [(-14, -70, 1.2, 14, -61, 4.4)]},
        "board": {"boxes": board_boxes(), "assembly": "mainboard"},
        "processor": {"boxes": [(-10, 36, 4.2, 8, 54, 5.3)], "assembly": "mainboard", "gap_scale": 0.45},
        "memory": {"boxes": [(12, 40, 4.2, 23, 53, 5.1)], "assembly": "mainboard", "gap_scale": 0.45},
        "camera_module": {"boxes": [(-23, 56, 4.2, -11, 68, 6.5)], "assembly": "mainboard", "gap_scale": 0.45},
        "button": {"boxes": [(34.2, 11, 3.2, 36.6, 29, 5.3)]},
        "panel": {"boxes": [(-34, -72, 7.0, 34, 72, 7.8)], "assembly": "display", "gap_scale": 1.6},
        "glass": {"boxes": [(-36, -75, 7.8, 36, 75, 8.8)], "assembly": "display"},
    }
    for index, (x, y) in enumerate(SCREW_XY, 1):
        table[f"screw_{index}"] = {"boxes": [square(x, y, HEAD, BOARD[5], HEAD_TOP),
                                             square(x, y, SHANK, SHANK_BOTTOM, BOARD[5])],
                                   "group": "screws"}
    return table


def document(scale: float = 0.001) -> dict:
    out = []
    for name, info in parts().items():
        item = {k: v for k, v in info.items() if k != "boxes"}
        item.update(name=name, boxes=[[round(v * scale, 7) for v in b] for b in info["boxes"]])
        out.append(item)
    return {"units": "metres", "parts": out}


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1].startswith("-"):
        print(__doc__)
        sys.exit(0 if "--help" in sys.argv or "-h" in sys.argv else 1)
    target = Path(sys.argv[1])
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(document(), indent=1) + "\n", encoding="utf-8")
    print(f"{len(parts())} parts -> {target.name}")
