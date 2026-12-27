#!/usr/bin/env python3
"""Where each tag sits on a player body, and the posed body itself, for building vanities in place.

python3 player_tags.py [--body male|female|janitor|<data folder>] [--anim idle|bind|<file.iqm>]
                       [--frame N] [--tag NAME ...] [--json OUT.json] [--obj OUT.obj] [--head REF|none]

Run it from the root of a redeclipse-base clone. It reads the body's iqm.cfg (following exec, so
actors/player/player.cfg's iqmtag lines count), poses the skeleton at frame N (default 0) of the
anim (default idle, the pose the vanity menu and an idle player show; `bind` for the bind pose),
and prints each tag's frame in **Blender/file space** (the engine mirrors Y on load; this undoes it):

    origin   where the tag is, in world units, relative to the body's origin (between the feet)
    x y z    where the tag's own axes point. An attached vanity's file-space +X/+Y/+Z go along these
             (before its own mdlyaw/mdlpitch/mdlroll/mdltrans).

--json writes {tag: 4x4 row-major matrix, file space} for vanity_bake.py / Blender.
--obj writes the posed body to model against, and OUT_head.obj with the head vanity it wears
(default head/default). Import both with vanity_bake.import_reference() in Blender.
male and female are the headless bodies the game draws in third person. The full meshes in
actors/player/male and female have a built-in head with a tuft at the back that never shows in game:
don't fit to them.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "preview", "scripts"))
from iqmlib import IQM, FLIP, posed_world, skin, quat_to_mat, euler_quat, mat_mul, mat_apply, \
    attach_matrix, engine_to_file, cfg_commands  # noqa: E402

# the third-person bodies, playertypes[][1] in src/game/player.h; actors/player/male itself has a built-in head the game never draws
BODIES = {"male": "actors/player/male/headless", "female": "actors/player/female/headless", "janitor": "actors/janitor"}


def read_cfg(data, folder, path=None, out=None):
    """Follow iqm.cfg (and exec'd files) collecting iqmload, iqmdir, iqmtag and mdlscale."""
    out = out if out is not None else {"dir": folder, "load": None, "tags": [], "scale": 100.0, "anims": {}}
    path = path or os.path.join(data, folder, "iqm.cfg")
    for _, w in cfg_commands(path):
        if w[0] == "exec":
            read_cfg(data, folder, os.path.join(data, w[1]), out)   # exec paths are relative to data/
        elif w[0] == "iqmdir":
            out["dir"] = w[1]
        elif w[0] == "iqmload" and out["load"] is None:
            out["load"] = os.path.join(data, folder, w[1])
        elif w[0] == "iqmtag" and len(w) >= 3:
            v = [float(x) for x in w[3:9]] + [0.0] * (6 - len(w[3:9]))
            out["tags"].append((w[1], w[2], v[:3], v[3:6]))
        elif w[0] == "mdlscale":
            out["scale"] = float(w[1])
        elif w[0] == "iqmanim" and len(w) >= 3:
            for alt in w[1].split("|"):
                out["anims"].setdefault(alt, w[2])
    return out


def tag_frames(data, body="male", anim="idle", frame=0, parenttags=None):
    """{tag: 4x4 file-space matrix} for a body posed at `frame` of `anim` ("bind" for the bind pose),
    plus the skeleton, world matrices, body scale and a description of the pose.
    parenttags {tag: [tx ty tz rx ry rz]} replaces a tag's offset from its bone, as an attached
    model's mdlparenttag does."""
    folder = BODIES.get(body, body)
    cfg = read_cfg(data, folder)
    skel = IQM(cfg["load"])
    names = [j["name"] for j in skel.joints]
    if anim == "bind" or not skel.joints:
        world, what = posed_world(skel), "bind pose"
    else:
        f = cfg["anims"].get(anim, anim).split(":")[0]
        for d in (os.path.join(data, cfg["dir"]), os.path.join(data, folder)):
            if os.path.exists(os.path.join(d, f)):
                f = os.path.join(d, f)
                break
        world, what = posed_world(skel, IQM(f), None, frame), f"{os.path.basename(f)} frame {frame}"
    s = cfg["scale"] / 100.0          # the body's mdlscale scales tag offsets with the mesh
    out = {}
    for bone, tag, t, r in cfg["tags"]:
        if bone not in names:
            print(f"warning: iqmtag {tag}: no bone {bone}", file=sys.stderr)
            continue
        if parenttags and tag in parenttags:
            t, r = parenttags[tag][:3], parenttags[tag][3:6]
        m = mat_mul(world[names.index(bone)], quat_to_mat(euler_quat(*r), t))
        for k in range(3):
            m[k][3] *= s
        out[tag] = engine_to_file(m)
    return dict(folder=folder, cfg=cfg, skel=skel, world=world, scale=s, pose=what, tags=out)


def place(mc, tf, tag):
    """An attached model's bind-pose vertices placed on the posed body (file space), and its
    triangles. mc is vanitylib.read_model_cfg() of its config, tf is tag_frames() of the body."""
    A = attach_matrix(mc["scale"], mc["trans"], mc["yaw"], mc["pitch"], mc["roll"])
    M = mat_mul(tf["tags"][tag], mat_mul(mat_mul(FLIP, A), FLIP))      # file-space model -> file-space body
    v = IQM(mc["load"])
    return [mat_apply(M, tuple(p)) for p in v.array(0)], v.triangles()


def write_obj(path, verts, tris, name="mesh", flip_winding=True):
    with open(path, "w") as fh:
        fh.write(f"o {name}\n")
        fh.writelines("v %.4f %.4f %.4f\n" % tuple(p) for p in verts)
        fh.writelines("f %d %d %d\n" % ((t[0] + 1, t[2] + 1, t[1] + 1) if flip_winding else (t[0] + 1, t[1] + 1, t[2] + 1))
                      for t in tris)


def main():
    a = sys.argv[1:]
    if "-h" in a or "--help" in a:
        sys.exit(__doc__)
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    data = os.path.join(os.getcwd(), "data")
    tf = tag_frames(data, opt("--body", "male"), opt("--anim", "idle"), int(opt("--frame", 0)))
    folder, cfg, skel, world, s, what, out = (tf[k] for k in ("folder", "cfg", "skel", "world", "scale", "pose", "tags"))
    if not out:
        print("note: this body declares no iqmtag lines, so nothing can attach to it", file=sys.stderr)

    want = a[a.index("--tag") + 1:] if "--tag" in a else None
    if want:
        want = [x for x in want if not x.startswith("--")]
    print(f"{folder} ({os.path.basename(cfg['load'])}, mdlscale {cfg['scale']:g}), {what}; file/Blender space")
    print(f"{'tag':16} {'origin':>24}   {'x axis':>20} {'y axis':>20} {'z axis':>20}")
    fmt = lambda v: "(" + " ".join(f"{c:6.2f}" for c in v) + ")"
    for tag in sorted(out):
        if want and tag not in want:
            continue
        m = out[tag]
        print(f"{tag:16} {fmt([m[i][3] for i in range(3)]):>24}   " +
              " ".join(f"{fmt([m[i][k] for i in range(3)]):>20}" for k in range(3)))

    if opt("--json"):
        json.dump({"body": folder, "pose": what, "space": "file", "tags": out}, open(opt("--json"), "w"), indent=1)
        print("wrote", opt("--json"))
    if opt("--obj"):
        verts, tris, ranges = skin(skel, world)
        verts = [(p[0] * s, -p[1] * s, p[2] * s) for p in verts]           # engine -> file space
        write_obj(opt("--obj"), verts, tris, "body")
        lo = [min(v[k] for v in verts) for k in range(3)]
        hi = [max(v[k] for v in verts) for k in range(3)]
        print("wrote", opt("--obj"), f"({len(verts)} verts; height {hi[2] - lo[2]:.2f}, z {lo[2]:.2f}..{hi[2]:.2f})")
        head = opt("--head", "head/default")
        if head != "none" and folder.startswith("actors/player"):
            from vanitylib import parse_package, folder as vfolder, model_cfg, read_model_cfg
            pkg = parse_package(os.path.join(data, "vanities", "package.cfg"))
            h = next((v for v in pkg["vanities"] if v["ref"] == head and v["type"] == 0), None)
            hcfg = h and model_cfg([data], vfolder(h, None, "female" if "/female" in folder else "male", "none"))
            if not hcfg:
                sys.exit(f"--head {head}: no such head vanity")
            hm = read_model_cfg(hcfg)
            hv, ht = place(hm, tag_frames(data, opt("--body", "male"), opt("--anim", "idle"), int(opt("--frame", 0)),
                                          hm["parenttags"]), h["tag"])
            hp = os.path.splitext(opt("--obj"))[0] + "_head.obj"
            write_obj(hp, hv, ht, "head")
            print("wrote", hp, f"({os.path.relpath(hcfg)})")


if __name__ == "__main__":
    main()
