"""Convert misc/alien_egg (OBJ) to IQM with a breathing loop, for the main mesh and both LODs.

Example build script for the redeclipse-mapmodel skill.

blender --background --python build_alien_egg.py -- <redeclipse-base>/data/misc/alien_egg [out dir]
Reads the original mesh.obj files; writes <out>/mesh.iqe, lod1.iqe and lod2.iqe (default: next
to this script). Compile each with iqm.
The IQM loader ignores bone scale, so the breath is five 'swell' bones pushed out from the egg's
centre; each vertex is weighted by its direction, and the underside stays on Root so the base
never leaves the floor.
"""
import bpy, math, os, sys
from mathutils import Matrix, Vector
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(HERE, "..", "..", ".claude", "skills", "redeclipse-mapmodel", "scripts"))
from export_iqe import export_scene_to_iqe

args = sys.argv[sys.argv.index("--") + 1:]
SRC = os.path.abspath(args[0])
OUT = os.path.abspath(args[1]) if len(args) > 1 else HERE
SIDE, TOP = 0.045, 0.07          # model units (x6 at mdlscale 600): ~5% swell at the sides
AXES = {"SwellXp": (1, 0, 0), "SwellXn": (-1, 0, 0), "SwellYp": (0, 1, 0),
        "SwellYn": (0, -1, 0), "SwellUp": (0, 0, 1)}


def build(obj_path, iqe_path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.obj_import(filepath=obj_path, use_split_groups=True)
    objs = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    # Blender's OBJ import gives (x, -z, y); turning 90 degrees about Z gives (z, x, y), which the
    # IQM loader shows exactly where the engine's OBJ loader put the original.
    for ob in objs:
        ob.data.transform(Matrix.Rotation(math.radians(90), 4, 'Z') @ ob.matrix_world)
        ob.matrix_world = Matrix.Identity(4)
        ob.data.materials.clear()
        name = "collide" if "collide" in ob.name.lower() else "egg"
        ob.data.materials.append(bpy.data.materials.get(name) or bpy.data.materials.new(name))

    egg = [o for o in objs if o.data.materials[0].name == "egg"]
    pts = [v.co for o in egg for v in o.data.vertices]
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    centre = (lo + hi) / 2

    arm = bpy.data.objects.new("Rig", bpy.data.armatures.new("Rig"))
    bpy.context.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')
    root = arm.data.edit_bones.new("Root"); root.head, root.tail = (0, 0, 0), (0, 0, 0.2)
    for name, a in AXES.items():               # each bone points the way it pushes
        b = arm.data.edit_bones.new(name); b.parent = root
        b.head = centre; b.tail = centre + Vector(a) * 0.2
    bpy.ops.object.mode_set(mode='OBJECT')

    for ob in objs:
        groups = {n: ob.vertex_groups.new(name=n) for n in ["Root", *AXES]}
        for v in ob.data.vertices:
            if ob.data.materials[0].name == "collide":
                groups["Root"].add([v.index], 1.0, 'REPLACE'); continue
            d = (v.co - centre).normalized()
            w = {n: max(0.0, d.dot(Vector(a))) ** 2 for n, a in AXES.items()}
            w["Root"] = max(0.0, -d.z) ** 2
            total = sum(w.values()) or 1.0
            for n, x in w.items():
                if x > 1e-4:
                    groups[n].add([v.index], x / total, 'REPLACE')
        ob.modifiers.new("Rig", 'ARMATURE').object = arm

    arm.animation_data_create()
    act = bpy.data.actions.new("breathe"); act.use_fake_user = True
    arm.animation_data.action = act
    # 3 s loop: inhale 1.3 s, brief hold, slower exhale; Bezier easing reads as breathing
    for frame, k in ((0, 0.0), (40, 1.0), (48, 1.0), (90, 0.0)):
        for name in AXES:
            pb = arm.pose.bones[name]
            pb.location = (0, (TOP if name == "SwellUp" else SIDE) * k, 0)
            pb.keyframe_insert("location", frame=frame)

    export_scene_to_iqe(iqe_path, objs, arm, actions=["breathe"], fps=30, loops=["breathe"])


for src, dst in (("mesh.obj", "mesh.iqe"), ("lod1/mesh.obj", "lod1.iqe"), ("lod2/mesh.obj", "lod2.iqe")):
    build(os.path.join(SRC, src), os.path.join(OUT, dst))
