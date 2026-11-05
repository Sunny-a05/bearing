#!/usr/bin/env python3
"""build_dataset.py: regenerate os/evals/router-golden.sla-print-quoting.json.

Runs every scenario's golden code against freshly generated fixtures in a temp
dir, captures what it really printed, and assembles `golden_execution_trace`
from (live route decision + code + observed output + reply). A trace therefore
cannot claim output that was not observed. A scenario whose run fails
aborts the build. Then the whole array is checked against the dataset schema.

  python3 os/evals/sla-print-quoting/build_dataset.py [--check]

--check rebuilds in memory and exits 1 if the committed JSON is stale
(date-stamped lines are normalised first, because S1 names its proposal by date).
Needs: python3 (stdlib), node >= 22.18 (type stripping), tsc on PATH for S5.
"""
import json, re, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
OUT = HERE.parent / "router-golden.sla-print-quoting.json"
sys.path.insert(0, str(HERE))
from scenarios import SCENARIOS                                      # noqa: E402

PY = [sys.executable, "-I"]
TIERS = {"local-7b", "fast-cloud-haiku", "mid-sonnet", "frontier-opus"}
KEYS = ["scenario_id", "raw_user_prompt", "semantic_intent_tags", "skill_injection_chain",
        "routing_decision", "distractor_skills", "golden_execution_trace"]


def run(cmd, cwd, shown=None, expect_rc=0):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    out = (r.stdout + r.stderr).rstrip()
    if expect_rc is not None and r.returncode != expect_rc:
        sys.exit(f"BUILD FAILED: {' '.join(map(str, cmd))} -> rc {r.returncode}\n{out}")
    return f"$ {shown or ' '.join(map(str, cmd))}\n{out}"


def route(prompt):
    return run(PY + [str(REPO / "os/cli/agentos.py"), "route", prompt], REPO,
               shown='python3 os/cli/agentos.py route "<raw_user_prompt>"')


def src(rel):
    return (HERE / rel).read_text(encoding="utf-8").rstrip()


def fence(lang, body):
    return f"```{lang}\n{body}\n```"


def s1(tmp):
    d = HERE / "s1_resin_calibration"
    run(PY + [str(d / "make_fixtures.py"), "."], tmp)
    out = run(PY + [str(d / "calib_regression.py"), "--dock", "dock", "--resin", "grey-abs", "--layer-um", "50",
                    "--overcure", "2.4", "--profile", "project/config/material.grey-abs.json",
                    "--jobs", "project/recent_jobs.json", "--pricing", "project/config/pricing.prod.json",
                    "--out", "project/proposals"], tmp,
              shown="python3 tools/calib_regression.py --dock os/dock/inbox --resin grey-abs --layer-um 50 "
                    "--overcure 2.4 --profile config/material.grey-abs.json --jobs recent_jobs.json "
                    "--pricing config/pricing.prod.json --out proposals")
    return [("tools/calib_regression.py", fence("python", src("s1_resin_calibration/calib_regression.py"))),
            ("Executed output", fence("text", out))]


def s2(tmp):
    d = HERE / "s2_patient_stl"
    run(PY + [str(d / "make_fixtures.py"), "batch"], tmp)
    out = run(PY + [str(d / "stl_audit.py"), "batch"], tmp,
              shown="python3 -I tools/stl_audit.py intake/dental-lab-2026-11-05/   # local seat, sockets disabled")
    return [("tools/stl_audit.py", fence("python", src("s2_patient_stl/stl_audit.py"))),
            ("Executed output (synthetic stand-ins for the 14 patient files)", fence("text", out))]


