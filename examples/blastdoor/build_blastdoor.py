"""Sliding blast door: 32 x 32 frame around a 24 x 26 opening; two leaves slide sideways into
the wall. Floor-mounted (base at z=0), front faces -Y.
Example build script for the redeclipse-mapmodel skill.

blender --background --python build_blastdoor.py -- [output.iqe]
Then compile with: iqm mesh.iqm blastdoor.iqe (default output is blastdoor.iqe next to this script).
"""
import bpy, bmesh, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(HERE, "..", "..", ".claude", "skills", "redeclipse-mapmodel", "scripts"))
from export_iqe import export_scene_to_iqe
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0]) if argv else os.path.join(HERE, "blastdoor.iqe")

TILE = 32.0                  # dc metals: 2048 px * texscale 0.125 / 8
OPEN_W, OPEN_H = 12.0, 26.0  # half-width and height of the opening
FRAME_D, LEAF_D = 4.0, 1.5   # half-depths: frame 8 deep, leaf 3 deep (+0.5 ribs each side)
SLIDE = 12.0                 # each leaf slides its full width into the wall

bpy.ops.wm.read_factory_settings(use_empty=True)
mats = {n: bpy.data.materials.new(n) for n in ("frame", "door", "hazard")}


def mesh_box(lo, hi):
    me = bpy.data.meshes.new("box"); bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = [lo[i] + (v.co[i] + 0.5) * (hi[i] - lo[i]) for i in range(3)]
    uv = bm.loops.layers.uv.verify()
    for f in bm.faces:                       # box projection, TILE units per UV
        ax = max(range(3), key=lambda i: abs(f.normal[i]))
        a, b = [i for i in range(3) if i != ax]
        for l in f.loops:
            l[uv].uv = (l.vert.co[a] / TILE, l.vert.co[b] / TILE)
    bm.to_mesh(me); bm.free()
    return me


def quad(x0, x1, z0, z1, y, facing):
    """Hazard band: stripe texture is 10:1, so one tile spans 10x the band height."""
    me = bpy.data.meshes.new("band"); bm = bmesh.new(); uv = bm.loops.layers.uv.new()
    vs = [bm.verts.new(c) for c in ((x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1))]
    f = bm.faces.new(vs if facing < 0 else vs[::-1])
    span = (z1 - z0) * 10
    for l in f.loops:
        l[uv].uv = (l.vert.co.x / span, (l.vert.co.z - z0) / (z1 - z0))
    bm.to_mesh(me); bm.free()
    return me


objs = []
def add(me, mat, bone):
    ob = bpy.data.objects.new(mat, me)
    bpy.context.collection.objects.link(ob)
    me.materials.append(mats[mat])
    ob.vertex_groups.new(name=bone).add(list(range(len(me.vertices))), 1.0, 'REPLACE')
    objs.append(ob)


# Frame: two jambs and a lintel.
add(mesh_box((-16, -FRAME_D, 0), (-OPEN_W, FRAME_D, OPEN_H)), "frame", "Root")
add(mesh_box((OPEN_W, -FRAME_D, 0), (16, FRAME_D, OPEN_H)), "frame", "Root")
add(mesh_box((-16, -FRAME_D, OPEN_H), (16, FRAME_D, 32)), "frame", "Root")
# Hazard lip along the underside front edge of the lintel.
add(quad(-OPEN_W, OPEN_W, OPEN_H - 0.01 - 1.6, OPEN_H - 0.01, -FRAME_D - 0.02, -1), "hazard", "Root")

# Leaves: slab + three ribs per face + a hazard band per face. sign -1 = left leaf, +1 = right.
for sign, bone in ((-1, "LeafL"), (1, "LeafR")):
    x0, x1 = sorted((0.0, sign * OPEN_W))
    add(mesh_box((x0, -LEAF_D, 0), (x1, LEAF_D, OPEN_H - 0.05)), "door", bone)
    for z in (8.0, 14.0, 20.0):
        for y0, y1 in ((-LEAF_D - 0.5, -LEAF_D), (LEAF_D, LEAF_D + 0.5)):
            add(mesh_box((x0 + 0.6, y0, z), (x1 - 0.6, y1, z + 1.6)), "door", bone)
    add(quad(x0, x1, 2.0, 4.4, -LEAF_D - 0.02, -1), "hazard", bone)
    add(quad(x0, x1, 2.0, 4.4, LEAF_D + 0.02, 1), "hazard", bone)

# Rig: each leaf bone points the way its leaf slides, so it moves along bone Y.
arm = bpy.data.objects.new("Rig", bpy.data.armatures.new("Rig"))
bpy.context.collection.objects.link(arm)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode='EDIT')
eb = arm.data.edit_bones
root = eb.new("Root"); root.head, root.tail = (0, 0, 0), (0, 0, 2)
for name, d in (("LeafL", -1), ("LeafR", 1)):
    b = eb.new(name); b.head, b.tail = (0, 0, 13), (2 * d, 0, 13); b.parent = root
bpy.ops.object.mode_set(mode='OBJECT')
for ob in objs:
    ob.modifiers.new("Rig", 'ARMATURE').object = arm

arm.animation_data_create()
leaves = [arm.pose.bones["LeafL"], arm.pose.bones["LeafR"]]


def action(name, keys):
    act = bpy.data.actions.new(name); act.use_fake_user = True
    arm.animation_data.action = act
    for f, slide in keys:
        for pb in leaves:
            pb.location = (0, slide, 0); pb.keyframe_insert("location", frame=f)


# 0.5 s each: collision drops 0.5 s after trigger on and returns 0.5 s after trigger off.
action("open", ((0, 0), (3, 0.4), (15, SLIDE)))      # unlatch kick, then slide fully open
action("close", ((0, SLIDE), (13, 0.3), (15, 0)))    # slide shut and seat

export_scene_to_iqe(OUT, objs, arm, actions=["open", "close"], fps=30)
