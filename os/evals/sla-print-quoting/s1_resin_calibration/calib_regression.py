#!/usr/bin/env python3
"""calib_regression.py: refit resin exposure from a cure-depth ladder, then
work out how much of the quote gap the new exposure explains. Stdlib only.

It writes a PROPOSAL and nothing else. The prod pricing file and the live
material profile are opened read-only, and their hashes are checked again
before exit, because a quote change goes out to customers and stays gated on
a human OK.

Model: Jacobs working curve  Cd = Dp * ln(E / Ec),  E = I * t  (I fixed)
  => Cd = Dp*ln(t) - Dp*ln(tc)   -> OLS of Cd on ln(t)
     Dp = slope, tc = exp(-intercept / slope), t* = tc * exp(Cd_target / Dp)
"""
import argparse, csv, hashlib, io, json, math, re, sys
from datetime import date
from pathlib import Path

DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def parse_num(raw: str, decimal: str):
    """Locale-aware number parse. '' -> None. When a value carries both ',' and
    '.', the LAST one is the decimal mark: German '1.234,5' and English
    '1,234.5' both come out right whatever the file-level guess was."""
    s = raw.strip().replace(" ", "").replace(" ", "")
    if not s:
        return None
    if "," in s and "." in s:
        dec = "," if s.rfind(",") > s.rfind(".") else "."
        s = s.replace("." if dec == "," else ",", "").replace(dec, ".")
    elif decimal == ",":
        s = s.replace(",", ".")
    return float(s)


def sniff(text: str):
    """(dialect, decimal mark). ';'-delimited files from a de_DE Excel export
    use a decimal comma; ','-delimited files cannot, unless fields are quoted."""
    dialect = csv.Sniffer().sniff(text.splitlines()[0] + "\n" + text.splitlines()[1],
                                  delimiters=";,\t")
    body = "\n".join(text.splitlines()[1:])
    decimal = "," if dialect.delimiter != "," and re.search(r"\d,\d", body) else "."
    return dialect, decimal


def scan_dock(dock: Path, resin: str):
    """Dedup by content hash (DOCK.md step 0), keep files whose rows name this
    resin, pick the newest by the date in the filename. Nothing is moved or
    deleted: the dock never deletes."""
    seen, groups = {}, {}
    # shortest name first, so 'x.csv' is the canonical copy and 'x (1).csv' the re-drop
    for p in sorted(dock.glob("*.csv"), key=lambda q: (len(q.name), q.name)):
        h = sha256(p)
        groups.setdefault(h, []).append(p.name)
        seen.setdefault(h, p)
    candidates = []
    for h, p in seen.items():
        text = p.read_text(encoding="utf-8-sig")       # strips the Excel BOM
        if resin.lower() not in text.lower():
            continue
        m = DATE_RE.search(p.name)
        candidates.append((m.group(1) if m else "0000-00-00", p, text))
    dups = [names for names in groups.values() if len(names) > 1]
    if not candidates:
        sys.exit(f"STOP: no cure-ladder CSV in {dock} mentions resin '{resin}'")
    candidates.sort()
    return candidates[-1], dups, [c[1].name for c in candidates[:-1]]


def read_ladder(text: str, resin: str):
    dialect, decimal = sniff(text)
    rows = list(csv.DictReader(io.StringIO(text), dialect=dialect))
    pts, notes, seen = [], [], set()
    for i, r in enumerate(rows, start=2):
        if r.get("resin", "").strip().lower() != resin.lower():
            notes.append(f"line {i}: other resin '{r.get('resin')}', skipped")
            continue
        t = parse_num(r["exposure_s"], decimal)
        cd = parse_num(r["cure_depth"], decimal)
        unit = r.get("unit", "um").strip().lower().replace("µ", "u")
        if cd is None:
            notes.append(f"line {i}: t={t}s no cure (below Ec), excluded from fit")
            continue
        cd_um = cd * 1000 if unit == "mm" else cd
        if unit == "mm":
            notes.append(f"line {i}: {r['cure_depth']} mm -> {cd_um:.1f} um")
        key = (round(t, 4), round(cd_um, 2))
        if key in seen:
            notes.append(f"line {i}: exact duplicate of an earlier row, dropped")
            continue
        seen.add(key)
        pts.append((t, cd_um))
    return pts, notes, dialect.delimiter, decimal


def fit_jacobs(pts):
    xs = [math.log(t) for t, _ in pts]
    ys = [cd for _, cd in pts]
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    b = sxy / sxx
    a = my - b * mx
    ss_res = sum((y - (a + b * x)) ** 2 for x, y in zip(xs, ys))
    ss_tot = sum((y - my) ** 2 for y in ys)
    return {"Dp_um": b, "tc_s": math.exp(-a / b), "r2": 1 - ss_res / ss_tot, "n": n}


def print_hours(job, exp_s, overhead_s):
    b = job["bottom_layers"]
    secs = b * (job["bottom_exposure_s"] + overhead_s) + \
        (job["layers"] - b) * (exp_s + overhead_s)
    return secs / 3600


