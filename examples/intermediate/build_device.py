#!/usr/bin/env python3
"""Blender: build the fictional handheld device of device_spec.py, with proxies, materials and lights.

    blender -b --factory-startup -t 4 --python-exit-code 1 --python build_device.py -- --out out/device.blend
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import device_spec as spec  # noqa: E402

try:
    import bpy
    import bmesh
    from mathutils import Matrix, Vector
except ImportError:
    bpy = None

S = 0.001  # millimetres to Blender units (metres)


def material(name, colour, metallic=0.0, roughness=0.4, emission=None, alpha=1.0):
    mat = bpy.data.materials.new(name)
    if mat.node_tree is None:  # Blender 4.2; later versions always have one
        mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*colour, 1)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Alpha"].default_value = alpha
    if emission:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1)
        bsdf.inputs["Emission Strength"].default_value = 0.55
    return mat


def outline(cx, cy, w, h, radius, segments=8):
    """Counter-clockwise rounded rectangle in millimetres."""
    points = []
    for quadrant, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        ox, oy = cx + sx * (w / 2 - radius), cy + sy * (h / 2 - radius)
        for i in range(segments + 1):
            a = math.radians(90 * quadrant + 90 * i / segments)
            points.append((ox + radius * math.cos(a), oy + radius * math.sin(a)))
    return points


def circle(cx, cy, r, segments=32):
    return [(cx + r * math.cos(2 * math.pi * i / segments), cy + r * math.sin(2 * math.pi * i / segments))
            for i in range(segments)]


def prism(bm, loop, z0, z1, slot=0):
    low = [bm.verts.new((x * S, y * S, z0 * S)) for x, y in loop]
    high = [bm.verts.new((x * S, y * S, z1 * S)) for x, y in loop]
    faces = [bm.faces.new(list(reversed(low))), bm.faces.new(high)]
    n = len(loop)
    faces += [bm.faces.new((low[i], low[(i + 1) % n], high[(i + 1) % n], high[i])) for i in range(n)]
    for face in faces:
        face.material_index = slot


def ring(bm, outer, inner, z0, z1):
    """Wall between two loops with the same vertex count."""
    verts = [[bm.verts.new((x * S, y * S, z * S)) for x, y in loop] for loop, z in
             ((outer, z0), (outer, z1), (inner, z1), (inner, z0))]
    n = len(outer)
    for a, b in ((0, 1), (1, 2), (2, 3), (3, 0)):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((verts[a][i], verts[a][j], verts[b][j], verts[b][i]))


def new_object(name, fill, materials, bevel=0.25):
    bm = bmesh.new()
    fill(bm)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for mat in materials:
        mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    if bevel:
        mod = obj.modifiers.new("edge", "BEVEL")
        mod.width, mod.segments, mod.limit_method = bevel * S, 2, "ANGLE"
    return obj


def cut(target, cutters):
    """Boolean difference, applied, then the cutter objects are removed."""
    bpy.context.view_layer.objects.active = target
    for index, cutter in enumerate(cutters):
        if not cutter.data.materials and target.data.materials:
            cutter.data.materials.append(target.data.materials[0])  # no empty slot after the cut
        mod = target.modifiers.new(f"cut{index}", "BOOLEAN")
        mod.operation, mod.object, mod.solver = "DIFFERENCE", cutter, "EXACT"
        bpy.ops.object.modifier_move_to_index(modifier=mod.name, index=0)
        bpy.ops.object.modifier_apply(modifier=mod.name)
    for cutter in cutters:
        bpy.data.objects.remove(cutter)


def join(target, others):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in [*others, target]:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.join()


def cuboid(name, box):
    x0, y0, z0, x1, y1, z1 = box
    loop = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return new_object(name, lambda bm: prism(bm, loop, z0, z1), [], bevel=0)


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    alu = material("anodised", (0.22, 0.31, 0.42), 0.85, 0.36)
    steel = material("steel", (0.62, 0.63, 0.65), 1.0, 0.28)
    pcb = material("pcb", (0.02, 0.26, 0.13), 0.1, 0.42)
    copper = material("copper", (0.75, 0.36, 0.18), 1.0, 0.35)
    chip = material("chip", (0.07, 0.072, 0.08), 0.2, 0.34)
    cell = material("cell", (0.42, 0.43, 0.45), 0.7, 0.42)
    label = material("label", (0.8, 0.42, 0.05), 0.0, 0.55)
    accent = material("accent", (0.75, 0.2, 0.04), 0.5, 0.3)
    screen = material("screen", (0.005, 0.01, 0.02), 0.0, 0.2, emission=(0.02, 0.14, 0.3))
    glyph = material("glyph", (0.02, 0.02, 0.02), 0.0, 0.3, emission=(0.55, 0.8, 0.9))
    glass = material("glass", (0.35, 0.55, 0.65), 0.0, 0.04, alpha=0.22)

    info = spec.parts()
    hw, hl = spec.WIDTH / 2, spec.LENGTH / 2
    made = {}

    # Cut each closed solid on its own, then join: booleans misbehave on touching shells in one mesh.
    shell = new_object("shell", lambda bm: prism(bm, outline(0, 0, spec.WIDTH, spec.LENGTH, 7), 0, spec.FLOOR),
                       [alu], bevel=0)
    wall = new_object("wall", lambda bm: ring(
        bm, outline(0, 0, spec.WIDTH, spec.LENGTH, 7),
        outline(0, 0, spec.WIDTH - 2 * spec.WALL, spec.LENGTH - 2 * spec.WALL, 5), spec.FLOOR, spec.WALL_TOP),
        [alu], bevel=0)
    cut(wall, [cuboid("slot", spec.SLOT)])
    bosses = []
    for i, (x, y) in enumerate(spec.SCREW_XY):
        def boss_fill(bm, x=x, y=y):
            ring(bm, circle(x, y, spec.BOSS / 2), circle(x, y, spec.BOSS_HOLE / 2), spec.FLOOR, spec.BOSS_TOP)
        bosses.append(new_object(f"boss{i}", boss_fill, [alu], bevel=0))
    join(shell, [wall, *bosses])
    mod = shell.modifiers.new("edge", "BEVEL")
    mod.width, mod.segments, mod.limit_method = 0.35 * S, 2, "ANGLE"
    made["shell"] = shell

    def box_part(name, mats, radius=1.0, extra=None):
        # The board proxy is drilled into pieces, so its outline comes from the undrilled box.
        x0, y0, z0, x1, y1, z1 = spec.BOARD if name == "board" else spec.parts()[name]["boxes"][0]

        def fill(bm):
            prism(bm, outline((x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0, radius), z0, z1)
            if extra:
                extra(bm)
        made[name] = new_object(name, fill, mats)
        return made[name]

    # Decals sit 0.02 mm proud of their part; the proxies ignore them.
    box_part("battery", [cell, label], 3, lambda bm: prism(bm, outline(0, -25, 40, 34, 2), 5.2, 5.22, 1))
    box_part("speaker", [chip, steel], 4, lambda bm: [prism(bm, circle(x, -65.5, 1.0, 12), 4.4, 4.42, 1)
                                                      for x in (-9, -6, -3, 0, 3, 6, 9)])
    box_part("processor", [chip, steel], 1, lambda bm: prism(bm, outline(-1, 45, 11, 11, 0.6), 5.3, 5.32, 1))
    box_part("memory", [chip, copper], 0.6, lambda bm: prism(bm, outline(17.5, 46.5, 7, 2, 0.3), 5.1, 5.12, 1))
    box_part("panel", [screen, glyph], 5, lambda bm: [prism(bm, outline(x, y, w, h, 1.2), 7.8, 7.81, 1)
             for x, y, w, h in ((0, 40, 44, 9), (-13, 18, 18, 18), (13, 18, 18, 18), (0, -8, 44, 14))])
    box_part("glass", [glass], 7)
    box_part("button", [accent], 0.8)

    board = box_part("board", [pcb, copper], 2)
    cut(board, [new_object(f"drill{i}", lambda bm, x=x, y=y: prism(bm, circle(x, y, spec.BOARD_HOLE / 2), 0, 8),
                           [], bevel=0) for i, (x, y) in enumerate(spec.SCREW_XY)])
    traces = ((0, 26, 40, 0.8), (0, 30, 40, 0.8), (-20, 40, 0.8, 18), (27, 40, 0.8, 30),
              (-6, 62, 6, 3), (6, 62, 6, 3), (-20, 18, 8, 3), (18, 18, 8, 3))
    join(board, [new_object("traces", lambda bm: [prism(bm, outline(x, y, w, h, 0.2), 4.2, 4.22, 1)
                                                  for x, y, w, h in traces], [pcb, copper], bevel=0)])

    def camera_fill(bm):
        prism(bm, outline(-17, 62, 12, 12, 2), 4.2, 5.4, 0)
        prism(bm, circle(-17, 62, 4.6), 5.4, 6.3, 1)
        prism(bm, circle(-17, 62, 3.0), 6.3, 6.5, 2)
    made["camera_module"] = new_object("camera_module", camera_fill,
                                       [chip, steel, material("lens", (0.01, 0.02, 0.07), 0.6, 0.05)])

    for index, (x, y) in enumerate(spec.SCREW_XY, 1):
        def screw_fill(bm, x=x, y=y):
            prism(bm, circle(x, y, spec.HEAD / 2), spec.BOARD[5], spec.HEAD_TOP)
            prism(bm, circle(x, y, spec.SHANK / 2), spec.SHANK_BOTTOM, spec.BOARD[5])
        screw = new_object(f"screw_{index}", screw_fill, [steel], bevel=0)
        cut(screw, [cuboid("a", (x - 1.3, y - 0.3, 4.6, x + 1.3, y + 0.3, 6)),
                    cuboid("b", (x - 0.3, y - 1.3, 4.6, x + 0.3, y + 1.3, 6))])
        made[screw.name] = screw

    # Origins at proxy centres; proxies and planning metadata as custom properties.
    bpy.context.view_layer.update()
    for name, obj in made.items():
        boxes = info[name]["boxes"]
        centre = Vector([(min(b[i] for b in boxes) + max(b[i + 3] for b in boxes)) / 2 * S for i in range(3)])
        obj.data.transform(Matrix.Translation(-centre))
        obj.location = centre
        obj["explode_boxes"] = json.dumps([[round(b[i] * S - centre[i % 3], 7) for i in range(6)] for b in boxes])
        for key in ("assembly", "group", "anchor", "gap_scale"):
            if key in info[name]:
                obj["explode_" + key] = info[name][key]
    bpy.context.view_layer.update()
    lights_and_world()
    return made


def fill_world(world, background):
    """Camera rays see the dark backdrop; reflections and bounce light see a soft grey studio."""
    nodes, links = world.node_tree.nodes, world.node_tree.links
    path = nodes.new("ShaderNodeLightPath")
    soft = nodes.new("ShaderNodeBackground")
    soft.inputs["Color"].default_value = (0.3, 0.33, 0.38, 1)
    mix = nodes.new("ShaderNodeMixShader")
    output = nodes["World Output"]
    links.new(path.outputs["Is Camera Ray"], mix.inputs["Fac"])
    links.new(soft.outputs["Background"], mix.inputs[1])
    links.new(background.outputs["Background"], mix.inputs[2])
    links.new(mix.outputs["Shader"], output.inputs["Surface"])


def lights_and_world():
    scene = bpy.context.scene
    world = bpy.data.worlds.new("studio")
    scene.world = world
    if world.node_tree is None:
        world.use_nodes = True
    background = world.node_tree.nodes["Background"]
    background.inputs["Color"].default_value = (0.018, 0.021, 0.027, 1)
    background.inputs["Strength"].default_value = 1.0
    fill_world(world, background)
    for name, location, size, power, colour in (
            ("key", (-0.45, -0.4, 0.55), 0.35, 12.0, (1.0, 0.96, 0.92)),
            ("fill", (0.6, -0.2, 0.2), 0.5, 5.0, (0.85, 0.9, 1.0)),
            ("rim", (0.15, 0.55, 0.35), 0.25, 9.0, (0.7, 0.82, 1.0))):
        light = bpy.data.lights.new(name, "AREA")
        light.size, light.energy, light.color = size, power, colour
        obj = bpy.data.objects.new(name, light)
        obj.location = location
        obj.rotation_euler = (-Vector(location)).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(obj)


def main():
    parser = argparse.ArgumentParser(prog="build_device.py", description="Build the example device .blend.")
    parser.add_argument("--out", required=bpy is not None, help=".blend to write")
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    args = parser.parse_args(argv)
    if bpy is None:
        parser.error("run inside Blender")
    made = build()
    out = Path(args.out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out))
    print(f"build_device: {len(made)} parts saved")


if __name__ == "__main__":
    main()
