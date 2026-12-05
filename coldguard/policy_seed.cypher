// ColdGuard policy seed: operation classes, controller states, categories and
// their sourced temperature requirements. Sources: docs/research/notes/.

// --- Operation classes the gateway understands (research: incident_and_vendors.md §3).
// risk: GREEN = read-only, AMBER = needs C1–C6 checks, RED = needs two approvers.
UNWIND [
  {name:'read_status',          risk:'GREEN', desc:'Read temperatures, states, alarms'},
  {name:'set_setpoint',         risk:'AMBER', desc:'Change a unit temperature setpoint'},
  {name:'start_defrost',        risk:'AMBER', desc:'Start a manual defrost'},
  {name:'set_defrost_schedule', risk:'AMBER', desc:'Change defrost interval or start times'},
  {name:'set_defrost_termination', risk:'AMBER', desc:'Change defrost end temperature or max defrost time'},
  {name:'set_alarm_limits',     risk:'RED',   desc:'Change alarm thresholds or delays'},
  {name:'set_alarm_notify',     risk:'RED',   desc:'Change who/how alarms are notified'},
  {name:'manage_users',         risk:'RED',   desc:'Add, remove or change users and passwords'},
  {name:'restore_config',       risk:'RED',   desc:'Import or restore a configuration/database'},
  {name:'firmware_update',      risk:'RED',   desc:'Upload firmware/OS or roll back software'},
  {name:'clear_history',        risk:'RED',   desc:'Clear history or event logs'},
  {name:'debug_modbus_tool',    risk:'RED',   desc:'Raw Modbus command tool (XWEB debug route)'}
] AS op
MERGE (o:Operation {name: op.name})
SET o.risk = op.risk, o.desc = op.desc;

// --- Controller state machine (C10). min_interval_min guards short-cycling;
// the 5-minute compressor restart delay is ColdGuard's own engineering choice
// (Danfoss EKC 202 ships with none; research: cold_chain_physics.md).
UNWIND ['cooling','defrost','drip','off','alarm','safe'] AS s
MERGE (:State {name: s});
UNWIND [
  ['cooling','defrost','defrost_start',0],
  ['defrost','drip','defrost_end',0],
  ['drip','cooling','drip_end',0],
  ['cooling','off','stop',0],
  ['off','cooling','start',5],
  ['cooling','alarm','high_temp',0],
  ['defrost','alarm','high_temp',0],
  ['alarm','safe','guard_revert',0],
  ['safe','cooling','start',5]
] AS t
MATCH (a:State {name: t[0]}), (b:State {name: t[1]})
MERGE (a)-[r:CAN_GO_TO {event: t[2]}]->(b)
SET r.min_interval_min = t[3];

// --- Categories and requirements (research: cold_chain_physics.md).
UNWIND [
  {cat:'frozen_food', id:'eu_frozen', min_c:-50.0, max_c:-18.0, tol_c:3.0, max_excursion_min:null,
   source:'Directive 89/108/EEC Art. 1(2), tolerance Art. 5'},
  {cat:'chilled_food', id:'fda_cold_hold', min_c:-1.0, max_c:5.0, tol_c:0.0, max_excursion_min:240,
   source:'FDA Food Code 2022 §3-501.16, TPHC §3-501.19 (4 h)'},
  {cat:'chilled_food_uk', id:'uk_chill', min_c:-1.0, max_c:8.0, tol_c:0.0, max_excursion_min:240,
   source:'UK FSA: 8°C legal limit (E/W/NI), 4 h once out of chill'},
  {cat:'vaccine', id:'who_vaccine', min_c:2.0, max_c:8.0, tol_c:0.0, max_excursion_min:600,
   source:'WHO: +2 to +8°C, alarm >10 h above 8°C or 60 min at ≤ −0.5°C'},
  {cat:'blood_red_cells', id:'edqm_rbc', min_c:2.0, max_c:6.0, tol_c:0.0, max_excursion_min:60,
   source:'EDQM Guide 22nd ed. §4.2.3, 60 min out of storage §11.7.2.1'},
  {cat:'blood_platelets', id:'edqm_plt', min_c:20.0, max_c:24.0, tol_c:0.0, max_excursion_min:null,
   source:'EDQM Guide 22nd ed. §4.2.4 (with agitation)'},
  {cat:'blood_plasma', id:'edqm_ffp', min_c:-80.0, max_c:-25.0, tol_c:7.0, max_excursion_min:null,
   source:'EDQM Guide 22nd ed. §4.2.5 (≤ −25°C 36 months, −18 to −25°C 3 months)'},
  {cat:'beverages', id:'quality_beverages', min_c:0.0, max_c:25.0, tol_c:0.0, max_excursion_min:null,
   source:'Illustrative quality limit for canned drinks (not a regulation)'},
  {cat:'insulin', id:'fda_insulin', min_c:2.0, max_c:8.0, tol_c:0.0, max_excursion_min:null,
   source:'FDA insulin storage: unopened 2–8°C, discard if frozen'}
] AS r
MERGE (c:Category {name: r.cat})
MERGE (q:Requirement {id: r.id})
SET q.min_c = r.min_c, q.max_c = r.max_c, q.tol_c = r.tol_c,
    q.max_excursion_min = r.max_excursion_min, q.source = r.source
MERGE (c)-[:REQUIRES]->(q);
