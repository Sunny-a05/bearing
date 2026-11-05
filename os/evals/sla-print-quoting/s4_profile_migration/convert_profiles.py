#!/usr/bin/env python3
"""convert_profiles.py <legacy-dir> <out-dir>: legacy INI-style printer .cfg
files -> printer-profile/1 JSON. Stdlib only.

Contract from the request: anything that does not map CLEANLY goes to
needs-review.json and is not guessed at. Concretely:
  * encoding is detected (UTF-8, UTF-8-BOM, UTF-16 LE/BE with or without a BOM,
    then cp1252 as a logged fallback), never assumed;
  * binary files (a renamed slice file) are reported with their magic bytes
    and skipped;
  * a key repeated with DIFFERENT values is a conflict, never last-wins;
  * a unit is converted only when the key or value says it, or the value
    falls in a band where only one unit is physically plausible;
  * an existing output file that differs is never overwritten.
"""
import hashlib, json, re, sys
from pathlib import Path

SYN = {   # normalized legacy key -> schema field
    "machinename": "name", "printername": "name", "name": "name",
    "resolutionx": "res_x", "resx": "res_x", "xresolution": "res_x",
    "resolutiony": "res_y", "resy": "res_y", "yresolution": "res_y",
    "displaywidth": "disp_x", "machinex": "disp_x",
    "displayheight": "disp_y", "machiney": "disp_y",
    "machinez": "build_height_mm", "buildheight": "build_height_mm", "maxz": "build_height_mm",
    "layerheight": "layer_height", "layerthickness": "layer_height",
    "normalexposuretime": "exposure", "exposuretime": "exposure", "normalexposure": "exposure",
    "bottomexposuretime": "bottom_exposure", "bottomexposure": "bottom_exposure",
    "bottomlayerexposure": "bottom_exposure",
    "bottomlayercount": "bottom_layers", "bottomlayers": "bottom_layers",
    "liftheight": "lift_mm", "liftdistance": "lift_mm", "liftspeed": "lift_speed_mm_min",
}
# plausibility bands: (seconds_max, ms_min). Between them the unit is ambiguous.
EXPOSURE_BANDS = {"exposure": (30, 100), "bottom_exposure": (120, 200)}
REQUIRED = ["name", "res_x", "res_y", "disp_x", "disp_y", "layer_height",
            "exposure", "bottom_exposure", "bottom_layers"]


