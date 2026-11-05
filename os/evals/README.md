---
type: spec
status: active
last_updated: 2026-11-05
---

# evals: ground truth for the router and the skill auto-injector

Labelled examples of what the control plane *should* have done, for training and
evaluating a semantic router and skill injector against `os/cli/orchestrator.py`.
Everything here is files. Nothing here is read by the OS at runtime, and deleting
this folder changes no behaviour.

## Datasets

| File | Domain | Scenarios |
|---|---|---|
| `router-golden.sla-print-quoting.json` | SLA resin print quoting & calibration (project-3d-printer) run through this OS | 5 |

Each record has exactly these keys: `scenario_id` (UUIDv4), `raw_user_prompt`,
`semantic_intent_tags` (4–6), `skill_injection_chain` (steps with a `trigger_condition`
and a JSON Schema `context_payload_schema`), `routing_decision` (`target_tier` ∈
local-7b | fast-cloud-haiku | mid-sonnet | frontier-opus, `complexity_score`,
`token_budget_estimate`, `routing_justification`), `distractor_skills` (2–3) and
`golden_execution_trace`.

## How the traces stay honest

`golden_execution_trace` is **generated, not written**. `sla-print-quoting/build_dataset.py`
runs each scenario's code against freshly generated fixtures, captures the real
output, and assembles the trace from four parts: the live `agentos.py route` result,
the code, the observed output, and the reply. A failing run aborts the build. Each
trace opens with what the current keyword router really decides, so every record
also documents a concrete misroute that the semantic layer has to correct.

```bash
python3 os/evals/sla-print-quoting/build_dataset.py           # rebuild + schema check
python3 os/evals/sla-print-quoting/build_dataset.py --check   # exit 1 if the committed JSON is stale
```

Needs python3 (stdlib only), plus node ≥ 22.18 and `tsc` for scenario 5.

## Verification level per scenario

| # | Scenario | Tier | Level |
|---|---|---|---|
| 1 | Resin refit + quote-gap attribution | mid-sonnet | executed: fixtures, fit, guards |
| 2 | Patient-scan STL audit, local only | local-7b | executed on synthetic STLs |
| 3 | Local vision seat + multimodal re-route | mid-sonnet | executed on scratch repo copies (6/6). **Not applied to the live tree**, because it is a spec change |
| 4 | Legacy .cfg → printer-profile/1 | fast-cloud-haiku | executed |
| 5 | Multi-printer selection engine | frontier-opus | spike executed (5/5) + `tsc --strict`. The plan itself is a proposal |

The fixtures are synthetic. Domain constants (bleed, lateral over-cure, AA factor,
support fill, unit bands) are labelled as calibration inputs in the code, not as
measured truth.

## Changelog

- 2026-11-05: folder created; first dataset (SLA print quoting, 5 scenarios)
