#!/usr/bin/env python3
"""Synthetic stand-ins for the patient scans (no real patient data ever goes
into a fixture): closed, open, flipped-face, metres-scaled, binary-with-
'solid'-header and truncated STLs."""
import struct, sys
from pathlib import Path

out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)


def box(sx, sy, sz, z0=0.0):
    v = [(x * sx, y * sy, z0 + z * sz) for x in (0, 1) for y in (0, 1) for z in (0, 1)]
    # outward CCW faces of a box (index = x*4 + y*2 + z)
    f = [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1),
         (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)]
    return [(v[a], v[b], v[c]) for a, b, c in f]


def bite_reg():
    """Two closed shells: a base on the plate and a separate 40x10 mm piece
    floating 12 mm up. Its underside is a real overhang that needs support."""
    return box(40, 10, 5) + box(40, 10, 3, z0=12.0)


def write_bin(name, tris, header=b"binary stl"):
    with open(out / name, "wb") as fh:
        fh.write(header.ljust(80, b"\0")[:80])
        fh.write(struct.pack("<I", len(tris)))
        for t in tris:
            fh.write(struct.pack("<3f", 0, 0, 0))
            for v in t:
                fh.write(struct.pack("<3f", *v))
            fh.write(b"\0\0")


def write_ascii(name, tris):
    lines = ["solid scan"]
    for t in tris:
        lines += ["  facet normal 0 0 0", "    outer loop"]
        lines += [f"      vertex {x:.6f} {y:.6f} {z:.6f}" for x, y, z in t]
        lines += ["    endloop", "  endfacet"]
    (out / name).write_text("\n".join(lines + ["endsolid scan"]) + "\n")


arch = box(60, 50, 25)
write_bin("upper_arch_01.stl", arch)
write_bin("lower_arch_01.stl", arch, header=b"solid exported by IOS-scanner v3")
write_ascii("upper_arch_02.stl", box(58, 48, 22))
write_bin("lower_arch_02.stl", arch[:-2])                       # missing a face pair: hole
flip = list(arch); a, b, c = flip[3]; flip[3] = (a, c, b)
write_bin("upper_arch_03.stl", flip)                            # one flipped face
write_bin("lower_arch_03.stl", [tuple(tuple(x / 1000 for x in v) for v in t) for t in arch])
write_bin("bite_reg_01.stl", bite_reg())                        # 2 shells, real overhang
data = (out / "upper_arch_01.stl").read_bytes()
(out / "lower_arch_04.stl").write_bytes(data[:-120])            # truncated transfer
print(f"fixtures in {out}")
