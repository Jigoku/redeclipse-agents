# Builds the halo vanity: a glowing torus floating above the head, bobbing gently.
# Run from the root of a redeclipse-base clone:
#   blender -b --python build_halo.py -- <scratch dir>
# The scratch dir must hold male.obj/male.json from
#   python3 .claude/skills/vanity/scripts/player_tags.py --tag tag_headtop --obj <scratch>/male.obj --json <scratch>/male.json
import sys, os, math, bpy
SCRATCH = sys.argv[sys.argv.index("--") + 1]
ROOT = os.getcwd()
sys.path += [os.path.join(ROOT, ".claude/skills/vanity/scripts"), os.path.join(ROOT, ".claude/skills/mapmodel/scripts")]
from vanity_bake import import_reference
from export_iqe import export_scene_to_iqe, set_linear

HEIGHT = 3.2      # ring centre above tag_headtop, along the tag's Z (the head's top is about 2.0 above it)
FORWARD = 0.35    # along the tag's +Y (forward), to centre the ring over the skull rather than the tag
RADIUS = 1.55     # ring radius: a head is about 2.6 wide
TUBE = 0.12       # tube radius
BOB = 0.12        # how far the ring rises and falls
FRAMES = 60       # 2 s at 30 fps
UVREPEAT = 4      # times the skin repeats around the ring
# (iqe, segments around the ring, segments around the tube): the full mesh, 768 tris, and lod1,
# 288 tris, drawn once the halo is under 128 pixels wide (mdllodpixels lod1 128)
MESHES = [("halo.iqe", 48, 8), ("halo_lod1.iqe", 24, 6)]


def build(out, major, minor):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ref = import_reference(os.path.join(SCRATCH, "male.obj"), os.path.join(SCRATCH, "male.json"), "tag_headtop")

    bpy.ops.mesh.primitive_torus_add(major_radius=RADIUS, minor_radius=TUBE, major_segments=major, minor_segments=minor,
                                     location=(0, FORWARD, HEIGHT), generate_uvs=True)
    halo = bpy.context.object
    halo.name = "halo"
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.shade_smooth()
    halo.data.materials.append(bpy.data.materials.new("halo"))
    # the skin is a tiling composite (caustic): repeat it around the ring so it isn't stretched, about
    # 2.4 units of ring to the tube's 0.75 around
    uvs = halo.data.uv_layers.active.data
    us = [l.uv[0] for l in uvs]; vs = [l.uv[1] for l in uvs]
    print("halo uv range u %.2f..%.2f v %.2f..%.2f" % (min(us), max(us), min(vs), max(vs)))
    for l in uvs: l.uv = (l.uv[0] * UVREPEAT, l.uv[1])

    arm = bpy.data.objects.new("rig", bpy.data.armatures.new("rig"))
    bpy.context.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')
    root = arm.data.edit_bones.new("Root"); root.head = (0, 0, 0); root.tail = (0, 0, 1)
    ring = arm.data.edit_bones.new("ring"); ring.head = (0, FORWARD, HEIGHT); ring.tail = (0, FORWARD, HEIGHT + 1); ring.parent = root
    bpy.ops.object.mode_set(mode='OBJECT')

    vg = halo.vertex_groups.new(name="ring")
    vg.add(list(range(len(halo.data.vertices))), 1.0, 'REPLACE')
    mod = halo.modifiers.new("arm", 'ARMATURE'); mod.object = arm

    # bob: the ring bone points along Z, so its local Y is the tag's Z
    act = bpy.data.actions.new("bob"); act.use_fake_user = True
    arm.animation_data_create(); arm.animation_data.action = act
    pb = arm.pose.bones["ring"]
    for f in range(0, FRAMES + 1, 5):
        pb.location = (0, BOB * math.sin(2 * math.pi * f / FRAMES), 0)
        pb.keyframe_insert("location", frame=f)
    set_linear(act)

    export_scene_to_iqe(os.path.join(SCRATCH, out), [halo], arm, actions=["bob"], fps=30, loops=["bob"])


for out, major, minor in MESHES:
    build(out, major, minor)
