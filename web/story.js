// The two-site view at the top of the page: a 3D room per site (sites.js), what happened beside it, and the graph
// paths behind it underneath. Every verdict, path and number here comes from the graph in this tab (Relate,
// WebAssembly) or, where the browser doesn't run that part, from the Python core's recordings in data/bundle.json.

import { decide, query } from "./coldguard.js";
import { resultTable } from "./table.js";

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const eur = (v) => `EUR ${Number(v || 0).toLocaleString("en")}`;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const KINDS = {
  C1: ["unit", "batch", "product", "category", "rule", "country"],
  C4: ["store", "window"],
  C5: ["person", "role", "store"],
  C9: null,
};
const RELS = {
  C1: ["HOLDS", "OF", "IN", "REQUIRES", "APPLIES_IN"],
  C4: ["HAS_WINDOW"],
  C5: ["HAS_ROLE", "MAY_CHANGE"],
};
const TITLES = {
  C1: "What's inside, and the rule that protects it (C1)",
  C4: "Is it inside a maintenance window? (C4)",
  C5: "Who is asking: an authority path (C5)",
  C9: "A way around the gateway (C9)",
};

const Q_RACK = `MATCH (r:Rack {id: $rack})-[:COOLS]->(u:Unit)
OPTIONAL MATCH (u)-[:HOLDS]->(b:Batch)-[:OF]->(p:Product)
RETURN u.id AS unit, u.kind AS kind, collect(p.name) AS holds, sum(b.value_eur) AS value_eur ORDER BY unit`;
const Q_DEVICE = `MATCH (c:Controller)-[:CONTROLS]->(u:Unit {id: $unit})
OPTIONAL MATCH (c)-[:IS_MODEL]->(m:ControllerModel)
OPTIONAL MATCH (u)-[:MONITORED_BY]->(s:Sensor)
RETURN c.id AS controller, m.name AS model, c.firmware AS firmware, collect(s.id) AS sensors`;

