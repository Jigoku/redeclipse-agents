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
    aimpitch=DEG  the player's aim pitch (the game's d->pitch), default 0; shoot both signs. The player bends at
                  the spine (iqmpitch in actors/player/player.cfg), and a vanity with no skeleton
                  turns about its tag by the whole angle unless its cfg has `iqmpitch "" 0`.
    anim=NAME     player anim (animnames[]): default idle. A vanity's own anims play off the
                  player's, so e.g. wings bound to jump animate with anim=jump.
    at=MS         hold the anim at this time, for a still. Default 0.
    gif           record the anim playing instead: frames=N (default 24) shot over dur=MS of real
                  time (default 1000; make it one loop of the vanity's anim).
    priv=N        the wearer's privilege (PRIV_ order: 0 none, 1 player, 2 supporter, 3 moderator,
                  4 administrator, 5 developer, 6 founder; add 16 for local). Default 0.
    mixer=ID      the wearer's pattern (an addmixer id in data/mixers/package.cfg: default, tiger,
                  bands...). Default none, as the old preview did. Vanities with mdlmixer 2 inherit it.
    team=N        the wearer's team (T_ order: 0 neutral, as in FFA, 1 alpha, 2 omega). Default 0.
                  Material slot 3 (mdlmaterial) is the team's colour: neutral grey in FFA.
    label=NAME    output file name. Default from the vanities and options.
A head vanity is added for you (head/default) unless the list has one. -p DIR adds a data root
searched before data/ (DIR holds vanities/<ref>/...); package.cfg is read from the first root that has
one, so a staged package.cfg with your new mkvanity line takes over. With more than one
shot it also writes grid.png, a captioned sheet of them all (a GIF's first frame). It runs headless,
for 4 s plus about 1.5 s a shot (no map loads). Needs Pillow (python3-pil). Launches through the preview skill's engine_preview.py.
"""
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "preview", "scripts"))
from vanitylib import parse_package  # noqa: E402
import engine_preview as ep  # noqa: E402

STEP = 1500      # ms from setting up a shot to taking it: time for new models to load and the pose to settle
SHOT_MS = 150    # about how long a screenshot holds the game up, taken out of a GIF's frame spacing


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
    pkgpath = next(os.path.join(r, "vanities", "package.cfg") for r in roots + [data]
                   if os.path.isfile(os.path.join(r, "vanities", "package.cfg")))
    pkg = parse_package(pkgpath)
    byref = {v["ref"]: v for v in pkg["vanities"]}
    os.makedirs(out_dir, exist_ok=True)

    shots, steps = [], [(0, "hideallui $SURFACE_FOREGROUND 1; showui vshots")]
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
            "".join(f"_{k}{sp[k]}" for k in ("body", "yaw", "pitch", "aimpitch", "dist", "up", "anim", "at", "aim", "priv", "team", "mixer") if k in sp and sp[k] is not True)
        label = re.sub(r"[^\w.-]+", "_", label)
        gif = bool(sp.get("gif"))
        label = ep.unique_label(label, gif, shots)
        n = int(sp.get("frames", 24)) if gif else 1
        dur = float(sp.get("dur", 1000))
        state = dict(vanity=" ".join(refs), model=1 if body == "female" else 0,
                     priv=int(sp.get("priv", 0)), team=int(sp.get("team", 0)), mixer=sp.get("mixer", ""), anim=sp.get("anim", "idle"), yaw=(180 + float(sp.get("yaw", 30))) % 360,   # preview yaw 0 shows the back
                     pitch=float(sp.get("pitch", -10)), aimpitch=float(sp.get("aimpitch", 0)), aim=-1 if aim == "full" else aim, dist=float(sp.get("dist", 18)),
                     up=float(sp.get("up", 0)), at=-1 if gif else int(float(sp.get("at", 0))))
        # a GIF lets the anim play (a held time doesn't reach anims that loop) and shoots at even
        # intervals of real time; a still holds the anim at its time. Steps run one after another
        # (ep.chain), so a slow load or screenshot can't put a shot out of step with the screen.
        steps.append((STEP, f"{ep.PRE_SHOT}; " + "; ".join(f"vs_{k} = {v!r}".replace("'", '"') for k, v in state.items())))
        for k in range(n):
            name = f"shots/{label}" + (f"/f{k:03d}" if gif else "")
            steps.append((STEP if k == 0 else max(round(dur / n) - SHOT_MS, 20), f'screenshot "{name}"'))
        shots.append(dict(label=label, gif=gif, n=n, dur=dur / n))

    ui = r'''
vs_vanity = ""; vs_model = 0; vs_priv = 0; vs_team = 0; vs_mixer = ""; vs_anim = "idle"; vs_at = 0
vs_yaw = 30; vs_pitch = -10; vs_aimpitch = 0; vs_aim = -1; vs_dist = 18; vs_up = 0; vs_pos = "0 0 0"
vs_d0 = %(d0).4f; vs_ez = %(ez).4f
newui vshots $SURFACE_FOREGROUND [
    uiallowinput 0
    uicolour 0x000000 (divf $screenw $screenh) 1 [
      uicolour 0x30343c 1 1 [
        uiplayerpreview 1 1 1 1 [
            uiplayerpreviewmodel $vs_model
            uiplayerpreviewcolour 0x5050a0 0
            uiplayerpreviewcolour 0xa0a050 1
            uiplayerpreviewmixer $vs_mixer
            uiplayerpreviewprivilege $vs_priv
            uiplayerpreviewteam $vs_team
            uiplayerpreviewvanity $vs_vanity
            uiplayerpreviewanim $vs_anim $vs_at 1 0      // a time of -1 loops
            uiplayerpreviewpitch $vs_aimpitch            // where the player aims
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
    print(f"running the client for about {ep.chain_ms(steps) // 1000 + 2} s, headless...", flush=True)
    home, text = ep.run(repo, ui + ep.chain(steps), roots, client, name="vshots", keep=keep)
    for line in ep.engine_problems(text):
        print("engine:", line)

    from PIL import Image
    box = {}

    def load(p):            # crop to the preview's square, found by its own backdrop colour, 0x30343c
        im = Image.open(p).convert("RGB")
        if "b" not in box:
            box["b"] = ep.crop_to_colour(im, (0x30, 0x34, 0x3c)) or (0, 0) + im.size
        return im.crop(box["b"]).resize((size, size), Image.LANCZOS)

    src_dir = os.path.join(home, "shots")
    for s in shots:
        src = os.path.join(src_dir, s["label"])
        if not s["gif"]:
            s["still"] = load(src + ".png")
            s["still"].save(os.path.join(out_dir, s["label"] + ".png"))
            print("wrote", os.path.join(out_dir, s["label"] + ".png"))
        else:
            frames = [load(os.path.join(src, f"f{k:03d}.png")) for k in range(s["n"])]
            s["still"] = frames[0]
            gif = os.path.join(out_dir, s["label"] + ".gif")
            ep.save_gif(frames, gif, s["dur"])
            print("wrote", gif, f"({s['n']} frames)")
    if len(shots) > 1:
        ep.save_grid([(s["label"], s["still"]) for s in shots], os.path.join(out_dir, "grid.png"))
    ep.finish(home, keep)


if __name__ == "__main__":
    main()