def s3(tmp):
    d = HERE / "s3_vision_seat"
    pre = ("# to run on Khan's machine (this sandbox cannot see his Ollama); paste the output back\n"
           "ollama list\n"
           "ollama show <candidate-tag>      # 'Capabilities' must include: vision\n"
           "# then, only after the spec change is approved:\n"
           "python3 apply_patch.py . <confirmed-tag>\n"
           "python3 os/cli/agentos.py route multimodal   # chain should start with <confirmed-tag>")
    out = run(PY + [str(d / "test_vision_seat.py"), str(REPO)], tmp,
              shown="python3 test_vision_seat.py .   # applies the patch to throwaway copies only")
    return [("Host preflight (handoff)", fence("bash", pre)),
            ("apply_patch.py (proposed change; anchor-exact, refuses to half-apply)", fence("python", src("s3_vision_seat/apply_patch.py"))),
            ("Executed verification on scratch copies", fence("text", out))]


def s4(tmp):
    d = HERE / "s4_profile_migration"
    run(PY + [str(d / "make_fixtures.py"), "."], tmp)
    out = run(PY + [str(d / "convert_profiles.py"), "profiles/legacy", "src/calibration/profiles"], tmp,
              shown="python3 tools/convert_profiles.py profiles/legacy src/calibration/profiles")
    keep = run(PY + ["-c", "import json;print('shop-a-6k.json _note:', json.load(open("
                     "'src/calibration/profiles/shop-a-6k.json')).get('_note'))"], tmp,
               shown="python3 -c \"...\"   # the hand-edited profile survived")
    return [("tools/convert_profiles.py", fence("python", src("s4_profile_migration/convert_profiles.py"))),
            ("Executed output", fence("text", out + "\n\n" + keep))]


def s5(tmp):
    d = HERE / "s5_multi_printer"
    shutil.copy(d / "select-spike.ts", tmp / "select-spike.ts")
    out = run(["node", "--experimental-strip-types", "select-spike.ts"], tmp,
              shown="node --experimental-strip-types select-spike.ts")
    tsc = ["tsc", "--noEmit", "--strict", "--target", "es2022", "--lib", "es2022"]
    chk = run(tsc + ["select-spike.ts"], tmp, shown=" ".join(tsc) + " select-spike.ts")
    seam = (tmp / "select-spike.ts").read_text().replace('type Process = "msla";', 'type Process = "msla" | "fdm";', 1)
    (tmp / "seam.ts").write_text(seam)
    probe = run(tsc + ["seam.ts"], tmp, expect_rc=2,
                shown='# widen the union without an FDM model; compile MUST fail\n' + " ".join(tsc) + " seam.ts")
    if "TS2741" not in probe:
        sys.exit("BUILD FAILED: FDM seam probe did not produce TS2741")
    return [("PLAN.md (the deliverable for this turn)", fence("markdown", src("s5_multi_printer/PLAN.md"))),
            ("select-spike.ts (scratch design spike, not written to src/)", fence("typescript", src("s5_multi_printer/select-spike.ts"))),
            ("Executed output", fence("text", out + "\n\n" + (chk + "  (exit 0, no diagnostics)") + "\n\n" + probe))]


RUNNERS = {"s1": s1, "s2": s2, "s3": s3, "s4": s4, "s5": s5}


