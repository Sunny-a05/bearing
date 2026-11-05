# Project State
**High-Level Goal:** Bearing: a file-based planner-researcher; its OS control plane routes work across model seats.

## Current Objective
Ground-truth training/eval data for the semantic router + skill auto-injector (`os/evals/`).

## Last Action Taken
- 2026-11-05: built `os/evals/router-golden.sla-print-quoting.json` (5 scenarios) plus the runnable golden traces and `build_dataset.py` that regenerates it. Committed on `claude/agentic-os-training-data-q1wb22`.
- Domain defaulted to **SLA print quoting & calibration (project-3d-printer)**, because the request's `{domain}` placeholder arrived unfilled.

## Current Status
- Dataset JSON: **executed**. The build ran every trace, validated the schema, and `--check` reports up to date.
- S1, S2, S4 code: **executed** on synthetic fixtures. S5 spike: **executed** (5/5) and `tsc --strict` clean.
- S3 vision-seat patch: **executed on scratch repo copies only** (6/6). Not applied, because it is a spec change.
- Nothing in `os/cli/` or `os/orchestration.md` was modified.

## Blockers / Open Issues
- **Spec drift (needs Khan's verdict):** `os/cli/orchestrator.py:163` says POLICY mirrors a "task-class table in os/orchestration.md"; `PolicyRefusal` cites a "routing policy table" and `Route.describe()` cites "§Connections layer". Neither the table nor that section exists in `os/orchestration.md`. Options: write the table into the spec, or fix the code comments and messages.
- Keyword router misroutes 4/5 dataset prompts. The worst: the negated "dont 'fix'" routes patient scans to `code.daily` (sonnet, cloud). No change made, because a fix belongs to the router design, not to this dataset.

## Unconfirmed Assumptions
- `{domain}` = SLA print quoting. Confirm with Khan; rerun with another domain by adding a `scenarios.py` + runners.
- Real project-3d-printer file layout (`src/calibration/profiles`, `config/pricing.prod.json`, etc.) is modelled, not read. This session had no access to that repo. Confirm against branch `dev1`.
- S3: `ollama run <vision-tag> "<prompt with image path>"` attaches the image, and Windows paths with spaces need staging. Confirm with one test image on Khan's host.
- Physics constants in S1/S2/S5 (overcure 2.4, support fill 12%, bleed 15 µm, lateral 40 µm/ln-dose, AA factor) are placeholders until calibrated.

## Immediate Next Steps
1. Khan: confirm the domain, or name the next one.
2. Khan: verdict on the spec drift (above).
3. Optional: `python3 os/evals/sla-print-quoting/build_dataset.py --check` in CI to keep the dataset honest.

## Pointers
- `os/evals/README.md` covers the schema, how traces are generated, and per-scenario verification levels.
- `os/orchestration.md` and `os/cli/orchestrator.py` (POLICY) are what the dataset labels against.
- `log.md` entry 2026-11-05.
