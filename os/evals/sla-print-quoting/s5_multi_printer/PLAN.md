# PLAN: multi-printer calibration & quote engine (awaiting Khan's OK, nothing built)

**Status:** plan + design spike only. `select-spike.ts` ran in scratch (5/5 cases,
`tsc --strict` clean). No file under `src/` has changed. Building starts after you OK this.

## Decisions I need from you (batched, with my recommendation)

1. **What does "tolerance" mean on the quote form?** One general ±XY/±Z value per part
   (rec, matches the form you have today), or per-feature tolerances (needs a
   CAD-feature UI, which is a separate project)?
2. **Uniformity maps: do they exist?** The 8K's bad corner has to be a *measured* grid
   (UV meter, ≥6×4 cells, per printer, re-measured when the LCD is replaced). Rec: you
   measure once, and the engine refuses to quote a printer that has no map instead of
   assuming the map is flat.
3. **Does the customer see which printer?** Rec: no. Show the achievable tolerance and
   price; keep the machine id internal.
4. **Tie-break when costs are within 5%.** Better achievable tolerance (rec) or
   queue availability (needs a queue model the app does not have).

## Target layout (project-3d-printer, branch dev1)

```
src/calibration/
  machines/types.ts          Machine = MslaMachine (discriminated on `process`); UniformityMap
  machines/registry.ts       loads printer-profile/1 JSON (the migrated profiles) + uniformity maps; validates
  process/ProcessModel.ts    interface: feasibility(machine, part, resin) / estimate(machine, part, fit)
  process/msla.ts            pitch (coarse axis), placement search, exposure compensation, XY budget
  select/selectMachine.ts    process-agnostic, ranks feasible machines, keeps every rejection reason
  select/__tests__/selectMachine.test.ts   the 5 spike cases + regression fixtures
src/quote/                   existing engine: swap the hard-coded printer for selectMachine(); front door stays thin
```

FDM later = add `"fdm"` to `Process`, plus `FdmMachine`, plus `process/fdm.ts`. The
`Record<Process, ProcessModel>` registry stops compiling until the model exists.
That was verified by widening the union in the spike: `TS2741: Property 'fdm' is missing`.

## Build sequence (each step ships green on its own)

1. `types.ts` + `ProcessModel.ts`. Types only; nothing else changes yet.
2. `msla.ts` ported from the spike, with unit tests on pitch, placement and compensation.
3. `registry.ts` reads `src/calibration/profiles/*.json`, plus a `uniformity/` folder; refuses a machine with no map.
4. `selectMachine.ts` + tests. Quote engine still single-printer.
5. Quote engine switches to `selectMachine()` behind a flag. Old vs new quotes are diffed on the last 50 jobs.
6. Flag on after you review the diff (customer-facing, so it's your verdict).

## Gotchas found by the spike

- **12K 10.3" panels have non-square 19×24 µm pixels.** Feasibility must use the coarse
  axis (or tolerance per axis). With AA off, even the 12K misses ±25 µm (0.5·24 + 15 = 27 µm).
- **Bad-corner compensation is global.** Mono LCD exposure is per layer, so lifting the
  weak cell to nominal over-cures everything else (+9.9 µm lateral at ×1.28). Big parts
  that cannot avoid the corner pay in both tolerance and time.
- **"No machine holds this" is a valid quote result.** Case D. The engine returns the
  nearest achievable tolerance (±45 µm on m8k-big) rather than silently picking the closest.
- Every constant (bleed 15 µm, lateral 40 µm/ln-dose, AA factor, U_OK 0.92, 3-px min
  feature) is a **calibration input**, not physics truth. Each one goes in a per-resin or per-machine
  file with a measured-on date.

## Definition of done

- All 5 spike cases plus a real-job regression set pass in CI; `tsc --strict` is clean.
- On the last 50 jobs, old vs new quotes are diffed and you have reviewed them; any job whose printer changed is explained.
- No printer without a measured uniformity map can be selected.
- Adding a 4th MSLA printer is one JSON profile and one map. No code change.
