---
name: exploded-view-animation
description: "Exploded view animation in Blender or from part bounds: disassembly order and directions, collision-free travel distances, staggered explode and reassemble keyframes, camera framing that keeps every part readable. Use for teardown or assembly product shots, parts passing through each other, hidden or cropped components. Not for gears or springs (mechanical-animation), camera rigs (blender-camera-rigging) or fracture (destruction-simulation)."
license: MIT
compatibility: "Planning, checking and framing scripts need Python 3.10+ (standard library only). Extraction, keyframing and rendering need Blender 4.2 LTS or later; tested with Blender 5.3.1. The preview assembler needs Pillow."
metadata:
  author: cbevss
  version: "1.0.0"
  collection: cinematic-production-skills
  category: mechanical-animation
---

# Exploded view animation

Take a product apart on screen so a viewer understands how it is built, then put it back. The core principle: an exploded view is a claim about assembly, so order and direction come from what blocks what, never from "push everything away from the centre". Radial scaling passes screws through boards, separates parts that belong together and teaches the wrong construction.

## Settle first

Inspect before asking: the object list, parenting and collections, real dimensions and unit scale, unapplied scales, whether screws and boards are separate objects, whether the board has modelled holes, existing animation and camera.

Ask only what changes the plan (`templates/shot-brief.md`):

1. True disassembly order, or an illustrative separation? Who signs off the order?
2. Which component is the hero, and which parts must be readable enough to label?
3. Which parts move as sub-assemblies, in the client's words?
4. Delivery size, frame rate, length, loop or not, camera locked or orbiting.

## Choose the approach

| Need | Use | Avoid |
|---|---|---|
| Layered product (phone, wearable, puck) | One stacking axis, side parts on their own axis | Radial explosion |
| Parts inside trays, slots, drilled boards | Compound proxy boxes per part | One bounding box per part: everything reads as interpenetrating |
| Identical fasteners | `explode_group`: same direction, travel and timing | Per-screw distances |
| Module that should open after it leaves | `explode_assembly` (nested with `a/b`) | One flat list of 40 parts |
| Curved or diagonal removal, unscrewing, hinged covers | Hand-key that part after the plan; re-check by eye or with proxies | Forcing it into an axis |
| Sub-assembly that must leave a particular way | `"axes": {"display": "+Z"}` in the config | `explode_axis` on its members: that only steers them inside it |
| A mating the boxes cannot describe (thread, snap, press fit) | `explode_ignore` plus `explode_axis` on that part | Raising the global tolerance |
| Shot for understanding | Locked or gently breathing camera, staged waves | Orbit plus explode plus focus pull at once |

## Workflow

1. **Prepare the model.** One mesh object per removable part; apply scale; no moving part parented to another moving part. Exit: the object list matches the parts list the client would recognise.
2. **Proxies and roles.** Add `explode_boxes` (local-space boxes) or `COL_*` children to anything concave; set `explode_anchor`, `explode_group`, `explode_assembly`. Objects hidden from render are treated as helpers and left out. Exit: step 4 reports no interference.
3. **Extract.** `blender -b model.blend -t 4 --python-exit-code 1 --python "${CLAUDE_SKILL_DIR}/scripts/blender_extract.py" -- --out parts.json`. Exit: part count matches the model and the log has no `WARNING` (proxies that miss their mesh, parts parented to parts).
4. **Plan.** Copy `templates/explode-config.json` to `config.json`; set `directions` to the product's axes and the shot timings. `python "${CLAUDE_SKILL_DIR}/scripts/plan_explode.py" parts.json --config config.json --out plan.json --report`. Exit: `OK`, and the order and directions match how the product is really assembled. Read the table; do not trust it blind.
5. **Choose the view.** `python "${CLAUDE_SKILL_DIR}/scripts/fit_camera.py" parts.json plan.json --search --width 1080 --height 1350` (your delivery size). Exit: hero and labelled parts show at least 0.6 of their silhouette; no unit below 0.3.
6. **Animate and frame.** `blender -b model.blend -t 4 --python-exit-code 1 --python "${CLAUDE_SKILL_DIR}/scripts/blender_animate.py" -- --plan plan.json --azimuth 45 --elevation 20 --fps 25 --width 1080 --height 1350 --render frames --frames key --save animated.blend`. `key` renders the assembled, fully open and last frames. Exit: the printed edge distance is at least the requested margin; the stills read.
7. **Render and review** the full range with `--frames all`, then watch it at speed. Exit: `references/quality-control.md`.

## Rules and reasons

