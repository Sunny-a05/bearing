// select-spike.ts: design spike for the multi-printer quote engine.
// Lives in scratch until Khan OKs PLAN.md; NOT written to src/.
// Run: node --experimental-strip-types select-spike.ts   |   tsc --noEmit --strict
// (Adding Node's ambient types, @types/node, is deliberately avoided: the core stays runtime-agnostic.)
declare const process: { exitCode?: number };
declare const console: { log(...a: unknown[]): void };

// ---------- machines: a discriminated union, so adding FDM is additive ----------
type Process = "msla"; // later: "msla" | "fdm". The Record below then refuses to compile until fdm has a model.

interface UniformityMap {            // measured with a UV meter: relative irradiance, 1.0 = nominal
  cols: number; rows: number; cells: number[][]; // cells[row][col], row 0 = front
}
interface MslaMachine {
  process: "msla"; id: string;
  resolutionPx: [number, number]; displayMm: [number, number]; buildZmm: number;
  layerOptionsMm: number[]; exposureS: number; layerOverheadS: number;
  bottomLayers: number; bottomExposureS: number;
  rateEurH: number; setupEur: number;
  antiAliasing: boolean; uniformity: UniformityMap;
}
type Machine = MslaMachine;

interface Resin { id: string; bleedUm: number; lateralUmPerLnDose: number }
interface PartRequest {
  id: string; footprintMm: [number, number]; heightMm: number;
  tolXyUm: number; tolZUm: number; minFeatureUm: number;
}
interface Feasible { ok: true; layerMm: number; achievableXyUm: number; exposureScale: number; notes: string[] }
interface Infeasible { ok: false; reasons: string[]; achievableXyUm?: number }
interface Estimate { hours: number; costEur: number }

interface ProcessModel<M extends Machine> {
  feasibility(m: M, p: PartRequest, r: Resin): Feasible | Infeasible;
  estimate(m: M, p: PartRequest, f: Feasible): Estimate;
}

// ---------- MSLA physics (first-order; every constant is a calibration input) ----------
const U_OK = 0.92;   // below this the weakest covered cell under-cures and we compensate
const pitchUm = (m: MslaMachine): number =>
  Math.max(m.displayMm[0] / m.resolutionPx[0], m.displayMm[1] / m.resolutionPx[1]) * 1000;

function bestPlacement(m: MslaMachine, fp: [number, number]): { minU: number; at: [number, number] } | null {
  const [W, D] = m.displayMm, u = m.uniformity, step = 5;
  let best: { minU: number; at: [number, number] } | null = null;
  for (const [w, d] of [fp, [fp[1], fp[0]] as [number, number]]) {       // allow 90° rotation
    if (w > W || d > D) continue;
    for (let x = 0; x + w <= W + 1e-9; x += step) for (let y = 0; y + d <= D + 1e-9; y += step) {
      const c0 = Math.floor((x / W) * u.cols), c1 = Math.min(u.cols - 1, Math.floor(((x + w) / W) * u.cols - 1e-9));
      const r0 = Math.floor((y / D) * u.rows), r1 = Math.min(u.rows - 1, Math.floor(((y + d) / D) * u.rows - 1e-9));
      let minU = Infinity;
      for (let r = r0; r <= r1; r++) for (let c = c0; c <= c1; c++) minU = Math.min(minU, u.cells[r][c]);
      if (!best || minU > best.minU) best = { minU, at: [x, y] };
    }
  }
  return best;
}

const msla: ProcessModel<MslaMachine> = {
  feasibility(m, p, r) {
    const reasons: string[] = [], notes: string[] = [];
    if (p.heightMm > m.buildZmm) reasons.push(`height ${p.heightMm} mm > build Z ${m.buildZmm} mm`);
    const place = bestPlacement(m, p.footprintMm);
    if (!place) reasons.push(`footprint ${p.footprintMm.join("x")} mm does not fit ${m.displayMm.join("x")} mm`);
    const pitch = pitchUm(m);
    if (p.minFeatureUm < 3 * pitch) reasons.push(`min feature ${p.minFeatureUm} um < 3 px (${(3 * pitch).toFixed(0)} um)`);
    const layer = m.layerOptionsMm.filter((l) => l * 1000 <= 2 * p.tolZUm).sort((a, b) => b - a)[0];
    if (layer === undefined) reasons.push(`no layer height <= 2x z-tol (${2 * p.tolZUm} um)`);
    if (reasons.length || !place) return { ok: false, reasons };
    const scale = place.minU >= U_OK ? 1 : 1 / place.minU;
    if (scale > 1) notes.push(`placement must touch a weak cell (u=${place.minU}): exposure x${scale.toFixed(2)}`);
    const quant = (m.antiAliasing ? 0.25 : 0.5) * pitch;
    const xy = quant + r.bleedUm + r.lateralUmPerLnDose * Math.log(scale);
    if (xy > p.tolXyUm) return { ok: false, achievableXyUm: xy, reasons: [`achievable XY +/-${xy.toFixed(1)} um > requested +/-${p.tolXyUm} um`, ...notes] };
    notes.push(`layer ${layer} mm, pitch ${pitch.toFixed(1)} um, placed at (${place.at.join(", ")}) mm`);
    return { ok: true, layerMm: layer!, achievableXyUm: +xy.toFixed(1), exposureScale: +scale.toFixed(3), notes };
  },
  estimate(m, p, f) {
    const layers = Math.ceil(p.heightMm / f.layerMm);
    const secs = m.bottomLayers * (m.bottomExposureS + m.layerOverheadS)
      + (layers - m.bottomLayers) * (m.exposureS * f.exposureScale + m.layerOverheadS);
    const hours = secs / 3600;
    return { hours: +hours.toFixed(2), costEur: +(hours * m.rateEurH + m.setupEur).toFixed(2) };
  },
};

