"""data/vanities/package.cfg, and the model folders the engine looks up for each vanity.

Mirrors vanityfile() and vanitypreload() in src/game/game.cpp:
    style 0          vanities/<ref>                      (+ /proj for the gib projectile)
    style & 4 (head) vanities/<ref>/<head ref>[/<body> if the head has style & 2] ... or /<body> when
                     the wearer has no head vanity (the janitor)
    style & 2 (body) vanities/<ref>/<body>               (only when style & 4 is not set)
    style & 1 (priv) .../<priv>                          appended after the above
    cond & 6         .../proj                            the copy thrown off on headshot/obliterate
"""
import os
import re
import shlex

STYLE_PRIV, STYLE_MODEL, STYLE_HEAD = 1, 2, 4
COND_NOFIRSTPERSON, COND_NOHEADLESS, COND_OBLITERATE = 1, 2, 4
PLAYER_BODIES = ["male", "female"]           # playertypes[][5] in src/game/player.h
JANITOR = "janitor"                           # actors[A_JANITOR].name; has no head
# server::privnamex(priv, actortype, local=true) for every priv a player can have, then bots
PLAYER_PRIVS = ["none", "player", "supporter", "moderator", "administrator", "developer", "founder",
                "localsupporter", "localmoderator", "localadministrator", "bot"]
BOT_PRIVS = ["bot"]
MODEL_FORMATS = ["md2", "md3", "md5", "obj", "smd", "iqm"]   # the order the engine tries them
ZONE_FALLBACK = ["Head", "Chest", "Eyes", "Crown", "Forehead", "Ears", "Face", "Back", "Left Foot",
                 "Right Foot", "Left Shoulder", "Right Shoulder", "Bottom"]


def parse_package(path):
    """{'types': [default tag per zone], 'zones': [zone names], 'vanities': [dict(...)]}"""
    types, zones, vans = [], None, []
    for n, raw in enumerate(open(path, encoding="utf-8", errors="replace"), 1):
        line = raw.split("//")[0].strip()
        if not line:
            continue
        if line.startswith("vanitynames"):
            body = line.split("=", 1)[1]
            body = body[body.index("[") + 1:body.rindex("]")]
            zones = [a or b for a, b in re.findall(r"\[([^\]]*)\]|(\S+)", body)]
            continue
        try:
            w = shlex.split(line)
        except ValueError:
            continue
        if w[0] == "vanitytype" and len(w) > 1:
            types.append(w[1])
        elif w[0] in ("mkvanity", "addvanity") and len(w) >= 7 and re.fullmatch(r"-?\d+", w[1]):
            nums = re.findall(r"-?[\d.]+", " ".join(w[7:])) if w[0] == "mkvanity" else []
            vans.append(dict(index=len(vans), line=n, type=int(w[1]), ref=w[2], name=w[3], tag=w[4],
                             cond=int(w[5]), style=int(w[6]),
                             prev_offset=[float(x) for x in nums[0:3]], prev_orient=[float(x) for x in nums[3:6]]))
    return dict(types=types, zones=zones or ZONE_FALLBACK, vanities=vans)


def folder(v, head, body, priv, proj=False):
    """vanityfile(): the model name (relative to data/) for vanity v, worn with head vanity `head`
    (a vanity dict, or None for a wearer without one) on `body` with privilege name `priv`."""
    fid = "vanities/" + v["ref"]
    if v["style"] == 0:
        return fid + ("/proj" if proj else "")
    if v["style"] & STYLE_HEAD:
        if head is not None:
            fid += "/" + head["ref"]
            if head["style"] & STYLE_MODEL:
                fid += "/" + body
        else:
            fid += "/" + body
    elif v["style"] & STYLE_MODEL:
        fid += "/" + body
    if v["style"] & STYLE_PRIV:
        fid += "/" + priv
    return fid + ("/proj" if proj else "")


def variants(v, pkg):
    """Every (folder, body, head ref, priv, proj) the engine preloads for v; duplicates folded."""
    heads = [h for h in pkg["vanities"] if h["type"] == 0]
    seen = {}
    for body, hashead, privs in [(b, True, PLAYER_PRIVS) for b in PLAYER_BODIES] + [(JANITOR, False, BOT_PRIVS)]:
        if v["type"] == 0 and not hashead:
            continue                               # a head vanity is the head: none on the janitor
        hs = heads if hashead and v["style"] & STYLE_HEAD else ([None] if not hashead else [heads[0] if heads else None])
        ps = privs if v["style"] & STYLE_PRIV else privs[:1]
        for h in hs:
            for p in ps:
                for proj in ([False, True] if v["cond"] & (COND_NOHEADLESS | COND_OBLITERATE) else [False]):
                    f = folder(v, h, body, p, proj)
                    seen.setdefault(f, dict(folder=f, body=body, head=h["ref"] if h else None, priv=p, proj=proj))
    return list(seen.values())


def model_cfg(data_roots, fid):
    """The config the engine would load for model name fid, or None (it then draws nothing)."""
    for r in data_roots:
        for fmt in MODEL_FORMATS:
            p = os.path.join(r, fid, fmt + ".cfg")
            if os.path.isfile(p):
                return p
    return None


def read_model_cfg(path):
    """The commands that place an attached model: iqmload, mdlscale, mdltrans, mdlyaw/pitch/roll,
    mdlparenttag, and iqmanim bindings."""
    c = dict(load=None, scale=100.0, trans=(0.0, 0.0, 0.0), yaw=0.0, pitch=0.0, roll=0.0, parenttags={}, anims=[])
    for raw in open(path, encoding="utf-8", errors="replace"):
        line = raw.split("//")[0].strip()
        if not line:
            continue
        try:
            w = shlex.split(line)
        except ValueError:
            continue
        num = lambda i: float(re.match(r"-?[\d.]*", w[i]).group() or 0) if len(w) > i else 0.0
        if w[0] in ("iqmload", "objload", "md5load", "smdload") and c["load"] is None and len(w) > 1:
            c["load"] = os.path.normpath(os.path.join(os.path.dirname(path), w[1]))
        elif w[0] == "mdlscale":
            c["scale"] = num(1)
        elif w[0] == "mdltrans":
            c["trans"] = (num(1), num(2), num(3))
        elif w[0] in ("mdlyaw", "mdlpitch", "mdlroll"):
            c[w[0][3:]] = num(1)
        elif w[0] == "mdlparenttag" and len(w) > 1:
            c["parenttags"][w[1]] = [num(i) for i in range(2, 8)]
        elif w[0] == "iqmanim" and len(w) > 2:
            c["anims"].append((w[1], w[2], num(3)))
    return c