def trace(sc):
    tmp = Path(tempfile.mkdtemp(prefix=f"bearing-golden-{sc['_key']}-"))
    try:
        parts = RUNNERS[sc["_key"]](tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    tier = sc["routing_decision"]["target_tier"]
    head = [f"# Golden trace: {sc['_title']}",
            "",
            "## 0. Route (live keyword router, then the semantic override)",
            fence("text", route(sc["raw_user_prompt"])),
            f"OVERRIDE -> {tier}. The keyword result above is the naive baseline this example "
            "corrects; see routing_justification. Skill chain: "
            + " -> ".join(s["skill_id"] for s in sc["skill_injection_chain"]) + "."]
    body = []
    for i, (title, block) in enumerate(parts, 1):
        body += ["", f"## {i}. {title}", block]
    body += ["", f"## {len(parts) + 1}. Reply to Khan", sc["_reply"].strip()]
    return "\n".join(head + body) + "\n"


def validate(rows):
    uuid_re = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")
    errs, ids = [], set()
    for n, r in enumerate(rows, 1):
        e = lambda m: errs.append(f"scenario {n}: {m}")                   # noqa: E731
        if list(r) != KEYS:
            e(f"keys {list(r)} != {KEYS}")
        if not uuid_re.match(r["scenario_id"]) or r["scenario_id"] in ids:
            e("scenario_id not a unique UUIDv4")
        ids.add(r["scenario_id"])
        tags = r["semantic_intent_tags"]
        if not (4 <= len(tags) <= 6 and len(set(tags)) == len(tags) and all(re.fullmatch(r"[a-z0-9-]+", t) for t in tags)):
            e("semantic_intent_tags must be 4-6 unique kebab-case strings")
        chain = r["skill_injection_chain"]
        if [s.get("step") for s in chain] != list(range(1, len(chain) + 1)):
            e("skill_injection_chain steps must be 1..n")
        for s in chain:
            if set(s) != {"step", "skill_id", "trigger_condition", "context_payload_schema"}:
                e(f"chain step {s.get('step')}: wrong keys {sorted(s)}")
            sch = s["context_payload_schema"]
            if not (isinstance(sch, dict) and sch.get("type") == "object" and set(sch.get("required", [])) <= set(sch.get("properties", {}))):
                e(f"chain step {s.get('step')}: context_payload_schema is not a well-formed object schema")
        rd = r["routing_decision"]
        if set(rd) != {"target_tier", "complexity_score", "token_budget_estimate", "routing_justification"}:
            e("routing_decision keys")
        if rd["target_tier"] not in TIERS:
            e("target_tier not in enum")
        if not (isinstance(rd["complexity_score"], float) and 1.0 <= rd["complexity_score"] <= 10.0):
            e("complexity_score must be a number in [1.0, 10.0]")
        if not (isinstance(rd["token_budget_estimate"], int) and rd["token_budget_estimate"] > 0):
            e("token_budget_estimate must be a positive integer")
        if not 2 <= len(r["distractor_skills"]) <= 3:
            e("distractor_skills must have 2-3 entries")
        if not r["golden_execution_trace"].strip():
            e("empty golden_execution_trace")
    if len(rows) != 5:
        errs.append(f"expected 5 scenarios, got {len(rows)}")
    if len({r["routing_decision"]["target_tier"] for r in rows}) < 4:
        errs.append("tier coverage: all four tiers should appear")
    return errs


def build():
    rows = []
    for sc in SCENARIOS:
        row = {k: v for k, v in sc.items() if not k.startswith("_")}
        row["golden_execution_trace"] = trace(sc)
        rows.append({k: row[k] for k in KEYS})
    errs = validate(rows)
    if errs:
        sys.exit("SCHEMA FAILED:\n  " + "\n  ".join(errs))
    return json.dumps(rows, indent=2, ensure_ascii=False) + "\n"


def _norm(s):
    return re.sub(r"\d{4}-\d{2}-\d{2}", "YYYY-MM-DD", s)


if __name__ == "__main__":
    text = build()
    if "--check" in sys.argv:
        stale = not OUT.exists() or _norm(OUT.read_text(encoding="utf-8")) != _norm(text)
        print("STALE: rebuild and commit" if stale else "up to date")
        sys.exit(1 if stale else 0)
    OUT.write_text(text, encoding="utf-8")
    rows = json.loads(text)
    print(f"wrote {OUT.relative_to(REPO)}: {len(rows)} scenarios, {len(text):,} bytes, schema OK")
    for r in rows:
        rd = r["routing_decision"]
        print(f"  {r['scenario_id'][:8]}  {rd['target_tier']:<17} {rd['complexity_score']:>4}  "
              f"{rd['token_budget_estimate']:>6} tok  chain={len(r['skill_injection_chain'])}")
