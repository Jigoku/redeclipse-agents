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

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vanity_bake import load_obj  # noqa: E402

TILE = 400
BACKGROUND = (0.18, 0.2, 0.24)


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    body_path, van_path, out = args[:3]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    load_obj(body_path, "body", (0.55, 0.55, 0.58), reference=False)
    for k, extra in enumerate(args[3:]):
        load_obj(extra, f"head{k}", (0.35, 0.5, 0.8), reference=False)
    vv = [v.co for v in load_obj(van_path, "vanity", (0.95, 0.5, 0.15), reference=False).data.vertices]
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
