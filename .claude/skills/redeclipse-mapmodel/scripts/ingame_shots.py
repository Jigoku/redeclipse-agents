#!/usr/bin/env python3
"""Render mapmodels in the real engine: thumbnail stills and animated GIFs, for READMEs and review.

python3 ingame_shots.py OUTDIR SPEC [SPEC ...] [-p DIR ...] [--size 256] [--client PATH] [--keep]

SPEC is a model folder relative to a data root, optionally followed by :key=value,key=value
    misc/clawd                          still of the bind pose, or of frame 0 of its mapmodel anim
    misc/clawd:anim=walk forward,gif    GIF through one loop of the walk
    test/blastdoor:anim=trigger on,label=blastdoor_open      still of the last frame (door open)
    test/ventfan:view=35/50             camera higher up, looking down into the fan
    test/blastdoor:anim=trigger on+trigger off,gif    GIF: opens, holds, closes, holds
  keys:
    anim=NAME     engine anim name (animnames[] in src/game/game.h) bound in the model's iqm.cfg.
                  Default: mapmodel if the cfg binds it, else none (bind pose).
    at=MS|end     time into the anim for a still. Default 0 for mapmodel and walk anims, end
                  (the last frame) for any other anim, such as trigger on.
    gif           make a GIF through the whole anim instead of a still: one loop of a looping
                  anim, or a play-through then a hold of the last frame for any other anim.
                  Chain anims with +, e.g. anim=trigger on+trigger off,gif opens then closes.
    frames=N      GIF frames per anim. Default: the anim's own frame count, up to 60.
    hold=MS       how long a GIF holds the last frame of a non-looping anim. Default 600.
    view=AZ/EL    camera azimuth and elevation in degrees. Azimuth 0 looks at the model's +Y side,
                  90 at its +X side. Default 35/15.
    zoom=F        >1 moves closer. Default 1.
    fov=DEG       camera field of view. Default 50.
    yaw=DEG       entity yaw. Default 0.
    label=NAME    output file name. Default: the model folder's name, plus _<anim> when anim= is given.

-p DIR adds a data root, for models staged outside data/ (the folder that holds <pack>/<name>).
Run it from the root of a redeclipse-base clone with a built client. A game window opens for
about half a minute. The engine writes frames into a throwaway home folder; --keep leaves it,
with its showcase map (maps/showcase.mpz), for a look around.
Needs Pillow (python3-pil) to make GIFs; without it, the GIF frames are kept as PNGs.
"""
import math
import os
import re
import shlex
import shutil
import struct
import subprocess
import sys
import tempfile

FLOOR = 512                      # newmap 10: a 1024 world whose lower half is solid
TRIGGERTIME = 1000               # ms the engine plays a trigger anim before holding its last frame


def iqm_info(path, hide=()):
    """Bind-pose bounds (engine axes: the loader mirrors Y) of the meshes not in hide, and
    {action: (frames, fps)}."""
    b = open(path, "rb").read()
    if b[:16] != b"INTERQUAKEMODEL\0":
        raise ValueError(f"{path} is not an IQM file")
    h = struct.unpack("<27I", b[16:124])
    ntext, otext, nmesh, omesh = h[3], h[4], h[5], h[6]
    nva, nvert, ova, nanim, oanim = h[7], h[8], h[9], h[17], h[18]
    txt = b[otext:otext + ntext]
    s = lambda o: txt[o:txt.index(b"\0", o)].decode()
    pos = None
    for i in range(nva):
        vtype, _, fmt, size, off = struct.unpack("<5I", b[ova + i * 20:ova + i * 20 + 20])
        if vtype == 0 and fmt == 7 and size == 3:
            pos = off
    keep = []
    for i in range(nmesh):
        name, _, first, count, _, _ = struct.unpack("<6I", b[omesh + i * 24:omesh + i * 24 + 24])
        if s(name) not in hide:
            keep += range(first, first + count)
    lo, hi = [1e9] * 3, [-1e9] * 3
    for v in keep or range(nvert):
        x, y, z = struct.unpack("<3f", b[pos + v * 12:pos + v * 12 + 12])
        for k, c in enumerate((x, -y, z)):
            lo[k], hi[k] = min(lo[k], c), max(hi[k], c)
    anims = {}
    for i in range(nanim):
        name, _, count, fps, _ = struct.unpack("<IIIfI", b[oanim + i * 20:oanim + i * 20 + 20])
        anims[s(name)] = (count, fps)
    return lo, hi, anims


