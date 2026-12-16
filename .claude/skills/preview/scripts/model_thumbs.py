#!/usr/bin/env python3
"""Render models as the game's menus draw them (uimodelpreview), with no map: thumbnails and GIFs.

usage: model_thumbs.py OUTDIR [-p ROOT]... [--size N] [--grid NAME] [--cols N] [--client PATH] [--keep] SPEC...

SPEC is a model name as the engine loads it (relative to a data root, the folder holding its
iqm.cfg), then options after a colon, comma separated:
    vanities/halo/head/default/male
    mapmodels/misc/clawd:anim=mapmodel,gif,dur=2000
    vanities/crown/head/default/male:yaw=330,roll=330,offset=-0.5/0/0,label=crown
  yaw= pitch= roll=   the preview's turn, as uimodelpreviewyaw/pitch/roll. Default 330, -15, 0.
                      Which way each turns a model depends on its axes: try a few.
  offset=X/Y/Z        uipreviewtranslate, as the vanity menu's preview offset. Default 0/0/0.
  anim=NAME           an anim the model's cfg binds (animnames[] in src/game/game.h, e.g. mapmodel,
                      idle, trigger on). Default none: the bind pose.
  at=MS               hold the anim at this time (uimodelpreviewanimtime). Default 0.
  gif                 a GIF instead: frames=N (default 20) over dur=MS (default 2000), each frame
                      held at its own anim time, so it plays evenly. Composite textures and glow
                      pulses run on the real clock, which the shots don't keep to.
  fov=DEG             default 20, as the menus. bg=RRGGBB backdrop, default 000000 (the menus' black).
  label=NAME          output file name and grid caption. Default the model name with / as -.
Each shot is written to OUTDIR/<label>.png or .gif at --size pixels (default 256), and all of them
to a captioned contact sheet, OUTDIR/<grid>.png (default grid; --grid "" for none).

The framing is the menu's: the model is fitted by its own bounding box, so it fills the square
whatever its size. Previews never switch LOD (MDL_NOLOD): pass a lod folder to see one.
-p ROOT adds a data root searched before data/, for staged models. Run from a redeclipse-base
clone with a built client. A game window opens for about 3 s plus 1.3 s a still (a GIF its dur).
Needs Pillow.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import engine_preview as ep  # noqa: E402

STEP = 1000            # ms for a model to settle and the menu to fade before a shot
WARM = 300             # ms each model is shown once before the shots, to load it
BACKDROP = (255, 0, 255)


def parse_spec(spec):
    model, _, opts = spec.partition(":")
    o = {"model": model.strip("/")}
    for kv in filter(None, (x.strip() for x in opts.split(","))):
        k, _, v = kv.partition("=")
        o[k.strip()] = v.strip() if v else True
    return o


def render(out_dir, specs, roots=(), size=256, grid="grid", cols=4, client=None, keep=False, repo=None):
    """specs: list of dicts as parse_spec gives. Returns [(label, path)] of the images written."""
    repo = repo or os.getcwd()
    os.makedirs(out_dir, exist_ok=True)
    # show every model once first: a model's first load stalls frames, which would hold up the shots
    steps, shots = [(0, f"hideallui $SURFACE_FOREGROUND 1; showui pthumbs")], []
    for m in dict.fromkeys(sp["model"] for sp in specs):
        steps.append((WARM, f'pt_model = "{m}"'))
    for sp in specs:
        label = re.sub(r"[^\w.-]+", "_", sp.get("label") or sp["model"].replace("/", "-"))
        gif = bool(sp.get("gif"))
        n = int(sp.get("frames", 20)) if gif else 1
        dur = float(sp.get("dur", 2000))
        x, y, z = (sp.get("offset") or "0/0/0").split("/")
        state = dict(model=sp["model"], anim=sp.get("anim", ""), at=int(float(sp.get("at", 0))),
                     yaw=sp.get("yaw", 330), pitch=sp.get("pitch", -15), roll=sp.get("roll", 0),
                     x=x, y=y, z=z, fov=sp.get("fov", 20), bg="0x" + str(sp.get("bg", "000000")).lstrip("#"))
        steps.append((WARM, f"{ep.PRE_SHOT}; " + "; ".join(f'pt_{k} = "{v}"' for k, v in state.items())))
        for k in range(n):
            # a GIF holds the anim at each frame's time in turn, so slow screenshots can't make it uneven
            if gif:
                steps.append((STEP if k == 0 else 50, f"pt_at = {round(k * dur / n)}"))
            steps.append((50 if gif else STEP, f'screenshot "shots/{label}' + (f'/f{k:03d}' if gif else "") + '"'))
        shots.append(dict(label=label, gif=gif, n=n, dur=dur / n, bg=tuple(int(state["bg"][i:i + 2], 16) for i in (2, 4, 6))))

    script = f'''
pt_model = ""; pt_anim = ""; pt_at = 0; pt_yaw = 330; pt_pitch = -15; pt_roll = 0; pt_x = 0; pt_y = 0; pt_z = 0; pt_fov = 20; pt_bg = 0
newui pthumbs $SURFACE_FOREGROUND [
    uiallowinput 0
    uicolour 0x{BACKDROP[0]:02x}{BACKDROP[1]:02x}{BACKDROP[2]:02x} (divf $screenw $screenh) 1 [
        uicolour $pt_bg 0.9 0.9 [
            uimodelpreview $pt_model $pt_anim 1 1 0.9 0.9 [
                uimodelpreviewyaw $pt_yaw; uimodelpreviewpitch $pt_pitch; uimodelpreviewroll $pt_roll
                uimodelpreviewfov $pt_fov
                uimodelpreviewanimtime $pt_at
                uipreviewtranslate $pt_x $pt_y $pt_z
            ]
        ]
    ]
]
''' + ep.chain(steps)
    print(f"running the client for about {ep.chain_ms(steps) // 1000 + 2} s (a full-screen window opens)...", flush=True)
    home, text = ep.run(repo, script, roots, client, name="pthumbs", keep=keep)
    for line in ep.engine_problems(text):
        print("engine:", line)

    from PIL import Image, ImageDraw
    written, box = [], {}

    def load(path, bg):
        im = Image.open(path).convert("RGB")
        if bg not in box:
            box[bg] = ep.crop_to_colour(im, bg) or (0, 0) + im.size
        return im.crop(box[bg]).resize((size, size), Image.LANCZOS)

    src = os.path.join(home, "shots")
    for s in shots:
        if s["gif"]:
            frames = [load(os.path.join(src, s["label"], f"f{k:03d}.png"), s["bg"]) for k in range(s["n"])]
            path = os.path.join(out_dir, s["label"] + ".gif")
            ep.save_gif(frames, path, s["dur"])
            s["still"] = frames[0]
        else:
            s["still"] = load(os.path.join(src, s["label"] + ".png"), s["bg"])
            path = os.path.join(out_dir, s["label"] + ".png")
            s["still"].save(path)
        written.append((s["label"], path))
        print("wrote", path)
    if grid and shots:
        cols = min(cols, len(shots))
        rows = (len(shots) + cols - 1) // cols
        cap = 20
        sheet = Image.new("RGB", (cols * (size + 4) + 4, rows * (size + cap + 4) + 4), (40, 40, 40))
        d = ImageDraw.Draw(sheet)
        for i, s in enumerate(shots):
            cx, cy = 4 + (i % cols) * (size + 4), 4 + (i // cols) * (size + cap + 4)
            sheet.paste(s["still"], (cx, cy))
            d.text((cx + 4, cy + size + 4), s["label"], fill=(230, 230, 230))
        path = os.path.join(out_dir, grid + ".png")
        sheet.save(path)
        print("wrote", path)
    ep.finish(home, keep)
    return written


def main():
    args = sys.argv[1:]
    if len(args) < 2 or args[0] in ("-h", "--help"):
        sys.exit(__doc__)
    out, specs, roots, opts = None, [], [], dict(size=256, grid="grid", cols=4, client=None, keep=False)
    i = 0
    while i < len(args):
        a = args[i]
        if a == "-p":
            roots.append(args[i + 1]); i += 1
        elif a in ("--size", "--cols"):
            opts[a[2:]] = int(args[i + 1]); i += 1
        elif a in ("--grid", "--client"):
            opts[a[2:]] = args[i + 1]; i += 1
        elif a == "--keep":
            opts["keep"] = True
        elif out is None:
            out = os.path.abspath(a)
        else:
            specs.append(parse_spec(a))
        i += 1
    render(out, specs, roots, **opts)


if __name__ == "__main__":
    main()
