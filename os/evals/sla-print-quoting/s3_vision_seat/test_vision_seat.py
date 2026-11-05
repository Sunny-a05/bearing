#!/usr/bin/env python3
"""Verifies apply_patch.py on throwaway copies of the repo. Never touches the
real tree. Usage: test_vision_seat.py <repo-root>"""
import json, shutil, subprocess, sys, tempfile
from pathlib import Path

REPO = Path(sys.argv[1]).resolve()
HERE = Path(__file__).resolve().parent
PROBE = r'''
import json, sys
sys.path.insert(0, "os/cli")
import orchestrator as o
r = o.resolve("multimodal")
out = {"chain": r.chain, "never": r.never, "why": r.why}
try:
    o.enforce_never(o.Path("."), r, r.chain); out["enforce"] = "ok"
except o.PolicyRefusal as e:
    out["enforce"] = "REFUSED " + e.seat
print(json.dumps(out))
'''


def scratch(tag, patch=True, settings=None):
    d = Path(tempfile.mkdtemp(prefix="bearing-s3-"))
    shutil.copytree(REPO / "os", d / "os", ignore=shutil.ignore_patterns("node_modules", "ui", "__pycache__"))
    if patch:
        subprocess.run([sys.executable, "-I", str(HERE / "apply_patch.py"), str(d)] + ([tag] if tag else []),
                       check=True, capture_output=True, text=True)
    if settings:
        (d / "os/settings.json").write_text(json.dumps(settings))
    res = subprocess.run([sys.executable, "-I", "-c", PROBE], cwd=d, capture_output=True, text=True)
    shutil.rmtree(d)
    if res.returncode:
        raise RuntimeError(res.stderr)
    return json.loads(res.stdout)


def check(name, cond, got):
    print(f"{'PASS' if cond else 'FAIL'}  {name}\n      {got}")
    return cond


FP, ESC = "qwen3.5:0.8b", "gemma4:e2b"
results = []
base = scratch(None, patch=False)
results.append(check("baseline (unpatched): multimodal = gemini-pro -> sonnet",
                     base["chain"] == ["gemini-pro", "sonnet"], base))

r = scratch(None)
results.append(check("patched, no vision key: behaviour identical to baseline",
                     r["chain"] == base["chain"] and r["never"] == base["never"], r))

r = scratch("VISION-TAG-FROM-OLLAMA-LIST:latest")
results.append(check("patched, dedicated vision tag: local first, never-list intact, enforce ok",
                     r["chain"][0].startswith("VISION-TAG") and r["never"] == [FP, ESC] and r["enforce"] == "ok", r))

r = scratch(ESC)
results.append(check("patched, vision=gemma4:e2b: tag cleared for images only, enforce ok",
                     r["chain"][0] == ESC and r["never"] == [FP] and r["enforce"] == "ok", r))

# the trap a naive edit falls into: prepend gemma4:e2b to the chain, leave never alone
sys.path.insert(0, str(REPO / "os/cli"))
import orchestrator as o                                             # noqa: E402
naive = o.Route("multimodal", [ESC, "gemini-pro", "sonnet"], [FP, ESC], "naive edit", REPO)
tmp = Path(tempfile.mkdtemp(prefix="bearing-s3-trail-")); (tmp / "os").mkdir()
try:
    o.enforce_never(tmp, naive, naive.chain); got = "ok"
except o.PolicyRefusal as e:
    got = "REFUSED: " + str(e).splitlines()[0]
shutil.rmtree(tmp)
results.append(check("naive edit (chain only) is a self-contradicting policy row", got.startswith("REFUSED"), got))

r = scratch("VISION-TAG-FROM-OLLAMA-LIST:latest",
            settings={"connections": {"ollama": {"kind": "agent-seat", "enabled": False}}})
results.append(check("ollama switched off: vision seat drops with it (off means off)",
                     not any(s.startswith("VISION-TAG") for s in r["chain"]), r))

print(f"\n{sum(results)}/{len(results)} passed")
sys.exit(0 if all(results) else 1)
