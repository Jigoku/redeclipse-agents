#!/usr/bin/env python3
"""Put a vanity on a posed player body the way the engine attaches it, and render close-ups.
Quick to iterate on (no game window): check fit, clipping and orientation here, then confirm with
vanity_shots.py in the real engine.

python3 vanity_fit.py MODEL OUT.png [--tag TAG] [--body male|female] [--head REF|none]
                      [--anim idle|bind|NAME] [--frame N] [-p DIR ...] [--obj OUT.obj] [--no-render]

MODEL is a vanity model folder, as a data-relative name (vanities/crown/head/default/male) or a
path to a folder holding its iqm.cfg. --tag defaults to the tag package.cfg gives the vanity.
Reads the folder's iqm.cfg (iqmload, mdlscale, mdltrans, mdlyaw/pitch/roll, mdlparenttag), poses the
body (default idle frame 0) and composes: tag frame x Rz(yaw) Rx(-roll) Ry(pitch) x
translate(mdltrans * scale) x scale, in engine space (Y mirrored), back to file space.
Prints where the vanity ends up and its size, and renders front, side, back and top views around it
(body grey, head blue, vanity orange) with Blender (blender on PATH). --obj also writes the placed
vanity. The head drawn is the one the folder implies (vanities/<ref>/head/giraffe/... wears
head/giraffe), else head/default; --head picks another, --head none leaves it off. --body defaults to
the body the folder names, else male.
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "preview", "scripts"))
from iqmlib import skin  # noqa: E402
from player_tags import tag_frames, place  # noqa: E402
from vanitylib import parse_package, model_cfg, read_model_cfg, folder  # noqa: E402


def main():
    a = sys.argv[1:]
    if len(a) < 2 or "-h" in a or "--help" in a:
        sys.exit(__doc__)
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    model, out_png = a[0], a[1]
    roots = [os.path.abspath(a[i + 1]) for i, x in enumerate(a) if x == "-p"]
    data = os.path.abspath("data")
    roots.append(data)
    if os.path.isdir(model) and model_cfg([os.path.dirname(os.path.abspath(model))], os.path.basename(os.path.abspath(model))):
        cfgpath = model_cfg([os.path.dirname(os.path.abspath(model))], os.path.basename(os.path.abspath(model)))
    else:
        cfgpath = model_cfg(roots, model.strip("/"))
    if not cfgpath:
        sys.exit(f"{model}: no model config found (tried {', '.join(roots)})")
    mc = read_model_cfg(cfgpath)
    if not mc["load"] or not mc["load"].endswith(".iqm"):
        sys.exit(f"{cfgpath}: only iqm vanities are supported here")

    pkgpath = next((os.path.join(r, "vanities", "package.cfg") for r in roots
                    if os.path.isfile(os.path.join(r, "vanities", "package.cfg"))), None)
    pkg = parse_package(pkgpath)
    root = next((r for r in roots if os.path.dirname(cfgpath).startswith(r + os.sep)), None)
    rel = os.path.relpath(os.path.dirname(cfgpath), root).replace(os.sep, "/") if root else ""
    owner = sorted((v for v in pkg["vanities"] if rel.startswith("vanities/" + v["ref"])), key=lambda v: -len(v["ref"]))
    tag = opt("--tag") or (owner[0]["tag"] if owner else None)
    if not tag:
        sys.exit(f"{cfgpath}: not under any package.cfg vanity; pass --tag")
    body = opt("--body") or ("female" if "/female" in rel else "male")
    tf = tag_frames(data, body, opt("--anim", "idle"), int(opt("--frame", 0)), mc["parenttags"])
    if tag not in tf["tags"]:
        sys.exit(f"{body} has no {tag} (has {', '.join(sorted(tf['tags']))})")
    placed, vt = place(mc, tf, tag)
    lo = [min(p[k] for p in placed) for k in range(3)]
    hi = [max(p[k] for p in placed) for k in range(3)]
    print(f"{os.path.relpath(cfgpath)} on {tf['folder']} ({tf['pose']}) at {tag}")
    print(f"  cfg: mdlscale {mc['scale']:g}, mdltrans {mc['trans']}, yaw {mc['yaw']:g} pitch {mc['pitch']:g} roll {mc['roll']:g}"
          + (f", mdlparenttag {mc['parenttags']}" if mc["parenttags"] else ""))
    print(f"  placed bounds (file space, world units): x {lo[0]:.2f}..{hi[0]:.2f}  y {lo[1]:.2f}..{hi[1]:.2f}  "
          f"z {lo[2]:.2f}..{hi[2]:.2f}; size {hi[0]-lo[0]:.2f} x {hi[1]-lo[1]:.2f} x {hi[2]-lo[2]:.2f}")
    t0 = [tf["tags"][tag][i][3] for i in range(3)]
    print(f"  tag origin {tuple(round(c, 2) for c in t0)}; the player faces -Y, +X is the player's left")
    print(f"  centre is {(lo[2] + hi[2]) / 2 - t0[2]:+.2f} units above the tag (vanity_shots.py up=)")

    # the head the wearer has on, which covers the body's own
    head = opt("--head")
    heads = [v for v in pkg["vanities"] if v["type"] == 0]
    if head is None:
        rest = rel[len("vanities/" + owner[0]["ref"]):].strip("/") if owner else ""
        head = next((h["ref"] for h in sorted(heads, key=lambda h: -len(h["ref"]))
                     if rest == h["ref"] or rest.startswith(h["ref"] + "/")), "head/default")
        if owner and owner[0]["type"] == 0:
            head = "none"                     # a head vanity is the head
    extra = []
    if head != "none":
        h = next((x for x in heads if x["ref"] == head), None)
        if not h:
            sys.exit(f"--head {head}: not a head vanity (heads: {', '.join(x['ref'] for x in heads)})")
        hcfg = model_cfg(roots, folder(h, None, body, "none"))
        if hcfg:
            hm = read_model_cfg(hcfg)
            htf = tag_frames(data, body, opt("--anim", "idle"), int(opt("--frame", 0)), hm["parenttags"])
            extra.append(place(hm, htf, h["tag"]))
            print(f"  wearing {os.path.relpath(hcfg)} (blue)")

    bverts, btris, _ = skin(tf["skel"], tf["world"])
    s = tf["scale"]
    tmp = tempfile.mkdtemp(prefix="vfit_")
    body_obj, van_obj = os.path.join(tmp, "body.obj"), opt("--obj") or os.path.join(tmp, "vanity.obj")
    with open(body_obj, "w") as fh:
        fh.writelines("v %.4f %.4f %.4f\n" % (p[0] * s, -p[1] * s, p[2] * s) for p in bverts)
        fh.writelines("f %d %d %d\n" % (t[0] + 1, t[2] + 1, t[1] + 1) for t in btris)
    with open(van_obj, "w") as fh:
        fh.writelines("v %.4f %.4f %.4f\n" % p for p in placed)
        fh.writelines("f %d %d %d\n" % (t[0] + 1, t[2] + 1, t[1] + 1) for t in vt)   # IQM winds the other way
    if "--no-render" in a:
        print("wrote", body_obj, van_obj)
        return
    extra_objs = []
    for k, (hp, ht) in enumerate(extra):
        extra_objs.append(os.path.join(tmp, f"head{k}.obj"))
        with open(extra_objs[-1], "w") as fh:
            fh.writelines("v %.4f %.4f %.4f\n" % p for p in hp)
            fh.writelines("f %d %d %d\n" % (t[0] + 1, t[2] + 1, t[1] + 1) for t in ht)
    r = subprocess.run(["blender", "--background", "-noaudio", "--python", os.path.join(HERE, "fit_render.py"), "--",
                        body_obj, van_obj, os.path.abspath(out_png)] + extra_objs, capture_output=True, text=True)
    for line in r.stdout.splitlines():
        if line.startswith("[fit]"):
            print(line)
    if r.returncode or not os.path.exists(out_png):
        sys.exit(r.stdout[-2000:] + r.stderr[-2000:])


if __name__ == "__main__":
    main()