- **Restrict directions to the product's own axes** (rarely more than two or three). Viewers reconstruct the assembly by tracing parts back; arbitrary vectors cannot be traced.
- **Blockers leave first and travel further.** With one shared duration and one monotonic ease, a blocker that starts no later and travels no less far can never be caught (proof in `references/fundamentals.md`). Overshoot, back or elastic easing voids this.
- **Keep one part still.** The anchor is the viewer's reference frame; choose the chassis, not the lid.
- **Size the gap from the camera, not from taste.** Layers of depth D seen from elevation e need a clear gap of about D x tan(e) to separate on screen; a share `reveal` of that is usually enough. Set `view_elevation` and `reveal`.
- **Compactness is a feature.** Every extra unit of travel shrinks the product in frame. Prefer a lower elevation over a bigger gap.
- **Stage the motion.** Waves that follow the blocking graph, overlap 0.4 to 0.65. All at once hides the order; strictly one at a time drags.
- **Bake what was checked.** One key per frame, linear. Blender's default Bezier handles are a different curve from the one the collision check used. Motion blur samples straight lines between those keys.
- **Offsets are world space.** A parented part needs the delta through the inverse of parent world matrix times parent-inverse. The script does this; hand-written `obj.location +=` does not.
- **Frame the whole travel before rendering.** Fit every frame's bounds, and never let smoothing pull the camera closer than the fit.
- **Reassembly is the explosion reversed,** slightly faster, ending exactly on the rest transforms.
- **Say when it is illustrative.** Box proxies and straight pulls do not prove a product can be serviced that way.

## Failure, cause, fix

| Failure | Cause | Fix |
|---|---|---|
| `INTERFERENCE` on a tray, shell or board | One box around a concave part | Proxy it as floor, walls, drilled pieces (`explode_core.subtract_box`) |
| `INTERLOCKED` | Parts trap each other on the allowed axes | Make an assembly, split the container, add a direction, or set `explode_axis` |
| Parts cross mid-motion | Hand-edited timing, overshoot easing, sideways mover | Run `check_plan.py`; restore equal durations and blocker-first starts |
| Screws float far above everything | They must clear every layer that later moves up beneath them | Correct, or lower `gap_scale` on the layers; do not shorten the screws alone |
| Exploded product is a tiny column in frame | Tall stack in a landscape frame | Lower `reveal`, raise `overlap`, recompose to 4:5 or 1:1, or split sideways sub-assemblies |
| A part hidden behind its neighbour | View angle or zero sideways separation | `fit_camera.py --search`, or give it its own axis |
| Moved part jumps by twice the travel | Its parent is also in the plan | Clear parent keeping transform; use `explode_assembly` for grouping |
| Loop jumps in size at the seam | Camera smoothing or an orbit that does not close | `blender_animate.py` smooths across the seam when it reassembles and `--orbit` is 0 or 360 |
| Frames render without motion | Script ran but keys went elsewhere, or old blend rendered | Render through `blender_animate.py --render`, or the saved animated blend |

## Acceptance criteria

- `plan_explode.py` exits 0: no interference, interlock or collision.
- Removal order confirmed by someone who knows the product, or the shot is labelled illustrative.
- Every frame keeps all parts inside the margin (printed value >= `--margin`).
- Hero and labelled parts visible fraction >= 0.6 at the hold; none below 0.3.
- Exploded hold lasts at least 1 s, longer if labelled (about 0.3 s per word plus 1 s).
- Parts are back on their rest transforms in the last frame. For identical first and last images with the follow camera, hold and tail need at least `2 x --smooth / fps` seconds each (0.5 s at the defaults), or use `--camera static`.

## Scripts

| Script | Does | Command |
|---|---|---|
| `scripts/plan_explode.py` | Order, directions, distances, stagger, collision check; exit 2 if not clean | `python "${CLAUDE_SKILL_DIR}/scripts/plan_explode.py" parts.json --out plan.json --report` |
| `scripts/check_plan.py` | Continuous collision check of an edited plan, and moves that would be cut off | `python "${CLAUDE_SKILL_DIR}/scripts/check_plan.py" parts.json plan.json` |
| `scripts/fit_camera.py` | Exact framing distance and per-part visibility | `python "${CLAUDE_SKILL_DIR}/scripts/fit_camera.py" parts.json plan.json --search` |
| `scripts/blender_extract.py` | Parts JSON from a .blend | step 3 |
| `scripts/blender_animate.py` | Keys, camera, render | step 6 |

`scripts/explode_core.py`, `scripts/explode_motion.py` and `scripts/explode_framing.py` are the importable libraries behind them.

## Read when

| File | Open it when |
|---|---|
| `references/fundamentals.md` | Deriving or changing directions, distances, timing or framing maths |
| `references/workflows.md` | Preparing a real model, writing proxies, directing the shot |
| `references/advanced-techniques.md` | Sub-assemblies, callouts, orbits, cutaways, non-linear removal |
| `references/troubleshooting.md` | A plan is refused or a render looks wrong |
| `references/quality-control.md` | Before delivering |
| `references/compatibility.md` | Another Blender version or platform |
| `references/sources.md` | Checking where a claim comes from |
| `templates/shot-brief.md`, `templates/explode-config.json`, `templates/parts.schema.json` | Briefing, configuring, writing parts by hand |
| `examples/basic/` | No Blender: plan a hand-written parts file |
| `examples/intermediate/` | Proxies, groups and sub-assemblies on a modelled device |
| `examples/advanced/` | The full explode, hold, reassemble loop |

## Related skills

If a neighbour is not installed, keep to its basics, say where the boundary is, and continue.

- `mechanical-animation`: gears, springs, hinges and linkages that move as mechanisms.
- `blender-camera-rigging`: crane, dolly and orbit rigs beyond the fitted camera here.
- `cinematic-camera-movement`: choosing whether the camera should move at all.
- `product-visualisation`: import clean-up, hero angles, backdrops.
- `blender-procedural-modelling`: modelling the parts.
- `destruction-simulation`: breaking things rather than disassembling them.