def read_cfg(model_dir):
    cfg = {"file": "mesh.iqm", "scale": 100.0, "anims": {}, "hide": set()}
    path = os.path.join(model_dir, "iqm.cfg")
    if not os.path.exists(path):
        return cfg
    for line in open(path, encoding="utf-8"):
        line = line.split("//")[0].strip()
        if not line:
            continue
        w = shlex.split(line)
        if w[0] == "iqmload":
            cfg["file"] = w[1]
        elif w[0] == "mdlscale":
            cfg["scale"] = float(w[1])
        elif w[0] == "iqmtricollide" and len(w) > 1:
            cfg["hide"].add(w[1])                       # a collision mesh, never drawn
        elif w[0] == "iqmanim":
            file, _, action = w[2].partition(":")
            fps = float(w[3]) if len(w) > 3 else 0
            for alt in w[1].split("|"):
                cfg["anims"][alt] = (file, action, fps)
    return cfg


def engine_anims(repo):
    src = open(os.path.join(repo, "src", "game", "game.h"), encoding="utf-8", errors="replace").read()
    m = re.search(r"animnames\[\]\s*=\s*\{(.*?)\};", src, re.S)
    return re.findall(r'"([^"]*)"', m.group(1))


def parse_spec(spec):
    path, _, opts = spec.partition(":")
    o = {"path": path.strip("/")}
    for kv in filter(None, (x.strip() for x in opts.split(","))):
        k, _, v = kv.partition("=")
        o[k.strip()] = v.strip() if v else True
    return o


def find_model(path, roots):
    for r in roots:
        d = os.path.join(r, path)
        if os.path.isfile(os.path.join(d, "iqm.cfg")):
            return d
    sys.exit(f"no {path}/iqm.cfg under {', '.join(roots)}")


def camera(center, radius, az, el, fov, zoom):
    """Camera far enough back for the bounding sphere to fill most of the frame."""
    dist = radius / math.sin(math.radians(fov) / 2) * 1.15 / zoom
    a, e = math.radians(az), math.radians(el)
    d = (math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e))   # target -> camera
    cam = [center[i] + d[i] * dist for i in range(3)]
    yaw = math.degrees(math.atan2(d[0], -d[1])) % 360    # yaw 0 looks along +Y; dir = (-sin, cos)
    return cam, round(yaw), round(-el)


