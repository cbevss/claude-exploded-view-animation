#!/usr/bin/env python3
"""Blender: key an exploded-view plan onto a .blend, frame it with a camera and render.

    blender -b model.blend -t 4 --python-exit-code 1 --python blender_animate.py -- \\
        --plan plan.json --save animated.blend --render frames --frames all

Motion is baked one key per frame with linear interpolation, so every whole frame shows exactly the
pose that was collision-checked (motion blur samples straight lines between those poses). The camera is fitted to the evaluated object bounds of every frame.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import explode_framing as framing  # noqa: E402
import explode_motion as motion  # noqa: E402

try:
    import bpy
    from mathutils import Matrix, Vector
    from bpy_extras.object_utils import world_to_camera_view
except ImportError:
    bpy = None


def fcurves_of(datablock):
    """F-curves of a datablock: slotted actions (4.4+) or the legacy list (4.2 LTS)."""
    adt = datablock.animation_data
    if not adt or not adt.action:
        return []
    if hasattr(adt, "action_slot"):
        from bpy_extras import anim_utils
        get = getattr(anim_utils, "action_get_channelbag_for_slot", None)
        bag = get(adt.action, adt.action_slot) if get else None
        if bag is not None:
            return list(bag.fcurves)
    return list(getattr(adt.action, "fcurves", []))


def set_linear(datablock):
    for curve in fcurves_of(datablock):
        for key in curve.keyframe_points:
            key.interpolation = "LINEAR"
        curve.update()


def world_to_local_delta(obj, delta):
    """Convert a world-space translation into a change of obj.location, honouring parents."""
    if obj.parent is None:
        return Vector(delta)
    frame = obj.parent.matrix_world @ obj.matrix_parent_inverse
    return frame.to_3x3().inverted() @ Vector(delta)


def plan_frames(plan, fps):
    c = plan["config"]
    length = motion.shot_length(c["hold_start_seconds"], c["explode_seconds"], c["hold_seconds"],
                                c["reassemble_seconds"], c["tail_seconds"])
    times = [motion.timeline(i / fps, c["hold_start_seconds"], c["explode_seconds"], c["hold_seconds"],
                             c["reassemble_seconds"]) for i in range(max(1, round(length * fps)))]
    return [motion.offsets_at(plan["moves"], t, c["easing"]) for t in times]


def local_corners(obj, depsgraph):
    """Bounding box corners with modifiers applied."""
    return [Vector(c) for c in obj.evaluated_get(depsgraph).bound_box]


def world_bounds(obj, depsgraph):
    points = [obj.matrix_world @ c for c in local_corners(obj, depsgraph)]
    return tuple(min(p[i] for p in points) for i in range(3)) + tuple(max(p[i] for p in points) for i in range(3))


def ancestors(obj):
    while obj.parent:
        obj = obj.parent
        yield obj


def set_frame_rate(scene, fps: float):
    """23.976, 29.97 and 59.94 need the integer rate plus a base of 1.001."""
    scene.render.fps = max(1, round(fps))
    scene.render.fps_base = scene.render.fps / fps


def apply_plan(plan, fps: float):
    """Key every moving object for every frame; return the per-frame world bounds used for framing."""
    scene = bpy.context.scene
    bpy.context.view_layer.update()
    missing = sorted(n for n in plan["part_offsets"] if n not in bpy.data.objects)
    if missing:
        raise SystemExit(f"blender_animate: objects in the plan are not in this file: {missing}")
    objects = {n: bpy.data.objects[n] for n in plan["part_offsets"]}
    nested = sorted(n for n, o in objects.items() if any(a.name in objects for a in ancestors(o)))
    if nested:
        raise SystemExit("blender_animate: these parts are parented to other moving parts, which would apply "
                         f"the parent's travel twice: {nested}. Clear the parent with keep transform.")
    rest = {n: o.location.copy() for n, o in objects.items()}
    depsgraph = bpy.context.evaluated_depsgraph_get()
    bounds = {n: world_bounds(o, depsgraph) for n, o in objects.items()}
    frames = plan_frames(plan, fps)
    set_frame_rate(scene, fps)
    scene.frame_start, scene.frame_end = 1, len(frames)
    boxes = []
    for index, offsets in enumerate(frames, 1):
        current = []
        for name, obj in objects.items():
            delta = offsets.get(name, (0.0, 0.0, 0.0))
            obj.location = rest[name] + world_to_local_delta(obj, delta)
            obj.keyframe_insert("location", frame=index)
            b = bounds[name]
            current.append(tuple(b[i] + delta[i % 3] for i in range(6)))
        boxes.append(current)
    for obj in objects.values():
        set_linear(obj)
    return boxes


def add_camera(boxes, args, loop=False):
    scene = bpy.context.scene
    data = bpy.data.cameras.new("ExplodeCamera")
    data.lens, data.sensor_width, data.sensor_fit = args.lens, args.sensor, "AUTO"
    cam = bpy.data.objects.new("ExplodeCamera", data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    n = len(boxes)
    azimuths = [args.azimuth + args.orbit * motion.smoothstep(i / max(1, n - 1)) for i in range(n)]
    tan_h, tan_v = framing.half_tangents(args.lens, args.sensor, args.width, args.height)
    track = framing.camera_track(boxes, azimuths, [args.elevation] * n, tan_h, tan_v,
                                 args.margin, args.camera, args.smooth, loop)
    previous = None
    for index, step in enumerate(track, 1):
        right, up, forward = (Vector(a) for a in step["axes"])
        rotation = Matrix((right, up, -forward)).transposed()
        euler = rotation.to_euler("XYZ", previous) if previous else rotation.to_euler("XYZ")
        previous = euler
        cam.location, cam.rotation_euler = Vector(step["position"]), euler
        cam.keyframe_insert("location", frame=index)
        cam.keyframe_insert("rotation_euler", frame=index)
    set_linear(cam)
    data.clip_start = min(s["distance"] for s in track) / 100
    data.clip_end = max(s["distance"] for s in track) * 10
    return cam


def frame_extremes(names, cam, frame_numbers):
    """Smallest distance of any part corner to the frame edge (negative = cropped), by Blender's projection."""
    scene = bpy.context.scene
    depsgraph = bpy.context.evaluated_depsgraph_get()
    corners = {n: local_corners(bpy.data.objects[n], depsgraph) for n in names}
    worst = 1.0
    for number in frame_numbers:
        scene.frame_set(number)
        for name, local in corners.items():
            matrix = bpy.data.objects[name].matrix_world
            for corner in local:
                ndc = world_to_camera_view(scene, cam, matrix @ corner)
                worst = min(worst, ndc.x, ndc.y, 1 - ndc.x, 1 - ndc.y)
    return worst


