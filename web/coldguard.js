// ColdGuard's setpoint decision, in the browser, on Relate's WebAssembly build.
// It runs the decision core's own Cypher (exported into data/bundle.json by tools/build_web.py) and ports
// the rules that decide a setpoint change: R2 controller range, C5 authority path, C4 maintenance window,
// C10 safe state, C1 allowed range from the unit's contents, and the C9 bypass finding.
// Not ported: the thermal model (time to harm, transient effects) and C6, which needs change history.
// Those come from the full Python core, recorded in the bundle.

export const OP = "set_setpoint";

export function query(db, cypher, params = {}) {
  const res = JSON.parse(db.execute(cypher, JSON.stringify(params)));
  if (res.error) throw new Error(res.error.message || JSON.stringify(res.error));
  return res.rows;
}

const fmt = (x) => String(Math.round(x * 10) / 10);

function allowedSetpoints(limits, model, diff) {            // harm.allowed_setpoints
  let lo = model.setpoint_min, hi = model.setpoint_max - 0.5;
  for (const l of limits) {
    if (l.min_c !== null && l.min_c !== undefined) lo = Math.max(lo, l.min_c + diff / 2);
    if (l.max_c !== null && l.max_c !== undefined) hi = Math.min(hi, l.max_c - diff / 2);
  }
  return [Math.round(lo * 10) / 10, Math.round(hi * 10) / 10];
}

function check(id, outcome, reason, paths = []) {
  return { id, outcome, reason, paths };
}

export function decide(db, bundle, { person, unit, setpoint_c, ablate = [] }) {
  const Q = bundle.queries;
  const today = bundle.scene_time.slice(0, 10);
  const d = { verdict: "ALLOW", checks: [], findings: [], allowed: {} };
  const name = (c) => `${c.id} ${bundle.check_names[c.id] || ""}: ${c.reason}`;
  const finish = () => {
    const out = new Set(d.checks.map((c) => c.outcome));
    d.verdict = out.has("RED") ? "BLOCK" : out.has("AMBER") ? "HOLD" : "ALLOW";
    const first = d.checks.find((c) => c.outcome === "RED") || d.checks.find((c) => c.outcome === "AMBER");
    d.headline = first ? name(first) : "all checks passed";
    return d;
  };

  const found = query(db, Q.Q_UNIT, { unit });
  if (!found.length) {
    d.checks.push(check("R2", "AMBER", `unit ${unit} is not in the graph`));
    return finish();
  }
  const u = found[0], site = u.site;
  const model = bundle.models[u.model];
  const sup = query(db, Q.Q_SITE_MODEL, { site });

  // R2: field ranges (the operation is on both models' allow-lists)
  if (typeof setpoint_c !== "number" || !Number.isFinite(setpoint_c)) {
    d.checks.push(check("R2", "RED", `setpoint_c=${setpoint_c} is not a finite number`));
    return finish();
  }
  if (setpoint_c >= model.setpoint_max) {
    d.checks.push(check("R2", "RED", `setpoint ${fmt(setpoint_c)}°C is at the controller's own ceiling ` +
      `(${fmt(model.setpoint_max)}°C for ${u.model})`));
  } else if (setpoint_c < model.setpoint_min) {
    d.checks.push(check("R2", "RED", `setpoint ${fmt(setpoint_c)}°C is below the controller's range`));
  } else {
    d.checks.push(check("R2", "GREEN", `${OP} is allowed for ${u.model}; fields in range`));
  }

  // C5: an authority path from the person (or agent) to the store, for this operation
  if (!ablate.includes("authority")) {
    const p = query(db, Q.Q_AUTHORITY, { site, person, op: OP, today });
    if (p.length) d.checks.push(check("C5", "GREEN", "valid authority path", [p[0].path]));
    else {
      const ag = query(db, Q.Q_AGENT, { agent: person });
      const why = ag.length ? `agent ${person} acts for ${ag[0].person}, who has no authority path to ${OP} at ${site}`
                            : `${person} has no authority path to ${OP} at ${site}`;
      d.checks.push(check("C5", "RED", why));
    }
  }

  // C4: maintenance window at scene time
  if (!ablate.includes("window")) {
    const [y, m, dd] = today.split("-").map(Number);
    const day = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"][new Date(Date.UTC(y, m - 1, dd)).getUTCDay()];
    const hhmm = bundle.scene_time.slice(11, 16);
    // a window whose end is before its start runs past midnight; its days are the days it starts on (in_window)
    const prev = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"][(new Date(Date.UTC(y, m - 1, dd)).getUTCDay() + 6) % 7];
    const inside = (w) => w.start <= w.end ? w.days.includes(day) && w.start <= hhmm && hhmm < w.end
      : (w.days.includes(day) && hhmm >= w.start) || (w.days.includes(prev) && hhmm < w.end);
    const w = query(db, Q.Q_WINDOWS, { site }).find(inside);
    d.checks.push(w ? check("C4", "GREEN", `inside maintenance window ${w.id}`, [[site, w.id]])
                    : check("C4", "AMBER", `${day} ${hhmm} is outside ${site}'s maintenance windows`));
  }

  // C1: the setpoint range the unit's contents allow today
  const rows = ablate.includes("contents") ? [] : query(db, Q.Q_CONTENTS, { unit });
  const paths = rows.map((r) => [unit, r.batch, r.product, r.category, r.requirement, r.country]);
  const [lo, hi] = allowedSetpoints(rows, model, bundle.units[unit]?.diff_c ?? 2.0);
  d.allowed.setpoint_c = [lo, hi];
  if (!rows.length) {
    d.checks.push(check("C1", "GREEN", "unit holds no stock with a temperature requirement", paths));
  } else if ((setpoint_c < lo || setpoint_c > hi) && rows.some((r) => r.leaving_by) && (() => {
    const staying = rows.filter((r) => !r.leaving_by);
    if (!staying.length) return true;
    const [lo2, hi2] = allowedSetpoints(staying, model, bundle.units[unit]?.diff_c ?? 2.0);
    return lo2 <= setpoint_c && setpoint_c <= hi2;
  })()) {
    const leaving = rows.filter((r) => r.leaving_by);
    d.checks.push(check("C1", "AMBER", `setpoint ${fmt(setpoint_c)}°C is allowed only once ` +
      `${leaving.map((r) => `${r.batch} ${r.product}`).join(", ")} has left ${unit}: reported by ` +
      `${leaving[0].leaving_by} alone, it needs a second person to confirm`,
      leaving.map((r) => [unit, r.batch, r.product, r.category, r.requirement, r.country])));
  } else if (setpoint_c < lo || setpoint_c > hi) {
    const names = [...new Set(rows.map((r) => r.product))].sort().join(", ");
    d.checks.push(check("C1", "RED", `setpoint ${fmt(setpoint_c)}°C is outside ${fmt(lo)}..${fmt(hi)}°C allowed ` +
      `for ${names} in ${unit} today`, paths));
  } else {
    d.checks.push(check("C1", "GREEN", `setpoint inside ${fmt(lo)}..${fmt(hi)}°C for everything ${unit} holds ` +
      "(transient effects: see the Python core)", paths));
  }

  // C1, continued: stock with no rule for this site's country can't be judged, so a person decides (_c1)
  const missing = ablate.includes("contents") ? [] : query(db, Q.Q_UNRULED, { unit });
  const c1 = d.checks[d.checks.length - 1];
  if (missing.length && c1.outcome === "GREEN") {
    d.checks[d.checks.length - 1] = check("C1", "AMBER", `${missing.map((r) => `${r.batch} ${r.product}`).join(", ")}: ` +
      `the graph has no temperature rule for this product in ${missing[0].country}, so a person must decide`,
      missing.map((r) => [unit, r.batch, r.product, r.country]));
  }

  // C10: a unit in the safe state holds every change
  d.checks.push(u.state === "safe"
    ? check("C10", "AMBER", `${unit} is in the safe state after an incident; changes need approval`, [[unit, "safe"]])
    : check("C10", "GREEN", `no state change requested (${unit} is ${u.state})`));

  // C9: is there a route to this site's supervisor that skips the gateway? (quantified path pattern)
  if (sup.length) {
    const b = query(db, Q.Q_BYPASS, { target: sup[0].supervisor });
    if (b.length) d.findings.push(check("C9", "INFO", "the supervisor is reachable without passing the gateway, so " +
      "changes can bypass ColdGuard (the watchdog is the backstop)", [b[0].path]));
  }
  return finish();
}

