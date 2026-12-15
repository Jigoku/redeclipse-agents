"""Write Blender meshes (+ optional armature and actions) as an Inter-Quake Export (.iqe)
file for Lee Salzman's `iqm` compiler. Run inside Blender (bpy).

Conventions match the official IQM Blender exporter: positions in armature space (world
space when there is no armature), V flipped, triangle winding reversed, per-mesh vertex
tables with `fm` indices relative to their mesh. One IQE mesh is written per Blender
material, named after the material, so iqm.cfg can skin each part separately.
"""
import bpy


def _fmt(vals):
    return " ".join(f"{v:.6f}" for v in vals)


def _pq(matrix):
    """4x4 local matrix -> 'pq' values: position + quaternion in IQE (x, y, z, w) order."""
    loc, rot, _ = matrix.decompose()
    return (loc.x, loc.y, loc.z, rot.x, rot.y, rot.z, rot.w)


def _bind_action(armature_obj, action):
    ad = armature_obj.animation_data
    ad.action = action
    # Blender 4.4+ layered actions: assignment alone can leave the object on no slot.
    if hasattr(ad, "action_slot") and ad.action_slot is None:
        slots = getattr(ad, "action_suitable_slots", None) or getattr(action, "slots", None)
        if slots:
            ad.action_slot = slots[0]


def action_fcurves(action):
    """Every F-curve of an action, on Blender 3.6 to 5.x (5.0 removed Action.fcurves)."""
    if hasattr(action, "layers"):
        curves = []
        for layer in action.layers:
            for strip in layer.strips:
                for bag in getattr(strip, "channelbags", ()):
                    curves.extend(bag.fcurves)
        if curves or not hasattr(action, "fcurves"):
            return curves
    return list(action.fcurves)


def set_linear(action):
    """Make every key of an action LINEAR: constant speed, so loops (spinners, conveyors)
    do not ease in and out. Call after inserting the keys."""
    for fc in action_fcurves(action):
        for kp in fc.keyframe_points:
            kp.interpolation = 'LINEAR'


def _corner_normal(mesh, loop_idx):
    if hasattr(mesh, "corner_normals"):  # Blender 4.1+
        return mesh.corner_normals[loop_idx].vector
    return mesh.loops[loop_idx].normal


