"""Run inside Blender by test_cli.py: compare evaluated positions and projection with the pure maths."""
import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import blender_animate as animate  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
plan_path, report_path = argv[argv.index("--plan") + 1], argv[argv.index("--report") + 1]
plan = json.loads(Path(plan_path).read_text(encoding="utf-8"))

# Parent one part under a rotated, scaled empty without moving it: travel must stay world-space.
parent = bpy.data.objects.new("tilted", None)
bpy.context.scene.collection.objects.link(parent)
parent.rotation_euler = (0.4, -0.3, 1.1)
parent.scale = (2.0, 2.0, 2.0)
bpy.context.view_layer.update()
child = bpy.data.objects["battery"]
child.parent = parent
child.matrix_parent_inverse = parent.matrix_world.inverted()
bpy.context.view_layer.update()
# Proxies on a viewport-hidden child: Blender leaves matrix_world stale, the extractor must not use it.
import blender_extract as extractor  # noqa: E402
host = bpy.data.objects["memory"]
proxy = bpy.data.objects.new("COL_memory", host.data)
bpy.context.scene.collection.objects.link(proxy)
proxy.parent = host
proxy.hide_viewport = proxy.hide_render = True
held = host["explode_boxes"]
del host["explode_boxes"]
hidden_mesh = bpy.data.objects.new("cutter", host.data)
bpy.context.scene.collection.objects.link(hidden_mesh)
hidden_mesh.hide_render = True
bpy.context.view_layer.update()
extracted = {p["name"]: p for p in extractor.extract()["parts"]}
got = extracted["memory"]
hidden_proxy_error = max(abs(a - b) for a, b in zip(got["boxes"][0], got["bounds"]))
cutter_left_out = "cutter" not in extracted
host["explode_boxes"] = held

# A modifier that enlarges a part must be framed at its evaluated size.
stretched = bpy.data.objects["speaker"]
array = stretched.modifiers.new("test_array", "ARRAY")
array.count = 3
bpy.context.view_layer.update()
raw = max(v.co.x for v in stretched.data.vertices)
rest = {n: bpy.data.objects[n].matrix_world.translation.copy() for n in plan["part_offsets"]}

fps = 24
boxes = animate.apply_plan(plan, fps)
args = animate.build_parser().parse_args(["--plan", plan_path, "--orbit", "30"])
bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y = args.width, args.height
speaker_index = list(plan["part_offsets"]).index("speaker")
speaker_box = boxes[0][speaker_index]
modifier_counted = speaker_box[3] - stretched.matrix_world.translation.x > 2 * raw
camera = animate.add_camera(boxes, args)
frames = animate.plan_frames(plan, fps)
error = parented = 0.0
for number in range(1, len(frames) + 1, 7):
    bpy.context.scene.frame_set(number)
    for name, start in rest.items():
        expected = start + Vector(frames[number - 1].get(name, (0, 0, 0)))
        miss = (bpy.data.objects[name].matrix_world.translation - expected).length
        error = max(error, miss)
        if name == "battery":
            parented = max(parented, miss)
edge = animate.frame_extremes(plan["part_offsets"], camera, range(1, len(frames) + 1))

# Portrait output: sensor_fit AUTO must apply the sensor to the height.
portrait = animate.build_parser().parse_args(["--plan", plan_path, "--width", "540", "--height", "960"])
bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y = portrait.width, portrait.height
tall = animate.add_camera(boxes, portrait)
portrait_edge = animate.frame_extremes(plan["part_offsets"], tall, range(1, len(frames) + 1))
animate.set_frame_rate(bpy.context.scene, 29.97)
ntsc = bpy.context.scene.render.fps / bpy.context.scene.render.fps_base
Path(report_path).write_text(json.dumps({"max_position_error": error, "modifier_counted": modifier_counted,
                                         "ntsc": ntsc,
                                         "hidden_proxy_error": hidden_proxy_error, "cutter_left_out": cutter_left_out, "parented_error": parented,
                                         "min_edge_margin": edge, "portrait_edge_margin": portrait_edge}), encoding="utf-8")
print("checks", error, parented, edge, portrait_edge)