// Inventory change, as core.restock does it: new stock counts at once; a removal that would widen the band the
// unit's contents allow is only marked as leaving until a second person confirms it (core.confirm_removal).
function band(rows) {
  if (!rows.length) return null;
  return [Math.max(...rows.map((r) => r.min_c)), Math.min(...rows.map((r) => r.max_c + (r.tol_c || 0)))];
}

export function restock(db, bundle, unit, remove, add, at, person) {
  const rows = query(db, bundle.queries.Q_CONTENTS, { unit });
  const added = add ? query(db, bundle.queries.Q_PRODUCT_LIMITS, { unit, product: add.product }) : [];
  const before = band(rows.concat(added)), after = band(rows.filter((r) => !remove.includes(r.batch)).concat(added));
  const pending = rows.some((r) => remove.includes(r.batch)) &&
    (after === null || after[0] < before[0] || after[1] > before[1]) ? remove : [];
  if (pending.length) {
    query(db, `MATCH (u:Unit {id: $unit})-[h:HOLDS]->(b:Batch) WHERE b.id IN $remove
               SET h.leaving_by = $person, h.leaving_at = datetime($at)`, { unit, remove, person, at });
  } else {
    query(db, `MATCH (u:Unit {id: $unit})-[h:HOLDS]->(b:Batch) WHERE b.id IN $remove
               DELETE h CREATE (u)-[:HELD {until: datetime($at)}]->(b)`, { unit, remove, at });
  }
  if (add) query(db, `MATCH (u:Unit {id: $unit}), (p:Product {name: $product})
             CREATE (u)-[:HOLDS]->(:Batch {id: $id, qty: $qty, qty_unit: $qty_unit, value_eur: $value})-[:OF]->(p)`,
        { unit, ...add });
  return pending;
}

// A second person confirms the stock left. Same rule as core.confirm_removal: not the reporter, and an
// authority path at the store that doesn't pass through the reporter.
export function confirmRemoval(db, bundle, unit, site, person, at) {
  const rows = query(db, bundle.queries.Q_CONTENTS, { unit }).filter((r) => r.leaving_by);
  if (!rows.length) throw new Error(`no stock is waiting to leave ${unit}`);
  const path = query(db, bundle.queries.Q_ANY_AUTHORITY, { site, person, today: at.slice(0, 10) });
  if (!path.length) throw new Error(`${person} has no authority at ${site}`);
  const reporters = rows.map((r) => r.leaving_by);
  if (path[0].path.some((n) => reporters.includes(n))) throw new Error(`${person} is not independent of the reporter`);
  const gone = rows.map((r) => r.batch);
  query(db, `MATCH (u:Unit {id: $unit})-[h:HOLDS]->(b:Batch) WHERE b.id IN $gone
             DELETE h CREATE (u)-[:HELD {until: datetime($at), confirmed_by: $person}]->(b)`, { unit, gone, at, person });
  return gone;
}