// The process registry. Record<Process, ...> is the "don't paint us into a corner" seam:
// widening Process to include "fdm" is a compile error here until an FDM model exists.
const MODELS: { [P in Process]: ProcessModel<Extract<Machine, { process: P }>> } = { msla };

// ---------- selection: process-agnostic, explainable ----------
interface Choice { machine: string; est: Estimate; fit: Feasible }
interface Selection { pick: Choice | null; ranked: Choice[]; rejected: { machine: string; reasons: string[]; achievableXyUm?: number }[] }

function selectMachine(machines: Machine[], p: PartRequest, r: Resin): Selection {
  const ranked: Choice[] = [], rejected: Selection["rejected"] = [];
  for (const m of machines) {
    const model = MODELS[m.process];
    const fit = model.feasibility(m, p, r);
    if (!fit.ok) { rejected.push({ machine: m.id, reasons: fit.reasons, achievableXyUm: fit.achievableXyUm }); continue; }
    ranked.push({ machine: m.id, est: model.estimate(m, p, fit), fit });
  }
  ranked.sort((a, b) => a.est.costEur - b.est.costEur || a.fit.achievableXyUm - b.fit.achievableXyUm);
  return { pick: ranked[0] ?? null, ranked, rejected };
}

// ---------- fixtures: the shop as described ----------
const flat = (cols: number, rows: number, v = 0.97): UniformityMap =>
  ({ cols, rows, cells: Array.from({ length: rows }, () => Array(cols).fill(v)) });
const badCorner = flat(6, 4);
badCorner.cells[3][5] = 0.78; badCorner.cells[3][4] = 0.86; badCorner.cells[2][5] = 0.88;

const base = { process: "msla" as const, bottomLayers: 6, bottomExposureS: 30, setupEur: 8, antiAliasing: false };
const SHOP: Machine[] = [
  { ...base, id: "m4k", resolutionPx: [3840, 2400], displayMm: [134.4, 84], buildZmm: 130,
    layerOptionsMm: [0.03, 0.05, 0.1], exposureS: 2.2, layerOverheadS: 6.2, rateEurH: 4.2, uniformity: flat(4, 3, 0.96) },
  // 10.3" "12K" panels have NON-SQUARE 19x24 um pixels: pitchUm() takes the coarse axis.
  // With AA off this machine cannot hold +/-25 um either (0.5*24 + 15 = 27 um).
  { ...base, id: "m12k", antiAliasing: true, resolutionPx: [11520, 5120], displayMm: [218.88, 122.88], buildZmm: 250,
    layerOptionsMm: [0.02, 0.03, 0.05, 0.1], exposureS: 2.6, layerOverheadS: 7.0, rateEurH: 7.8, uniformity: flat(6, 4, 0.95) },
  { ...base, id: "m8k-big", resolutionPx: [7680, 4320], displayMm: [298.08, 165.6], buildZmm: 300,
    layerOptionsMm: [0.05, 0.1], exposureS: 2.4, layerOverheadS: 8.5, rateEurH: 6.1, uniformity: badCorner },
];
const RESIN: Resin = { id: "grey-abs", bleedUm: 15, lateralUmPerLnDose: 40 };

const CASES: [PartRequest, string | null][] = [
  [{ id: "A bracket +/-50", footprintMm: [40, 30], heightMm: 30, tolXyUm: 50, tolZUm: 50, minFeatureUm: 400 }, "m4k"],
  [{ id: "B crown +/-25", footprintMm: [12, 10], heightMm: 9, tolXyUm: 25, tolZUm: 25, minFeatureUm: 150 }, "m12k"],
  [{ id: "C housing 250x140 +/-60", footprintMm: [250, 140], heightMm: 120, tolXyUm: 60, tolZUm: 50, minFeatureUm: 800 }, "m8k-big"],
  [{ id: "D housing 250x140 +/-40", footprintMm: [250, 140], heightMm: 120, tolXyUm: 40, tolZUm: 50, minFeatureUm: 800 }, null],
  [{ id: "E tray 150x100 +/-50", footprintMm: [150, 100], heightMm: 40, tolXyUm: 50, tolZUm: 50, minFeatureUm: 600 }, "m8k-big"],
];

let pass = 0;
for (const [part, want] of CASES) {
  const s = selectMachine(SHOP, part, RESIN);
  const got = s.pick?.machine ?? null, ok = got === want;
  pass += ok ? 1 : 0;
  console.log(`${ok ? "PASS" : "FAIL"} ${part.id}: pick=${got ?? "NONE"} (want ${want ?? "NONE"})`);
  for (const c of s.ranked) console.log(`   ok  ${c.machine.padEnd(8)} ${c.est.costEur.toFixed(2).padStart(7)} EUR ${c.est.hours.toFixed(2)} h  xy+/-${c.fit.achievableXyUm}um  ${c.fit.notes.join("; ")}`);
  for (const r of s.rejected) console.log(`   no  ${r.machine.padEnd(8)} ${r.reasons.join("; ")}`);
  if (!s.pick) {
    const near = s.rejected.filter((r) => r.achievableXyUm !== undefined)
      .sort((a, b) => a.achievableXyUm! - b.achievableXyUm!)[0];
    console.log("   -> no machine holds this. Say so on the quote; offer: "
      + (near ? `relax XY to +/-${Math.ceil(near.achievableXyUm!)} um on ${near.machine}, or ` : "")
      + "split the part.");
  }
}
console.log(`\n${pass}/${CASES.length} cases as expected`);
if (pass !== CASES.length) process.exitCode = 1;
