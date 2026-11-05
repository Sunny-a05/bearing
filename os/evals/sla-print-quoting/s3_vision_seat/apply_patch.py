#!/usr/bin/env python3
"""apply_patch.py <repo-root> [vision-tag]: the proposed local-vision-seat change.

Run it against a SCRATCH COPY until Khan has approved the spec change. Every
edit is an exact-anchor replacement that fails loudly when its anchor is
missing, so it can never half-apply onto a tree that has drifted.

  1. os/agents.d/ollama.json: models.vision = <tag>. The tag comes from
     `ollama list` on Khan's machine and is never guessed. With no tag given,
     the key is left out, and the change does nothing.
  2. os/cli/orchestrator.py: OLLAMA_VISION read from that key. The multimodal
     chain becomes [vision] + [gemini-pro, sonnet]. The multimodal `never` list
     still bans the text-only local tags, minus whichever tag is configured as
     the vision seat (configuring it is the explicit act of clearing it for images).
  3. os/orchestration.md: a roster row for the optional vision seat.
"""
import json, sys
from pathlib import Path

root = Path(sys.argv[1]); tag = sys.argv[2] if len(sys.argv) > 2 else None


def edit(rel, old, new):
    p = root / rel; s = p.read_text(encoding="utf-8")
    if s.count(old) != 1:
        sys.exit(f"ANCHOR MISSING/AMBIGUOUS in {rel}: {old[:60]!r} (tree drifted, re-plan)")
    p.write_text(s.replace(old, new), encoding="utf-8")
    print(f"patched {rel}")


if tag:
    p = root / "os/agents.d/ollama.json"
    spec = json.loads(p.read_text(encoding="utf-8"))
    spec["models"]["vision"] = tag
    spec["notes"] += f"; vision={tag} confirmed via `ollama show` capabilities"
    p.write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
    print(f"patched os/agents.d/ollama.json (vision={tag})")

edit("os/cli/orchestrator.py",
     'OLLAMA_ESCALATION = _ollama_spec.get("escalation", drv.OLLAMA_ESCALATION)\n',
     'OLLAMA_ESCALATION = _ollama_spec.get("escalation", drv.OLLAMA_ESCALATION)\n'
     '# Optional local vision seat: models.vision in os/agents.d/ollama.json. Absent\n'
     '# means there is no local vision model, and multimodal routing is unchanged.\n'
     'OLLAMA_VISION = _ollama_spec.get("vision")\n')
edit("os/cli/orchestrator.py",
     '    "user":            {"tier": "human", "executor": "human", "cost": 9},\n}\n',
     '    "user":            {"tier": "human", "executor": "human", "cost": 9},\n}\n'
     'if OLLAMA_VISION and OLLAMA_VISION not in MODELS:\n'
     '    MODELS[OLLAMA_VISION] = {"tier": "ollama", "executor": "ollama", "cost": 0}\n'
     'VISION_LADDER = [OLLAMA_VISION] if OLLAMA_VISION else []\n')
edit("os/cli/orchestrator.py",
     '''     ["video", "image", "multimodal", "scanned", "ocr", "vision"],
     ["gemini-pro", "sonnet"],
     [OLLAMA_FIRST_PASS, OLLAMA_ESCALATION],
     "multimodal -> Gemini; Claude vision as fallback (no local vision model)"),''',
     '''     ["video", "image", "multimodal", "scanned", "ocr", "vision"],
     VISION_LADDER + ["gemini-pro", "sonnet"],
     [t for t in LOCAL_LADDER if t != OLLAMA_VISION],
     "multimodal -> local vision seat if configured (free, stays on this machine); "
     "Gemini, then Claude vision as fallback. Text-only local tags stay banned."),''')
edit("os/orchestration.md",
     "| `qwen3.5:0.8b`, `gemma*` | local (free) | Thin digests, extraction, bulk classification |\n",
     "| `qwen3.5:0.8b`, `gemma*` | local (free) | Thin digests, extraction, bulk classification |\n"
     "| `models.vision` tag (optional) | local (free) | First rung of `multimodal`: image triage "
     "(failed-print photos). Drafts only. Tag set in `agents.d/ollama.json` from `ollama list` |\n")
