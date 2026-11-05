#!/usr/bin/env python3
"""stl_audit.py: audit a folder of STLs for an SLA quote, fully offline.
Stdlib only. Read-only on the inputs: it reports what is broken and never
repairs, because the customer's scan is the record and a "fixed" mesh is a
different part.

Per file: true format (binary vs ASCII, including the binary-with-'solid'-
header trap), triangle count, welded vertex count, shells, boundary edges,
non-manifold edges, winding conflicts, degenerate faces, bbox and units
sanity, volume (trusted only when the mesh is closed and consistent), and a
heuristic support estimate.
"""
import json, math, socket, struct, sys
from pathlib import Path


def _no_network(*_a, **_k):
    raise RuntimeError("network disabled: patient data stays on this machine")


socket.socket = _no_network            # defense in depth: no import can phone home
socket.create_connection = _no_network

WELD_MM = 1e-4          # vertices closer than 0.1 um are the same vertex
OVERHANG_COS = math.cos(math.radians(45))
SUPPORT_FILL = 0.12     # heuristic: support occupies ~12% of the column under an overhang


def sniff(data: bytes):
    if len(data) >= 84:
        n = struct.unpack_from("<I", data, 80)[0]
        if 84 + 50 * n == len(data):
            hdr = data[:5].lower() == b"solid"
            return "binary", ("header starts with 'solid' but the size math says binary"
                              if hdr else None)
    if data[:5].lower() == b"solid":
        try:
            txt = data.decode("ascii")
        except UnicodeDecodeError:
            return "corrupt", "starts with 'solid' but is neither valid ASCII nor size-consistent binary"
        if "facet" in txt and "endsolid" in txt:
            return "ascii", None
        return "corrupt", "ASCII STL without facets/endsolid (truncated?)"
    if len(data) >= 84:
        n = struct.unpack_from("<I", data, 80)[0]
        return "corrupt", f"binary header says {n} triangles ({84 + 50 * n} bytes) but file is {len(data)} bytes (truncated transfer?)"
    return "corrupt", "too short to be an STL"


def parse(data: bytes, fmt: str):
    tris = []
    if fmt == "binary":
        n = struct.unpack_from("<I", data, 80)[0]
        for i in range(n):
            v = struct.unpack_from("<12f", data, 84 + 50 * i)
            tris.append((v[3:6], v[6:9], v[9:12]))
    else:
        verts = [tuple(map(float, ln.split()[1:4]))
                 for ln in data.decode("ascii").splitlines() if ln.strip().startswith("vertex")]
        tris = [tuple(verts[i:i + 3]) for i in range(0, len(verts) - 2, 3)]
    return tris


