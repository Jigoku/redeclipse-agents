"""Check an iqm.cfg the way the engine reads it. The engine skips a missing texture silently.

python3 check_cfg.py <repo>/data/<pack>/<name> [--data <repo>/data] [--extra-root DIR ...] [-v]

- Texture paths: a leading / is relative to each data root, anything else to the model folder.
  <...> prefixes such as <dds> are ignored, and <comp...> textures are generated, so not checked.
- Mesh names in iqmskin/iqmbumpmap must exist in the loaded .iqm (or be *).
- iqmanim: the engine name (pattern: a|b, *) must match animnames[] (src/game/game.h), and "file.iqm:action"
  must name an action inside that file.
- mdllod/mdllodpixels folders (relative to the model folder, addlod() in src/engine/animmodel.h)
  are checked the same way.
Prints problems and a total; -v also prints what passed. Exits 1 on any problem.
"""
import fnmatch
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "preview", "scripts"))
from iqmlib import IQM, anim_names, cfg_commands  # noqa: E402

TEXTURE_EXTS = ("", ".png", ".tga", ".jpg", ".bmp")  # textureexts[] in src/engine/texture.cpp


def iqm_names(path):
    iqm = IQM(path)
    return [m["name"] for m in iqm.meshes], [a["name"] for a in iqm.anims]


def check(model_dir, roots, valid_anims=None, prefix=""):
    """(problems, notes) for model_dir/iqm.cfg and its LOD folders. roots: data roots, searched in order."""
    model_dir = os.path.abspath(model_dir)
    cfg = os.path.join(model_dir, "iqm.cfg")
    problems, notes, lods = [], [], []
    meshes, anims, loaded = [], {}, None
    if not os.path.isfile(cfg):
        return [f"{prefix}no iqm.cfg in {model_dir}"], []

    def resolve(p):
        p = re.sub(r"^(<[^>]*>)+", "", p)
        bases = [os.path.join(r, p[1:]) for r in roots] if p.startswith("/") else [os.path.join(model_dir, p)]
        for base in bases:
            for ext in TEXTURE_EXTS:  # the engine probes these when the name has none
                if os.path.isfile(base + ext):
                    return os.path.normpath(base + ext)
        return None

    for n, w in cfg_commands(cfg, problems):
        cmd = w[0]
        if cmd == "iqmload":
            f = os.path.join(model_dir, w[1])
            if not os.path.exists(f):
                problems.append(f"line {n}: mesh file {w[1]} not found")
                continue
            loaded = w[1]
            meshes, names = iqm_names(f)
            anims[w[1]] = names
            notes.append(f"{w[1]}: meshes {meshes}, actions {names}")
        elif cmd in ("iqmskin", "iqmbumpmap", "iqmdecal"):
            if w[1] != "*" and meshes and w[1] not in meshes:
                problems.append(f"line {n}: no mesh named '{w[1]}' (have {meshes})")
            for tex in w[2:4] if cmd == "iqmskin" else w[2:3]:
                if tex.startswith("<comp"):  # generated in-engine, not a file
                    notes.append(f"line {n}: {tex[:40]}... is a generated texture, not checked")
                elif tex and not re.fullmatch(r"[-0-9.]+", tex):
                    hit = resolve(tex)
                    if hit:
                        notes.append(f"line {n}: {tex} -> {os.path.relpath(hit)}")
                    else:
                        problems.append(f"line {n}: texture '{tex}' not found (plain = model folder, /x = data root)")
        elif cmd == "iqmanim":
            name, spec = w[1], w[2]
            # cubepattern: '|'-separated alternatives, each may use * wildcards
            if valid_anims is not None and not any(fnmatch.fnmatchcase(a, alt) for alt in name.split("|") for a in valid_anims):
                problems.append(f"line {n}: '{name}' is not an engine anim name (see animnames[] in src/game/game.h)")
            file, _, action = spec.partition(":")
            if not file.endswith(".iqm"):
                problems.append(f"line {n}: '{spec}' must be '<file>.iqm:<action>' (a bare action name is looked up as a file)")
                continue
            if file not in anims:
                f = os.path.join(model_dir, file)
                if not os.path.exists(f):
                    problems.append(f"line {n}: anim file {file} not found")
                    continue
                anims[file] = iqm_names(f)[1]
            if action and action not in anims[file]:
                problems.append(f"line {n}: no action '{action}' in {file} (have {anims[file]})")
        elif cmd in ("mdllod", "mdllodpixels") and len(w) > 1:
            lods.append(w[1])
    if not loaded:
        notes.append("no iqmload line: mesh names and actions were not checked")
    problems = [prefix + x for x in problems]
    notes = [prefix + x for x in notes]
    for lod in lods:
        p, o = check(os.path.join(model_dir, lod), roots, valid_anims, f"{prefix}{lod}/iqm.cfg ")
        problems += p
        notes += o
    return problems, notes


def main():
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        sys.exit(__doc__)
    here = os.path.dirname(os.path.abspath(__file__))
    data = os.path.abspath(args[args.index("--data") + 1]) if "--data" in args else \
        os.path.join(here, "..", "..", "..", "..", "data")
    roots = [os.path.abspath(data)] + [os.path.abspath(args[i + 1]) for i, a in enumerate(args) if a == "--extra-root"]
    problems, notes = check(args[0], roots, anim_names(os.path.dirname(os.path.abspath(data))))
    if "-v" in args:
        for x in notes:
            print("ok   ", x)
    for x in problems:
        print("ERROR", x)
    print(f"{len(problems)} problem(s)")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
