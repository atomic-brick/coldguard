import { decide, query, restock, confirmRemoval } from "./coldguard.js";

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const WRITE = /\b(CREATE|MERGE|DELETE|DETACH|SET|REMOVE|DROP|LOAD|CALL)\b/i;

let db = null, bundle = null, seed = null, restocked = 0;    // 0 none, 1 reported leaving, 2 confirmed

const LABELS = {
  attack: "Stolen login: P4 sets U07 to 20 °C",
  ablation: "Same request, graph without contents edges",
  restock: "Inventory says the red cells left (not yet confirmed): 20 °C",
  confirm: "P5 confirms they left; lab manager P3 sets 12 °C",
};

const EXAMPLES = {
  "What does U07 hold?": "Q_CONTENTS",
  "P4's authority path to H1": "authority",
  "Routes around the gateway (C9)": "Q_BYPASS",
  "Every batch and its limit": "all",
};

async function boot() {
  try {
    [bundle, seed] = await Promise.all([
      fetch("data/bundle.json").then((r) => r.json()),
      fetch("fleet_seed.cypher").then((r) => r.text()),
    ]);
  } catch (e) {
    $("status").textContent = "Couldn't load the demo data: " + e.message;
    $("status").classList.add("err");
    return;
  }
  setupForm();
  if (new URLSearchParams(location.search).has("recorded")) return fallback(new Error("recorded view requested"));
  try {
    const relate = await import("./vendor/relate/relate.js");
    await relate.default({ module_or_path: new URL("./vendor/relate/relate_bg.wasm", import.meta.url) });
    window.__relate = relate;
    load();
  } catch (e) {
    fallback(e);
  }
}

function load() {
  const t0 = performance.now();
  db?.free?.();
  db = new window.__relate.RelateDb();
  db.executeScript(seed);
  restocked = 0;
  const n = query(db, "MATCH (n) RETURN count(n) AS n")[0].n;
  const r = query(db, "MATCH ()-[r]->() RETURN count(r) AS n")[0].n;
  $("status").textContent = `Relate ${bundle.relate_wasm} (WebAssembly) in this tab: ${n} nodes, ${r} relationships ` +
    `loaded in ${Math.round(performance.now() - t0)} ms. Scene time: Thu 10 Dec 2026, 07:30.`;
  $("versions").textContent = `relate-wasm ${bundle.relate_wasm}.`;
}

function setupForm() {
  for (const p of bundle.people)
    $("person").append(new Option(`${p.id}: ${p.name}`, p.id));
  for (const [id, u] of Object.entries(bundle.units))
    $("unit").append(new Option(`${id}: ${u.kind.replace(/_/g, " ")} at ${u.site}`, id));
  $("person").value = "P4"; $("unit").value = "U07";
  $("form").addEventListener("submit", (e) => { e.preventDefault(); send(); });
  document.querySelectorAll("[data-scene]").forEach((b) => b.addEventListener("click", () => scene(b.dataset.scene)));
  for (const [label, key] of Object.entries(EXAMPLES)) {
    const b = document.createElement("button");
    b.type = "button"; b.textContent = label;
    b.addEventListener("click", () => { $("cypher").value = example(key); runQuery(); });
    $("examples").append(b);
  }
  $("cypher").value = example("Q_CONTENTS");
  $("run").addEventListener("click", runQuery);
}

function example(key) {
  if (key === "authority")
    return bundle.queries.Q_AUTHORITY.replaceAll("$site", "'H1'").replaceAll("$person", "'P4'")
      .replaceAll("$op", "'set_setpoint'").replaceAll("$today", "'2026-12-10'");
  if (key === "all")
    return "MATCH (st:Store)-[:HAS_RACK]->(:Rack)-[:COOLS]->(u:Unit)-[:HOLDS]->(b:Batch)-[:OF]->(p:Product)\n" +
           "      -[:IN]->(:Category)-[:REQUIRES]->(q:Requirement)-[:APPLIES_IN]->(j:Jurisdiction)<-[:IN_COUNTRY]-(st)\n" +
           "RETURN st.id AS store, j.code AS country, u.id AS unit, b.id AS batch, p.name AS product, q.min_c AS min_c, q.max_c AS max_c,\n" +
           "       q.source AS source ORDER BY unit, batch";
  if (key === "Q_BYPASS") return bundle.queries.Q_BYPASS.replaceAll("$target", "'SUP-S2'");
  return bundle.queries.Q_CONTENTS.replaceAll("$unit", "'U07'");
}

function scene(name) {
  if (!db) return;
  if (name === "reset") { load(); $("result").hidden = true; $("timeline").innerHTML = ""; $("timeline").hidden = true; return; }
  $("person").value = "P4"; $("unit").value = "U07"; $("sp").value = 20;
  $("ablate").checked = name === "ablation";
  if (name === "confirm") {
    if (restocked !== 1) return show('<p class="status err">Restock U07 first: nothing is waiting to leave.</p>');
    try { confirmRemoval(db, bundle, "U07", "H1", "P5", bundle.scene_time); }
    catch (e) { return show(`<p class="status err">${esc(e.message)}</p>`); }
    restocked = 2;
    $("person").value = "P3"; $("sp").value = 12;
    return send("P5, with authority at H1 not through P3, confirms the red cells left. Lab manager P3 sets 12 °C.", LABELS.confirm);
  }
  if (name === "restock" && !restocked) {
    restock(db, bundle, "U07", ["B17"], bundle.restock, bundle.scene_time, "P3");
    restocked = 1;
  }
  if (name !== "restock" && restocked) load();
  send(name === "restock" ? "The inventory says U07's red cells moved out and 900 canned drinks moved in (reported " +
    "by P3). That would loosen U07's limits, so the red cells keep protecting it until a second person confirms." : null,
    LABELS[name]);
}

