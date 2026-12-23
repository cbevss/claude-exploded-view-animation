# Fundamentals

Contents: the illustration conventions; proxies; blocking and order; distances; timing and the no-collision property; framing; visibility; gap from camera elevation.

## The conventions being implemented

Li, Agrawala, Curless and Salesin distilled these from technical illustration and built them into an exploded-view system (SIGGRAPH 2008):

| Convention | Meaning | Here |
|---|---|---|
| Blocking constraints | Parts leave in unblocked directions | blocking table and removal loop |
| Visibility | Parts of interest can be seen | gap sizing, `fit_camera.py` |
| Compactness | Move no further than needed | minimal travel per unit |
| Canonical directions | Few axes, taken from the object | `directions` |
| Part hierarchy | Sub-assemblies separate first, then open | `assembly` |

Their system also splits containers with a cutting plane and computes blocking on real geometry. This skill does neither: it works on box proxies, and container splitting is a modelling step you do yourself.

## Proxies

A part is a union of axis-aligned boxes. Rules:

- Boxes of different parts may touch but not overlap by more than the tolerance (default: model diagonal / 10 000).
- A concave part needs several boxes. A tray is a floor and four walls; a drilled board is the plate minus its holes (`subtract_box` returns up to six pieces per hole).
- A screw is a head box and a shank box. The hole in the board proxy must be slightly larger than the shank box.
- Proxies err outward on convex corners (a rounded corner stays square) and must not err inward anywhere a neighbour sits.

## Blocking and order

Unit A is blocked by unit B along direction d if sweeping any box of A along d, without limit, would pass into a box of B: their projections on the two other axes overlap by more than the tolerance, and B's far face is ahead of A's near face.

Order, repeated until only the anchor remains:

1. Among remaining units, list every (unit, direction) not blocked by another remaining unit.
2. Take the pair with the shortest escape: the travel needed to clear the bounds of the remaining units it touches or is nested with (bounds overlapping on all three axes, such as a driver in its baffle hole). A unit that does neither is measured against the anchor. Ties go to the earlier entry in `directions`, then to the name.
3. Record which already-removed units had been blocking it; remove it.

If no pair exists the set is interlocked and the planner reports who blocks whom. Removing a part never blocks another, so this greedy loop cannot paint itself into a corner for single straight pulls; it can only fail when no straight-pull order exists on the given axes with these units.

A group is one unit with all its members' boxes, so it can only leave along a direction free for every member. An assembly is one unit at its parent's level and is analysed again inside.

**Wave** = longest chain of blockers behind a unit (0 = nothing in its way). Units in the same wave never block each other along their removal direction, so they start together.

## Distances

Solved from the innermost unit (removed last) outwards, so each gets the smallest offset compatible with what is already placed. For unit u along direction d, travel is the largest of:

1. Clearing the final bounds of the placed units it touched or was nested with when assembled, plus the gap. This stops a button that merely sits in a slot from "exploding" by zero.
2. Ending beyond every placed unit it was originally blocking, plus the gap. This preserves stacking order.
3. Any further push needed so that no box is within the gap, along d, of a placed box it overlaps sideways.

The effective gap is `gap x gap_scale` of the unit; for a group or sub-assembly that is the largest `gap_scale` among its members, so a hero inside a module also lifts the module further. Default gap: `gap_ratio` 0.12 of the model diagonal. Sub-assemblies are solved first and the parent level makes room for their opened shape.

## Timing

With n time slots, total time T and overlap k in [0, 1], one move lasts `d = T / (1 + (n - 1)(1 - k))` and slots start `d (1 - k)` apart. n = 4, T = 2 s, k = 0.55 gives d = 0.85 s and starts 0.38 s apart.

Outer hierarchy levels take the first slots; inner levels follow. A monotonic ease is required. Smootherstep `6x^5 - 15x^4 + 10x^3` has zero velocity and acceleration at both ends and peaks at 1.875 times the average speed.

### Why a blocker-first stagger cannot collide

Let B be ahead of A along d with initial clearance g0 >= 0, final offsets oB and oA, the same duration and the same monotonic ease e into [0, 1], and B starting no later. Separation is `g0 + oB eB - oA eA` with `eB >= eA`, hence at least `g0 + (oB - oA) eA`. That is linear in eA between g0 and `g0 + oB - oA` (the final clearance, which the solver makes at least the gap), so it never goes negative.

The argument covers pairs on the same axis. Sideways movers are not covered, so every plan is also tested continuously: time is split at every start and end; inside an interval each offset is monotonic, so the box swept by each part bounds its motion; overlapping sweeps are bisected, up to 24 times, so only an overlap shorter than about 1/16 000 000 of an interval can escape. When a pair hits, the later-removed unit is delayed by a tenth of a move and the schedule rescaled.

## Framing

For camera basis (right, up, forward) and a point at camera-space (x, y, z), with horizontal half-angle tangent t and camera distance D behind the reference plane, the point is in frame when `|x - px| <= (z + D) t`. Over all points, the smallest D satisfying it is

`D = (max(x - z t) - min(x + z t)) / (2 t)`

and the same vertically; take the larger. A margin m per side replaces t by `t (1 - 2m)`. This is exact for the points supplied; no bounding-sphere slack.

Blender's `sensor_fit = AUTO` applies the sensor size to the longer image side, so for 16:9, `tan_h = sensor / (2 lens)` and `tan_v = tan_h x 9/16`. An 85 mm lens on 36 mm gives a horizontal field of 23.9 degrees.

Moving camera: aim at the smoothed centre of each frame's bounds, compute the distance needed for that aim, then apply a max filter followed by a mean filter of the same half-width. Every value averaged comes from a window that includes the current frame, so the result never drops below the requirement. For a loop both filters and the aim smoothing wrap around, so the last frame leads into the first; clamped windows left a 28 % distance jump at the seam of the example device in 16:9.

## Visibility

`fit_camera.py` casts a grid of rays through the proxy boxes. A unit's visible fraction is the number of rays on which it is the first hit divided by the number that hit it at all. It measures occlusion, not legibility: a part can score 1.0 and still be too small to read, so also check its size in the still.

## Gap from camera elevation

A layer of horizontal depth D seen from elevation e covers `D sin(e)` of screen height; a vertical gap g covers `g cos(e)`. To uncover a share r of the layer below: `g = r D tan(e)`. D = 150 mm, e = 24 degrees, r = 0.45 gives 30 mm. The formula assumes layers stacked along Z. For a product that opens sideways set `gap` or `gap_ratio` instead. Halving the elevation roughly halves the travel needed. This is an orthographic approximation, close for long lenses.
