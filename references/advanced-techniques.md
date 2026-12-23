# Advanced techniques

## Hierarchical reveals

`explode_assembly = "mainboard"` makes the module leave as one object, then open. Nest with `mainboard/camera`. Outer levels take the first time slots, so the viewer learns "these are the modules" before "this is what is in one". The parent level reserves space for each module's opened shape, so opening never runs into a neighbour. If the pause between levels matters editorially, edit `start` in `plan.json` and run `check_plan.py`.

## Giving a part the stage

- Set `gap_scale` above 1 on the hero so it gets more air than its neighbours; below 1 on small parts that would otherwise drift.
- Dim or desaturate everything else during the hold. Animate material values, not visibility: popping parts out breaks the assembly claim.
- Push in only after the last part has settled.

## Guidelines and callouts

Illustrators draw leader lines from a displaced part to where it sits. In 3D, add a thin emissive curve from the part's assembled position to its current one, keyed with the same offsets (`explode_motion.offsets_at`). Use them only for parts whose home is ambiguous; a full set becomes a cage. For text, project the part's position with `bpy_extras.object_utils.world_to_camera_view` per frame and composite the labels, placing them only on frames where the part is still.

## Orbit while open

An orbit adds parallax, which helps depth reading, but two motions at once cost attention. Orbit during the open hold rather than during the explosion, and keep it under about 30 degrees. `--orbit` spreads a smooth azimuth travel over the whole shot and the fit accounts for it; the camera never crops. For crane or dolly moves hand over to `blender-camera-rigging` and pass `--no-camera`, then check framing yourself.

## Containers and cutaways

A part completely enclosed by another is reported as interlocked or interfering. Model the container as two halves (two objects, each with proxies), split across the axis that needs the least separation to uncover the contents, which is the rule Li et al. apply automatically. For context, keep a ghosted copy of the assembled product behind the exploded one.

## Non-straight removal

| Case | Technique |
|---|---|
| Unscrewing | Keep the planned lift; add rotation about the screw axis, one turn per pitch of travel over the threaded length only |
| Hinged lid | Hinge first with a pivot empty, then let the plan lift it: delay its `start` |
| Slide then lift (snap hook) | Split into two moves for the same part in `plan.json`; offsets add. Give each its own `start` and `duration`, then run `check_plan.py` |
| Tilted module | Describe it with several small `COL_*` children: each becomes a world-aligned box, so many short ones hug a slope better than one long one. `explode_ignore` where they still overlap a neighbour |

`check_plan.py` accepts any number of moves per part as long as each uses the plan's monotonic ease. Every move must still end within `explode_seconds`; later motion is cut off, and `check_plan.py` reports it as `LATE`.

## Perception limits

Tversky, Morrison and Betrancourt's review found animations often fail because they are too fast or too complex to apprehend, and recommend that the structure of the animation match the structure of the idea. For exploded views that means: motion along the assembly axes, waves that correspond to real assembly steps, a still hold long enough to inspect, and, for instruction rather than advertising, a set of stills or a scrubbable version alongside the film. Agrawala et al. found people group parts by hierarchy and prefer one significant part per instruction step; if the deliverable is instructions, lower `overlap` to 0 and render one frame per wave.