def export_scene_to_iqe(filepath, mesh_obj, armature_obj=None, actions=(), fps=30, loops=()):
    """
    mesh_obj:     a mesh object, or a list of them (all are merged into one model).
    armature_obj: the rig, or None for a static prop (no joints, no animations).
    actions:      names of bpy.data.actions to export, in order.
    fps:          framerate written into every animation.
    loops:        action names that cycle; their last frame is dropped (it should repeat
                  frame 0, which would stall the loop) and they get the IQE loop flag.
    """
    mesh_objs = list(mesh_obj) if isinstance(mesh_obj, (list, tuple)) else [mesh_obj]
    actions = list(actions)
    if armature_obj is None and actions:
        raise ValueError("actions need an armature_obj")
    unknown = set(loops) - set(actions)
    if unknown:
        raise ValueError(f"loops names actions that are not exported: {sorted(unknown)}")

    scene = bpy.context.scene
    scene.render.fps = fps

    # Rest pose for the mesh and bind pose.
    bones, bone_index = [], {}
    if armature_obj:
        if not armature_obj.animation_data:
            armature_obj.animation_data_create()
        armature_obj.animation_data.action = None
        for pb in armature_obj.pose.bones:
            pb.matrix_basis.identity()

        def visit(bone):  # parents before children
            if bone.name in bone_index:
                return
            if bone.parent:
                visit(bone.parent)
            bone_index[bone.name] = len(bones)
            bones.append(bone)

        for b in armature_obj.data.bones:
            visit(b)
        to_space = armature_obj.matrix_world.inverted()
    else:
        to_space = None

    # Evaluate each mesh without its Armature modifiers so vertices are in bind space.
    hidden = []
    for obj in mesh_objs:
        for mod in obj.modifiers:
            if mod.type == 'ARMATURE' and mod.show_viewport:
                mod.show_viewport = False
                hidden.append(mod)
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()

    groups = {}  # material name -> {"verts": [...], "map": {...}, "tris": [...]}
    unweighted = 0
    lo = [float("inf")] * 3
    hi = [float("-inf")] * 3
    evaluated = []
    try:
        for obj in mesh_objs:
            eval_obj = obj.evaluated_get(depsgraph)
            mesh = eval_obj.to_mesh()
            evaluated.append(eval_obj)
            mesh.calc_loop_triangles()
            mat = obj.matrix_world if to_space is None else to_space @ obj.matrix_world
            nmat = mat.to_3x3().inverted().transposed()
            uv_layer = mesh.uv_layers.active.data if mesh.uv_layers.active else None
            vg_joint = {vg.index: bone_index[vg.name] for vg in obj.vertex_groups if vg.name in bone_index}
            slot_names = [s.material.name if s.material else "skin" for s in obj.material_slots] or ["skin"]
            vert_weights = {}

            for tri in mesh.loop_triangles:
                name = slot_names[tri.material_index] if tri.material_index < len(slot_names) else slot_names[0]
                g = groups.setdefault(name, {"verts": [], "map": {}, "tris": []})
                idx = []
                for li in tri.loops:
                    vi = mesh.loops[li].vertex_index
                    pos = mat @ mesh.vertices[vi].co
                    nrm = (nmat @ _corner_normal(mesh, li)).normalized()
                    u, v = uv_layer[li].uv if uv_layer else (0.0, 0.0)
                    uv = (u, 1.0 - v)  # IQM's V runs down
                    if vi not in vert_weights:
                        w = sorted(((vg_joint[e.group], e.weight) for e in mesh.vertices[vi].groups
                                    if e.group in vg_joint and e.weight > 1e-4), key=lambda x: -x[1])[:4]
                        total = sum(x for _, x in w)
                        if armature_obj and total <= 0:
                            unweighted += 1
                        vert_weights[vi] = [(j, x / total) for j, x in w] if total > 0 else [(0, 1.0)]
                    weights = vert_weights[vi]
                    key = (tuple(round(c, 5) for c in pos), tuple(round(c, 4) for c in nrm),
                           (round(uv[0], 5), round(uv[1], 5)), tuple((j, round(x, 4)) for j, x in weights))
                    if key not in g["map"]:
                        g["map"][key] = len(g["verts"])
                        g["verts"].append((pos, nrm, uv, weights))
                        for i in range(3):
                            lo[i] = min(lo[i], pos[i])
                            hi[i] = max(hi[i], pos[i])
                    idx.append(g["map"][key])
                g["tris"].append((idx[0], idx[2], idx[1]))  # Quake winding is reversed
    finally:
        for eval_obj in evaluated:
            eval_obj.to_mesh_clear()
        for mod in hidden:
            mod.show_viewport = True

    if not groups:
        raise ValueError("no triangles to export")

    lines = ["# Inter-Quake Export", ""]
    for b in bones:
        local = b.parent.matrix_local.inverted() @ b.matrix_local if b.parent else b.matrix_local
        lines.append(f'joint "{b.name}" {bone_index[b.parent.name] if b.parent else -1}')
        lines.append(f"\tpq {_fmt(_pq(local))}")
    if bones:
        lines.append("")

    for name, g in groups.items():
        lines += [f'mesh "{name}"', f'\tmaterial "{name}"']
        for pos, nrm, uv, weights in g["verts"]:
            lines.append(f"vp {_fmt(pos)}")
            lines.append(f"\tvt {uv[0]:.6f} {uv[1]:.6f}")
            lines.append(f"\tvn {_fmt(nrm)}")
            if bones:
                lines.append("\tvb " + " ".join(f"{j} {x:.6f}" for j, x in weights))
        lines += [f"fm {a} {b} {c}" for a, b, c in g["tris"]]
        lines.append("")

    anim_report = []
    for act_name in actions:
        act = bpy.data.actions.get(act_name)
        if not act:
            raise ValueError(f"Action '{act_name}' not found in bpy.data.actions")
        _bind_action(armature_obj, act)
        start, end = (int(round(f)) for f in act.frame_range)
        if act_name in loops and end > start:
            end -= 1
        lines += [f'animation "{act_name}"', f"\tframerate {float(fps):.2f}"]
        if act_name in loops:
            lines.append("\tloop")
        for f in range(start, end + 1):
            scene.frame_set(f)
            lines.append("frame")
            for b in bones:
                pb = armature_obj.pose.bones[b.name]
                local = pb.parent.matrix.inverted() @ pb.matrix if pb.parent else pb.matrix
                lines.append(f"pq {_fmt(_pq(local))}")
        lines.append("")
        n = end - start + 1
        anim_report.append(f"{act_name}: {n} frames, {n / fps:.2f}s{' (loop)' if act_name in loops else ''}")

    with open(filepath, "w", encoding="utf-8") as out:
        out.write("\n".join(lines) + "\n")

    total_v = sum(len(g["verts"]) for g in groups.values())
    total_t = sum(len(g["tris"]) for g in groups.values())
    print(f"[export_iqe] {filepath}: {total_v} verts, {total_t} tris, {len(bones)} joints")
    for name, g in groups.items():
        print(f"[export_iqe]   mesh/material '{name}': {len(g['tris'])} tris")
    for a in anim_report:
        print(f"[export_iqe]   anim {a}")
    print(f"[export_iqe]   bbox min {_fmt(lo)} max {_fmt(hi)} (model units; world units = x mdlscale/100)")
    if unweighted:
        print(f"[export_iqe] WARNING: {unweighted} vertices have no bone weight and were bound to joint 0 ({bones[0].name})")
    if lo[2] < -0.01 * max(hi[2] - lo[2], 1e-6) or lo[2] > 0.01 * max(hi[2] - lo[2], 1e-6):
        print(f"[export_iqe] NOTE: lowest point is z={lo[2]:.3f}, not 0; a floor-standing mapmodel's "
              f"origin should be at its base (ignore for wall, ceiling or hanging models)")