def main():
    args = sys.argv[1:]
    if len(args) < 2 or args[0] in ("-h", "--help"):
        sys.exit(__doc__)
    repo = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
    out_dir, specs, roots, size, client, keep = None, [], [], 256, None, False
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
    roots.append(os.path.join(repo, "data"))
    client = client or os.path.join(repo, "src", "redeclipse_linux")
    if not os.access(client, os.X_OK):
        sys.exit(f"no client at {client}: build it (make -C src) or pass --client")
    names = engine_anims(repo)
    os.makedirs(out_dir, exist_ok=True)

    # Work out each shot: where the model stands, its camera, and the anim times to capture.
    models, shots = [], []
    for sp in specs:
        mdir = find_model(sp["path"], roots)
        cfg = read_cfg(mdir)
        lo, hi, actions = iqm_info(os.path.join(mdir, cfg["file"]), cfg["hide"])
        sc = cfg["scale"] / 100
        lo, hi = [c * sc for c in lo], [c * sc for c in hi]
        radius = max(0.5 * math.dist(lo, hi), 1.0)
        if sp["path"] not in models:
            models.append(sp["path"])
        chain = sp["anim"].split("+") if "anim" in sp else (["mapmodel"] if "mapmodel" in cfg["anims"] else [])
        for a in chain:
            if a not in cfg["anims"]:
                sys.exit(f"{sp['path']}: iqm.cfg binds no '{a}' (has {sorted(cfg['anims'])})")
        # frames: (engine anim index, ms into the anim, ms the GIF shows it)
        frames = [(0, None, 0)]
        for j, a in enumerate(chain if sp.get("gif") else chain[:1]):
            file, action, fps = cfg["anims"][a]
            fa = iqm_info(os.path.join(mdir, file))[2] if file != cfg["file"] else actions
            count, ifps = fa.get(action, (1, 30))
            fps = fps or ifps or 30
            alen = count * 1000 / fps
            loops = a in ("mapmodel", "idle") or a.startswith("walk")
            if not loops:
                alen = min(alen, TRIGGERTIME)
            last = max(alen - 1000 / fps, 0)
            if not sp.get("gif"):
                at = sp.get("at", "0" if loops else "end")
                frames = [(names.index(a), last if at == "end" else float(at), 0)]
                break
            if j == 0:
                frames = []
            n = int(sp.get("frames", min(count, 60)))
            if loops:          # one loop, without repeating frame 0 at the end
                frames += [(names.index(a), k * alen / n, alen / n) for k in range(n)]
            else:              # play through to the last frame, then hold it
                step = last / max(n - 1, 1)
                frames += [(names.index(a), k * step, step) for k in range(n)]
                frames[-1] = frames[-1][:2] + (float(sp.get("hold", 600)),)
        label = sp.get("label") or os.path.basename(sp["path"]) + \
            (f"_{re.sub('[ +]', '_', sp['anim'])}" if "anim" in sp else "")
        pos = (0, 0, FLOOR)                        # placed on the grid below
        az, el = (float(v) for v in sp.get("view", "35/15").split("/"))
        shots.append(dict(label=label, model=models.index(sp["path"]), yaw=int(float(sp.get("yaw", 0))),
                          anim=frames[0][0], frames=frames, gif=bool(sp.get("gif")), fov=int(float(sp.get("fov", 50))), lo=lo, hi=hi, radius=radius,
                          view=(az, el), zoom=float(sp.get("zoom", 1))))
    # One grid cell per shot, wide enough that neighbours stay small in the background. Rows
    # run towards -Y, away from cameras on the default +Y side.
    cell = max(6 * s["radius"] + 32 for s in shots)
    cols = max(int(896 // cell), 1)
    if math.ceil(len(shots) / cols) * cell > 896:
        sys.exit("too many shots or too big a model for one 1024-unit map: split them over several runs")
    for k, s in enumerate(shots):
        x, y = 64 + cell * (k % cols + 0.5), 960 - cell * (k // cols + 0.5)
        s["pos"] = (x, y, FLOOR)
        lo, hi = s["lo"], s["hi"]
        center = (x + (lo[0] + hi[0]) / 2, y + (lo[1] + hi[1]) / 2, FLOOR + (lo[2] + hi[2]) / 2)
        s["cam"] = camera(center, s["radius"], *s["view"], s["fov"], s["zoom"])

    setup = ["mapshotsize %d" % size, "if (= $editing 0) [edittoggle]", "mapmodelreset 0",
             *[f'mapmodel "{m}"' for m in models],
             "sunlight 0xFFF2E0", "sunlightscale 0.9", "sunlightyaw 200", "sunlightpitch 50",
             "skylight 0x485060", "ambient 0x202020", 'skybox "skyboxes/clouds2"', "fog 4000"]
    for k, s in enumerate(shots):
        attrs = [s["model"], s["yaw"]] + [0] * 16 + [s["anim"], -1 if s["frames"][0][1] is not None else 0, 0]
        setup += ["entcancel", f'm{k} = (newent mapmodel "{" ".join(map(str, attrs))}")',
                  "entpos %.1f %.1f %.1f" % s["pos"]]
    # floor: dark dc metal plates in place of newmap's default grid (slot 1, DEFAULT_GEOM)
    setup += ["floortex = -1",
              'loop i $numvslots [if (>= (strstr (gettexname $i 0) "metalplates5_diff") 0) [floortex = $i]]',
              "if (>= $floortex 0) [replacetex $floortex 1]", "entcancel", "calclight"]
    run = []
    for k, s in enumerate(shots):
        (cx, cy, cz), yaw, pitch = s["cam"]
        run += ["entcancel", f'cam = (newent camera "1 0 {yaw} {pitch} 0 0 0 0 0 0 0 {s["fov"]}")',
                f"entpos {cx:.1f} {cy:.1f} {cz:.1f}", "entcancel"]
        for f, (a, t, _) in enumerate(s["frames"]):
            if t is not None:
                run += [f"enttoggleidx $m{k}", f"entattr 18 {a}", f"entattr 20 {round(t)}", "entcancel"]
            run.append(f'savemapshot "shots/{s["label"]}' + (f'/f{f:03d}"' if s["gif"] else '"'))
        run += ["enttoggleidx $cam", "delent", "entcancel"]

    home = tempfile.mkdtemp(prefix="re_shots_")
    with open(os.path.join(home, "shots.cfg"), "w") as fh:
        # newmap needs edit mode, which needs an editing game: load a map first (nextmode
        # defaults to Editing), then make the new map
        fh.write("sleep 500 [map atop]\n")
        fh.write("sleep 6000 [if (= $editing 0) [edittoggle]; newmap 10]\n")
        fh.write("sleep 8000 [\n    " + "\n    ".join(setup) + "\n]\n")
        fh.write('sleep 12000 [savemapshot "shots/warmup"]\n')      # loads every model and texture
        fh.write("sleep 15000 [\n    " + "\n    ".join(run) + '\n    savemap "showcase"\n    echo SHOTSDONE\n    quit\n]\n')
    log = os.path.join(home, "log.txt")
    cmd = [client, f"-h{home}", f"-g{log}", "-xexec shots.cfg"] + [f"-p{r}" for r in roots[:-1]]
    print("running the client (a window opens)...", flush=True)
    subprocess.run(cmd, cwd=repo, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=600)
    text = open(log, errors="replace").read() if os.path.exists(log) else ""
    for line in text.splitlines():
        if re.search(r"Could not|not find|Empty mesh|failed", line):
            print("engine:", line)
    if "SHOTSDONE" not in text:
        sys.exit(f"the client stopped before the shots were done; see {log}")

    try:
        from PIL import Image
    except ImportError:
        Image = None
    shot_dir = os.path.join(home, "shots")
    for s in shots:
        src = os.path.join(shot_dir, s["label"])
        if not s["gif"]:
            shutil.copy(src + ".png", os.path.join(out_dir, s["label"] + ".png"))
            print("wrote", os.path.join(out_dir, s["label"] + ".png"))
        elif Image is None:
            shutil.copytree(src, os.path.join(out_dir, s["label"]), dirs_exist_ok=True)
            print("no Pillow: GIF frames in", os.path.join(out_dir, s["label"]))
        else:
            frames = [Image.open(os.path.join(src, f"f{f:03d}.png")).convert("RGB") for f in range(len(s["frames"]))]
            pal = frames[len(frames) // 2].quantize(colors=255, method=Image.Quantize.MEDIANCUT)
            q = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in frames]
            gif = os.path.join(out_dir, s["label"] + ".gif")
            q[0].save(gif, save_all=True, append_images=q[1:], loop=0, optimize=True,
                      duration=[max(round(d / 10) * 10, 20) for _, _, d in s["frames"]])
            total = sum(d for _, _, d in s["frames"]) / 1000
            print("wrote", gif, f"({len(frames)} frames, {total:g} s a loop)")
    if keep:
        print("home folder kept:", home)
    else:
        shutil.rmtree(home, ignore_errors=True)


if __name__ == "__main__":
    main()
