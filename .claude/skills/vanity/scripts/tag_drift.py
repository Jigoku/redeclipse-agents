#!/usr/bin/env python3
"""How far the body under a vanity slides against its tag as the player animates: what a rigid
vanity can't follow.

python3 tag_drift.py MODEL [--tag TAG] [--body male|female] [-p DIR ...] [--radius R]
                     [--anims "idle,run forward,pistol,..."] [--frame N]

A vanity is rigid on its tag's bone, but the skin under it is weighted to several bones: the upper
back is about 3/4 ribs and up to 1/4 each shoulder, the lower back spine and hips. player.cfg splits
the skeleton at ribs (iqmanimpart ribs), so in a match the weapon's anim drives ribs, shoulders and
arms while the movement anim drives spine, hips and legs. Weapon poses move the shoulders unevenly
(the gun arm forward), so the back slides sideways under a back item by up to 0.6 units (shotgun,
smg) or 0.9 (eclipse), while the menu's idle pose shows it centred.

MODEL is a vanity model folder, as vanity_fit.py takes it. Each vertex of the vanity, placed on the
idle body, picks the nearest body vertex within --radius (default 1.0 world units). For each anim
(frame 0; weapon names play the weapon's pose, as the upper body does in a match), those body
vertices are put in the tag's frame and compared with idle. Printed per anim: the mean shift along
the tag's own x, y and z axes (the axes the vanity is built along, so a fix in its rig or mdltrans
uses the same numbers), the shift at the vanity's lowest and highest anchor (a difference means the
skin tilts against it), and how far 90% of the anchors stay within (p90; the rest are usually
on an arm or shoulder that the item only reaches over). Default anims: idle, run forward, crouch
and every weapon the body binds. Body vertices sliding more than about 0.1 against a vanity that sits
on them will show in game: see reference/package.md, "Skin that moves under a rigid vanity".
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "preview", "scripts"))
from iqmlib import skin  # noqa: E402
from player_tags import tag_frames, place  # noqa: E402
from vanitylib import parse_package, model_cfg, read_model_cfg  # noqa: E402

WEAPONS = ["pistol", "plasma", "smg", "shotgun", "flamer", "rifle", "zapper", "rocket", "minigun", "sword",
           "jetsaw", "trident", "claw", "grenade", "mine", "corroder", "eclipse"]


def body_verts(tf):
    s = tf["scale"]
    verts, _, _ = skin(tf["skel"], tf["world"])
    return [(p[0] * s, -p[1] * s, p[2] * s) for p in verts]        # engine -> file space, as --obj writes


def to_tag(m, p):
    """A file-space point into the tag's frame (the tag matrix is rigid)."""
    d = [p[i] - m[i][3] for i in range(3)]
    return [sum(m[i][k] * d[i] for i in range(3)) for k in range(3)]


def main():
    a = sys.argv[1:]
    if not a or "-h" in a or "--help" in a:
        sys.exit(__doc__)
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    model = a[0]
    roots = [os.path.abspath(a[i + 1]) for i, x in enumerate(a) if x == "-p"]
    data = os.path.abspath("data")
    roots.append(data)
    am = os.path.abspath(model)
    cfgpath = model_cfg([os.path.dirname(am)], os.path.basename(am)) if os.path.isdir(model) else None
    cfgpath = cfgpath or model_cfg(roots, model.strip("/"))
    if not cfgpath:
        sys.exit(f"{model}: no model config found (tried {', '.join(roots)})")
    mc = read_model_cfg(cfgpath)
    pkgpath = next((os.path.join(r, "vanities", "package.cfg") for r in roots
                    if os.path.isfile(os.path.join(r, "vanities", "package.cfg"))), None)
    root = next((r for r in roots if os.path.dirname(cfgpath).startswith(r + os.sep)), None)
    rel = os.path.relpath(os.path.dirname(cfgpath), root).replace(os.sep, "/") if root else ""
    owner = sorted((v for v in parse_package(pkgpath)["vanities"] if rel.startswith("vanities/" + v["ref"])),
                   key=lambda v: -len(v["ref"]))
    tag = opt("--tag") or (owner[0]["tag"] if owner else None)
    if not tag:
        sys.exit(f"{cfgpath}: not under any package.cfg vanity; pass --tag")
    body = opt("--body") or ("female" if "/female" in rel else "male")
    frame, radius = int(opt("--frame", 0)), float(opt("--radius", 1.0))

    idle = tag_frames(data, body, "idle", 0, mc["parenttags"])
    placed, _ = place(mc, idle, tag)
    bv = body_verts(idle)
    anchors = set()
    for p in placed:
        j, dd = min(((j, sum((p[k] - q[k]) ** 2 for k in range(3))) for j, q in enumerate(bv)), key=lambda t: t[1])
        if dd <= radius * radius:
            anchors.add(j)
    if not anchors:
        sys.exit(f"no body vertex within {radius} of the vanity: it doesn't sit on the body (raise --radius)")
    anchors = sorted(anchors)
    ref = {j: to_tag(idle["tags"][tag], bv[j]) for j in anchors}
    lo = min(anchors, key=lambda j: ref[j][2])
    hi = max(anchors, key=lambda j: ref[j][2])

    names = opt("--anims")
    names = [n.strip() for n in names.split(",")] if names else \
        ["idle", "run forward", "crouch"] + [w for w in WEAPONS if w in idle["cfg"]["anims"]]
    print(f"{os.path.relpath(cfgpath)} on {idle['folder']} at {tag}: {len(anchors)} body vertices under it; "
          f"shifts in the tag's frame against idle, world units")
    print(f"{'anim':14} {'file':22} {'mean x':>7} {'mean y':>7} {'mean z':>7}   {'x low':>6} {'x high':>6}   {'p90':>5}")
    seen = set()
    for n in names:
        f = idle["cfg"]["anims"].get(n)
        if not f:
            print(f"{n:14} (not bound on {body})")
            continue
        if f in seen:
            continue
        seen.add(f)
        tf = tag_frames(data, body, n, frame, mc["parenttags"])
        v = body_verts(tf)
        d = {j: [c - r for c, r in zip(to_tag(tf["tags"][tag], v[j]), ref[j])] for j in anchors}
        mean = [sum(d[j][k] for j in anchors) / len(anchors) for k in range(3)]
        lens = sorted(sum(c * c for c in d[j]) ** 0.5 for j in anchors)
        big = lens[min(len(lens) - 1, int(0.9 * len(lens)))]
        print(f"{n:14} {os.path.basename(f.split(':')[0]):22} {mean[0]:7.2f} {mean[1]:7.2f} {mean[2]:7.2f}   "
              f"{d[lo][0]:6.2f} {d[hi][0]:6.2f}   {big:5.2f}")
    m = idle["tags"][tag]
    ax = lambda k: "(" + " ".join(f"{m[i][k]:.2f}" for i in range(3)) + ")"
    print(f"tag axes at idle, file space (player faces -Y, +X is the player's left): x {ax(0)} y {ax(1)} z {ax(2)}")


if __name__ == "__main__":
    main()