def open_frame(plan, fps):
    """First frame number at which everything has arrived."""
    c = plan["config"]
    return math.ceil(round((c["hold_start_seconds"] + c["explode_seconds"]) * fps, 6)) + 1


def parse_frames(text, last, opened):
    if text == "all":
        return list(range(1, last + 1))
    if text == "key":
        return sorted({1, min(opened, last), last})
    if text == "none":
        return []
    frames = [int(t) for t in text.split(",")]
    if any(not 1 <= f <= last for f in frames):
        raise SystemExit(f"blender_animate: frames must be between 1 and {last}")
    return frames


def build_parser():
    p = argparse.ArgumentParser(prog="blender_animate.py", description="Animate and render an exploded view.")
    p.add_argument("--plan", required=bpy is not None, help="plan JSON from plan_explode.py")
    p.add_argument("--fps", type=float, default=24, help="fractional rates such as 29.97 are accepted")
    p.add_argument("--width", type=int, default=960)
    p.add_argument("--height", type=int, default=540)
    p.add_argument("--azimuth", type=float, default=35)
    p.add_argument("--elevation", type=float, default=25)
    p.add_argument("--orbit", type=float, default=0, help="degrees of azimuth travel over the shot")
    p.add_argument("--lens", type=float, default=85)
    p.add_argument("--sensor", type=float, default=36)
    p.add_argument("--margin", type=float, default=0.08)
    p.add_argument("--camera", choices=("follow", "static"), default="follow")
    p.add_argument("--smooth", type=int, default=6, help="camera smoothing half-window in frames")
    p.add_argument("--no-camera", action="store_true", help="keep the scene's camera")
    p.add_argument("--save", help="write the animated .blend here")
    p.add_argument("--render", help="folder for PNG frames")
    p.add_argument("--frames", default="all", help="'all', 'none', 'key' (assembled, fully open, last) or a comma-separated list")
    p.add_argument("--engine", choices=("CYCLES", "keep"), default="CYCLES")
    p.add_argument("--samples", type=int, default=48)
    p.add_argument("--report", help="write a JSON report (frame count, framing margin) here")
    return p


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    parser = build_parser()
    args = parser.parse_args(argv)
    if bpy is None:
        parser.error("run inside Blender: blender -b model.blend --python blender_animate.py -- --plan plan.json")
    plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
    if not plan.get("ok"):
        raise SystemExit("blender_animate: the plan is not clean; run plan_explode.py --report and fix it")
    scene = bpy.context.scene
    boxes = apply_plan(plan, args.fps)
    scene.render.resolution_x, scene.render.resolution_y = args.width, args.height
    scene.render.resolution_percentage = 100
    scene.render.pixel_aspect_x = scene.render.pixel_aspect_y = 1.0
    edge = None
    if not args.no_camera:
        loop = plan["config"]["reassemble_seconds"] > 0 and args.orbit % 360 == 0
        cam = add_camera(boxes, args, loop)
        edge = frame_extremes(plan["part_offsets"], cam, range(1, len(boxes) + 1))
        print(f"blender_animate: closest any part comes to the frame edge: {edge:.4f} of the frame")
    wanted = parse_frames(args.frames, len(boxes), open_frame(plan, args.fps)) if args.render else []
    if args.report:
        Path(args.report).write_text(json.dumps({
            "frames": len(boxes), "open_frame": open_frame(plan, args.fps), "fps": args.fps, "min_edge_margin": edge,
            "blender": bpy.app.version_string}, indent=1) + "\n", encoding="utf-8")
    if args.save:
        scene.frame_set(1)
        bpy.ops.wm.save_as_mainfile(filepath=str(Path(args.save).resolve()))
    if wanted:
        if args.engine == "CYCLES":
            scene.render.engine = "CYCLES"
            scene.cycles.device = "CPU"
            scene.cycles.samples = args.samples
            scene.cycles.use_denoising = True
            scene.cycles.seed = 0
        image = scene.render.image_settings
        if hasattr(image, "media_type"):
            image.media_type = "IMAGE"
        image.file_format = "PNG"
        out = Path(args.render).resolve()
        out.mkdir(parents=True, exist_ok=True)
        for number in wanted:
            scene.frame_set(number)
            scene.render.filepath = str(out / f"frame_{number:04d}.png")
            bpy.ops.render.render(write_still=True)
    print(f"blender_animate: {len(boxes)} frames keyed, {len(wanted)} rendered")


if __name__ == "__main__":
    main()
