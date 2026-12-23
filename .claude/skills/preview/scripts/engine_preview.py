"""Run the Red Eclipse client to draw previews and screenshot them.

Shared by model_thumbs.py, ingame_shots.py and the vanity skill's shot scripts: reuse it for any
new preview script. A fresh home folder is used each time, so the player's own settings never leak
in. It runs headless on the GPU, with SDL's offscreen driver: no window opens, and it's silent.
Most scripts load no map, which saves most of the time a run takes:
- the first-run welcome only opens for a player with no name, so autoexec.cfg sets one;
- the mouse pointer is hidden (cursorblend 0);
- the main menu reopens itself while no map is loaded, so close it (PRE_SHOT) at least about
  500 ms before a screenshot, so it has faded out, not in the same command as the screenshot.
Chain the steps (chain()), don't schedule them at fixed times: a screenshot holds the game up about
150 ms and a model's first load stalls frames, so commands at fixed times fire late together and a
shot shows the model before, or nothing. Show every model once before the first shot, so each one
is loaded. Crop by a known colour (crop_to_colour()): put the preview on a backdrop of its own
colour, since other panels can show around it when no map is drawn. The script must end by echoing
DONE and quitting, which chain() does.
Previews (uimodelpreview, uiplayerpreview) never switch LOD: rendermodel() sets MDL_NOLOD for them.
"""
import os
import re
import shutil
import platform
import subprocess
import sys
import tempfile

START = 1500                                   # ms from launch until the UI can be shown
PRE_SHOT = "hideui main; hideui main_overlay"  # run at least ~500 ms before a screenshot
DONE = "PREVIEWDONE"
SIZE = (1920, 1080)                            # a screenshot's size. -dF0 lets it pass the 1024x768 offscreen desktop
# the offscreen display reports 0 Hz, which the default limits follow: without these it runs at 1 fps
FPS = "maxfps 60\nmenufps 60\n"


def client_path(repo, client=None):
    client = client or os.path.join(repo, "src", "redeclipse_linux")
    if not os.access(client, os.X_OK):
        sys.exit(f"no client at {client}: run from redeclipse-base with a built client, or pass --client")
    return client


