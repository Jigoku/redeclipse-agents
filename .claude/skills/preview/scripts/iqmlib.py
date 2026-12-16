"""Minimal IQM reader, the engine's transform maths and cfg helpers, in pure Python (no numpy).
Shared by the preview, mapmodel and vanity skills.

Coordinates: the engine mirrors Y when it loads an IQM (src/engine/iqm.h), so "engine space" is
file space with y negated. Blender (and the IQE exporter) work in file space. Everything here that
returns positions says which space it is in.
"""
import math
import os
import re
import shlex
import struct

# ---------------------------------------------------------------- 4x4 matrices as row-major lists


def mat_identity():
    return [[1.0 if i == j else 0.0 for j in range(4)] for i in range(4)]


def mat_mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def mat_apply(m, v):
    return tuple(m[i][0] * v[0] + m[i][1] * v[1] + m[i][2] * v[2] + m[i][3] for i in range(3))


def mat_apply_dir(m, v):
    return tuple(m[i][0] * v[0] + m[i][1] * v[1] + m[i][2] * v[2] for i in range(3))


def mat_inverse_rigid(m):
    """Inverse of rotation (possibly uniformly scaled) + translation."""
    r = [[m[j][i] for j in range(3)] for i in range(3)]          # transpose
    s2 = sum(m[k][0] ** 2 for k in range(3)) or 1.0              # squared scale
    r = [[r[i][j] / s2 for j in range(3)] for i in range(3)]
    t = [-sum(r[i][k] * m[k][3] for k in range(3)) for i in range(3)]
    return [r[0] + [t[0]], r[1] + [t[1]], r[2] + [t[2]], [0.0, 0.0, 0.0, 1.0]]


def quat_to_mat(q, t=(0, 0, 0)):
    """matrix3(const quat &) in src/shared/geom.h, with translation t."""
    x, y, z, w = q
    tx, ty, tz = 2 * x, 2 * y, 2 * z
    txx, tyy, tzz, txy, txz, tyz = tx * x, ty * y, tz * z, tx * y, tx * z, ty * z
    twx, twy, twz = w * tx, w * ty, w * tz
    a = (1 - (tyy + tzz), txy + twz, txz - twy)                  # columns a, b, c
    b = (txy - twz, 1 - (txx + tzz), tyz + twx)
    c = (txz + twy, tyz - twx, 1 - (txx + tyy))
    return [[a[0], b[0], c[0], t[0]], [a[1], b[1], c[1], t[1]], [a[2], b[2], c[2], t[2]], [0, 0, 0, 1.0]]


def euler_quat(rx, ry, rz):
    """The quat iqmtag and mdlparenttag build from their three angles (degrees): Rz * Ry * Rx."""
    h = math.radians(0.5)
    cx, sx = math.cos(rx * h), math.sin(rx * h)
    cy, sy = math.cos(ry * h), math.sin(ry * h)
    cz, sz = math.cos(rz * h), math.sin(rz * h)
    return (sx * cy * cz - cx * sy * sz, cx * sy * cz + sx * cy * sz,
            cx * cy * sz - sx * sy * cz, cx * cy * cz + sx * sy * sz)


