"""Blender side of vanity_fit.py: render a 2x2 sheet (front, player's left side, back, top) of a
vanity OBJ on a body OBJ, framed on the vanity. Both OBJs are in file space (Z up, player faces -Y).

blender --background --python fit_render.py -- body.obj vanity.obj out.png [head.obj ...]
"""
import math
import os
import sys
import tempfile

import bpy
import mathutils
import numpy as np

TILE = 400
BACKGROUND = (0.18, 0.2, 0.24)


def load_obj(path, colour):
    verts, faces = [], []
    for line in open(path):
        p = line.split()
        if p and p[0] == "v":
            verts.append(tuple(float(x) for x in p[1:4]))
        elif p and p[0] == "f":
            faces.append(tuple(int(x.split("/")[0]) - 1 for x in p[1:4]))
    me = bpy.data.meshes.new(os.path.basename(path))
    me.from_pydata(verts, [], faces)
    me.update()
    ob = bpy.data.objects.new(me.name, me)
    bpy.context.collection.objects.link(ob)
    mat = bpy.data.materials.new(me.name)
    mat.diffuse_color = colour + (1.0,)
    me.materials.append(mat)
    return ob, verts


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    body_path, van_path, out = args[:3]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    load_obj(body_path, (0.55, 0.55, 0.58))
    for extra in args[3:]:
        load_obj(extra, (0.35, 0.5, 0.8))
    _, vv = load_obj(van_path, (0.95, 0.5, 0.15))
    lo = mathutils.Vector([min(p[k] for p in vv) for k in range(3)])
    hi = mathutils.Vector([max(p[k] for p in vv) for k in range(3)])
    centre = (lo + hi) / 2
    radius = max((hi - lo).length / 2, 1.5) * 1.6 + 2.0       # leave room to see what it sits on

    scene = bpy.context.scene
    scene.world = bpy.data.worlds.new("bg")
    scene.world.color = BACKGROUND
    scene.render.engine = 'BLENDER_WORKBENCH'
    scene.display.shading.light = 'STUDIO'
    scene.display.shading.color_type = 'MATERIAL'
    scene.display.shading.show_cavity = True
    scene.display.shading.show_object_outline = True
    scene.render.resolution_x = scene.render.resolution_y = TILE
    scene.render.image_settings.file_format = 'PNG'
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = radius * 2
    cam.data.clip_end = 1000
    views = [("front", (0, -1, 0.15)), ("left side", (1, 0, 0.15)), ("back", (0, 1, 0.15)), ("top", (0.001, -0.3, 1))]
    sheet = np.ones((2 * TILE, 2 * TILE, 4), dtype=np.float32)
    tmp = tempfile.mkdtemp()
    for i, (name, d) in enumerate(views):
        d = mathutils.Vector(d).normalized()
        cam.location = centre + d * 100
        cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = os.path.join(tmp, f"{i}.png")
        bpy.ops.render.render(write_still=True)
        img = bpy.data.images.load(scene.render.filepath)
        px = np.empty(TILE * TILE * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        r, c = divmod(i, 2)
        sheet[(1 - r) * TILE:(2 - r) * TILE, c * TILE:(c + 1) * TILE] = px.reshape(TILE, TILE, 4)
        print(f"[fit] tile {i + 1}: {name}")
    img = bpy.data.images.new("sheet", 2 * TILE, 2 * TILE, alpha=True)
    img.pixels.foreach_set(sheet.ravel())
    img.filepath_raw = out
    img.file_format = 'PNG'
    img.save()
    print(f"[fit] saved {out} (tiles: front, left side / back, top; {radius * 2:.1f} units across)")


if __name__ == "__main__":
    main()