def run(repo, script, roots=(), client=None, name="preview", keep=False, timeout=900):
    """Run the client with `script` (cubescript; times in it count from launch, and it must end by
    echoing DONE and quitting). Returns (home, log text); screenshots land in home/shots/."""
    home = tempfile.mkdtemp(prefix="re_preview_")
    # silent: init.cfg runs before the sound device opens (main.cpp), so not even the menu music starts
    with open(os.path.join(home, "init.cfg"), "w") as fh:
        fh.write("soundmastervol 0\n" + FPS)
    with open(os.path.join(home, "autoexec.cfg"), "w") as fh:
        fh.write("soundmastervol 0\n" + FPS)
        fh.write(f'playername "{name}"\n')    # a named player gets no first-run welcome
        fh.write("cursorblend 0\n")            # and no mouse pointer in the shots
    with open(os.path.join(home, "preview.cfg"), "w") as fh:
        fh.write(script)
    log = os.path.join(home, "log.txt")
    cmd = [client_path(repo, client), f"-h{home}", f"-g{log}", "-xexec preview.cfg",
           f"-dw{SIZE[0]}", f"-dh{SIZE[1]}", "-df0", "-dF0"] + [f"-p{os.path.abspath(r)}" for r in roots]
    # the client links libsteam_api and libdiscord-rpc from bin/<arch>, as redeclipse.sh arranges
    env = {k: v for k, v in os.environ.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY")}
    xdg = os.path.join(home, "xdg")        # an empty runtime folder keeps it off the user's Discord
    os.mkdir(xdg, 0o700)
    env.update(SDL_VIDEODRIVER="offscreen", ALSOFT_DRIVERS="null", XDG_RUNTIME_DIR=xdg)
    arch = {"x86_64": "amd64", "amd64": "amd64", "aarch64": "arm64", "arm64": "arm64"}.get(platform.machine().lower(), "x86")
    libdir = os.path.join(os.path.abspath(repo), "bin", arch)
    if os.path.isdir(libdir):
        env["LD_LIBRARY_PATH"] = libdir + (":" + env["LD_LIBRARY_PATH"] if env.get("LD_LIBRARY_PATH") else "")
    proc = subprocess.run(cmd, cwd=repo, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=timeout)
    text = open(log, errors="replace").read() if os.path.exists(log) else ""
    if DONE not in text:
        err = proc.stderr.decode(errors="replace").strip()
        if not text and err:   # it never started (a missing library, no EGL): say why
            sys.exit(f"the client didn't start: {err.splitlines()[-1]}")
        sys.exit(f"the client stopped before the shots were done; see {log}")
    if "llvmpipe" in text:
        print("warning: the client used software rendering (llvmpipe), not the GPU")
    return home, text


def chain(steps, start=START):
    """Cubescript that runs steps, [(delay_ms, command)], one after another: each step's delay counts
    from when the step before it actually ran. Absolute sleep times drift: a screenshot takes ~150 ms
    and a model's first load stalls frames, and the commands caught behind them then fire late
    together, out of step with what is on screen. Ends by echoing DONE and quitting."""
    steps = list(steps) + [(200, f"echo {DONE}; quit")]
    out = []
    for i, (delay, cmd) in enumerate(steps):
        nxt = f"; sleep {steps[i + 1][0]} [pv_step{i + 1}]" if i + 1 < len(steps) else ""
        out.append(f"pv_step{i} = [{cmd}{nxt}]")
    out.append(f"sleep {start + steps[0][0]} [pv_step0]")
    return "\n".join(out) + "\n"


def chain_ms(steps, start=START):
    return start + sum(d for d, _ in steps) + 200


def engine_problems(text):
    return [l for l in text.splitlines() if re.search(r"Could not|not find|Empty mesh|failed|WARNING", l)]


def finish(home, keep):
    if keep:
        print("home folder kept:", home)
    else:
        shutil.rmtree(home, ignore_errors=True)


def crop_to_colour(im, colour, tol=3):
    """Crop a screenshot to the bounds of the pixels of one exact backdrop colour (a preview's square)."""
    from PIL import Image, ImageChops
    diff = ImageChops.difference(im.convert("RGB"), Image.new("RGB", im.size, colour)).convert("L")
    box = Image.eval(diff, lambda p: 255 if p < tol else 0).getbbox()
    return box


def unique_label(label, gif, shots):
    """label, or label_2, label_3... if a shot in shots already writes that file (a still and a GIF
    can share a label)."""
    used = {s["label"] for s in shots if s["gif"] == gif}
    n, new = 2, label
    while new in used:
        new, n = f"{label}_{n}", n + 1
    return new


def save_grid(tiles, path, size=256, cols=4):
    """tiles: [(label, image)]. One captioned sheet, which is cheaper to view than each image."""
    from PIL import Image, ImageDraw
    cols, cap = min(cols, len(tiles)), 20
    rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (size + 4) + 4, rows * (size + cap + 4) + 4), (40, 40, 40))
    d = ImageDraw.Draw(sheet)
    for i, (label, im) in enumerate(tiles):
        x, y = 4 + (i % cols) * (size + 4), 4 + (i // cols) * (size + cap + 4)
        sheet.paste(im if im.size == (size, size) else im.resize((size, size), Image.LANCZOS), (x, y))
        while len(label) > 4 and d.textlength(label) > size - 8:    # keep it off the next caption
            label = label[:-3] + ".."
        d.text((x + 4, y + size + 4), label, fill=(230, 230, 230))
    sheet.save(path)
    print("wrote", path)


def save_gif(frames, path, frame_ms):
    """frame_ms: one duration for every frame, or a list with one per frame."""
    from PIL import Image
    pal = frames[len(frames) // 2].quantize(colors=255, method=Image.Quantize.MEDIANCUT)
    q = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in frames]
    q[0].save(path, save_all=True, append_images=q[1:], loop=0, optimize=True, duration=[max(round(d / 10) * 10, 20) for d in frame_ms] if isinstance(frame_ms, (list, tuple))
            else max(round(frame_ms / 10) * 10, 20))
