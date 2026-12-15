"""Clawd, a blocky Claude Code mascot: example build script for the redeclipse-mapmodel skill.

blender --background --python build_clawd.py -- [output.iqe]
Then compile with: iqm mesh.iqm clawd.iqe (default output is clawd.iqe next to this script).
"""
import bpy, bmesh, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(HERE, "..", "..", ".claude", "skills", "redeclipse-mapmodel", "scripts"))
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(argv[0]) if argv else os.path.join(HERE, "clawd.iqe")
from export_iqe import export_scene_to_iqe, set_linear

bpy.ops.wm.read_factory_settings(use_empty=True)

mats = {n: bpy.data.materials.new(n) for n in ("body", "eyes")}
mats["body"].diffuse_color = (0.85, 0.47, 0.34, 1)
mats["eyes"].diffuse_color = (0.05, 0.05, 0.05, 1)

# Voxel mascot, world units, front faces -Y, base at z=0.
# (name, min corner, max corner, material, bone)
BOXES = [
    ("torso", (-6, -3, 4), (6, 3, 12), "body", "Body"),
    ("eye_l", (-3.5, -3.3, 8.5), (-2, -2.9, 11), "eyes", "Body"),
    ("eye_r", (2, -3.3, 8.5), (3.5, -2.9, 11), "eyes", "Body"),
    ("arm_l", (-10, -1.25, 7), (-6, 1.25, 8.5), "body", "ArmL"),
    ("arm_r", (6, -1.25, 7), (10, 1.25, 8.5), "body", "ArmR"),
    ("leg_fl", (-5, -2.5, 0), (-3.5, -1, 4.2), "body", "LegFL"),
    ("leg_fr", (3.5, -2.5, 0), (5, -1, 4.2), "body", "LegFR"),
    ("leg_bl", (-5, 1, 0), (-3.5, 2.5, 4.2), "body", "LegBL"),
    ("leg_br", (3.5, 1, 0), (5, 2.5, 4.2), "body", "LegBR"),
]

objs = []
for name, lo, hi, mat, bone in BOXES:
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = tuple(lo[i] + (v.co[i] + 0.5) * (hi[i] - lo[i]) for i in range(3))
    uv = bm.loops.layers.uv.new()
    for f in bm.faces:            # flat-colour textures: one texel is enough
        for l in f.loops:
            l[uv].uv = (0.5, 0.5)
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    me.materials.append(mats[mat])
    ob.vertex_groups.new(name=bone).add(list(range(len(me.vertices))), 1.0, 'REPLACE')
    objs.append(ob)

# Rig. Each bone points along its rotation axis; rotations are keyed about bone Y.
arm = bpy.data.objects.new("Rig", bpy.data.armatures.new("Rig"))
bpy.context.collection.objects.link(arm)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode='EDIT')
eb = arm.data.edit_bones
def bone(name, head, tail, parent=None):
    b = eb.new(name); b.head, b.tail = head, tail
    if parent: b.parent = eb[parent]
root = bone("Root", (0, 0, 0), (0, 0, 2))
bone("Body", (0, 0, 4), (0, 0, 6), "Root")                    # vertical: bob along bone Y
bone("ArmL", (-6, 0, 7.75), (-6, -2, 7.75), "Body")           # along -Y: flap about the front-back axis
bone("ArmR", (6, 0, 7.75), (6, -2, 7.75), "Body")
for n, x, y in (("LegFL", -4.25, -1.75), ("LegFR", 4.25, -1.75), ("LegBL", -4.25, 1.75), ("LegBR", 4.25, 1.75)):
    bone(n, (x, y, 4), (x + 1, y, 4), "Root")                 # along +X: swing fore/aft at the hip
bpy.ops.object.mode_set(mode='OBJECT')
for ob in objs:
    ob.modifiers.new("Rig", 'ARMATURE').object = arm

arm.animation_data_create()
pbs = arm.pose.bones
for pb in pbs:
    pb.rotation_mode = 'XYZ'

def action(name, keys, linear=True):
    """keys: {frame: {bone: (bob_along_bone_y, angle_deg_about_bone_y)}}"""
    act = bpy.data.actions.new(name); act.use_fake_user = True
    arm.animation_data.action = act
    for f, pose in keys.items():
        for pb in pbs:
            bob, ang = pose.get(pb.name, (0, 0))
            pb.location = (0, bob, 0)
            pb.rotation_euler = (0, math.radians(ang), 0)
            pb.keyframe_insert("location", frame=f)
            pb.keyframe_insert("rotation_euler", frame=f)
    if linear:
        set_linear(act)

# idle: 2 s breathing bob with a little arm sway (loop: last key == first)
action("idle", {
    0:  {"Body": (0, 0), "ArmL": (0, 0), "ArmR": (0, 0)},
    30: {"Body": (0.5, 0), "ArmL": (0, 8), "ArmR": (0, -8)},
    60: {"Body": (0, 0), "ArmL": (0, 0), "ArmR": (0, 0)},
}, linear=False)
# walk: 1 s, diagonal leg pairs alternate, body dips on each step
S1 = {"LegFL": (0, 25), "LegBR": (0, 25), "LegFR": (0, -25), "LegBL": (0, -25)}
S2 = {k: (0, -a) for k, (_, a) in S1.items()}
action("walk", {
    0:  {**S1, "Body": (0, 0)},
    8:  {"Body": (-0.4, 0)},
    15: {**S2, "Body": (0, 0)},
    23: {"Body": (-0.4, 0)},
    30: {**S1, "Body": (0, 0)},
})
# raise: 0.8 s, arms swing up and wave once, ending raised (trigger on)
UP_L, UP_R = -70, 70
action("raise", {
    0:  {},
    12: {"ArmL": (0, UP_L), "ArmR": (0, UP_R), "Body": (0.8, 0)},
    18: {"ArmL": (0, UP_L + 20), "ArmR": (0, UP_R - 20), "Body": (0.8, 0)},
    24: {"ArmL": (0, UP_L), "ArmR": (0, UP_R), "Body": (0.8, 0)},
}, linear=False)
# lower: 0.5 s back to rest (trigger off)
action("lower", {
    0:  {"ArmL": (0, UP_L), "ArmR": (0, UP_R), "Body": (0.8, 0)},
    15: {},
}, linear=False)

export_scene_to_iqe(OUT, objs, arm,
                    actions=["idle", "walk", "raise", "lower"], fps=30, loops=["idle", "walk"])
