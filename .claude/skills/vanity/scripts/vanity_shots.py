#!/usr/bin/env python3
"""Render a player wearing vanities in the real engine, through the game's own player preview
(the one the vanity menu uses): stills and GIFs, for review and READMEs.

python3 vanity_shots.py OUTDIR SPEC [SPEC ...] [-p DIR ...] [--size 512] [--client PATH] [--keep]

SPEC is the vanities to wear (package.cfg refs, joined with +), then :key=value options:
    crown                                 male, default head, idle, close on the crown's zone
    crown:body=female,yaw=90              female, turned to show her left side
    wings1:aim=full,anim=jump,gif         the whole body through the jump anim, as a GIF
    head/default/female+cap:yaw=200       a head vanity plus the cap
  keys:
    body=male|female  default male. (The janitor declares no vanity tags, so nothing it "wears" draws.)
    yaw=DEG       turns the player: 0 faces the camera, 180 shows the back, 90/270 the sides.
                  Default 30.
    pitch=DEG     camera pitch, negative looks down. Default -10.
    aim=ZONE|full the zone (package.cfg vanitytype index or name, e.g. Back) whose tag the camera
                  centres on. Default: the zone of the last vanity in the list. full shows the body.
    dist=U        camera distance from the tag in world units when aiming at a zone. Default 18.
    up=U          aim this many units above the tag, for vanities that sit well above it (a halo,
                  a tall hat). vanity_fit.py prints where the vanity sits relative to its tag.
    anim=NAME     player anim (animnames[]): default idle. A vanity's own anims play off the
                  player's, so e.g. wings bound to jump animate with anim=jump.
    at=MS         hold the anim at this time, for a still. Default 0.
    gif           record the anim playing instead: frames=N (default 24) shot over dur=MS of real
                  time (default 1000; make it one loop of the vanity's anim).
    priv=N        the wearer's privilege (PRIV_ order: 0 none, 1 player, 2 supporter, 3 moderator,
                  4 administrator, 5 developer, 6 founder; add 16 for local). Default 0.
    team=N        the wearer's team (T_ order: 0 neutral, as in FFA, 1 alpha, 2 omega). Default 0.
                  Material slot 3 (mdlmaterial) is the team's colour: neutral grey in FFA.
    label=NAME    output file name. Default from the vanities and options.
A head vanity is added for you (head/default) unless the list has one. -p DIR adds a data root
searched before data/ (DIR holds vanities/<ref>/...); package.cfg is read from the first root that has
one, so a staged package.cfg with your new mkvanity line takes over. A game window opens, full
screen, for 10 s plus about 1.5 s a shot. Needs Pillow (python3-pil) to crop and make GIFs.
"""
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from vanitylib import parse_package  # noqa: E402

STEP = 1500      # ms between shots: time for new models to load and the pose to settle


def parse_spec(spec):
    refs, _, opts = spec.partition(":")
    o = {"refs": [r.strip("/") for r in refs.split("+") if r]}
    for kv in filter(None, (x.strip() for x in opts.split(","))):
        k, _, v = kv.partition("=")
        o[k.strip()] = v.strip() if v else True
    return o