function send(note, label) {
  if (!db) return;
  const req = { person: $("person").value, unit: $("unit").value, setpoint_c: parseFloat($("sp").value),
                ablate: $("ablate").checked ? ["contents"] : [] };
  let d;
  try { d = decide(db, bundle, req); } catch (e) { return show(`<p class="status err">${esc(e.message)}</p>`); }
  show(render(req, d, recorded(req), note));
  if (label) addStep(label, d);
}

function addStep(label, d) {
  const li = document.createElement("li");
  li.innerHTML = `<span class="verdict v-${d.verdict}">${d.verdict}</span> <b>${esc(label)}</b> ` +
                 `<span class="muted">${esc(d.headline)}</span>`;
  $("timeline").append(li);
  $("timeline").hidden = false;
}

function recorded(req) {
  return Object.entries(bundle.recorded).find(([k, r]) =>
    r.person === req.person && r.unit === req.unit && r.setpoint_c === req.setpoint_c &&
    r.ablate.join() === req.ablate.join() &&
    (restocked === 1 ? k.startsWith("restocked") : restocked === 2 ? k.startsWith("confirmed") :
     !k.startsWith("restocked") && !k.startsWith("confirmed")))?.[1];
}

function path(p) {
  return `<div class="path">${p.map((n) => `<span class="node">${esc(n)}</span>`).join('<span class="arrow">→</span>')}</div>`;
}

function render(req, d, rec, note) {
  const who = bundle.people.find((p) => p.id === req.person);
  const rows = [...d.checks, ...d.findings].map((c) => `<tr><td>${c.id}</td><td><span class="o o-${c.outcome}">${c.outcome}</span></td>
    <td>${esc(bundle.check_names[c.id] || "")}: ${esc(c.reason)}${c.paths.map(path).join("")}</td></tr>`).join("");
  const [lo, hi] = d.allowed.setpoint_c || [];
  let core = "";
  if (rec) {
    const harm = (rec.time_to_harm || []).filter((h) => h.harm_min !== null);
    core = `<div class="core"><b>Python core (recorded):</b> ${rec.verdict}, ${esc(rec.headline)}` +
      (harm.length ? `<br>Thermal model: ${harm.map((h) => `${esc(h.batch)} ${esc(h.product)} leaves its limits after ` +
        `${h.leaves_band_min} min and is harmed after ${h.harm_min} min (EUR ${h.value_eur.toLocaleString("en")})`).join("; ")}` : "") +
      `</div>`;
  }
  return `${note ? `<p class="muted">${esc(note)}</p>` : ""}
    <p class="request">${esc(who ? who.name : req.person)} sets ${esc(req.unit)} to ${req.setpoint_c} °C
      ${req.ablate.length ? "(contents edges hidden)" : ""}</p>
    <span class="verdict v-${d.verdict}">${d.verdict}</span>
    <p class="headline">${esc(d.headline)}</p>
    ${lo !== undefined ? `<p class="muted">Allowed for what ${esc(req.unit)} holds now: ${lo}..${hi} °C</p>` : ""}
    <table class="checks">${rows}</table>${core}`;
}

function show(html) { $("result").innerHTML = html; $("result").hidden = false; }

function runQuery() {
  if (!db) return;
  const q = $("cypher").value;
  if (WRITE.test(q)) { $("qinfo").textContent = "Read queries only here."; return; }
  const t0 = performance.now();
  try {
    const rows = query(db, q);
    $("qinfo").textContent = `${rows.length} row(s), ${Math.round(performance.now() - t0)} ms`;
    if (!rows.length) { $("table").innerHTML = ""; return; }
    const cols = Object.keys(rows[0]);
    const cell = (v) => esc(Array.isArray(v) ? v.join(" → ") : v === null ? "" : typeof v === "object" ? JSON.stringify(v) : v);
    $("table").innerHTML = `<table><tr>${cols.map((c) => `<th>${esc(c)}</th>`).join("")}</tr>` +
      rows.slice(0, 200).map((r) => `<tr>${cols.map((c) => `<td>${cell(r[c])}</td>`).join("")}</tr>`).join("") + "</table>";
  } catch (e) {
    $("qinfo").textContent = e.message;
    $("table").innerHTML = "";
  }
}

function fallback(err) {
  $("status").textContent = "WebAssembly couldn't start in this browser, so the page shows verdicts recorded " +
    "from the Python core instead (" + err.message + ").";
  $("status").classList.add("err");
  document.querySelectorAll("form button, #run").forEach((b) => (b.disabled = true));
  const names = { attack_20: "Stolen login, U07 → 20 °C", attack_50: "Stolen login, U07 → 50 °C",
    ablation_20: "Same attack, contents edges hidden", lab_12: "Lab manager, U07 → 12 °C",
    restocked_12: "After restocking with drinks, U07 → 12 °C", restocked_20: "After restocking, U07 → 20 °C",
    confirmed_12: "After a second person confirms, U07 → 12 °C", confirmed_20: "After confirmation, U07 → 20 °C" };
  const html = Object.entries(bundle.recorded).map(([k, r]) =>
    `<h3>${esc(names[k] || k)}</h3>` + render({ person: r.person, unit: r.unit, setpoint_c: r.setpoint_c, ablate: r.ablate },
      r, r, null)).join("");
  show(`<div class="fallback">Recorded verdicts (Python core)</div>${html}`);
  document.querySelectorAll("[data-scene]").forEach((b) => (b.disabled = true));
}

boot();