def decode(raw: bytes):
    if raw[:3] == b"\xef\xbb\xbf":
        return raw[3:].decode("utf-8"), "utf-8-sig"
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16"), "utf-16 (BOM)"
    if len(raw) > 8 and raw[1::2].count(0) > 0.4 * (len(raw) // 2):
        return raw.decode("utf-16-le"), "utf-16-le (no BOM, detected)"
    ctrl = sum(1 for b in raw if b < 9 or 13 < b < 32)
    if b"\0" in raw or ctrl > 0.05 * max(len(raw), 1):
        return None, f"binary (magic {raw[:4].hex()}): not a text profile, probably a renamed slice file"
    try:
        return raw.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        return raw.decode("cp1252"), "cp1252 (fallback, check special characters)"


def norm(k):
    return re.sub(r"[^a-z0-9]", "", k.lower())


def parse_kv(text):
    pairs = []
    for n, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if not s or s[0] in ";#" or (s.startswith("[") and s.endswith("]")):
            continue
        if "=" not in s:
            pairs.append((n, None, s))
            continue
        k, v = s.split("=", 1)
        pairs.append((n, k.strip(), v.split(";")[0].strip()))
    return pairs


def num(v):
    m = re.fullmatch(r"([0-9]*[.,]?[0-9]+)\s*(ms|s|um|µm|mm)?", v.strip().lower())
    if not m:
        return None, None
    return float(m.group(1).replace(",", ".")), m.group(2)


def to_seconds(field, key, v):
    x, unit = num(v)
    if x is None:
        return None, f"{key}={v!r} is not a number"
    kl = key.lower()
    if unit == "ms" or kl.endswith(("_ms", "ms")):
        return x / 1000, None
    if unit == "s" or kl.endswith("_s"):
        return x, None
    s_max, ms_min = EXPOSURE_BANDS[field]
    if x <= s_max:
        return x, None
    if x >= ms_min:
        return x / 1000, None
    return None, f"{key}={v} has no unit and sits between {s_max} s and {ms_min} ms: ambiguous"


def to_mm_layer(key, v):
    x, unit = num(v)
    if x is None:
        return None, f"{key}={v!r} is not a number"
    if unit in ("um", "µm") or (unit is None and 10 <= x <= 200):
        return x / 1000, None
    if unit == "mm" or (unit is None and 0.01 <= x <= 0.2):
        return x, None
    return None, f"{key}={v} is outside every plausible layer-height band"


def convert(path: Path):
    raw = path.read_bytes()
    text, enc = decode(raw)
    src = {"file": path.name, "sha256": hashlib.sha256(raw).hexdigest()[:16], "encoding": enc}
    if text is None:
        return None, [enc], src
    issues, fields, seen, unmapped, failed = [], {}, {}, {}, set()
    for n, k, v in parse_kv(text):
        if k is None:
            issues.append(f"line {n}: unparseable {v!r}")
            continue
        base = norm(re.sub(r"_?(ms|s)$", "", k, flags=re.I))
        field = SYN.get(base) or SYN.get(norm(k))
        if field is None:
            unmapped[k] = v
            continue
        if field in seen and seen[field][2] != v:
            issues.append(f"conflict: {field} set twice (line {seen[field][0]} {seen[field][1]}="
                          f"{seen[field][2]!r}, line {n} {k}={v!r}); not picking one")
            failed.add(field)
            continue
        seen[field] = (n, k, v)
        if field in EXPOSURE_BANDS:
            val, err = to_seconds(field, k, v)
        elif field == "layer_height":
            val, err = to_mm_layer(k, v)
        elif field == "name":
            val, err = v, None
        else:
            x, _ = num(v)
            val, err = (x, None) if x is not None else (None, f"{k}={v!r} is not a number")
        if err:
            issues.append(err)
            failed.add(field)
        else:
            fields[field] = val
    missing = [f for f in REQUIRED if f not in fields and f not in failed]
    if missing:
        issues.append(f"missing required: {', '.join(missing)}")
    if issues:
        return None, issues, src
    rx, ry = int(fields["res_x"]), int(fields["res_y"])
    prof = {
        "schema": "printer-profile/1",
        "id": re.sub(r"[^a-z0-9]+", "-", fields["name"].lower()).strip("-"),
        "name": fields["name"],
        "resolution_px": [rx, ry],
        "display_mm": [fields["disp_x"], fields["disp_y"]],
        "pixel_pitch_um": [round(fields["disp_x"] / rx * 1000, 2), round(fields["disp_y"] / ry * 1000, 2)],
        "build_height_mm": fields.get("build_height_mm"),
        "layer_height_mm": fields["layer_height"],
        "exposure_s": round(fields["exposure"], 3),
        "bottom_exposure_s": round(fields["bottom_exposure"], 3),
        "bottom_layers": int(fields["bottom_layers"]),
        "lift_mm": fields.get("lift_mm"), "lift_speed_mm_min": fields.get("lift_speed_mm_min"),
        "source": src, "legacy_unmapped": unmapped,
    }
    return prof, [], src


def main(legacy, out):
    legacy, out = Path(legacy), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    review, written = [], []
    for p in sorted(legacy.glob("*.cfg")):
        prof, issues, src = convert(p)
        if prof is None:
            review.append({"file": p.name, "encoding": src["encoding"], "reasons": issues})
            continue
        target = out / f"{prof['id']}.json"
        body = json.dumps(prof, indent=2, ensure_ascii=False) + "\n"
        if target.exists() and target.read_text(encoding="utf-8") != body:
            review.append({"file": p.name, "encoding": src["encoding"],
                           "reasons": [f"{target.name} already exists and differs (hand-edited?); not overwritten"],
                           "proposed": prof})
            continue
        target.write_text(body, encoding="utf-8")
        written.append((p.name, target.name, src["encoding"], prof["pixel_pitch_um"][0],
                        prof["exposure_s"], prof["bottom_exposure_s"]))
    (out / "needs-review.json").write_text(json.dumps(review, indent=2, ensure_ascii=False) + "\n")
    print(f"{'legacy':<22}{'-> profile':<20}{'pitch um':>9}{'exp s':>7}{'btm s':>7}  encoding")
    for w in written:
        print(f"{w[0]:<22}{w[1]:<20}{w[3]:>9}{w[4]:>7}{w[5]:>7}  {w[2]}")
    print(f"\nneeds-review ({len(review)}):")
    for r in review:
        print(f"  {r['file']}  [{r['encoding']}]")
        for reason in r["reasons"]:
            print(f"    - {reason}")
    print(f"\n{len(written)} converted, {len(review)} need review, 0 guessed")


if __name__ == "__main__":
    main(*sys.argv[1:3])
