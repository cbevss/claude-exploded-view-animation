"""Known-answer tests for the analyser and the distance solver."""
import math
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import explode_core as core  # noqa: E402


def part(name, *boxes, **extra):
    return dict(name=name, boxes=[list(b) for b in boxes], **extra)


def solve(*items, gap=1.0, **kw):
    return core.plan_offsets(core.load_parts({"parts": list(items)}), gap=gap, **kw)


def test_parse_direction():
    assert core.parse_direction("+Z") == (2, 1)
    assert core.parse_direction("-x") == (0, -1)
    assert core.parse_direction("y") == (1, 1)
    with pytest.raises(core.PlanError):
        core.parse_direction("up")


def test_subtract_box_conserves_volume():
    plate, hole = (0, 0, 0, 10, 10, 1), (4, 4, -1, 6, 6, 2)
    pieces = core.subtract_box(plate, hole)
    assert len(pieces) == 4
    assert sum(core.volume(p) for p in pieces) == pytest.approx(100 - 4)
    assert all(core.penetration(p, hole) <= 1e-9 for p in pieces)
    assert core.subtract_box(plate, (20, 20, 0, 21, 21, 1)) == [plate]


def test_stack_of_three_known_distances():
    result = solve(part("base", (0, 0, 0, 10, 10, 2), anchor=True),
                   part("mid", (0, 0, 2, 10, 10, 3)), part("top", (0, 0, 3, 10, 10, 4)), directions=("+Z",))
    # mid: escape the base (0) + gap 1. top: must clear mid's final top (4) by the gap, from z=3.
    assert result["part_offsets"]["mid"] == pytest.approx((0, 0, 1))
    assert result["part_offsets"]["top"] == pytest.approx((0, 0, 2))
    assert [m["unit"] for m in result["moves"]] == ["top", "mid"]
    assert [m["wave"] for m in result["moves"]] == [0, 1]


def test_screw_through_drilled_board_comes_out_first():
    board = core.subtract_box((0, 0, 2, 10, 10, 3), (4, 4, 0, 6, 6, 9))
    base = core.subtract_box((0, 0, 0, 10, 10, 2), (4, 4, 1, 6, 6, 9))
    result = solve(part("base", *base, anchor=True), part("board", *board),
                   part("screw", (3, 3, 3, 7, 7, 4), (4.1, 4.1, 1, 5.9, 5.9, 3)))
    moves = {m["unit"]: m for m in result["moves"]}
    assert result["moves"][0]["unit"] == "screw"
    assert moves["screw"]["direction"] == "+Z"
    assert moves["board"]["after"] == ["screw"]
    # the screw ends above the lifted board by at least the gap
    board_top = 3 + moves["board"]["vector"][2]
    assert 1 + moves["screw"]["vector"][2] >= board_top + 1 - 1e-6


def test_direction_follows_the_only_opening():
    tray = core.subtract_box((0, 0, 0, 10, 10, 6), (2, 2, 2, 12, 8, 4))  # slot open towards +X
    result = solve(part("tray", *tray, anchor=True), part("drawer", (2, 2, 2, 10, 8, 4)))
    assert result["moves"][0]["direction"] == "+X"
    assert result["part_offsets"]["drawer"] == pytest.approx((9, 0, 0))  # 8 to clear the tray + gap


def test_group_moves_rigidly_and_equally():
    result = solve(part("base", (0, 0, 0, 10, 10, 1), anchor=True),
                   part("a", (1, 1, 1, 2, 2, 2), group="pins"), part("b", (8, 8, 1, 9, 9, 3), group="pins"))
    assert result["part_offsets"]["a"] == result["part_offsets"]["b"]


