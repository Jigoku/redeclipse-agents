#!/usr/bin/env python3
"""Check vanities the way the engine finds them. A vanity the engine can't find draws nothing, with
no error, so this is the only place a missing variant shows up.

python3 check_vanity.py [REF ...] [--all] [-p DIR ...] [--no-cfg] [-v]

Run from the root of a redeclipse-base clone. REF is a vanity's model path as package.cfg names it
(e.g. crown, boots/left). With --all, every vanity in data/vanities/package.cfg.
For each vanity:
  - its package.cfg entry: zone declared with vanitytype, tag exists on the male and female player
    (actors/player/player.cfg iqmtag) and, for janitor variants, on the janitor;
  - every model folder the engine resolves from style and cond (heads x bodies x privileges, and
    /proj when cond has 2 or 4), and whether each has a config;
  - each config, and its LOD folders, through the mapmodel skill's check_cfg.py (textures, mesh
    names, anims), unless --no-cfg.
Prints problems and a total; -v also lists the folders that passed.
-p DIR adds a data root searched before data/, for vanities staged outside the submodule (DIR holds
vanities/<ref>/...). Exits 1 on any problem.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from vanitylib import parse_package, variants, model_cfg, JANITOR  # noqa: E402
from player_tags import read_cfg, BODIES  # noqa: E402
sys.path.insert(0, os.path.join(HERE, "..", "..", "mapmodel", "scripts"))
from check_cfg import check  # noqa: E402
from iqmlib import anim_names  # noqa: E402


def main():
    a = sys.argv[1:]
    if "-h" in a or "--help" in a:
        sys.exit(__doc__)
    roots, refs, i = [], [], 0
    while i < len(a):
        if a[i] == "-p":
            roots.append(os.path.abspath(a[i + 1])); i += 1
        elif not a[i].startswith("--"):
            refs.append(a[i].strip("/"))
        i += 1
    data = os.path.abspath("data")
    if not os.path.isfile(os.path.join(data, "actors", "player", "male", "iqm.cfg")):
        sys.exit("no data/actors/player: run from the root of redeclipse-base")
    roots.append(data)
    pkgpath = next((os.path.join(r, "vanities", "package.cfg") for r in roots
                    if os.path.isfile(os.path.join(r, "vanities", "package.cfg"))), None)
    if not pkgpath:
        sys.exit("no vanities/package.cfg: run from the root of redeclipse-base")
    pkg = parse_package(pkgpath)
    valid_anims = anim_names(os.path.dirname(data))
    tags = {b: {t[1] for t in read_cfg(data, f)["tags"]} for b, f in BODIES.items()}
    todo = pkg["vanities"] if "--all" in a else []
    for r in refs:
        hit = [v for v in pkg["vanities"] if v["ref"] == r]
        if not hit:
            print(f"ERROR {r}: not in {os.path.relpath(pkgpath)} (add an mkvanity line)")
            todo.append(None)
        todo += hit
    if not todo:
        sys.exit(__doc__)
    problems = 0
    for v in todo:
        if v is None:
            problems += 1
            continue
        zone = pkg["zones"][v["type"]] if v["type"] < len(pkg["zones"]) else "?"
        print(f"\n== {v['ref']} \"{v['name']}\" zone {v['type']} ({zone}) tag {v['tag']} cond {v['cond']} "
              f"style {v['style']}  ({os.path.relpath(pkgpath)}:{v['line']})")
        errs, warns = [], []
        if v["type"] >= len(pkg["types"]):
            errs.append(f"zone {v['type']} has no vanitytype line (VANITYMAX is 16)")
        for b in ("male", "female"):
            if v["tag"] not in tags[b]:
                errs.append(f"no {v['tag']} on the {b} player: it never attaches (tags: {' '.join(sorted(tags[b]))})")
        missing = []
        for var in variants(v, pkg):
            cfg = model_cfg(roots, var["folder"])
            if var["body"] == JANITOR and v["tag"] not in tags["janitor"]:
                if cfg:
                    warns.append(f"{var['folder']}: the janitor has no {v['tag']}, so this never draws")
                continue
            if not cfg:
                missing.append(var)
                continue
            if "-v" in a:
                print(f"ok    {var['folder']}")
            if "--no-cfg" not in a and os.path.basename(cfg) == "iqm.cfg":
                cfg_roots = [data] + roots[:-1]       # check_cfg's order: data/ first, as before
                errs += [f"{var['folder']}/iqm.cfg: {e}" for e in check(os.path.dirname(cfg), cfg_roots, valid_anims)[0]]
        for m in missing:
            what = ("thrown on " + ("obliterate" if v["cond"] & 4 else "") + ("/" if v["cond"] & 6 == 6 else "") +
                    ("headshot" if v["cond"] & 2 else "")) if m["proj"] else "worn"
            who = f"{m['body']}" + (f" with head {m['head']}" if m["head"] else "") + \
                  (f" at priv {m['priv']}" if v["style"] & 1 else "")
            errs.append(f"{m['folder']}: no config, so nothing is {what} by a {who}")
        for w in warns:
            print("warn ", w)
        for e in errs:
            print("ERROR", e)
        problems += len(errs)
    print(f"\n{problems} problem(s)")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
