# Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `INTERFERENCE a / b` | Bounding box around a concave or drilled part; or the model really intersects | Add proxy boxes; if the mesh intersects (thread, press fit), `explode_ignore` and `explode_axis` |
| `INTERLOCKED x: blocked +Z by ...` | No straight pull is free on the allowed axes | Read the blockers: often a screw proxy too fat for its hole, or a hook that needs its own direction |
| `COLLISION a / b at t=` | Could not be resolved by delaying | Change `overlap` to 0, then `directions` or `axis` for the sideways mover |
| Part leaves through a floor or wall | The wall has no proxy box there, or the part's `ignore` hides it | Complete the proxies; remove the `ignore` |
| Two parts that should move together separate | They are separate units | Same `explode_group`, or join them |
| Group reported interlocked, members alone would be free | One member is trapped | Split the group |
| Nothing moves in the rendered file | Rendered the original blend | Use `--render` on the same run or render the `--save` output |
| Motion eases differently from the plan | Keys were re-interpolated in the graph editor | Re-run `blender_animate.py`; it sets linear keys |
| `objects in the plan are not in this file` | Parts renamed after extraction | Extract and plan again |
| `parented to other moving parts` | Travel would apply twice | Clear parent keeping transform; group with `explode_assembly` |
| Camera shows black or clips parts | With `--no-camera`, the scene camera's clip start is larger than a small product | Set clip start to about distance / 100; the built-in camera does this |
| Python error but Blender exits 0 | Flag missing | `--python-exit-code 1` before `--python` |
| Script output seems missing | Blender's own lines print after Python's in captured logs | Search the whole log, not its tail |
| `fcurves` attribute error in your own script | Blender 5.0 removed `action.fcurves` | Use `bpy_extras.anim_utils.action_get_channelbag_for_slot` |
| Stale `matrix_world` after setting location | Not yet evaluated | `bpy.context.view_layer.update()` |
| Loop jumps | Orbit that does not close, or reassemble 0 | `--orbit 0` or 360, set `reassemble_seconds` |
| `LATE x` from `check_plan.py` | An edited move ends after `explode_seconds` | Shorten it, or raise `explode_seconds` in the plan's `config` |
| `WARNING proxies of x do not match` | Proxy boxes written in the wrong space or scale | `explode_boxes` is in the object's local space; `COL_*` children are placed like any child |
| A part is missing from `parts.json` | Hidden from render, not a mesh, or `explode_skip` | The extractor lists what it left out; unhide or convert it |
| `more than one anchor at the same level` | Two anchors among parts that move together | Keep one; an anchor inside a sub-assembly holds that sub-assembly's own level |