def test_subassembly_opens_inside_a_parent_that_made_room():
    result = solve(part("base", (0, 0, 0, 10, 10, 1), anchor=True),
                   part("m1", (0, 0, 1, 10, 10, 2), assembly="module"),
                   part("m2", (1, 1, 2, 9, 9, 3), assembly="module"),
                   part("lid", (0, 0, 3, 10, 10, 4)), directions=("+Z",))
    offsets = result["part_offsets"]
    assert offsets["m2"][2] - offsets["m1"][2] == pytest.approx(1)     # opened by one gap
    assert 3 + offsets["lid"][2] >= 3 + offsets["m2"][2] + 1 - 1e-6    # lid cleared the opened module


def test_solid_box_around_a_part_is_interference_not_a_solution():
    parts = core.load_parts({"parts": [part("tray", (0, 0, 0, 10, 10, 4)), part("cell", (2, 2, 1, 8, 8, 3))]})
    found = core.interferences(parts, 1e-6)
    assert found and found[0][2] == pytest.approx(2)


def test_interlock_is_reported():
    a = [(0, 0, 0, 10, 1, 1), (0, 9, 0, 10, 10, 1), (0, 1, 0, 1, 9, 1)]
    cage = a + [(9, 1, 0, 10, 9, 1), (0, 0, 1, 10, 10, 2), (0, 0, -1, 10, 10, 0)]
    result = solve(part("cage", *cage, anchor=True), part("bead", (4, 4, 0.2, 6, 6, 0.8)))
    assert result["stuck"]["bead"]["+Z"] == ["cage"]
    assert not result["moves"]


def test_axis_override_wins():
    result = solve(part("base", (0, 0, 0, 10, 10, 1), anchor=True), part("cap", (0, 0, 1, 10, 10, 2), axis="-Y"))
    assert result["moves"][0]["direction"] == "-Y"


def test_anchor_inside_a_module_only_anchors_that_module():
    result = solve(part("base", (0, 0, 0, 10, 10, 1), anchor=True),
                   part("m1", (0, 0, 1, 10, 10, 2), assembly="module"),
                   part("m2", (1, 1, 2, 9, 9, 3), assembly="module", anchor=True))
    assert result["part_offsets"]["base"] == (0, 0, 0)
    inner = next(m for m in result["moves"] if m["depth"] == 1)
    assert inner["unit"] == "m1"


def test_floating_part_takes_the_nearer_opening():
    # Open at both ends along Y, touching nothing, closer to the +Y end.
    tube = core.subtract_box((0, 0, 0, 10, 10, 10), (1, -1, 1, 9, 11, 9))
    result = solve(part("tube", *tube, anchor=True), part("board", (3, 7, 3, 7, 8, 7)), directions=("-Y", "+Y"))
    assert result["moves"][0]["direction"] == "+Y"
    assert result["part_offsets"]["board"] == pytest.approx((0, 4, 0))


def test_part_nested_with_clearance_still_leaves_its_hole():
    # The plug is 0.5 smaller than the hole all round, so no boxes touch.
    plate = core.subtract_box((0, 0, 0, 10, 10, 2), (2, 2, -1, 8, 8, 9))
    result = solve(part("plate", *plate, anchor=True), part("plug", (2.5, 2.5, 0, 7.5, 7.5, 2)), directions=("+Z",))
    assert result["part_offsets"]["plug"] == pytest.approx((0, 0, 3))


def test_view_gap():
    assert core.view_gap(150, 45, 1.0) == pytest.approx(150)
    assert core.view_gap(100, 30, 0.5) == pytest.approx(50 * math.tan(math.radians(30)))


@pytest.mark.parametrize("bad", [
    {"parts": []},
    {"parts": [{"name": "a"}]},
    {"parts": [{"name": "a", "boxes": [[0, 0, 0, 0, 1, 1]]}]},
    {"parts": [{"name": "a", "boxes": [[0, 0, 0, 1, 1, 1]]}] * 2},
    {"parts": [{"name": "a", "boxes": [[0, 0, 0, 1, 1, 1]], "ignore": ["nope"]}]},
])
def test_bad_input_is_rejected(bad):
    with pytest.raises(core.PlanError):
        core.load_parts(bad)
