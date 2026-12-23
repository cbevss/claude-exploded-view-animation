"""Stagger, easing, collision check and camera maths."""
import math
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import explode_core as core  # noqa: E402
import explode_framing as framing  # noqa: E402
import explode_motion as motion  # noqa: E402


def test_stagger_known_answers():
    assert motion.stagger(4, 2.0, 1.0) == pytest.approx((2.0, 0.0))
    assert motion.stagger(4, 2.0, 0.0) == pytest.approx((0.5, 0.5))
    duration, delay = motion.stagger(3, 2.0, 0.5)
    assert (duration, delay) == pytest.approx((1.0, 0.5))
    assert 2 * delay + duration == pytest.approx(2.0)


@pytest.mark.parametrize("name", sorted(motion.EASINGS))
def test_easings_are_monotonic_and_bounded(name):
    values = [motion.ease(name, i / 500) for i in range(501)]
    assert values[0] == 0 and values[-1] == pytest.approx(1)
    assert all(b >= a - 1e-12 for a, b in zip(values, values[1:]))
    assert motion.ease(name, -1) == 0 and motion.ease(name, 2) == pytest.approx(1)


def test_smootherstep_midpoint_and_peak_speed():
    assert motion.smootherstep(0.5) == pytest.approx(0.5)
    slope = (motion.smootherstep(0.5001) - motion.smootherstep(0.4999)) / 0.0002
    assert slope == pytest.approx(1.875, abs=1e-4)


def parts(*items):
    return core.load_parts({"parts": [{"name": n, "boxes": [list(b)]} for n, b in items]})


def move(name, vector, start=0.0, duration=1.0):
    return {"parts": [name], "vector": list(vector), "start": start, "duration": duration}


def test_collision_between_samples_is_found():
    # A thin blade crosses a thin wall completely between t=0 and t=1.
    scene = parts(("blade", (0, 0, 0, 0.01, 1, 1)), ("wall", (5, 0, 0, 5.01, 1, 1)))
    hits = motion.find_collisions(scene, [move("blade", (10, 0, 0))], "linear", 1e-4)
    assert hits and 0.45 < hits[0]["time"] < 0.55


def test_very_brief_crossing_is_found():
    # Two foils meet for about 2e-5 of the move.
    scene = parts(("foil", (0, 0, 0, 1e-4, 1, 1)), ("film", (5.0301, 0, 0, 5.0302, 1, 1)))
    assert motion.find_collisions(scene, [move("foil", (10, 0, 0))], "linear", 1e-6)


def test_follower_with_shorter_travel_and_later_start_is_safe():
    scene = parts(("low", (0, 0, 0, 1, 1, 1)), ("high", (0, 0, 1, 1, 1, 2)))
    moves = [move("high", (0, 0, 5)), move("low", (0, 0, 3), start=0.3)]
    assert motion.find_collisions(scene, moves, "smootherstep", 1e-4) == []
    wrong_order = [move("low", (0, 0, 3)), move("high", (0, 0, 5), start=0.3)]
    assert motion.find_collisions(scene, wrong_order, "smootherstep", 1e-4)


def test_scheduler_delays_the_later_unit_until_clean():
    scene = parts(("slider", (0, 0, 0, 1, 1, 1)), ("bar", (2, -1, 0, 3, 1, 1)))
    moves = [dict(move("bar", (0, 4, 0)), unit="bar", depth=0, wave=0, rank=0),
             dict(move("slider", (5, 0, 0)), unit="slider", depth=0, wave=0, rank=1)]
    timed, hits, delayed = motion.scheduled_without_collisions(scene, moves, 2.0, 0.8, "smootherstep", 1e-4)
    assert hits == [] and delayed.get("slider", 0) > 0
    assert max(m["start"] + m["duration"] for m in timed) == pytest.approx(2.0)


def test_timeline_reassembly_is_reverse():
    args = (0.5, 2.0, 1.0, 1.0)
    assert motion.timeline(0.2, *args) == 0
    assert motion.timeline(1.5, *args) == pytest.approx(1.0)
    assert motion.timeline(3.0, *args) == 2.0
    assert motion.timeline(4.0, *args) == pytest.approx(1.0)
    assert motion.timeline(9.0, *args) == 0
    assert motion.shot_length(0.5, 2.0, 1.0, 1.0, 0.5) == pytest.approx(5.0)
    assert motion.shot_length(0.5, 2.0, 1.0, 0.0, 0.5) == pytest.approx(3.5)


