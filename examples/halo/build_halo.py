import sys, math, bpy
sys.path.append("<repo>/.claude/skills/vanity/scripts")
sys.path.append("<repo>/.claude/skills/mapmodel/scripts")
from vanity_bake import import_reference
from export_iqe import export_scene_to_iqe, set_linear
bpy.ops.wm.read_factory_settings(use_empty=True)
ref = import_reference("$SCRATCH/male.obj", "$SCRATCH/male.json", "tag_headtop")
bpy.ops.mesh.primitive_torus_add(major_radius=1.7, minor_radius=0.16, major_segments=48, minor_segments=10, location=(0, 0, 3.2))
halo = bpy.context.object
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
mat = bpy.data.materials.new("halo"); halo.data.materials.append(mat)
# a notch so the spin reads
bpy.ops.mesh.primitive_cube_add(size=0.5, location=(1.7, 0, 3.2))
notch = bpy.context.object; bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
notch.data.materials.append(mat)
arm = bpy.data.objects.new("rig", bpy.data.armatures.new("rig")); bpy.context.collection.objects.link(arm)
bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode='EDIT')
r = arm.data.edit_bones.new("Root"); r.head = (0,0,0); r.tail = (0,0,1)
b = arm.data.edit_bones.new("ring"); b.head = (0,0,3.2); b.tail = (0,0,5); b.parent = r
bpy.ops.object.mode_set(mode='OBJECT')
for ob in (halo, notch):
    vg = ob.vertex_groups.new(name="ring"); vg.add(list(range(len(ob.data.vertices))), 1.0, 'REPLACE')
    m = ob.modifiers.new("arm", 'ARMATURE'); m.object = arm
act = bpy.data.actions.new("spin"); act.use_fake_user = True
arm.animation_data_create(); arm.animation_data.action = act
pb = arm.pose.bones["ring"]; pb.rotation_mode = 'XYZ'
for f, a in ((0, 0), (60, 360)):
    pb.rotation_euler = (0, math.radians(a), 0); pb.keyframe_insert("rotation_euler", frame=f)
set_linear(act)
export_scene_to_iqe("$SCRATCH/halo/halo.iqe", [halo, notch], arm, actions=["spin"], fps=30, loops=["spin"])
