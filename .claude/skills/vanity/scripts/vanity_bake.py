"""Blender helpers for building a vanity in place on the player, then moving it into its tag's frame.

    import sys; sys.path.append("<abs>/.claude/skills/vanity/scripts")
    from vanity_bake import import_reference, tag_matrix, bake_to_tag

    # either: model on the body as it stands, then move the result into the tag's frame
    ref = import_reference("$SCRATCH/male.obj")      # also imports male_head.obj if it is there
    ... model the vanity where it should sit (world units, Z up, player faces -Y, +X is his left) ...
    bake_to_tag([hat_obj], "$SCRATCH/male.json", "tag_headtop")

    # or: bring the body into the tag's frame and model there (the origin is the tag)
    ref = import_reference("$SCRATCH/male.obj", "$SCRATCH/male.json", "tag_headtop")

    export_scene_to_iqe(...)                          # the mapmodel skill's exporter

Make male.obj / male.json with player_tags.py --obj/--json. After bake_to_tag the objects sit in the
tag's frame, so the iqm.cfg needs mdlscale 100 and no mdltrans/mdlyaw/mdlpitch/mdlroll to put the
vanity back exactly where you modelled it. Delete or hide the reference objects before exporting
(export_scene_to_iqe only takes the objects you pass it, so they are safe to leave).
"""
import json
import os

import bpy
import mathutils


def load_obj(path, name, colour, reference=True):
    """Import a plain OBJ (v and f lines) as one mesh with a flat-colour material."""
    verts, faces = [], []
    for line in open(path):
        p = line.split()
        if p and p[0] == "v":
            verts.append(tuple(float(x) for x in p[1:4]))
        elif p and p[0] == "f":
            faces.append(tuple(int(x.split("/")[0]) - 1 for x in p[1:]))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = colour + (1.0,)
    me.materials.append(mat)
    ob.hide_render = False
    ob.hide_select = reference     # reference meshes can't be selected
    return ob


def import_reference(body_obj, tags_json=None, tag=None):
    """Import the posed body (and <stem>_head.obj beside it, if any) as unselectable reference meshes.
    With tags_json and tag, the reference comes in already moved into that tag's frame: model there
    and the vanity needs no bake_to_tag (easier for rigging: bone axes are then the tag's axes)."""
    obs = [load_obj(body_obj, "REF_body", (0.55, 0.55, 0.58))]
    head = os.path.splitext(body_obj)[0] + "_head.obj"
    if os.path.exists(head):
        obs.append(load_obj(head, "REF_head", (0.35, 0.5, 0.8)))
    if tag:
        inv = tag_matrix(tags_json, tag).inverted()
        for ob in obs:
            ob.matrix_world = inv @ ob.matrix_world
    return obs


def tag_matrix(tags_json, tag):
    """The tag's frame on the posed body (file/Blender space) as a mathutils.Matrix."""
    tags = json.load(open(tags_json))["tags"]
    if tag not in tags:
        raise KeyError(f"{tag} not in {tags_json} (has {', '.join(sorted(tags))})")
    return mathutils.Matrix(tags[tag])


def bake_to_tag(objects, tags_json, tag):
    """Move objects (meshes and their armature) from where they sit on the body into the tag's frame,
    and apply the transform, so they export ready for mdlscale 100 with no offsets."""
    inv = tag_matrix(tags_json, tag).inverted()
    for ob in objects:
        ob.matrix_world = inv @ ob.matrix_world
    bpy.ops.object.select_all(action='DESELECT')
    for ob in objects:
        ob.hide_select = False
        ob.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return inv
