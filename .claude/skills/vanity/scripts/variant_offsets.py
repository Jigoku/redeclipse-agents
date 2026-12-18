"""The mdlyaw, mdlpitch, mdlroll and mdltrans lines that place a vanity's one shared mesh where a
variant wants it, so variants share one mesh.iqm and differ only in their iqm.cfg.

python3 variant_offsets.py SHARED TARGET [--scale 100]

SHARED is the mesh every variant loads (.iqm or .iqe), in its tag's frame as a cfg with no
offsets shows it. TARGET is the same model (same build, same vertex order) placed where this
variant wants it, in the same tag's frame: for example the build exported again with this body's
placement before bake_to_tag. Prints the cfg lines and checks them through attach_matrix (the
composition vanity_fit.py and the engine use: Rz(yaw) Rx(-roll) Ry(pitch), then mdltrans, in
engine space with Y mirrored). The move must be rigid: a different shape needs its own mesh. It
exits with an error when the lines don't reproduce TARGET (a non-rigid move, or a turn exactly on
the singularity, such as a pure 90 degree roll, which you write by hand).
"""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "preview", "scripts"))
from iqmlib import IQM, FLIP, attach_matrix  # noqa: E402


def verts(path):
    if path.endswith(".iqe"):
        return np.array([list(map(float, l.split()[1:4])) for l in open(path) if l.split()[:1] == ["vp"]])
    return np.array(IQM(path).array(0), float).reshape(-1, 3)


def offsets(A, B, scale=100.0):
    """yaw, pitch, roll (degrees) and trans that move A onto B (file space, tag frame), and the error."""
    if A.shape != B.shape:
        sys.exit(f"the meshes differ in vertex count ({len(A)} and {len(B)}): export both from the same build")
    ca, cb = A.mean(0), B.mean(0)
    U, _, Vt = np.linalg.svd((A - ca).T @ (B - cb))
    R = Vt.T @ U.T
    if np.linalg.det(R) < 0:
        sys.exit("the move is a mirror, which mdlyaw/pitch/roll can't make")
    t = cb - ca @ R.T
    F = np.array(FLIP)[:3, :3]
    rot = F @ R @ F                                       # engine space
    a = math.asin(max(-1.0, min(1.0, rot[2, 1])))          # rot = Rz(yaw) Rx(-roll) Ry(pitch)
    yaw, pitch, roll = math.degrees(math.atan2(-rot[0, 1], rot[1, 1])), math.degrees(math.atan2(-rot[2, 0], rot[2, 2])), -math.degrees(a)
    trans = rot.T @ (F @ t) / (scale / 100.0)
    M = np.array(FLIP) @ np.array(attach_matrix(scale, tuple(trans), yaw, pitch, roll)) @ np.array(FLIP)
    err = np.abs(A @ M[:3, :3].T + M[:3, 3] - B).max()
    return yaw, pitch, roll, trans, err


def main():
    args = sys.argv[1:]
    if len(args) < 2 or "-h" in args:
        print(__doc__)
        return
    scale = float(args[args.index("--scale") + 1]) if "--scale" in args else 100.0
    yaw, pitch, roll, trans, err = offsets(verts(args[0]), verts(args[1]), scale)
    print(f"// largest vertex error through attach_matrix: {err:.5f}", file=sys.stderr)
    if err > 0.01:
        sys.exit("the offsets found don't reproduce TARGET: either the move isn't rigid (give it its own mesh), "
                 "or it's a turn on the yaw/roll singularity (pitch or roll of exactly 90): write those angles by hand")
    print(f"mdlyaw {yaw:.3f}\nmdlpitch {pitch:.3f}\nmdlroll {roll:.3f}\nmdltrans {trans[0]:.4f} {trans[1]:.4f} {trans[2]:.4f}")


if __name__ == "__main__":
    main()
