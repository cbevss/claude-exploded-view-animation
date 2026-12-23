# Compatibility

| Item | Status | Detail |
|---|---|---|
| Blender 5.3.1, Windows 11, Cycles CPU, background mode | Tested | build, extract, animate, frame check, render |
| Blender 4.4 to 5.2 | Documented, not tested | slotted actions since 4.4; `action.fcurves` removed in 5.0 |
| Blender 4.2 LTS | Documented, not tested | the script falls back to `action.fcurves` and sets `use_nodes` only when there is no node tree |
| Python 3.13.5 planning, checking, framing scripts | Tested | standard library only |
| Python 3.10 to 3.12 | Documented, not tested | no newer syntax is used |
| Linux | Documented, not tested | CI is configured to run the pure-Python tests on Ubuntu; Blender has not been run there |
| macOS | Conceptual | paths use `pathlib`; nothing was run |
| EEVEE renders (`--engine keep` with an EEVEE scene) | Conceptual | only Cycles was rendered |
| Perspective cameras, square pixels, landscape and portrait | Tested | framing checked against Blender's own projection |
| Fractional frame rates (29.97 as 30 / 1.001) | Tested | `render.fps` and `render.fps_base` |
| Parts under a scaled import root, opening along Y, 4:5 frame | Tested | a procedural speaker, not an imported file |
| Orthographic cameras, non-square pixels, lens shift | Conceptual | the framing solver does not handle them; use `--no-camera` |
| Scale-inheriting or rotating parents of moving parts | Tested | one static rotated and uniformly scaled parent; animated parents are not supported |
| Other DCC tools | Conceptual | any tool that can write the parts JSON and read `plan.json` |

## Version notes for Blender

- 5.0 removed the legacy action API (`action.fcurves`, `action.groups`). Curves live in a channelbag per slot.
- 5.0 added `ImageFormatSettings.media_type`; set it before `file_format`.
- `Material.use_nodes` and `World.use_nodes` print deprecation warnings in 5.3 and are not needed there.
- The EEVEE engine identifier is `BLENDER_EEVEE` from 5.0 (`BLENDER_EEVEE_NEXT` in 4.2 to 4.5).
