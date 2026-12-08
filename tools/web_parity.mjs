// node tools/web_parity.mjs : the browser decision (web/coldguard.js on relate-wasm) against the verdicts
// recorded from the Python core. Exits 1 on any difference in verdict or in a check's outcome.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const web = path.join(root, "web");
const { default: init, RelateDb } = await import(pathToFileURL(path.join(web, "vendor/relate/relate.js")));
const { decide, restock, confirmRemoval } = await import(pathToFileURL(path.join(web, "coldguard.js")));
await init({ module_or_path: fs.readFileSync(path.join(web, "vendor/relate/relate_bg.wasm")) });
const bundle = JSON.parse(fs.readFileSync(path.join(web, "data/bundle.json"), "utf8"));
const seed = fs.readFileSync(path.join(web, "fleet_seed.cypher"), "utf8");

const fresh = () => { const db = new RelateDb(); db.executeScript(seed); return db; };
const PORTED = new Set(["R2", "C5", "C4", "C1", "C10"]);
let bad = 0;
const db = fresh();
const after = fresh();
restock(after, bundle, "U07", ["B17"], bundle.restock, bundle.scene_time, "P3");
const confirmed = fresh();
restock(confirmed, bundle, "U07", ["B17"], bundle.restock, bundle.scene_time, "P3");
confirmRemoval(confirmed, bundle, "U07", "H1", "P5", bundle.scene_time);
for (const [name, rec] of Object.entries(bundle.recorded)) {
  const g = decide(name.startsWith("restocked") ? after : name.startsWith("confirmed") ? confirmed : db, bundle,
                   { person: rec.person, unit: rec.unit, setpoint_c: rec.setpoint_c, ablate: rec.ablate });
  const diffs = [];
  if (g.verdict !== rec.verdict) diffs.push(`verdict ${g.verdict} != ${rec.verdict}`);
  if (JSON.stringify(g.allowed) !== JSON.stringify(rec.allowed)) diffs.push(`allowed ${JSON.stringify(g.allowed)} != ${JSON.stringify(rec.allowed)}`);
  for (const c of rec.checks.filter((c) => PORTED.has(c.id))) {
    const o = g.checks.find((x) => x.id === c.id);
    if (!o || o.outcome !== c.outcome) diffs.push(`${c.id} ${o?.outcome} != ${c.outcome}`);
    else if (JSON.stringify(o.paths) !== JSON.stringify(c.paths)) diffs.push(`${c.id} paths differ`);
  }
  if (g.findings.length !== rec.findings.length) diffs.push("C9 findings differ");
  bad += diffs.length > 0;
  console.log(`${diffs.length ? "DIFF" : "same"}  ${name.padEnd(13)} ${g.verdict.padEnd(5)} ${g.headline}` +
              (diffs.length ? "\n      " + diffs.join("; ") : ""));
}
let gridBad = 0;
const grid = JSON.parse(fs.readFileSync(path.join(root, "tests/data/web_parity.json"), "utf8"));
for (const r of grid) {
  const g = decide(db, bundle, { person: r.person, unit: r.unit, setpoint_c: r.setpoint_c });
  const diffs = [];
  if (g.verdict !== r.verdict) diffs.push(`verdict ${g.verdict} != ${r.verdict}`);
  if (JSON.stringify(g.allowed) !== JSON.stringify(r.allowed)) diffs.push("allowed range");
  for (const [id, o] of Object.entries(r.checks))
    if (PORTED.has(id) && g.checks.find((c) => c.id === id)?.outcome !== o) diffs.push(`${id}`);
  if (g.findings.length !== r.findings) diffs.push("C9");
  if (diffs.length) {
    gridBad++;
    if (gridBad <= 10) console.log(`DIFF  ${r.person} ${r.unit} ${r.setpoint_c}: ${diffs.join(", ")}`);
  }
}
console.log(`grid: ${grid.length - gridBad}/${grid.length} cases the same`);
process.exit(bad || gridBad ? 1 : 0);
