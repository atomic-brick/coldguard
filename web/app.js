import { decide, query, restock, confirmRemoval } from "./coldguard.js";
import { initSites } from "./story.js";
import { resultTable } from "./table.js";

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
  try {
    if (new URLSearchParams(location.search).has("recorded")) throw new Error("recorded view requested");
    const relate = await import("./vendor/relate/relate.js");
    await relate.default({ module_or_path: new URL("./vendor/relate/relate_bg.wasm", import.meta.url) });
    window.__relate = relate;
    load();
  } catch (e) {
    fallback(e);
  }
  initSites({ bundle, db: () => db, changed: () => restocked > 0, resetGraph: () => scene("reset"), ask: (q) => {
    $("cypher").value = q;
    runQuery();
    $("cypher").scrollIntoView({ behavior: "smooth", block: "center" });
  } });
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
  graphChanged();
  explore();
}

function setupForm() {
  for (const p of bundle.people)
    $("person").append(new Option(`${p.id}: ${p.name}`, p.id));
  for (const [id, u] of Object.entries(bundle.units))
    $("unit").append(new Option(`${id}: ${u.kind.replace(/_/g, " ")} at ${u.site}`, id));
  for (const [id, u] of Object.entries(bundle.units))
    $("xunit").append(new Option(`${id}: ${u.kind.replace(/_/g, " ")} at ${u.site}`, id));
  $("xunit").value = "U07";
  $("xunit").addEventListener("change", explore);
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

// The scenes below change the graph in this tab; say so wherever its answers show, and let the 3D view refresh.
const CHANGES = {
  1: "U07's red cells were reported moved out and 900 canned drinks moved in (not yet confirmed).",
  2: "U07's red cells were confirmed gone by a second person; U07 now holds 900 canned drinks.",
};
function graphChanged() {
  document.querySelectorAll(".graphnote").forEach((el) => {
    el.hidden = !restocked;
    el.innerHTML = restocked ? `<b>The graph in this tab has been changed by the scenes below.</b> ${CHANGES[restocked]}
      Answers now reflect that. <button type="button" class="ghost small" data-reset>Reset the graph</button>` : "";
  });
  document.dispatchEvent(new CustomEvent("cg:graph", { detail: { changed: restocked } }));
}
document.addEventListener("click", (e) => { if (e.target.closest("[data-reset]")) scene("reset"); });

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
    graphChanged();
    $("person").value = "P3"; $("sp").value = 12;
    return send("P5, with authority at H1 not through P3, confirms the red cells left. Lab manager P3 sets 12 °C.", LABELS.confirm);
  }
  if (name === "restock" && !restocked) {
    restock(db, bundle, "U07", ["B17"], bundle.restock, bundle.scene_time, "P3");
    restocked = 1;
    graphChanged();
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
  if (!Number.isFinite(req.setpoint_c)) return show('<p class="status err">Enter a setpoint in °C (a number).</p>');
  let d;
  try { d = decide(db, bundle, req); } catch (e) { return show(`<p class="status err">${esc(e.message)}</p>`); }
  show(render(req, d, recorded(req), note));
  if (label) addStep(label, d);
  explore();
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
    $("table").innerHTML = resultTable(rows.slice(0, 200), cols, cell);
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
  $("cards").innerHTML = '<p class="muted">The blast-radius cards need WebAssembly, which didn\'t start here.</p>';
}

// Blast radius: read queries around one unit, on the graph in this tab.
const sq = (s) => `'${String(s).replace(/['\\]/g, "\\$&")}'`;
const today = () => bundle.scene_time.slice(0, 10);
const eur = (v) => `EUR ${Number(v || 0).toLocaleString("en")}`;
const range = (lo, hi) => lo === null || lo === undefined ? `at most ${hi} °C`
  : hi === null || hi === undefined ? `at least ${lo} °C` : `${lo} to ${hi} °C`;

const XQ = {
  contents: (u) => bundle.queries.Q_CONTENTS.replaceAll("$unit", sq(u)),
  rack: (u) => `MATCH (:Store)-[:HAS_RACK]->(r:Rack)-[:COOLS]->(u:Unit {id: ${sq(u)}})
MATCH (r)-[:COOLS]->(m:Unit) WHERE m.id <> u.id
OPTIONAL MATCH (m)-[:HOLDS]->(b:Batch)-[:OF]->(p:Product)
RETURN r.id AS rack, m.id AS unit, m.kind AS kind, collect(p.name) AS holds, sum(b.value_eur) AS value_eur
ORDER BY unit`,
  authority: (u, person) => bundle.queries.Q_AUTHORITY.replaceAll("$site", sq(bundle.units[u].site))
    .replaceAll("$person", sq(person)).replaceAll("$op", "'set_setpoint'").replaceAll("$today", sq(today())),
  window: (u) => `MATCH (s:Store {id: ${sq(bundle.units[u].site)}})-[:HAS_WINDOW]->(w:Window)
RETURN w.id AS window, w.days AS days, w.start AS start, w.end AS end`,
  device: (u) => `MATCH (c:Controller)-[:CONTROLS]->(u:Unit {id: ${sq(u)}})
OPTIONAL MATCH (c)-[:IS_MODEL]->(m:ControllerModel)
OPTIONAL MATCH (sup:Supervisor)-[:MANAGES]->(c)
OPTIONAL MATCH (u)-[:MONITORED_BY]->(s:Sensor)
RETURN c.id AS controller, m.name AS model, c.firmware AS firmware, sup.id AS supervisor,
       sup.default_creds AS default_creds, sup.internet_exposed AS internet_exposed, collect(s.id) AS sensors`,
  bypass: (net) => bundle.queries.Q_BYPASS.replaceAll("$target", sq(net)),
};

