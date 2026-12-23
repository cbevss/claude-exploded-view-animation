# Sources

| Source | URL | Version or date of the source | Used for | Checked |
|---|---|---|---|---|
| Li, Agrawala, Curless, Salesin, Automated Generation of Interactive 3D Exploded View Diagrams | https://grail.cs.washington.edu/projects/exview3D/exview3D-SIG08.pdf | SIGGRAPH 2008 | Illustration conventions, blocking, minimum escape distance, hierarchy, container splitting | 2026-12-22 |
| Agrawala et al., Designing Effective Step-By-Step Assembly Instructions | https://graphics.stanford.edu/papers/assembly_instructions/assembly.pdf | SIGGRAPH 2003 | Directional blocking, hierarchy and grouping, one significant part per step | 2026-12-22 |
| Heer and Robertson, Animated Transitions in Statistical Data Graphics | https://idl.cs.washington.edu/files/2007-AnimatedTransitions-InfoVis.pdf | InfoVis 2007 | Staging, staggering to reduce occlusion, slow-in slow-out, transition length | 2026-12-22 |
| Tversky, Morrison, Betrancourt, Animation: can it facilitate? | https://hci.stanford.edu/courses/cs448b/papers/Tversky_AnimationFacilitate_IJHCS02.pdf | IJHCS 2002 | Congruence and apprehension principles | 2026-12-22 |
| Blender Python API, bpy_struct.keyframe_insert | https://docs.blender.org/api/current/bpy.types.bpy_struct.html | current (5.x) | Keying locations | 2026-12-22 |
| Blender Python API, Object | https://docs.blender.org/api/current/bpy.types.Object.html | current (5.x) | bound_box is object space | 2026-12-22 |
| Blender Python API, Camera | https://docs.blender.org/api/current/bpy.types.Camera.html | current (5.x) | lens, sensor_width, sensor_fit | 2026-12-22 |
| Blender Python API, object_utils | https://docs.blender.org/api/current/bpy_extras.object_utils.html | current (5.x) | world_to_camera_view return convention | 2026-12-22 |
| Blender Python API, anim_utils | https://docs.blender.org/api/current/bpy_extras.anim_utils.html | current (5.x) | action_get_channelbag_for_slot | 2026-12-22 |
| Blender Python API, gotchas with internal data | https://docs.blender.org/api/current/info_gotchas_internal_data_and_python_objects.html | current (5.x) | view_layer.update after changing transforms | 2026-12-22 |
| Blender 5.0 Python API release notes | https://developer.blender.org/docs/release_notes/5.0/python_api/ | 5.0 | Removal of action.fcurves, image_settings.media_type | 2026-12-22 |
| Blender 4.4 Python API release notes | https://developer.blender.org/docs/release_notes/4.4/python_api/ | 4.4 | Slotted actions | 2026-12-22 |
| Blender manual, command line arguments | https://docs.blender.org/manual/en/latest/advanced/command_line/arguments.html | latest | --python-exit-code | 2026-12-22 |
| Blender manual, parenting objects | https://docs.blender.org/manual/en/latest/scene_layout/object/editing/parent.html | latest | Parent inverse matrix, keep transform | 2026-12-22 |
| Khronos glTF 2.0 specification | https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html | 2.0 | Linear units are metres | 2026-12-22 |

The framing solution, the visibility measure, the gap-from-elevation formula and the no-collision argument for blocker-first staggering are derived in `references/fundamentals.md` and checked by the tests; they are not taken from a source.
