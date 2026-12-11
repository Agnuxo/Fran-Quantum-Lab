# Copyright (c) 2026 Francisco Angulo de Lafuente
# ORCID 0009-0001-1634-7063 | Fran Quantum Lab | SPDX-License-Identifier: MIT
# Preserve the copyright and permission notice in copies or substantial portions.
# Collaboration and citation: https://orcid.org/0009-0001-1634-7063
"""Build or verify the animated QBOX lattice from the saved numerical amplitudes.

blender -b -P blender_walk.py -- build walk.json Fran-Quantum-Lab.blend
blender -b Fran-Quantum-Lab.blend -P blender_walk.py -- verify walk.json receipt.json
"""
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector


def material(name, color):
    value = bpy.data.materials.new(name)
    value.diffuse_color = (*color, 1)
    value.use_nodes = True
    shader = value.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Metallic"].default_value = 0.30
    shader.inputs["Roughness"].default_value = 0.26
    return value


def build(trace_file, target):
    trace = json.loads(trace_file.read_text())
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = "Fran Quantum Lab | QBOX open lattice"
    scene["author"] = "Francisco Angulo de Lafuente | ORCID 0009-0001-1634-7063"
    scene["license"] = "MIT | Preserve copyright and permission notice. See accompanying LICENSE."
    scene["source_sha256"] = hashlib.sha256(trace_file.read_bytes()).hexdigest()
    scene["units"] = "Time Jt/hbar; H/J is the adjacency matrix; radius = 0.08 + 0.37 sqrt(probability)."
    note = bpy.data.texts.new("AUTHOR-CREDIT")
    note.write(scene["author"] + "\n" + scene["license"] + "\nhttps://orcid.org/0009-0001-1634-7063")
    bpy.data.texts.new("amplitudes.json").write(trace_file.read_text())
    nodes_mat = material("Copper | occupancy", (0.95, 0.38, 0.082))
    edges_mat = material("Teal | coupling", (0.09, 0.48, 0.51))
    ink = material("Type | silver", (0.72, 0.92, 0.88))
    points = [Vector(tuple(1.3 * (v - 1) for v in xyz)) for xyz in trace["coordinates"]]
    for i, position in enumerate(points):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1, location=position)
        obj = bpy.context.object
        obj.name = f"Site {i:02d}"
        obj.data.materials.append(nodes_mat)
        for f, row in enumerate(trace["probabilities"], 1):
            radius = 0.08 + 0.37 * math.sqrt(row[i])
            obj.scale = (radius,) * 3
            obj.keyframe_insert(data_path="scale", frame=f)
    for i, j in trace["edges"]:
        a, z = points[i], points[j]
        bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.018, depth=(z - a).length,
                                            location=(a + z) / 2)
        edge = bpy.context.object
        edge.name = f"Coupling {i:02d}-{j:02d}"
        edge.rotation_euler = (z - a).to_track_quat("Z", "Y").to_euler()
        edge.data.materials.append(edges_mat)
    bpy.ops.object.camera_add(location=(6.8, -8.0, 5.2))
    camera = bpy.context.object
    camera.rotation_euler = (-camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 7.8
    scene.camera = camera
    for text, y, size in (("FRAN QUANTUM LAB  /  QBOX", 1.94, 0.19),
                          ("Francisco Angulo de Lafuente   |   ORCID 0009-0001-1634-7063", -2.02, 0.112)):
        curve = bpy.data.curves.new(text, type="FONT")
        curve.body, curve.align_x, curve.size = text, "CENTER", size
        obj = bpy.data.objects.new(text, curve)
        scene.collection.objects.link(obj)
        obj.parent, obj.location = camera, (0, y, -6.0)
        curve.materials.append(ink)
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.show_shadows = True
    scene.display.shading.background_type = "VIEWPORT"
    scene.display.shading.background_color = (0.02, 0.033, 0.05)
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = 880, 500, 100
    scene.frame_start, scene.frame_end = 1, len(trace["time"])
    scene.frame_set(61)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                area.spaces.active.region_3d.view_perspective = "CAMERA"
                area.spaces.active.shading.color_type = "MATERIAL"
    bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)


def verify(trace_file, output):
    trace = json.loads(trace_file.read_text())
    scene = bpy.context.scene
    assert scene["source_sha256"] == hashlib.sha256(trace_file.read_bytes()).hexdigest()
    assert json.loads(bpy.data.texts["amplitudes.json"].as_string()) == trace
    worst = 0.0
    for f, row in enumerate(trace["probabilities"], 1):
        scene.frame_set(f)
        for i, expected in enumerate(row):
            radius = bpy.data.objects[f"Site {i:02d}"].scale.x
            recovered = ((radius - 0.08) / 0.37) ** 2
            worst = max(worst, abs(recovered - expected))
    assert worst < 2e-6 and len([o for o in scene.objects if o.name.startswith("Coupling ")]) == 54
    output.write_text(json.dumps(dict(status="PASS", values=27*121, max_probability_error=worst,
                                      blender=bpy.app.version_string, author=scene["author"],
                                      blend_sha256=hashlib.sha256(Path(bpy.data.filepath).read_bytes()).hexdigest())), encoding="utf-8")


action, trace_path, output_path = sys.argv[sys.argv.index("--") + 1:]
{"build": build, "verify": verify}[action](Path(trace_path), Path(output_path))
