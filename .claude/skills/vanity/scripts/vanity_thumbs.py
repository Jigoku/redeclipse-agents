#!/usr/bin/env python3
"""Render vanity menu thumbnails in the engine, to set a vanity's preview offset/orient.

usage: vanity_thumbs.py OUTDIR [-p ROOT]... [--size N] [--cols N] [--client PATH] SPEC...

The vanity menu (ui_gameui_player_vanity_select_overlay in config/ui/game/player.cfg) draws each
item alone with uimodelpreview, as the wearer's own variant (vanityfname: default male head, no
privilege), turned by mkvanity's preview orient [yaw pitch roll] and moved by its preview offset
[x y z] (uipreviewtranslate). The model is framed on its own bounding box, so a vanity built far
from its tag (a halo 3 units above it) needs no offset to be centred.

SPEC is one tile:
    REF                         as package.cfg configures it (label: REF)
    REF:X Y Z:YAW PITCH ROLL    a candidate, e.g. "halo:0 0 0:0 -30 0"
    vanities/PATH[:X Y Z:YAW PITCH ROLL]  a model folder as it is, e.g. a variant's lod1/: previews
                                never switch LOD (MDL_NOLOD), so this is the way to see one
    ...:LABEL                   optional label after any form
What the angles do depends on how the model is built: on a model built in tag_headtop's frame,
pitch tips it towards the camera (a flat ring opens up from edge-on) and roll spins it in the
picture. Put a few shipped items of the same zone beside the candidates to match their framing.

Writes OUTDIR/<label>.png for each tile and OUTDIR/grid.png with them all, captioned. It renders
through the preview skill's model_thumbs.py (no map loads; about 3 s plus 1.3 s a tile).
-p ROOT adds a data root searched before data/ (ROOT holds vanities/...), as in vanity_shots.py.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "preview", "scripts"))
from vanitylib import parse_package, folder, PLAYER_BODIES  # noqa: E402
from model_thumbs import render  # noqa: E402


def fmt(v):
    return "%g" % v


def main():
    args = sys.argv[1:]
    if len(args) < 2 or args[0] in ("-h", "--help"):
        sys.exit(__doc__)
    repo = os.getcwd()
    out, roots, specs, opts = None, [], [], dict(size=256, cols=4, client=None)
    i = 0
    while i < len(args):
        a = args[i]
        if a == "-p":
            roots.append(os.path.abspath(args[i + 1])); i += 1
        elif a in ("--size", "--cols"):
            opts[a[2:]] = int(args[i + 1]); i += 1
        elif a == "--client":
            opts["client"] = os.path.abspath(args[i + 1]); i += 1
        elif out is None:
            out = os.path.abspath(a)
        else:
            specs.append(a)
        i += 1
    data = os.path.join(repo, "data")
    pkgpath = next(os.path.join(r, "vanities", "package.cfg") for r in roots + [data]
                   if os.path.isfile(os.path.join(r, "vanities", "package.cfg")))
    pkg = parse_package(pkgpath)
    byref = {v["ref"]: v for v in pkg["vanities"]}
    head = byref.get("head/default")

    tiles = []
    for s in specs:
        parts = s.split(":")
        ref = parts[0].strip("/")
        if ref.startswith("vanities/"):       # a model folder itself, such as a variant's lod1
            v = dict(prev_offset=[0, 0, 0], prev_orient=[0, 0, 0])
        elif ref in byref:
            v = byref[ref]
        else:
            sys.exit(f"{ref}: not in {pkgpath}, and not a vanities/... model folder")
        if len(parts) >= 3:
            off, ori = [float(x) for x in parts[1].split()], [float(x) for x in parts[2].split()]
            label = parts[3] if len(parts) > 3 else f"{ref} [{parts[1]}] [{parts[2]}]"
        else:
            off, ori = v["prev_offset"] or [0, 0, 0], v["prev_orient"] or [0, 0, 0]
            label = parts[1] if len(parts) > 1 else ref
        mdl = ref if "ref" not in v else folder(v, None if v["type"] == 0 else head, PLAYER_BODIES[0], "none")
        print(f"  {label}: {mdl}  offset {off}  orient {ori}")
        tiles.append(dict(model=mdl, yaw=fmt(ori[0]), pitch=fmt(ori[1]), roll=fmt(ori[2]),
                          offset="/".join(fmt(x) for x in off), label=label))
    render(out, tiles, roots, grid="grid", repo=repo, **opts)


if __name__ == "__main__":
    main()
