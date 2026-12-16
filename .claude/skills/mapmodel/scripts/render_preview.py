"""Render a contact sheet of an exported .iqe, as the engine would pose it.

blender --background --python render_preview.py -- model.iqe out.png [--scale 100] [--no-anim] [--hide a,b] [--close]

Tiles, left to right then down: the bind pose, then the first, middle and last frame of
every animation (the order is printed). Each mesh/material group gets its own colour.
The floor plane is z=0; the grey cylinder beside the model is a player (20.4 units tall, radius 4.25) for scale.
--scale is the iqm.cfg mdlscale, so the model is shown at its in-game world size.
--hide skips meshes that never render in-game, such as a tricollide-only collision mesh.
--close is for vanities and other small parts: no floor or player, the camera framed on the model
alone, and the bind pose from four sides (iso, +X, -Y, +Z) before any anim tiles.
"""
import math
import os
import sys
import tempfile

import bpy
import mathutils
import numpy as np

PLAYER_HEIGHT, PLAYER_RADIUS = 20.4, 4.25
TILE_W, TILE_H = 480, 360
BACKGROUND = (0.18, 0.2, 0.24)
COLOURS = [(0.85, 0.35, 0.25), (0.25, 0.55, 0.85), (0.9, 0.75, 0.2), (0.35, 0.75, 0.4),
           (0.7, 0.4, 0.8), (0.9, 0.55, 0.15), (0.4, 0.8, 0.8), (0.75, 0.75, 0.75)]


def parse_iqe(path):
    joints, meshes, anims = [], [], []
    cur_mesh = cur_frame = None
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            p = line.split()
            if not p:
                continue
            k = p[0]
            if k == "joint":
                joints.append({"parent": int(p[-1]), "pq": None})
            elif k == "pq":
                vals = [float(x) for x in p[1:8]]
                if cur_frame is not None:
                    cur_frame.append(vals)
                elif joints:
                    joints[-1]["pq"] = vals
            elif k == "mesh":
                cur_mesh = {"name": line.split('"')[1] if '"' in line else p[1], "vp": [], "vb": [], "tris": []}
                meshes.append(cur_mesh)
            elif k == "vp":
                cur_mesh["vp"].append(tuple(float(x) for x in p[1:4]))
                cur_mesh["vb"].append([(0, 1.0)])
            elif k == "vb":
                cur_mesh["vb"][-1] = [(int(p[i]), float(p[i + 1])) for i in range(1, len(p) - 1, 2)]
            elif k == "fm":
                i = [int(x) for x in p[1:4]]
                cur_mesh["tris"].append((i[0], i[2], i[1]))  # back to Blender winding
            elif k == "animation":
                anims.append({"name": line.split('"')[1] if '"' in line else p[1], "frames": []})
                cur_frame = None
            elif k == "frame" and anims:
                cur_frame = []
                anims[-1]["frames"].append(cur_frame)
    return joints, meshes, anims


def pq_matrix(pq):
    x, y, z, qx, qy, qz, qw = pq
    return mathutils.Matrix.Translation((x, y, z)) @ mathutils.Quaternion((qw, qx, qy, qz)).to_matrix().to_4x4()


def globals_of(joints, locals_):
    out = []
    for j, local in zip(joints, locals_):
        out.append(out[j["parent"]] @ local if j["parent"] >= 0 else local)
    return out


def posed_positions(mesh, skin):
    if not skin:
        return mesh["vp"]
    res = []
    for v, weights in zip(mesh["vp"], mesh["vb"]):
        co = mathutils.Vector(v)
        acc = mathutils.Vector((0, 0, 0))
        for j, w in weights:
            acc += w * (skin[j] @ co)
        res.append(tuple(acc))
    return res


def build_objects(meshes, positions, scale):
    objs = []
    for i, (m, pos) in enumerate(zip(meshes, positions)):
        me = bpy.data.meshes.new(m["name"])
        me.from_pydata([tuple(c * scale for c in p) for p in pos], [], m["tris"])
        me.update()
        mat = bpy.data.materials.new(m["name"])
        mat.diffuse_color = (*COLOURS[i % len(COLOURS)], 1.0)
        me.materials.append(mat)
        ob = bpy.data.objects.new(m["name"], me)
        bpy.context.collection.objects.link(ob)
        objs.append(ob)
    return objs


