"""Vent fan trap: 32-unit square housing, floor-mounted (base at z=0), spin axis +Z.
Example build script for the redeclipse-mapmodel skill.

blender --background --python build_ventfan.py -- [output.iqe]
Then compile with: iqm mesh.iqm ventfan.iqe (default output is ventfan.iqe next to this script).
"""
import bpy, bmesh, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(HERE, "..", "..", ".claude", "skills", "redeclipse-mapmodel", "scripts"))
from export_iqe import export_scene_to_iqe, set_linear
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0]) if argv else os.path.join(HERE, "ventfan.iqe")

HALF, HEIGHT = 16.0, 8.0          # housing 32 x 32 x 8
THROAT = 14.0                     # radius of the round opening
TILE = 32.0                       # dc metal: 2048 px * texscale 0.125 / 8 = 32 units per tile

bpy.ops.wm.read_factory_settings(use_empty=True)
mats = {n: bpy.data.materials.new(n) for n in ("housing", "blades", "hazard")}


def link(name, me, mat, group):
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    me.materials.append(mats[mat])
    ob.vertex_groups.new(name=group).add(list(range(len(me.vertices))), 1.0, 'REPLACE')
    return ob


def box_uv(me):
    """Box projection at TILE world units per UV unit."""
    bm = bmesh.new(); bm.from_mesh(me)
    uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        a, b = [i for i in range(3) if i != ax]
        for l in f.loops:
            l[uv].uv = (l.vert.co[a] / TILE, l.vert.co[b] / TILE)
    bm.to_mesh(me); bm.free()


def box(name, lo, hi):
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = [lo[i] + (v.co[i] + 0.5) * (hi[i] - lo[i]) for i in range(3)]
    bm.to_mesh(me); bm.free()
    return me


def cylinder(name, r, z0, z1, segs=32):
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r, radius2=r, depth=z1 - z0)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, (z0 + z1) / 2))
    bm.to_mesh(me); bm.free()
    return me


# Housing: square block with a round throat cut through (boolean, then applied).
housing = link("housing", box("housing", (-HALF, -HALF, 0), (HALF, HALF, HEIGHT)), "housing", "Root")
cutter = bpy.data.objects.new("cutter", cylinder("cutter", THROAT, -1, HEIGHT + 1, 48))
bpy.context.collection.objects.link(cutter)
mod = housing.modifiers.new("cut", 'BOOLEAN'); mod.operation = 'DIFFERENCE'; mod.object = cutter
bpy.context.view_layer.objects.active = housing
bpy.ops.object.modifier_apply(modifier="cut")
bpy.data.objects.remove(cutter)
housing.vertex_groups["Root"].add(list(range(len(housing.data.vertices))), 1.0, 'REPLACE')  # the cut added vertices
box_uv(housing.data)

# Static motor mount: two cross struts under the rotor plus a motor block.
static = [housing]
for i, (lo, hi) in enumerate((((-THROAT - 0.5, -1, 0.5), (THROAT + 0.5, 1, 2)),
                              ((-1, -THROAT - 0.5, 0.5), (1, THROAT + 0.5, 2)))):
    me = box(f"strut{i}", lo, hi); box_uv(me); static.append(link(f"strut{i}", me, "housing", "Root"))
me = cylinder("motor", 3.0, 2, 4.2, 24); box_uv(me); static.append(link("motor", me, "housing", "Root"))

# Hazard ring on the top face around the throat: u runs around it, v across it.
ring_in, ring_out, ring_z, segs = THROAT, THROAT + 1.6, HEIGHT + 0.02, 48
repeats = round(2 * math.pi * (ring_in + ring_out) / 2 / ((ring_out - ring_in) * 10))  # keep the 10:1 stripe aspect
me = bpy.data.meshes.new("hazard"); bm = bmesh.new(); uv = bm.loops.layers.uv.new()
rings = [[bm.verts.new((r * math.cos(a), r * math.sin(a), ring_z))
          for a in (2 * math.pi * k / segs for k in range(segs))] for r in (ring_in, ring_out)]
for k in range(segs):
    k2 = (k + 1) % segs
    f = bm.faces.new((rings[0][k], rings[1][k], rings[1][k2], rings[0][k2]))
    u0, u1 = repeats * k / segs, repeats * (k + 1) / segs
    for l, t in zip(f.loops, ((u0, 1), (u0, 0), (u1, 0), (u1, 1))):
        l[uv].uv = t
bm.normal_update()
if f.normal.z < 0:
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
bm.to_mesh(me); bm.free()
static.append(link("hazard", me, "hazard", "Root"))

# Rotor: hub + 4 blades pitched 25 degrees, all on the Rotor bone.
rotor = []
me = cylinder("hub", 2.6, 4.2, 6.8, 24); box_uv(me); rotor.append(link("hub", me, "blades", "Rotor"))
for i in range(4):
    me = box(f"blade{i}", (2.4, -2.6, -0.3), (THROAT - 0.6, 2.6, 0.3))  # tip 0.6 inside the throat
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.rotate(bm, verts=bm.verts, matrix=__import__("mathutils").Matrix.Rotation(math.radians(25), 3, 'X'))
    bmesh.ops.rotate(bm, verts=bm.verts, matrix=__import__("mathutils").Matrix.Rotation(math.radians(90 * i), 3, 'Z'))
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, 5.5))
    bm.to_mesh(me); bm.free(); box_uv(me)
    rotor.append(link(f"blade{i}", me, "blades", "Rotor"))

# Rig: Root at origin; Rotor vertical along the spin axis (bone Y = world +Z).
arm = bpy.data.objects.new("Rig", bpy.data.armatures.new("Rig"))
bpy.context.collection.objects.link(arm)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode='EDIT')
r = arm.data.edit_bones.new("Root"); r.head, r.tail = (0, 0, 0), (0, 0, 2)
b = arm.data.edit_bones.new("Rotor"); b.head, b.tail = (0, 0, 4.2), (0, 0, 6.8); b.parent = r
bpy.ops.object.mode_set(mode='OBJECT')
objs = static + rotor
for ob in objs:
    ob.modifiers.new("Rig", 'ARMATURE').object = arm

arm.animation_data_create()
pb = arm.pose.bones["Rotor"]; pb.rotation_mode = 'XYZ'


def spin(name, frames):
    act = bpy.data.actions.new(name); act.use_fake_user = True
    arm.animation_data.action = act
    for f, ang in ((0, 0), (frames, 2 * math.pi)):
        pb.rotation_euler = (0, ang, 0); pb.keyframe_insert("rotation_euler", frame=f)
    set_linear(act)


spin("spin", 15)      # 2 rev/s: the trap running
spin("idle", 60)      # 0.5 rev/s: a slow, harmless-looking idle

export_scene_to_iqe(OUT, objs, arm, actions=["spin", "idle"], fps=30, loops=["spin", "idle"])