def main():
    args = sys.argv[1:]
    if len(args) < 2 or args[0] in ("-h", "--help"):
        sys.exit(__doc__)
    repo = os.getcwd()
    out_dir, specs, roots, size, client, keep = None, [], [], 512, None, False
    i = 0
    while i < len(args):
        a = args[i]
        if a == "-p":
            roots.append(os.path.abspath(args[i + 1])); i += 1
        elif a == "--size":
            size = int(args[i + 1]); i += 1
        elif a == "--client":
            client = os.path.abspath(args[i + 1]); i += 1
        elif a == "--keep":
            keep = True
        elif out_dir is None:
            out_dir = os.path.abspath(a)
        else:
            specs.append(parse_spec(a))
        i += 1
    data = os.path.join(repo, "data")
    client = client or os.path.join(repo, "src", "redeclipse_linux")
    if not os.access(client, os.X_OK):
        sys.exit(f"no client at {client}: run from redeclipse-base with a built client, or pass --client")
    pkgpath = next(os.path.join(r, "vanities", "package.cfg") for r in roots + [data]
                   if os.path.isfile(os.path.join(r, "vanities", "package.cfg")))
    pkg = parse_package(pkgpath)
    byref = {v["ref"]: v for v in pkg["vanities"]}
    os.makedirs(out_dir, exist_ok=True)

    shots, run = [], []
    t = 0
    for sp in specs:
        for r in sp["refs"]:
            if r not in byref:
                sys.exit(f"{r}: not in {pkgpath}; add its mkvanity line (stage a package.cfg with -p to try it first)")
        refs = list(sp["refs"])
        body = sp.get("body", "male")
        if body not in ("male", "female"):
            sys.exit(f"body={body}: male or female")
        if not any(byref[r]["type"] == 0 for r in refs):
            refs.insert(0, "head/default")
        aim = sp.get("aim")
        if aim is None:
            aim = byref[refs[-1]]["type"]
        elif aim != "full":
            aim = int(aim) if re.fullmatch(r"\d+", aim) else \
                next((k for k, z in enumerate(pkg["zones"]) if z.lower() == aim.lower()), None)
            if aim is None:
                sys.exit(f"aim: no zone {sp['aim']} (zones: {', '.join(pkg['zones'])})")
        label = sp.get("label") or "_".join(r.replace("/", "-") for r in sp["refs"]) + \
            "".join(f"_{k}{sp[k]}" for k in ("body", "yaw", "pitch", "dist", "up", "anim", "at", "aim", "priv", "team") if k in sp and sp[k] is not True)
        label = re.sub(r"[^\w.-]+", "_", label)
        gif = bool(sp.get("gif"))
        n = int(sp.get("frames", 24)) if gif else 1
        dur = float(sp.get("dur", 1000))
        state = dict(vanity=" ".join(refs), model=1 if body == "female" else 0,
                     priv=int(sp.get("priv", 0)), team=int(sp.get("team", 0)), anim=sp.get("anim", "idle"), yaw=(180 + float(sp.get("yaw", 30))) % 360,   # preview yaw 0 shows the back
                     pitch=float(sp.get("pitch", -10)), aim=-1 if aim == "full" else aim, dist=float(sp.get("dist", 18)),
                     up=float(sp.get("up", 0)), at=-1 if gif else int(float(sp.get("at", 0))))
        # a GIF lets the anim play (a held time doesn't reach anims that loop) and shoots at even
        # intervals of real time; a still holds the anim at its time
        t += STEP
        run.append(f"sleep {t} [" + "; ".join(f"vs_{k} = {v!r}".replace("'", '"') for k, v in state.items()) + "]")
        t += STEP
        for k in range(n):
            name = f"shots/{label}" + (f"/f{k:03d}" if gif else "")
            run.append(f"sleep {t + round(k * dur / n)} [hideallui $SURFACE_FOREGROUND 1; showui vshots; screenshot \"{name}\"]")
        t += round(dur) if gif else 0
        shots.append(dict(label=label, gif=gif, n=n, dur=dur / n))

    ui = r'''
vs_vanity = ""; vs_model = 0; vs_priv = 0; vs_team = 0; vs_anim = "idle"; vs_at = 0
vs_yaw = 30; vs_pitch = -10; vs_aim = -1; vs_dist = 18; vs_up = 0; vs_pos = "0 0 0"
vs_d0 = %(d0).4f; vs_ez = %(ez).4f
newui vshots $SURFACE_FOREGROUND [
    uiallowinput 0
    uicolour 0x000000 (divf $screenw $screenh) 1 [
      uicolour 0x30343c 1 1 [
        uiplayerpreview 1 1 1 1 [
            uiplayerpreviewmodel $vs_model
            uiplayerpreviewcolour 0x5050a0 0
            uiplayerpreviewcolour 0xa0a050 1
            uiplayerpreviewmixer ""
            uiplayerpreviewprivilege $vs_priv
            uiplayerpreviewteam $vs_team
            uiplayerpreviewvanity $vs_vanity
            uiplayerpreviewanim $vs_anim $vs_at 1 0      // a time of -1 loops
        ] [
            uipreviewyaw $vs_yaw
            uipreviewpitch $vs_pitch
            uipreviewskycol 0x606870
            uipreviewsuncol 0xc0c0b8
            uipreviewsundir 0.4 -1 1.5
            if (>= $vs_aim 0) [
                vs_pos = (uiplayerpreviewvanitypos $vs_aim)
                // as the vanity menu does: the camera moves onto the tag, then backs off along its view
                // the preview puts the eye at P = Rx(pitch) (0, d0, 0) + (0, 0, ez) (calcmodelpreviewpos)
                // and the tag at P - pos; the camera backs off from the tag along its view by vs_dist
                uipreviewtranslate (-f 0 (at $vs_pos 0)) (-f (*f (-f $vs_d0 $vs_dist) (cos $vs_pitch)) (at $vs_pos 1)) (-f (+f (*f (-f $vs_d0 $vs_dist) (sin $vs_pitch)) $vs_ez $vs_up) (at $vs_pos 2))
            ]
        ]
      ]
    ]
]
'''
    # where the preview stands the player (game::renderplayerpreview, calcmodelpreviewpos in
    # src/engine/rendergl.cpp): actor height 20.4, radius 4.25, aboveeye 1; PlayerPreview fov 20, square
    height, radius, aboveeye, fov = 20.4, 4.25, 1.0, 20.0
    zrad = (height + aboveeye) / 2
    xy = max(radius, (height + aboveeye) / 4)
    d0 = max(math.hypot(xy, xy), math.sqrt(2 * xy * xy + zrad * zrad)) / math.sin(math.radians(fov / 2))
    ui = ui % dict(d0=d0, ez=height - zrad)
    home = tempfile.mkdtemp(prefix="re_vshots_")
    with open(os.path.join(home, "vshots.cfg"), "w") as fh:
        fh.write(ui)
        # in a map no menu is up to draw over the preview (the first-run welcome otherwise is)
        fh.write("sleep 500 [map atop]\n")
        fh.write("sleep 6000 [hideallui $SURFACE_FOREGROUND 1; showui vshots]\n")
        fh.write("\n".join(re.sub(r"^sleep (\d+)", lambda m: f"sleep {int(m.group(1)) + 8000}", x) for x in run))
        fh.write(f"\nsleep {t + 9000} [echo VSHOTSDONE; quit]\n")
    log = os.path.join(home, "log.txt")
    cmd = [client, f"-h{home}", f"-g{log}", "-xexec vshots.cfg"] + [f"-p{r}" for r in roots]
    print(f"running the client for about {(t + 10000) // 1000} s (a full-screen window opens)...", flush=True)
    subprocess.run(cmd, cwd=repo, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=900)
    text = open(log, errors="replace").read() if os.path.exists(log) else ""
    for line in text.splitlines():
        if re.search(r"Could not|not find|Empty mesh|failed|WARNING", line):
            print("engine:", line)
    if "VSHOTSDONE" not in text:
        sys.exit(f"the client stopped before the shots were done; see {log}")

    try:
        from PIL import Image
    except ImportError:
        Image = None

    box = {}

    def load(p):            # crop to the preview's square, found by its background colour
        im = Image.open(p).convert("RGB")
        if "b" not in box:
            mask = im.point(lambda v: 255 if v else 0).convert("L")      # the backdrop around it is black
            box["b"] = mask.getbbox() or (0, 0) + im.size
        return im.crop(box["b"]).resize((size, size), Image.LANCZOS)

    src_dir = os.path.join(home, "shots")
    for s in shots:
        src = os.path.join(src_dir, s["label"])
        if Image is None:
            dst = os.path.join(out_dir, s["label"] + ("" if s["gif"] else ".png"))
            (shutil.copytree if s["gif"] else shutil.copy)(src if s["gif"] else src + ".png", dst)
            print("no Pillow, uncropped:", dst)
        elif not s["gif"]:
            load(src + ".png").save(os.path.join(out_dir, s["label"] + ".png"))
            print("wrote", os.path.join(out_dir, s["label"] + ".png"))
        else:
            frames = [load(os.path.join(src, f"f{k:03d}.png")) for k in range(s["n"])]
            pal = frames[len(frames) // 2].quantize(colors=255, method=Image.Quantize.MEDIANCUT)
            q = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in frames]
            gif = os.path.join(out_dir, s["label"] + ".gif")
            q[0].save(gif, save_all=True, append_images=q[1:], loop=0, optimize=True,
                      duration=max(round(s["dur"] / 10) * 10, 20))
            print("wrote", gif, f"({s['n']} frames)")
    if keep:
        print("home folder kept:", home)
    else:
        shutil.rmtree(home, ignore_errors=True)


if __name__ == "__main__":
    main()
