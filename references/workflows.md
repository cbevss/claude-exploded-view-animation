# Workflows

## 1. Preparing a supplied CAD or DCC model

1. Import, then check scale: measure a known dimension. glTF linear units are metres.
2. Separate what a technician would remove; join what never comes apart (a chip soldered to a board may stay joined unless the shot is about it).
3. Apply scale (`Object > Apply > Scale`) so proxies and bounds are honest. Rotation can stay, but axis-aligned boxes around a rotated part are loose; model its proxies explicitly.
4. Unparent moving parts from each other, keeping transforms. Parent everything to one static empty if you need to reposition the product.
5. Name parts as the client names them; the names become the report and the callouts.
6. Set `explode_skip` on floors and backdrops. Objects hidden from render (boolean cutters) are left out and listed. Curves and text are left out too: convert a cable to a mesh if it should move.

Decision: more than about 25 visible parts? Group fasteners and passives, make assemblies, and show at most five or six units at the first level.

## 2. Writing proxies

| Shape | Proxy |
|---|---|
| Plate, cell, chip | one box (the default) |
| Tray, shell, frame | floor plus walls |
| Wall with a slot | `subtract_box(wall, slot)` |
| Drilled board | `subtract_box` per hole |
| Screw, pin, post | head box plus shank box |
| Ring, gasket | four bars |
| L-bracket | two boxes |

Three ways to attach them, in the order the extractor looks:

```python
obj["explode_boxes"] = json.dumps([[x0, y0, z0, x1, y1, z1], ...])   # object local space
# or: child cube objects named COL_<anything>; hide them from render (viewport hiding is fine too)
# or: nothing, and the evaluated bounding box is used
```

Run the planner. Each `INTERFERENCE` line names two parts and a depth: fix the proxy of the concave one. Use `explode_ignore = "other_part"` only for a deliberate overlap, because it also removes that pair from blocking and collision tests.

## 3. Planning and reading the report

For each row ask: could a technician pull this part that way at that moment? Typical corrections:

| Report shows | Do |
|---|---|
| A cover leaving sideways because that is shorter | `explode_axis = "+Z"`; for a sub-assembly, `"axes": {"display": "+Z"}` in the config |
| A part that floats free leaving at the wrong end | Remove the unwanted entry from `directions`, or `explode_axis` |
| Battery leaving before the screws that hold its bracket | Model the bracket and give it proxies that block |
| A flex cable or adhesive not represented | Add it as a part, or note the shot as illustrative |
| Wrong anchor | `explode_anchor` on the chassis |
| Too many simultaneous movers | Lower `overlap`, or group |

## 4. Choosing the view

1. `fit_camera.py --search` ranks 50 angle pairs by the worst-shown unit. Pass the delivery `--width` and `--height`.
2. Among the good ones, prefer the angle the product is normally photographed from, and keep a vertical stack close to screen vertical. A product that opens front to back needs a steep side view (azimuth 60 to 75), or its layers hide each other.
3. Elevation 15 to 30 degrees shows both the stack and the face of each layer. Under 10 degrees, faces vanish; over 45, the gaps close up.
4. Lens 70 to 100 mm keeps identical parts near and far the same apparent size.

## 5. Timing a shot

| Shot length | Hold | Explode | Open hold | Reassemble | Rest |
|---|---|---|---|---|---|
| 5 s (the example) | 0.25 | 2.0 | 1.0 | 1.5 | 0.25 |
| 8 s | 0.5 | 2.8 | 2.0 | 2.0 | 0.7 |
| 15 s with callouts | 1.0 | 4.0 | 6.0 | 3.0 | 1.0 |

These are starting points from editing practice, not measured optima. Heer and Robertson found staged transitions helped readers track items in data graphics and, citing earlier work, suggest times around one second; a single part's move of 0.7 to 1.2 s follows the same reasoning. Set `hold_start_seconds`, `explode_seconds`, `hold_seconds`, `reassemble_seconds` and `tail_seconds`. For a one-way film set `reassemble_seconds` to 0.

## 6. Animating and rendering

1. Render the assembled and fully open frames first (`--frames key`, which adds the last frame) and fix lighting and materials there.
2. Check reflective parts at the open state: faces that were hidden now see the lights.
3. Render all frames as PNG, then encode. Never render straight to a movie file for a long job.
4. Loop: keep `--orbit 0` or a full 360, so the camera closes. The follow camera is smoothed across the seam; look at the last frame followed by the first.

## 7. Hand-finishing

After the plan is baked, a part may get its own flourish (a screw spin around its axis, a cover that hinges open before lifting). Add it on rotation channels or on a child object, keep the location keys as they are, and watch the result: the collision check knows nothing about rotation.
