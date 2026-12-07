# Project State
**High-Level Goal:** Decide what Bearing should become, given the Dec 2026 agent landscape.

## Current Objective
Re-direction. Khan judged the repo "outdated by a mile" and on the wrong path; selected
causes: **thesis is stale** + **repo is behind** (newer work exists elsewhere — location unknown).

## Last Action Taken
- 2026-12-07: landscape scan of Claude / ChatGPT / Gemini / Perplexity / Copilot / Grok /
  spec-driven tools / idea validators vs. Bearing's loop. Docked (not ingested) at
  `os/dock/inbox/2026-12-07-ai-agent-landscape-scan.md`. **unverified** — search snippets only.
- Repo audit (no code changed): CLI `status`, `agents`, `route`, `query` run OK (**executed**).

## Current Status
- Core loop (`os/skills/*.md`, ~300 lines): never run — zero maps, empty wiki. **unverified**
- CLI (~3.9k lines Python): works for the commands above. **executed**
- UI (~2.7k lines, Next.js): not run. **static-verified** (read-through only)
- Known bug: UI "Convene a council" calls `agentos.py council`, which does not exist
  (`os/ui/app/agents/page.tsx:35`). Not fixed — pending direction decision.

## Blockers / Open Issues
- Direction undecided — Khan's call. Scan suggests memory + deep research are commoditized;
  grilling is a free installable skill; the uncovered niche is "human-decided plan map with
  first-class unknowns, for non-code plans, portable across agents."
- Newer Bearing / Agentic OS work is not in this repo. Evidence: `os/agents.d/README.md`
  documents a `hermes.json` that is absent; `DOCK.md` links `[[skills/auto-researcher]]` and
  `[[llm-wiki-pattern]]`, which do not exist here; DOCK.md lists claude-mem as an intake source.
- Branch `claude/agentic-os-training-data-q1wb22` (Nov 5) adds 3D-printer quoting evals into
  Bearing's `os/` — belongs to project-3d-printer, not Bearing.

## Unconfirmed Assumptions
- "Repo is behind" means Khan's local copy (`D:\…` Windows) is ahead → confirm by asking where it lives.
- Landscape facts (dates, features) are from secondary search snippets → open primary pages before relying.

## Immediate Next Steps
1. Khan: say where the newer work lives; pull or upload it before any rebuild.
2. Khan: decide direction (keep / narrow / retire). Recommended path: grill on it, chart a map
   at `os/wayfinder/bearing-v2/map.md`.
3. Then, per decision: fix or delete the council button; strip leaked private-OS references.

## Pointers
- Loop spec: `os/skills/bearing.md` · Kernel: `os/OS.md` · Dock: `os/dock/DOCK.md`
- Scan: `os/dock/inbox/2026-12-07-ai-agent-landscape-scan.md`