def test_fit_cube_head_on():
    axes = framing.basis(0, 0)
    points = framing.corners([(-1, -1, -1, 1, 1, 1)])
    position, distance = framing.fit(points, axes, 0.5, 0.5, margin=0.0)
    # the near face (depth -1) limits: (distance - 1) * 0.5 = 1
    assert distance == pytest.approx(3.0)
    assert position == pytest.approx((0, -3, 0))


@pytest.mark.parametrize("azimuth,elevation", [(0, 0), (35, 25), (-60, 45), (170, -10)])
def test_fit_touches_the_margin_and_never_crosses_it(azimuth, elevation):
    axes = framing.basis(azimuth, elevation)
    tan_h, tan_v = framing.half_tangents(85, 36, 1920, 1080)
    points = framing.corners([(-3, -1, 0, 2, 4, 1), (1, 1, 2, 2, 2, 7)])
    position, _ = framing.fit(points, axes, tan_h, tan_v, margin=0.1)
    edge = min(min(u, v, 1 - u, 1 - v) for u, v, _ in
               (framing.project(p, position, axes, tan_h, tan_v) for p in points))
    assert edge == pytest.approx(0.1, abs=1e-9)


def test_half_tangents_follow_auto_fit():
    assert framing.half_tangents(36, 36, 200, 100) == pytest.approx((0.5, 0.25))
    assert framing.half_tangents(36, 36, 100, 200) == pytest.approx((0.25, 0.5))


def test_envelope_never_drops_below_the_input():
    values = [1, 1, 5, 2, 2, 9, 1, 1, 1]
    out = framing.envelope(values, 2)
    assert all(o >= v - 1e-12 for o, v in zip(out, values))


def test_follow_track_never_crops():
    frames = [[(-1, -1, 0, 1, 1, 1), (-1, -1, 1 + k * 0.3, 1, 1, 2 + k * 0.3)] for k in range(30)]
    tan_h, tan_v = framing.half_tangents(85, 36, 960, 540)
    track = framing.camera_track(frames, [35] * 30, [25] * 30, tan_h, tan_v, margin=0.05, window=4)
    for boxes, step in zip(frames, track):
        for p in framing.corners(boxes):
            u, v, _ = framing.project(p, step["position"], step["axes"], tan_h, tan_v)
            assert 0.05 - 1e-9 <= u <= 0.95 + 1e-9 and 0.05 - 1e-9 <= v <= 0.95 + 1e-9


def test_looping_track_has_no_jump_at_the_seam():
    # Short holds: the smoothing window reaches into the motion at both ends of the shot.
    heights = [0, 0, 2, 5, 8, 10, 10, 10, 9, 7, 4, 2, 1, 0]
    frames = [[(-1, -1, 0, 1, 1, 1), (-1, -1, 1 + h, 1, 1, 2 + h)] for h in heights]
    tan_h, tan_v = framing.half_tangents(85, 36, 960, 540)

    def distances(loop):
        return [s["distance"] for s in framing.camera_track(frames, [35] * 14, [25] * 14, tan_h, tan_v,
                                                            window=2, loop=loop)]
    d = distances(True)
    assert abs(d[-1] - d[0]) <= max(abs(a - b) for a, b in zip(d, d[1:]))
    needed = [framing.camera_track([f], [35], [25], tan_h, tan_v, window=0)[0]["distance"] for f in frames]
    assert all(a >= b * 0.98 for a, b in zip(d, needed))


def test_visibility_of_a_hidden_box():
    axes = framing.basis(0, 0)
    boxes = {"front": [(-1, 0, -1, 1, 0.1, 1)], "back": [(-0.4, 1, -0.4, 0.4, 1.1, 0.4)]}
    seen = framing.visibility(boxes, (0, -5, 0), axes, 0.3, 0.3, 60, 60)
    assert seen["front"]["visible"] == 1 and seen["back"]["visible"] == 0
