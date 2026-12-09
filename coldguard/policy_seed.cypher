// ColdGuard policy seed: operation classes and controller states.
// Temperature rules are per country: data/rules/.

// --- Operation classes the gateway understands.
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
// (the emulated EKC 202 defaults to none).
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

// --- Categories and their temperature rules are per country: data/rules/*.json, loaded with the fleet
// (coldguard/fleet.py). Quotes behind each rule: docs/research/quotes.json.