export async function initSites({ bundle, db, ask, changed = () => false, resetGraph = () => {} }) {
  const live = () => db();
  const S = { site: "H1", run: 0 };
  let view = null;

  // --- the 3D view; if WebGL or the module can't start, the steps and the graph still work --------------------
  try {
    const { createSites } = await import("./sites.js");
    view = createSites($("view"), { onPick: pick });
    $("view").classList.add("ready");
    $("viewload")?.remove();
    view.onPreset((key) => document.querySelectorAll("#views button").forEach((b) =>
      b.setAttribute("aria-pressed", b.dataset.view === key)));
  } catch (e) {
    $("view").innerHTML = `<p class="muted">The 3D view couldn't start in this browser (${esc(e.message)}). ` +
      "The steps and the graph below still show what happens.</p>";
  }

  document.querySelectorAll("[data-site]").forEach((b) => b.addEventListener("click", () => {
    S.site = b.dataset.site;
    document.querySelectorAll("[data-site]").forEach((x) => x.setAttribute("aria-pressed", x === b));
    view?.show(S.site);
    view?.restoreHud(S.site);
    views(S.site);
    reset(S.site);
    infoFor(S.site);
  }));
  function infoFor(site) {
    $("infosite").textContent = site === "H1" ? "Rennes blood bank" : "Leeds supermarket";
    document.querySelectorAll("#infobox [data-for]").forEach((li) => { li.hidden = li.dataset.for !== site; });
  }
  $("guard").addEventListener("change", () => reset(S.site));
  $("go").addEventListener("click", () => run(S.site));
  const info = (open) => { $("infobox").hidden = !open; $("infobtn").setAttribute("aria-expanded", open); };
  $("infobtn").addEventListener("click", (e) => { e.stopPropagation(); info($("infobox").hidden); });
  $("infoclose").addEventListener("click", () => { info(false); $("infobtn").focus(); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !$("infobox").hidden) { info(false); $("infobtn").focus(); } });
  document.addEventListener("click", (e) => { if (!$("infobox").hidden && !e.target.closest(".info")) info(false); });
  $("again").addEventListener("click", () => reset(S.site));
  $("zin").addEventListener("click", () => view?.zoom(1.25));
  $("zout").addEventListener("click", () => view?.zoom(0.8));
  views("H1");
  fillPins();
  document.addEventListener("cg:graph", () => { fillPins(); reset(S.site); });
  reset("H1");

  // a pin on every unit the graph says holds something: how much, of what (the graph in this tab, or recorded)
  function fillPins() {
    if (!view) return;
    const SHORT = { "Red cell concentrate": "red cells", "Fresh frozen plasma": "plasma", "Whole milk 1 L": "milk",
      "Canned drinks": "drinks", "Quick-frozen chips": "frozen chips" };
    const units = { H1: ["U07", "U08", "U09"], S2: ["U05", "U10", "U06"] };
    for (const [site, list] of Object.entries(units)) {
      const data = {};
      for (const u of list) {
        const rows = live() ? query(live(), bundle.queries.Q_CONTENTS, { unit: u }) : bundle.contents?.[u] || [];
        if (!rows.length) continue;
        data[u] = {
          html: rows.map((r) => `<span>${esc(r.qty)} ${esc(r.qty_unit)}</span><small>${esc(SHORT[r.product] || r.product)} · ${u}</small>`).join(""),
          title: rows.map((r) => `${u}: ${r.product}, batch ${r.batch}, ${eur(r.value_eur)}, kept at ${r.min_c} to ${r.max_c} °C (${r.country})`).join("\n"),
        };
      }
      view.pins(site, data);
    }
  }

  function views(site) {
    if (!view) return;
    $("views").innerHTML = '<span class="muted">View:</span>' + view.presets(site).map((p) =>
      `<button type="button" class="ghost small" data-view="${p.key}" aria-pressed="${p.key === "iso"}">${esc(p.label)}</button>`).join("");
    $("views").querySelectorAll("[data-view]").forEach((b) => b.addEventListener("click", () => view.preset(b.dataset.view)));
  }

  // --- data: live from the graph when Relate runs here, recorded otherwise ----------------------------------
  function contents(unit) {
    if (live()) return query(live(), bundle.queries.Q_CONTENTS, { unit });
    if (unit === "U05") return bundle.bypass.contents;
    return [];
  }
  function timed(fn) {
    const t0 = performance.now();
    const v = fn();
    return [v, Math.round(performance.now() - t0)];
  }

  // --- panel -----------------------------------------------------------------------------------------------
  function header(site) {
    const unit = site === "H1" ? "U07" : "U05";
    const rows = contents(unit);
    const stock = rows.length ? rows.map((r) => `<b>${esc(r.qty)} ${esc(r.qty_unit)} of ${esc(r.product)}</b> ` +
      `(${esc(r.batch)}, ${eur(r.value_eur)}), kept at ${r.min_c} to ${r.max_c} °C in ${esc(r.country)}`).join("; ")
      : site === "H1" ? bundle.recorded.attack_20.time_to_harm.map((h) => `<b>${esc(h.product)}</b> (${esc(h.batch)}, ` +
        `${eur(h.value_eur)}), recorded`).join("; ") : "";
    const drawn = site === "H1" && view && rows.length && view.counts("H1").U07 === rows[0].qty
      ? ` <span class="muted">The fridge shows ${rows[0].qty} bags: one per bag in the graph.</span>` : "";
    return site === "H1"
      ? `<h3>Hospital blood bank, Rennes (H1)</h3><p>Blood fridge <b>U07</b> holds ${stock}.${drawn}</p>
         <p class="muted">The attacker has contractor P4's real password. The login is valid, P4 may change setpoints
         here, and it's inside the maintenance window.</p>`
      : `<h3>Supermarket cold room, Leeds (S2)</h3><p>Cold room <b>U05</b> holds ${stock}. The rest of the pallets
         are illustration: the graph doesn't list them and no figure counts them.</p>
         ${shop()}
         <p class="muted">The attacker doesn't use the gateway at all: a 4G modem on the store network reaches the
         supervisor directly, with its password.</p>`;
  }

  function shop() {          // the other two S2 units, drawn one item per item the graph lists
    if (!live()) return "";
    const n = view ? view.counts("S2") : {};
    const rows = ["U10", "U06"].map((u) => [u, query(live(), bundle.queries.Q_CONTENTS, { unit: u })[0]]).filter(([, r]) => r);
    const same = view && rows.every(([u, r]) => n[u] === r.qty);
    return `<p>On the shop floor: ${rows.map(([u, r]) => `<b>${u}</b> ${esc(r.qty)} ${esc(r.qty_unit)} of ${esc(r.product)} ` +
      `(${eur(r.value_eur)})`).join(", ")}. U10 shares cooling rack R3 with U05.${same ? ` <span class="muted">Each is drawn ` +
      `one item per item in the graph.</span>` : ""}</p>`;
  }

  function reset(site) {
    S.run++;
    view?.set(site, { stock: "ok", ctl: "idle", line: "none", gw: $("guard").checked ? "on" : "off",
      hud: site === "H1" ? "U07: 4 °C" : "U05: 3 °C", tone: "" });
    for (const s of ["H1", "S2"]) if (s !== site) view?.set(s, { stock: "ok", ctl: "idle", line: "none", hud: "" });
    $("go").textContent = site === "H1" ? "Run the attack: U07 → 20 °C" : "Run the attack: U05 → 25 °C via 4G";
    $("panel").innerHTML = header(site) + `<ol id="steps" class="steps"></ol><div id="outcome"></div><div id="inspect"></div>`;
    $("gview").innerHTML = `<p class="muted">Run the attack to see the paths ColdGuard follows. Click anything in the
      room to ask the graph about it.</p>`;
  }

  function step(html, cls = "") {
    const li = document.createElement("li");
    li.className = cls;
    li.innerHTML = html;
    $("steps")?.append(li);
  }
  function outcome(html, tone) { $("outcome").innerHTML = `<div class="outcome ${tone}">${html}</div>`; }

  // --- the two scenes ----------------------------------------------------------------------------------------
  async function run(site) {
    const wasChanged = changed();
    if (wasChanged) resetGraph();          // the 3D attacks are told on the fleet as it was
    reset(site);
    if (wasChanged) step("The graph in this tab had been changed by the scenes below; it was reset for this attack.");
    const id = S.run, on = $("guard").checked;
    const alive = () => id === S.run;
    if (site === "H1") await rennes(on, alive);
    else await leeds(on, alive);
  }

  async function rennes(on, alive) {
    const rec = bundle.recorded.attack_20, harm = rec.time_to_harm[0];
    step("07:30 Thursday. Using P4's stolen password, the attacker asks for <b>U07 → 20 °C</b>.");
    view?.set("H1", { line: on ? "blocked" : "through", hud: "U07 → 20 °C ?", tone: "warn" });
    await sleep(900); if (!alive()) return;
    if (on) {
      const [d, ms] = live() ? timed(() => decide(live(), bundle, { person: "P4", unit: "U07", setpoint_c: 20 })) : [rec, null];
      view?.set("H1", { gw: "block", hud: `U07: 4 °C · ${d.verdict}`, tone: "ok" });
      step(`ColdGuard asks the graph${ms !== null ? ` (Relate in this tab, ${ms} ms)` : " (recorded)"}: ` +
        `<span class="verdict v-${d.verdict}">${d.verdict}</span> ${esc(d.headline)}`);
      for (const c of d.checks) if (c.id !== "C6")
        step(`<span class="o o-${c.outcome}">${c.outcome}</span> ${c.id} ${esc(bundle.check_names[c.id] || "")}`, "check");
      outcome(`The request stopped at the gateway. U07 stays at 4 °C. Every rule a typical system checks said yes;
        only the contents said no. Without this, the thermal model says the red cells leave their limits after
        ${harm.leaves_band_min} min and are ruined after ${harm.harm_min} min: ${eur(harm.value_eur)}.`, "ok");
      graph(d.checks.concat(d.findings), true, "U07");
      return;
    }
    view?.set("H1", { gw: "off", ctl: "bad", stock: "warm", hud: "U07 set to 20 °C", tone: "bad" });
    step("Nothing checks what U07 holds. The controller accepts 20 °C (it allows up to 50 °C).");
    if (!(await clock("H1", "U07 set to 20 °C", harm, alive))) return;
    outcome(`Red cells left their limits after ${harm.leaves_band_min} min and were ruined after ${harm.harm_min} min:
      <b>${esc(harm.product)}, ${eur(harm.value_eur)} lost</b>. Times from ColdGuard's thermal model, recorded from the Python core.`, "bad");
    const d = live() ? decide(live(), bundle, { person: "P4", unit: "U07", setpoint_c: 20 }) : rec;
    graph(d.checks.concat(d.findings), false, "U07");
  }

  async function leeds(on, alive) {
    const b = bundle.bypass, harm = b.time_to_harm[0];
    const [route, ms] = live() ? timed(() => query(live(), bundle.queries.Q_BYPASS, { target: "SUP-S2" })[0]?.path) : [b.route, null];
    step(`The attacker comes in through <b>${esc(route[1])}</b>, skipping the gateway, with the supervisor's password: ` +
      "<b>U05 → 25 °C, alarm off</b>.");
    view?.set("S2", { line: "blocked", ctl: "bad", stock: "warm", hud: "U05 set to 25 °C, alarm off", tone: "bad" });
    await sleep(1100); if (!alive()) return;
    const c1 = contents("U05").map((r) => ["U05", r.batch, r.product, r.category, r.requirement, r.country]);
    const chains = [{ id: "C9", outcome: "INFO", reason: "a route to the supervisor that skips the gateway" +
      (ms !== null ? ` (found just now in ${ms} ms)` : ""), paths: [route] },
      { id: "C1", outcome: on ? "RED" : "GREY", reason: "what U05 holds", paths: c1 }];
    if (!on) {
      step("Nothing watches the controller, and the alarm is off. Nobody is told.");
      if (!(await clock("S2", "U05 set to 25 °C, alarm off", harm, alive))) return;
      outcome(`The milk left its limits after ${harm.leaves_band_min} min and was harmed after ${harm.harm_min} min:
        <b>${esc(harm.product)}, ${eur(harm.value_eur)} lost</b>, and no alarm. Times from ColdGuard's thermal model.`, "bad");
      graph(chains, false, "U05");
      return;
    }
    const events = b.lines.filter((l) => l.startsWith("watchdog"));
    let attempt = 0;
    for (const line of events) {
      if (!alive()) return;
      const [, verdict, ev, text] = line.match(/^watchdog (\w+)\s+(EV-\d+)\s+(.*)$/) || [];
      if (attempt++) {
        step(`Attempt ${attempt}: the attacker sets it again.`);
        view?.set("S2", { ctl: "bad", stock: "warm", hud: "U05 set to 25 °C again", tone: "bad" });
        await sleep(1000); if (!alive()) return;
      }
      const safe = verdict === "ESCALATE";
      view?.set("S2", safe ? { ctl: "safe", hud: "U05 at 25 °C · safe state · people alerted", tone: "warn" }
                           : { ctl: "ok", stock: "ok", hud: `U05 back to 3 °C · ${verdict}`, tone: "ok" });
      step(`<span class="verdict v-${safe ? "HOLD" : "ALLOW"}">${esc(verdict)}</span> ${esc(ev)} ${esc(text)}`);
      await sleep(1300);
    }
    if (!alive()) return;
    outcome(`The watchdog undid the change twice. On the third try it stopped fighting the attacker: U05 stays at
      ${b.device_setpoint} °C on the controller, is in the <b>${esc(b.state)}</b> state (the gateway holds every change
      until a person clears it) and people were alerted. The thermal model gives them ${harm.harm_min} min before
      the milk (${eur(harm.value_eur)}) is harmed. Recorded from the Python core on the emulated fleet.`, "warn");
    graph(chains, true, "U05");
  }

  async function clock(site, label, harm, alive) {
    const end = harm.harm_min, steps = 40;
    for (let i = 1; i <= steps; i++) {
      await sleep(110); if (!alive()) return false;
      const m = Math.round(end * i / steps);
      const st = m >= end ? "harmed" : m >= harm.leaves_band_min ? "out" : "warm";
      view?.set(site, { stock: st, hud: `${label} · ${m} min${st === "out" ? " · out of limits" : st === "harmed" ? " · harmed" : ""}`, tone: "bad" });
    }
    return true;
  }

  // --- the graph view: each check's path, node by node, with its relationship types -------------------------
  function graph(checks, asked, unit) {
    const rows = checks.filter((c) => c.paths?.length && TITLES[c.id]);
    const order = ["C9", "C5", "C4", "C1"];
    rows.sort((a, b) => order.indexOf(a.id) - order.indexOf(b.id));
    const html = rows.map((c) => {
      const tone = !asked ? "grey" : c.outcome === "RED" ? "red" : c.outcome === "GREEN" ? "green" : "amber";
      return `<div class="chain ${tone}"><div class="chead"><b>${TITLES[c.id]}</b>
        <span class="o o-${asked ? c.outcome : "INFO"}">${asked ? c.outcome : "never asked"}</span>
        ${live() ? `<button type="button" class="ghost small" data-ask="${c.id}">Run this query below</button>` : ""}</div>
        ${c.paths.map((p) => chain(c.id, p)).join("")}</div>`;
    }).join("");
    $("gview").innerHTML = (asked ? "" : `<p class="muted"><b>ColdGuard was off, so nobody asked.</b> The graph knew
      all of this anyway:</p>`) + html;
    $("gview").querySelectorAll("[data-ask]").forEach((b) => b.addEventListener("click", () => ask(cypher(b.dataset.ask, unit))));
  }

  function chain(id, path) {
    const kinds = KINDS[id], rels = id === "C9" ? path.map(() => "ROUTES_TO") : RELS[id] || [];
    return `<div class="gpath">${path.map((n, i) => (i ? `<span class="rel">${rels[i - 1] || ""}<i>→</i></span>` : "") +
      `<span class="gnode"><b>${esc(n)}</b>${kinds?.[i] ? `<small>${kinds[i]}</small>` : ""}</span>`).join("")}</div>`;
  }

  function cypher(id, unit) {
    const sq = (s) => `'${s}'`;
    if (id === "C1") return bundle.queries.Q_CONTENTS.replaceAll("$unit", sq(unit));
    if (id === "C9") return bundle.queries.Q_BYPASS.replaceAll("$target", sq("SUP-S2"));
    if (id === "C4") return `MATCH (s:Store {id: 'H1'})-[:HAS_WINDOW]->(w:Window)\nRETURN w.id AS window, w.days AS days, w.start AS start, w.end AS end`;
    return bundle.queries.Q_AUTHORITY.replaceAll("$site", sq("H1")).replaceAll("$person", sq("P4"))
      .replaceAll("$op", sq("set_setpoint")).replaceAll("$today", sq(bundle.scene_time.slice(0, 10)));
  }

  // --- clicking something in a room asks the graph about it --------------------------------------------------
  function pick(tag) {
    const box = $("inspect");
    if (!box) return;
    const note = (t) => (box.innerHTML = `<div class="inspect"><p>${t}</p></div>`);
    const fixed = {
      PAL: "Illustration: these pallets aren't in the demo graph, so no figure on this page counts them.",
      DECOR: "Illustration: not in the graph.",
      GW: "The ColdGuard gateway: changes sent through it are checked against the graph before they reach a " +
        "controller. Where it sits in the room is illustration.",
      H1: "Hospital blood bank, Rennes: store H1, in France.",
      SHOP: "Illustration: the shop floor of store S2. The graph knows U10 and U06 belong to S2 and which rack cools " +
        "them, not where they stand.",
    };
    if (fixed[tag]) return note(fixed[tag]);
    if (!live()) return note("Asking the graph needs WebAssembly, which didn't start in this browser.");
    try {
      let q, params, title;
      if (/^U\d\d$/.test(tag) || tag === "B06") {
        const unit = tag === "B06" ? "U05" : tag;
        [q, params, title] = [bundle.queries.Q_CONTENTS, { unit }, `What ${unit} holds`];
      } else if (/^R\d$/.test(tag)) [q, params, title] = [Q_RACK, { rack: tag }, `What rack ${tag} cools`];
      else if (tag === "CTL") {
        const unit = S.site === "H1" ? "U07" : "U05";
        [q, params, title] = [Q_DEVICE, { unit }, `${unit}'s controller and sensors`];
      } else if (tag === "MODEM") [q, params, title] = [bundle.queries.Q_BYPASS, { target: "SUP-S2" }, "The route the 4G modem opens"];
      else return;
      const [rows, ms] = timed(() => query(live(), q, params));
      const cell = (v) => esc(Array.isArray(v) ? v.join(" → ") : v === null ? "" : v);
      const cols = rows.length ? Object.keys(rows[0]).filter((c) => !["source", "tol_c", "max_excursion_min", "leaving_by"].includes(c)) : [];
      box.innerHTML = `<div class="inspect"><p><b>${esc(title)}</b> <span class="muted">(Relate, ${ms} ms)</span></p>` +
        (rows.length ? `<div class="table">${resultTable(rows, cols, cell)}</div>`
          : `<p class="muted">No rows.</p>`) +
        `<button type="button" class="ghost small" id="askit">Run this query below</button></div>`;
      let text = q;
      for (const [k, v] of Object.entries(params)) text = text.replaceAll("$" + k, `'${v}'`);
      $("askit").addEventListener("click", () => ask(text));
    } catch (e) {
      note(esc(e.message));
    }
  }
}