def analyse(tris):
    index, faces = {}, []
    for t in tris:
        f = []
        for v in t:
            k = tuple(round(c / WELD_MM) for c in v)
            f.append(index.setdefault(k, len(index)))
        faces.append(tuple(f))
    pts = [None] * len(index)
    for k, i in index.items():
        pts[i] = tuple(c * WELD_MM for c in k)

    degenerate, directed, undirected = 0, {}, {}
    for a, b, c in faces:
        if len({a, b, c}) < 3:
            degenerate += 1
            continue
        for u, w in ((a, b), (b, c), (c, a)):
            directed[(u, w)] = directed.get((u, w), 0) + 1
            e = (min(u, w), max(u, w))
            undirected[e] = undirected.get(e, 0) + 1
    boundary = sum(1 for n in undirected.values() if n == 1)
    nonmanifold = sum(1 for n in undirected.values() if n > 2)
    winding = sum(1 for e, n in directed.items() if n > 1)

    parent = list(range(len(pts)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for a, b, c in faces:
        for u in (b, c):
            ra, ru = find(a), find(u)
            if ra != ru:
                parent[ru] = ra
    shells = len({find(i) for f in faces for i in f})

    vol6, area, overhang_area, support_mm3 = 0.0, 0.0, 0.0, 0.0
    zmin = min(p[2] for p in pts)
    for a, b, c in faces:
        p, q, r = pts[a], pts[b], pts[c]
        vol6 += (p[0] * (q[1] * r[2] - q[2] * r[1]) - p[1] * (q[0] * r[2] - q[2] * r[0])
                 + p[2] * (q[0] * r[1] - q[1] * r[0]))
        u = [q[i] - p[i] for i in range(3)]
        w = [r[i] - p[i] for i in range(3)]
        n = (u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0])
        mag = math.sqrt(sum(x * x for x in n))
        if mag == 0:
            continue
        area += mag / 2
        if n[2] / mag < -OVERHANG_COS:
            proj = abs(n[2]) / 2
            h = (p[2] + q[2] + r[2]) / 3 - zmin
            overhang_area += proj
            support_mm3 += proj * h * SUPPORT_FILL
    lo = [min(p[i] for p in pts) for i in range(3)]
    hi = [max(p[i] for p in pts) for i in range(3)]
    return {
        "triangles": len(faces), "vertices": len(pts), "shells": shells,
        "degenerate_faces": degenerate, "boundary_edges": boundary,
        "nonmanifold_edges": nonmanifold, "winding_conflicts": winding,
        "signed_volume_mm3": vol6 / 6, "area_mm2": area,
        "bbox_mm": [round(h - l, 3) for l, h in zip(lo, hi)],
        "overhang_area_mm2": overhang_area, "support_est_mm3": support_mm3,
    }


def verdict(m):
    issues = []
    if m["boundary_edges"]:
        issues.append(f"open mesh: {m['boundary_edges']} boundary edges (holes), so volume is unreliable")
    if m["nonmanifold_edges"]:
        issues.append(f"{m['nonmanifold_edges']} non-manifold edges (>2 faces share an edge)")
    if m["winding_conflicts"]:
        issues.append(f"{m['winding_conflicts']} edges with inconsistent winding (flipped faces)")
    if m["degenerate_faces"]:
        issues.append(f"{m['degenerate_faces']} zero-area faces")
    if m["signed_volume_mm3"] < 0 and not issues:
        issues.append("all normals inverted (negative signed volume); magnitude is still valid")
    big = max(m["bbox_mm"])
    if big < 2:
        issues.append(f"largest extent {big} mm: probably exported in METRES; "
                      f"if so, volume = {abs(m['signed_volume_mm3']) * 1e6:.3f} ml after x1000")
    elif big > 400:
        issues.append(f"largest extent {big} mm: probably microns or wrong units")
    if m["shells"] > 1:
        issues.append(f"info: {m['shells']} separate shells; confirm the floating pieces are intended")
    closed = not (m["boundary_edges"] or m["nonmanifold_edges"] or m["winding_conflicts"])
    return issues, closed


def main(folder):
    rows = []
    for p in sorted(Path(folder).glob("*.[sS][tT][lL]")):
        data = p.read_bytes()
        fmt, note = sniff(data)
        row = {"file": p.name, "format": fmt, "bytes": len(data)}
        if fmt == "corrupt":
            row.update(status="BAD", issues=[note])
            rows.append(row)
            continue
        m = analyse(parse(data, fmt))
        issues, closed = verdict(m)
        if note:
            issues.insert(0, f"note: {note} (this is what breaks naive loaders)")
        units_bad = any("METRES" in i or "microns" in i for i in issues)
        hard = [i for i in issues if not i.startswith(("note:", "info:")) and "inverted" not in i]
        trusted = closed and not units_bad
        row.update(
            status="OK" if not hard else ("CHECK" if closed and units_bad else "BAD"),
            triangles=m["triangles"], shells=m["shells"], bbox_mm=m["bbox_mm"],
            volume_ml=round(abs(m["signed_volume_mm3"]) / 1000, 3) if trusted else None,
            support_est_ml=round(m["support_est_mm3"] / 1000, 3) if trusted else None,
            issues=issues)
        rows.append(row)
    print(f"{'file':<26}{'fmt':<8}{'status':<7}{'vol ml':>8}{'supp ml':>9}  issues")
    for r in rows:
        v = "-" if r.get("volume_ml") is None else f"{r['volume_ml']:.3f}"
        s = "-" if r.get("support_est_ml") is None else f"{r['support_est_ml']:.3f}"
        print(f"{r['file']:<26}{r['format']:<8}{r['status']:<7}{v:>8}{s:>9}  "
              + ("; ".join(r["issues"]) or "-"))
    ok = [r for r in rows if r["status"] == "OK"]
    print(f"\n{len(ok)}/{len(rows)} quotable as-is. No volume is reported for open, inconsistent or "
          "unit-suspect meshes: a number there would be a guess presented as a measurement.")
    print("support_est is a heuristic (overhang area x height x 12%); label it 'estimate' on the quote.")
    out = Path(folder) / "_audit.json"
    out.write_text(json.dumps(rows, indent=2))
    print(f"report: {out.name} (inputs untouched, no network used)")


if __name__ == "__main__":
    main(sys.argv[1])
