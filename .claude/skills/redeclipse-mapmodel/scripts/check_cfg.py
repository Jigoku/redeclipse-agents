#!/usr/bin/env python3
"""Check an iqm.cfg the way the engine reads it. The engine skips a missing texture silently.

python3 check_cfg.py <repo>/data/<pack>/<name> [--data <repo>/data] [--extra-root DIR ...]

- Texture paths: a leading / is relative to each data root, anything else to the model folder.
  <...> prefixes such as <dds> are ignored.
- Mesh names in iqmskin/iqmbumpmap must exist in the loaded .iqm (or be *).
- iqmanim: the engine name (pattern: a|b, *) must match animnames[] (src/game/game.h), and "file.iqm:action"
  must name an action inside that file.
Exits 1 on any problem.
"""
import fnmatch
import os
import re
import shlex
import struct
import sys


TEXTURE_EXTS = ("", ".png", ".tga", ".jpg", ".bmp")  # textureexts[] in src/engine/texture.cpp


def iqm_names(path):
    b = open(path, "rb").read()
    if b[:16] != b"INTERQUAKEMODEL\0":
        raise ValueError(f"{path} is not an IQM file")
    h = struct.unpack("<27I", b[16:16 + 108])
    ntext, otext, nmesh, omesh = h[3], h[4], h[5], h[6]
    nanim, oanim = h[17], h[18]
    txt = b[otext:otext + ntext]
    s = lambda o: txt[o:txt.index(b"\0", o)].decode()
    meshes = [s(struct.unpack("<I", b[omesh + i * 24:omesh + i * 24 + 4])[0]) for i in range(nmesh)]
    anims = [s(struct.unpack("<I", b[oanim + i * 20:oanim + i * 20 + 4])[0]) for i in range(nanim)]
    return meshes, anims


def engine_anim_names(data_root):
    game_h = os.path.join(os.path.dirname(os.path.abspath(data_root)), "src", "game", "game.h")
    if not os.path.exists(game_h):
        return None
    src = open(game_h, encoding="utf-8", errors="replace").read()
    m = re.search(r"animnames\[\]\s*=\s*\{(.*?)\};", src, re.S)
    return set(re.findall(r'"([^"]*)"', m.group(1))) if m else None


def main():
    args = sys.argv[1:]
    model_dir = os.path.abspath(args[0])
    data = os.path.abspath(args[args.index("--data") + 1]) if "--data" in args else \
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "data")
    roots = [os.path.abspath(data)] + [os.path.abspath(args[i + 1]) for i, a in enumerate(args) if a == "--extra-root"]
    cfg = os.path.join(model_dir, "iqm.cfg")
    problems, notes = [], []
    meshes, anims, loaded = [], {}, None
    valid_anims = engine_anim_names(data)

    def resolve(p):
        p = re.sub(r"^(<[^>]*>)+", "", p)
        bases = [os.path.join(r, p[1:]) for r in roots] if p.startswith("/") else [os.path.join(model_dir, p)]
        for base in bases:
            for ext in TEXTURE_EXTS:  # the engine probes these when the name has none
                if os.path.isfile(base + ext):
                    return os.path.normpath(base + ext)
        return None

    for n, line in enumerate(open(cfg, encoding="utf-8"), 1):
        line = line.split("//")[0].strip()
        if not line:
            continue
        try:
            w = shlex.split(line)
        except ValueError as e:
            problems.append(f"line {n}: {e}")
            continue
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
    if not loaded:
        notes.append("no iqmload line: mesh names and actions were not checked")
    for x in notes:
        print("ok   ", x)
    for x in problems:
        print("ERROR", x)
    print(f"{len(problems)} problem(s)")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
