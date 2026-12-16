#!/usr/bin/env python3
"""Render vanity menu thumbnails in the engine, side by side, to set a vanity's preview offset/orient.

usage: vanity_thumbs.py OUT.png [-p ROOT]... [--cols N] [--client PATH] SPEC...

The vanity menu (ui_gameui_player_vanity_select_overlay in config/ui/game/player.cfg) draws each
item alone with uimodelpreview, as the wearer's own variant (vanityfname: default male head, no
privilege), turned by mkvanity's preview orient [yaw pitch roll] and moved by its preview offset
[x y z] (uipreviewtranslate). The model is framed on its own bounding box, so a vanity built far
from its tag (a halo 3 units above it) needs no offset to be centred.

SPEC is one tile:
    REF                         as package.cfg configures it (label: REF)
    REF:X Y Z:YAW PITCH ROLL    a candidate, e.g. "halo:0 0 0:0 -30 0"
    ...:LABEL                   optional label after either form
What the angles do depends on how the model is built: on a model built in tag_headtop's frame,
pitch tips it towards the camera (a flat ring opens up from edge-on) and roll spins it in the
picture. Put a few shipped items of the same zone beside the candidates to match their framing.

-p ROOT adds a data root searched before data/ (ROOT holds vanities/...), as in vanity_shots.py.
A game window opens, full screen, for about 15 s. Needs Pillow.
"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from vanitylib import parse_package, folder, PLAYER_BODIES  # noqa: E402

CELL = 0.24          # tile size, in UI units (screen height = 1); the menu's own is 0.18
BACKDROP = (255, 0, 255)


def main():
    args = sys.argv[1:]
    if len(args) < 2 or args[0] in ("-h", "--help"):
        sys.exit(__doc__)
    repo = os.getcwd()
    out, roots, specs, cols, client = None, [], [], 4, None
    i = 0
    while i < len(args):
        a = args[i]
        if a == "-p":
            roots.append(os.path.abspath(args[i + 1])); i += 1
        elif a == "--cols":
            cols = int(args[i + 1]); i += 1
        elif a == "--client":
            client = os.path.abspath(args[i + 1]); i += 1
        elif out is None:
            out = os.path.abspath(a)
        else:
            specs.append(a)
        i += 1
    client = client or os.path.join(repo, "src", "redeclipse_linux")
    if not os.access(client, os.X_OK):
        sys.exit(f"no client at {client}: run from redeclipse-base with a built client, or pass --client")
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
        if ref not in byref:
            sys.exit(f"{ref}: not in {pkgpath}")
        v = byref[ref]
        if len(parts) >= 3:
            off, ori = [float(x) for x in parts[1].split()], [float(x) for x in parts[2].split()]
            label = parts[3] if len(parts) > 3 else f"{ref} [{parts[1]}] [{parts[2]}]"
        else:
            off, ori = v["prev_offset"] or [0, 0, 0], v["prev_orient"] or [0, 0, 0]
            label = parts[1] if len(parts) > 1 else ref
        mdl = folder(v, None if v["type"] == 0 else head, PLAYER_BODIES[0], "none")
        tiles.append((mdl, off, ori, label))

    rows = []
    for r in range(0, len(tiles), cols):
        row = ""
        for mdl, (x, y, z), (yaw, pitch, roll), label in tiles[r:r + cols]:
            row += f'''
            uicolour 0x000000 {CELL} {CELL} [
                uimodelpreview "{mdl}" "" 1 1 {CELL * 0.95} {CELL * 0.95} [
                    uimodelpreviewyaw {yaw}; uimodelpreviewpitch {pitch}; uimodelpreviewroll {roll}
                    uipreviewtranslate {x} {y} {z}
                ]
                uitext "{label}" 0.7 [uialign 0 1]
            ]'''
        rows.append(f"uihlist 0.01 [{row}\n        ]")
    ui = f'''
newui vthumbs $SURFACE_FOREGROUND [
    uiallowinput 0
    uicolour 0x{BACKDROP[0]:02x}{BACKDROP[1]:02x}{BACKDROP[2]:02x} (divf $screenw $screenh) 1 [
        uivlist 0.01 [
        {chr(10).join(rows)}
        ]
    ]
]
sleep 500 [map atop]
sleep 9000 [hideallui $SURFACE_FOREGROUND 1; showui vthumbs]
sleep 12500 [screenshot "shots/vthumbs"]
sleep 13500 [echo VTHUMBSDONE; quit]
'''
    home = tempfile.mkdtemp(prefix="re_vthumbs_")
    with open(os.path.join(home, "vthumbs.cfg"), "w") as fh:
        fh.write(ui)
    log = os.path.join(home, "log.txt")
    cmd = [client, f"-h{home}", f"-g{log}", "-xexec vthumbs.cfg"] + [f"-p{r}" for r in roots]
    print("running the client for about 15 s (a full-screen window opens)...", flush=True)
    subprocess.run(cmd, cwd=repo, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=300)
    text = open(log, errors="replace").read() if os.path.exists(log) else ""
    if "VTHUMBSDONE" not in text:
        sys.exit(f"the client stopped before the shot; see {log}")
    from PIL import Image, ImageChops
    shots = os.path.join(home, "shots")
    im = Image.open(os.path.join(shots, sorted(os.listdir(shots))[0])).convert("RGB")
    diff = ImageChops.difference(im, Image.new("RGB", im.size, BACKDROP)).convert("L").point(lambda p: 255 if p > 40 else 0)
    im.crop(diff.getbbox() or (0, 0) + im.size).save(out)
    print("wrote", out)
    for mdl, off, ori, label in tiles:
        print(f"  {label}: {mdl}  offset {off}  orient {ori}")
    shutil.rmtree(home, ignore_errors=True)


if __name__ == "__main__":
    main()