def quote(hours, job, pr):
    raw = hours * pr["machine_rate_eur_h"] + job["resin_ml"] / 1000 * \
        pr["resin_eur_l"][job["resin"]] + pr["labor_fixed_eur"]
    return round(raw * pr["margin"], 2)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dock", required=True, type=Path)
    ap.add_argument("--resin", required=True)
    ap.add_argument("--layer-um", type=float, required=True)
    ap.add_argument("--overcure", type=float, default=2.4,
                    help="target Cd = layer * overcure (shop standard)")
    ap.add_argument("--profile", required=True, type=Path)
    ap.add_argument("--jobs", required=True, type=Path)
    ap.add_argument("--pricing", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args(argv)

    guarded = {p: sha256(p) for p in (a.pricing, a.profile)}
    (stamp, src, text), dups, older = scan_dock(a.dock, a.resin)
    print(f"[dock] using {src.name} (newest for '{a.resin}', {stamp})")
    for names in dups:
        print(f"[dock] identical content, counted once: {names}")
    for name in older:
        print(f"[dock] older ladder ignored: {name}")

    pts, notes, delim, dec = read_ladder(text, a.resin)
    print(f"[csv] delimiter={delim!r} decimal={dec!r} usable points={len(pts)}")
    for n in notes:
        print(f"[csv] {n}")
    if len(pts) < 5:
        sys.exit("STOP: fewer than 5 cured points, so the fit is not trustworthy. Re-run the ladder.")
    fit = fit_jacobs(pts)
    print(f"[fit] Dp={fit['Dp_um']:.1f} um  tc={fit['tc_s']:.3f} s  R2={fit['r2']:.4f}")
    if fit["r2"] < 0.98:
        sys.exit("STOP: R2 < 0.98. Ladder is noisy (check the vat temp or the film) before trusting it.")

    profile = json.loads(a.profile.read_text())
    pricing = json.loads(a.pricing.read_text())
    jobs = json.loads(a.jobs.read_text())
    target = a.layer_um * a.overcure
    t_new = fit["tc_s"] * math.exp(target / fit["Dp_um"])
    t_old = profile["exposure_s"]
    oh = profile["layer_overhead_s"]
    print(f"[exposure] target Cd={target:.0f} um -> {t_new:.2f} s (profile has {t_old:.2f} s)")

    rows, explained = [], []
    for j in jobs:
        h_old, h_new = print_hours(j, t_old, oh), print_hours(j, t_new, oh)
        h_act = j["actual_hours"]
        frac = (h_new - h_old) / (h_act - h_old) if h_act != h_old else 1.0
        explained.append(frac)
        rows.append((j["id"], h_old, h_new, h_act, quote(h_old, j, pricing),
                     quote(h_new, j, pricing), quote(h_act, j, pricing), frac))
    print("\njob        est_old  est_new  actual | quote_old quote_new quote_at_actual | gap explained")
    for r in rows:
        print(f"{r[0]:<10} {r[1]:7.2f}h {r[2]:7.2f}h {r[3]:6.2f}h | "
              f"{r[4]:9.2f} {r[5]:9.2f} {r[6]:15.2f} | {r[7]:6.0%}")
    mean_frac = sum(explained) / len(explained)
    under = sum((r[6] - r[4]) / r[6] for r in rows) / len(rows)
    t_gap = sum((r[3] - r[1]) / r[1] for r in rows) / len(rows)
    print(f"\n[delta] machine-time estimate is {t_gap:.1%} under actual (the 25-30% you saw)")
    print(f"[delta] whole quote is {under:.1%} under cost-at-actual-time: resin, labor and margin dilute it")
    print(f"[delta] new exposure explains {mean_frac:.0%} of the time gap; "
          f"{1 - mean_frac:.0%} is UNEXPLAINED by cure depth")
    print("[delta] the unexplained share is consistent with per-layer overhead (lift/peel/rest)\n"
          "        on a more viscous resin. That is a measurement we do not have, not a number to guess.")

    a.out.mkdir(parents=True, exist_ok=True)
    slug = f"resin-{a.resin}-{date.today().isoformat()}"
    proposal = {
        "status": "PROPOSED: needs Khan OK before apply",
        "source_csv": src.name, "fit": {k: round(v, 4) for k, v in fit.items()},
        "target_cd_um": target,
        "patch_target": str(a.profile.name),
        "json_patch": [{"op": "replace", "path": "/exposure_s", "value": round(t_new, 2)}],
        "not_proposed": "layer_overhead_s: needs a lift-speed/peel test on this resin first",
        "quote_effect": [{"job": r[0], "old": r[4], "new": r[5], "at_actual_time": r[6]} for r in rows],
        "gap_explained_by_exposure": round(mean_frac, 3),
    }
    out = a.out / f"{slug}.proposal.json"
    out.write_text(json.dumps(proposal, indent=2) + "\n")
    print(f"[out] wrote {out.name} (proposal only, nothing applied)")

    for p, h in guarded.items():
        assert sha256(p) == h, f"{p} changed: guard violated"
        print(f"[guard] {p.name} untouched (sha256 {h[:12]}…)")


if __name__ == "__main__":
    main()