def rot_x(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return [[1, 0, 0, 0], [0, c, -s, 0], [0, s, c, 0], [0, 0, 0, 1.0]]


def rot_y(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return [[c, 0, s, 0], [0, 1, 0, 0], [-s, 0, c, 0], [0, 0, 0, 1.0]]


def rot_z(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return [[c, -s, 0, 0], [s, c, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1.0]]


def translate(t):
    m = mat_identity()
    m[0][3], m[1][3], m[2][3] = t
    return m


def scale(s):
    m = mat_identity()
    m[0][0] = m[1][1] = m[2][2] = s
    return m


FLIP = [[1, 0, 0, 0], [0, -1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1.0]]   # file space <-> engine space


def engine_to_file(m):
    return mat_mul(mat_mul(FLIP, m), FLIP)


def attach_matrix(scale_pct=100, trans=(0, 0, 0), yaw=0, pitch=0, roll=0):
    """How an attached model sits in its tag's frame (engine space), from its own iqm.cfg:
    src/engine/animmodel.h links it with rotate (mdlyaw, mdlpitch, mdlroll) applied as
    Rz(yaw) * Rx(-roll) * Ry(pitch), then the part translates by mdltrans * scale and scales.
    NB: on an attached model mdlroll turns about the tag's X axis and mdlpitch about its Y axis."""
    s = scale_pct / 100.0
    m = mat_mul(rot_z(yaw), mat_mul(rot_x(-roll), rot_y(pitch)))
    m = mat_mul(m, translate(tuple(c * s for c in trans)))
    return mat_mul(m, scale(s))


# ---------------------------------------------------------------- IQM file


class IQM:
    def __init__(self, path):
        self.path = path
        b = self.b = open(path, "rb").read()
        if b[:16] != b"INTERQUAKEMODEL\0":
            raise ValueError(f"{path} is not an IQM file")
        h = self.h = struct.unpack("<27I", b[16:124])
        (_, _, _, ntext, otext, nmesh, omesh, nva, nvert, ova, ntri, otri, _, njoint, ojoint,
         npose, opose, nanim, oanim, nframe, nchan, oframe) = h[:22]
        txt = b[otext:otext + ntext]
        self.s = lambda o: txt[o:txt.index(b"\0", o)].decode()
        self.meshes = []
        for i in range(nmesh):
            name, mat, fv, nv, ft, nt = struct.unpack_from("<6I", b, omesh + i * 24)
            self.meshes.append(dict(name=self.s(name), material=self.s(mat), first_vertex=fv,
                                    num_vertexes=nv, first_triangle=ft, num_triangles=nt))
        self.joints = []
        for i in range(njoint):
            v = struct.unpack_from("<Ii10f", b, ojoint + i * 48)
            self.joints.append(dict(name=self.s(v[0]), parent=v[1], t=v[2:5], q=v[5:9], s=v[9:12]))
        self.poses = [struct.unpack_from("<iI20f", b, opose + i * 88) for i in range(npose)]
        self.anims = []
        for i in range(nanim):
            name, first, count, fps, flags = struct.unpack_from("<IIIfI", b, oanim + i * 20)
            self.anims.append(dict(name=self.s(name), first=first, count=count, fps=fps, flags=flags))
        self.num_frames, self.num_channels, self.ofs_frames = nframe, nchan, oframe
        self.num_vertexes, self.num_triangles, self.ofs_triangles = nvert, ntri, otri
        self.va = {}
        for i in range(nva):
            vtype, _, fmt, size, off = struct.unpack_from("<5I", b, ova + i * 20)
            self.va[vtype] = (fmt, size, off)

    def array(self, vtype):
        if vtype not in self.va:
            return None
        fmt, size, off = self.va[vtype]
        code, width = {1: ("B", 1), 7: ("f", 4)}[fmt]
        n = self.num_vertexes
        flat = struct.unpack_from(f"<{n * size}{code}", self.b, off)
        return [flat[i * size:(i + 1) * size] for i in range(n)]

    def bounds(self, hide=()):
        """Bind-pose (lo, hi) corners, engine space, of the meshes not named in hide."""
        pos, keep = self.array(0), []
        for m in self.meshes:
            if m["name"] not in hide:
                keep += range(m["first_vertex"], m["first_vertex"] + m["num_vertexes"])
        lo, hi = [1e9] * 3, [-1e9] * 3
        for v in keep or range(self.num_vertexes):
            x, y, z = pos[v]
            for k, c in enumerate((x, -y, z)):
                lo[k], hi[k] = min(lo[k], c), max(hi[k], c)
        return lo, hi

    def triangles(self):
        return [struct.unpack_from("<3I", self.b, self.ofs_triangles + i * 12) for i in range(self.num_triangles)]

    # -- skeleton, in engine space (Y mirrored, as src/engine/iqm.h loads it)

    def bind_world(self):
        """World bind matrix per joint, engine space."""
        out = []
        for j in self.joints:
            x, y, z, w = j["q"]
            local = quat_to_mat(_norm((-x, y, -z, w)), (j["t"][0], -j["t"][1], j["t"][2]))
            out.append(mat_mul(out[j["parent"]], local) if j["parent"] >= 0 else local)
        return out

    def frame_locals(self, frame):
        """Local joint matrices (engine space) of absolute frame index `frame`, from this file's poses."""
        data = struct.unpack_from(f"<{self.num_channels}H", self.b, self.ofs_frames + frame * self.num_channels * 2)
        k, out = 0, []
        for parent, mask, *ch in self.poses:
            off, sc = ch[:10], ch[10:]
            v = []
            for c in range(10):
                val = off[c]
                if mask & (1 << c):
                    val += data[k] * sc[c]
                    k += 1
                v.append(val)
            t = (v[0], -v[1], v[2])
            q = _norm((-v[3], v[4], -v[5], v[6]))
            out.append(quat_to_mat(q, t))
        return out


def _norm(q):
    n = math.sqrt(sum(c * c for c in q)) or 1.0
    return tuple(c / n for c in q)


def posed_world(skel, anim_file=None, anim=None, frame=0):
    """World matrices (engine space) of skel's joints, in the bind pose or at `frame` of an anim.
    anim_file is an IQM holding poses for the same skeleton (the player keeps each anim in its own
    file); anim is an action name in it, default the first."""
    if anim_file is None:
        return skel.bind_world()
    a = anim_file.anims[0] if anim is None else next(x for x in anim_file.anims if x["name"] == anim)
    loc = anim_file.frame_locals(a["first"] + min(frame, a["count"] - 1))
    out = []
    for i, j in enumerate(skel.joints):
        out.append(mat_mul(out[j["parent"]], loc[i]) if j["parent"] >= 0 else loc[i])
    return out


def skin(iqm, world, meshes=None):
    """Posed vertices (engine space) and triangles of the named meshes (default all):
    v' = sum w_i * world_i * invbind_i * v. Returns (verts, tris, per-mesh triangle ranges)."""
    pos = iqm.array(0)
    bi, bw = iqm.array(4), iqm.array(5)
    bind = iqm.bind_world()
    skinmats = [mat_mul(world[i], mat_inverse_rigid(bind[i])) for i in range(len(bind))] if bind else []
    tris_all = iqm.triangles()
    verts, tris, ranges = [], [], []
    for m in iqm.meshes:
        if meshes and m["name"] not in meshes:
            continue
        base = len(verts)
        for vi in range(m["first_vertex"], m["first_vertex"] + m["num_vertexes"]):
            p = (pos[vi][0], -pos[vi][1], pos[vi][2])
            if bi and skinmats:
                acc, tot = [0.0, 0.0, 0.0], 0.0
                for idx, wt in zip(bi[vi], bw[vi]):
                    if wt:
                        q = mat_apply(skinmats[idx], p)
                        for c in range(3):
                            acc[c] += q[c] * wt
                        tot += wt
                p = tuple(c / tot for c in acc) if tot else p
            verts.append(p)
        start = len(tris)
        for t in tris_all[m["first_triangle"]:m["first_triangle"] + m["num_triangles"]]:
            tris.append(tuple(base + v - m["first_vertex"] for v in t))
        ranges.append((m["name"], start, len(tris)))
    return verts, tris, ranges


# ---------------------------------------------------------------- engine sources and cfg files


def anim_names(repo):
    """animnames[] from src/game/game.h in a redeclipse-base clone (the engine anim names), or None."""
    path = os.path.join(repo, "src", "game", "game.h")
    if not os.path.exists(path):
        return None
    m = re.search(r"animnames\[\]\s*=\s*\{(.*?)\};", open(path, encoding="utf-8", errors="replace").read(), re.S)
    return re.findall(r'"([^"]*)"', m.group(1)) if m else None


def cfg_commands(path, errors=None):
    """Yield (line number, words) for each command in a cfg file, with // comments stripped.
    A line shlex can't split is skipped, or reported to the list `errors` when one is given."""
    for n, raw in enumerate(open(path, encoding="utf-8", errors="replace"), 1):
        line = raw.split("//")[0].strip()
        if not line:
            continue
        try:
            yield n, shlex.split(line)
        except ValueError as e:
            if errors is not None:
                errors.append(f"line {n}: {e}")