def add_player(x):
    bpy.ops.mesh.primitive_cylinder_add(radius=PLAYER_RADIUS, depth=PLAYER_HEIGHT,
                                        location=(x, 0, PLAYER_HEIGHT / 2), vertices=16)
    ob = bpy.context.object
    mat = bpy.data.materials.new("player")
    mat.diffuse_color = (0.5, 0.5, 0.5, 1.0)
    ob.data.materials.append(mat)
    return ob


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    iqe_path, out_png = argv[0], argv[1]
    scale = float(argv[argv.index("--scale") + 1]) / 100.0 if "--scale" in argv else 1.0
    no_anim = "--no-anim" in argv
    hide = set(argv[argv.index("--hide") + 1].split(",")) if "--hide" in argv else set()
    close = "--close" in argv

    bpy.ops.wm.read_factory_settings(use_empty=True)
    joints, meshes, anims = parse_iqe(iqe_path)
    meshes = [m for m in meshes if m["name"] not in hide]
    if not meshes:
        raise SystemExit(f"[render_preview] no meshes in {iqe_path}")
    bind = globals_of(joints, [pq_matrix(j["pq"]) for j in joints]) if joints else []
    bind_inv = [m.inverted() for m in bind]

    ISO = (1.0, -1.3, 0.8)
    if close:
        poses = [("bind pose, iso", None, ISO), ("bind pose, +X", None, (1, 0, 0)),
                 ("bind pose, -Y", None, (0, -1, 0)), ("bind pose, +Z", None, (0.001, -0.001, 1))]
    else:
        poses = [("bind pose", None, ISO)]
    if not no_anim:
        for a in anims:
            n = len(a["frames"])
            for f in sorted({0, n // 2, n - 1}):
                poses.append((f"{a['name']} frame {f}/{n - 1}", a["frames"][f], ISO))

    # Pose every tile first so all tiles share one camera framing.
    posed = []
    lo = mathutils.Vector((math.inf,) * 3)
    hi = mathutils.Vector((-math.inf,) * 3)
    for label, frame, view in poses:
        skin = [g @ bi for g, bi in zip(globals_of(joints, [pq_matrix(pq) for pq in frame]), bind_inv)] if frame else None
        positions = [posed_positions(m, skin) for m in meshes]
        for pos in positions:
            for p in pos:
                for i in range(3):
                    lo[i] = min(lo[i], p[i] * scale)
                    hi[i] = max(hi[i], p[i] * scale)
        posed.append((label, positions, view))

    size = hi - lo
    print(f"[render_preview] bounds over all tiles, world units at mdlscale {scale * 100:g}: "
          f"min {tuple(round(c, 2) for c in lo)} max {tuple(round(c, 2) for c in hi)} "
          f"size {tuple(round(c, 2) for c in size)}")
    print(f"[render_preview] size in player heights: {tuple(round(c / PLAYER_HEIGHT, 2) for c in size)}")

    if close:
        flo, fhi = lo.copy(), hi.copy()
    else:
        player_x = hi.x + PLAYER_RADIUS * 3
        add_player(player_x)
        flo = mathutils.Vector((min(lo.x, player_x - PLAYER_RADIUS), min(lo.y, -PLAYER_RADIUS), min(lo.z, 0)))
        fhi = mathutils.Vector((player_x + PLAYER_RADIUS, max(hi.y, PLAYER_RADIUS), max(hi.z, PLAYER_HEIGHT)))
    centre = (flo + fhi) * 0.5
    radius = max((fhi - flo).length * 0.5, 0.05 if close else 1.0)

    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    bpy.context.collection.objects.link(cam)
    def aim(view):
        cam.location = centre + mathutils.Vector(view).normalized() * radius * (3.4 if close else 3.2)
        cam.rotation_euler = (centre - cam.location).to_track_quat('-Z', 'Y').to_euler()
    aim(ISO)
    cam.data.lens = 50
    cam.data.clip_end = radius * 20

    # Floor at z=0: a floor-standing model should rest on it, not sink or float.
    if not close:
        span = (fhi - flo).length * 1.5
        bpy.ops.mesh.primitive_plane_add(size=span, location=(centre.x, centre.y, 0))
        floor_mat = bpy.data.materials.new("floor")
        floor_mat.diffuse_color = (0.55, 0.55, 0.5, 1.0)
        bpy.context.object.data.materials.append(floor_mat)

    scene = bpy.context.scene
    scene.world = bpy.data.worlds.new("bg")
    scene.world.color = BACKGROUND
    scene.camera = cam
    scene.render.engine = 'BLENDER_WORKBENCH'
    scene.display.shading.light = 'STUDIO'
    scene.display.shading.color_type = 'MATERIAL'
    scene.display.shading.show_cavity = True
    scene.display.shading.show_object_outline = True
    scene.render.resolution_x, scene.render.resolution_y = TILE_W, TILE_H
    scene.render.image_settings.file_format = 'PNG'

    cols = min(4, len(posed))
    rows = math.ceil(len(posed) / cols)
    sheet = np.ones((rows * TILE_H, cols * TILE_W, 4), dtype=np.float32)
    sheet[..., :3] = BACKGROUND
    tmp = tempfile.mkdtemp()
    for i, (label, positions, view) in enumerate(posed):
        aim(view)
        objs = build_objects(meshes, positions, scale)
        scene.render.filepath = os.path.join(tmp, f"tile{i}.png")
        bpy.ops.render.render(write_still=True)
        img = bpy.data.images.load(scene.render.filepath)
        px = np.empty(TILE_W * TILE_H * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        r, c = divmod(i, cols)
        y0 = (rows - 1 - r) * TILE_H  # Blender pixel rows start at the bottom
        sheet[y0:y0 + TILE_H, c * TILE_W:(c + 1) * TILE_W] = px.reshape(TILE_H, TILE_W, 4)
        bpy.data.images.remove(img)
        for ob in objs:
            bpy.data.objects.remove(ob)
        print(f"[render_preview] tile {i + 1} (row {r + 1}, col {c + 1}): {label}")

    out = bpy.data.images.new("sheet", cols * TILE_W, rows * TILE_H, alpha=True)
    out.pixels.foreach_set(sheet.ravel())
    out.filepath_raw = os.path.abspath(out_png)
    out.file_format = 'PNG'
    out.save()
    print(f"[render_preview] saved {out_png}")


if __name__ == "__main__":
    main()