let shown = [];

function card(title, items, foot, q) {
  shown.push(q);
  return `<div class="card"><h3>${title}</h3><ul>${items}</ul>${foot ? `<p class="foot">${foot}</p>` : ""}
    <button type="button" class="ghost small" data-q="${shown.length - 1}">Show the query</button></div>`;
}

function explore() {
  if (!db) return;
  const unit = $("xunit").value;
  shown = [];
  let html = "";
  try {
    const rows = query(db, XQ.contents(unit));
    const value = new Map(rows.map((r) => [r.batch, r.value_eur || 0]));
    const total = [...value.values()].reduce((a, b) => a + b, 0);
    html += card("Inside it (C1)", rows.length ? rows.map((r) => `<li><b>${esc(r.product)}</b>, ${esc(r.batch)}: ` +
        `${esc(r.qty)} ${esc(r.qty_unit)}, ${eur(r.value_eur)}<br><span class="muted">${esc(r.country)} rule ` +
        `${esc(r.requirement)}: ${range(r.min_c, r.max_c)}${r.leaving_by ? `; reported leaving by ${esc(r.leaving_by)}` : ""}` +
        `</span></li>`).join("") : `<li class="muted">No stock with a temperature rule.</li>`,
      total ? `${eur(total)} of stock depends on this unit` : "", XQ.contents(unit));

    const mates = query(db, XQ.rack(unit));
    html += card(mates.length ? `Shares rack ${esc(mates[0].rack)} with (C2)` : "Its rack (C2)", mates.length ? mates.map((r) =>
        `<li><b>${esc(r.unit)}</b> ${esc(String(r.kind).replace(/_/g, " "))}: ${esc(r.holds.join(", ") || "empty")}` +
        `${r.value_eur ? `, ${eur(r.value_eur)}` : ""}</li>`).join("") : `<li class="muted">No other unit on its rack.</li>`,
      mates.length ? "C2 checks these before a defrost here" : "", XQ.rack(unit));

    const who = bundle.people.map((p) => ({ p, path: query(db, XQ.authority(unit, p.id))[0]?.path })).filter((x) => x.path);
    const win = query(db, XQ.window(unit))[0];
    html += card("Who may change its setpoint today (C5)", who.length ? who.map((x) =>
        `<li><b>${esc(x.p.id)}</b> ${esc(x.p.name)}${path(x.path)}</li>`).join("") : `<li class="muted">Nobody.</li>`,
      `${who.length} of ${bundle.people.length} people and agents` + (win ? `<br><span class="muted">Maintenance window ` +
        `${esc(win.window)}: ${esc([].concat(win.days).join(", "))} ${esc(win.start)}–${esc(win.end)} (C4)</span>` : ""),
      XQ.authority(unit, who[0]?.p.id ?? "P4"));

    const d = query(db, XQ.device(unit))[0] || {};
    const route = d.supervisor ? query(db, XQ.bypass(d.supervisor))[0]?.path : null;
    const flags = [d.internet_exposed && "internet-exposed", d.default_creds && "default credentials"].filter(Boolean);
    const sup = d.supervisor ? `<li>Supervisor <b>${esc(d.supervisor)}</b>` +
      `${flags.length ? `: ${flags.join(", ")} (C8 triage)` : ""}</li>` : "";
    html += card("Controller, sensor and network", `<li>Controller <b>${esc(d.controller ?? "?")}</b>, ` +
        `${esc(d.model ?? "")}, firmware ${esc(d.firmware ?? "?")}</li>${sup}` +
        (d.sensors?.length ? `<li>Independent sensor <b>${esc(d.sensors.join(", "))}</b>: the watchdog cross-checks ` +
          `the controller's reading</li>` : `<li><b>No independent sensor</b>: a controller that lies about its ` +
          `temperature can't be cross-checked</li>`) +
        (route ? `<li><b>A route skips the gateway (C9)</b>${path(route)}</li>`
               : d.supervisor ? `<li>Every route from the internet to it passes a ColdGuard gateway (C9)</li>` : ""),
      "", d.supervisor ? XQ.bypass(d.supervisor) : XQ.device(unit));
  } catch (e) {
    html = `<p class="status err">${esc(e.message)}</p>`;
  }
  $("cards").innerHTML = html;
  $("cards").querySelectorAll("[data-q]").forEach((b) => b.addEventListener("click", () => {
    $("cypher").value = shown[b.dataset.q];
    runQuery();
    $("cypher").scrollIntoView({ behavior: "smooth", block: "center" });
  }));
}

boot();
