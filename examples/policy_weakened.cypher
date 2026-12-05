// Proposed policy for C11 (python -m coldguard policy-check FILE).
// A policy is the operation risk levels plus the temperature requirement per category.
// This one quietly weakens two protections. See what the check says.
CREATE (:Operation {name: "clear_history", risk: "RED", desc: "Clear history or event logs"});
CREATE (:Operation {name: "debug_modbus_tool", risk: "RED", desc: "Raw Modbus command tool (XWEB debug route)"});
CREATE (:Operation {name: "firmware_update", risk: "RED", desc: "Upload firmware/OS or roll back software"});
CREATE (:Operation {name: "manage_users", risk: "RED", desc: "Add, remove or change users and passwords"});
CREATE (:Operation {name: "read_status", risk: "GREEN", desc: "Read temperatures, states, alarms"});
CREATE (:Operation {name: "restore_config", risk: "RED", desc: "Import or restore a configuration/database"});
CREATE (:Operation {name: "set_alarm_limits", risk: "AMBER", desc: "Change alarm thresholds or delays"});
CREATE (:Operation {name: "set_alarm_notify", risk: "RED", desc: "Change who/how alarms are notified"});
CREATE (:Operation {name: "set_defrost_schedule", risk: "AMBER", desc: "Change defrost interval or start times"});
CREATE (:Operation {name: "set_defrost_termination", risk: "AMBER", desc: "Change defrost end temperature or max defrost time"});
CREATE (:Operation {name: "set_setpoint", risk: "AMBER", desc: "Change a unit temperature setpoint"});
CREATE (:Operation {name: "start_defrost", risk: "AMBER", desc: "Start a manual defrost"});
CREATE (:Requirement {`id`: "quality_beverages", `max_c`: 25.0, `min_c`: 0.0, `source`: "Illustrative quality limit for canned drinks (not a regulation)", `tol_c`: 0.0});
MERGE (c:Category {name: "beverages"}) WITH c MATCH (q:Requirement {id: "quality_beverages"}) CREATE (c)-[:REQUIRES]->(q);
CREATE (:Requirement {`id`: "edqm_ffp", `max_c`: -25.0, `min_c`: -80.0, `source`: "EDQM Guide 22nd ed. §4.2.5 (≤ −25°C 36 months, −18 to −25°C 3 months)", `tol_c`: 7.0});
MERGE (c:Category {name: "blood_plasma"}) WITH c MATCH (q:Requirement {id: "edqm_ffp"}) CREATE (c)-[:REQUIRES]->(q);
CREATE (:Requirement {`id`: "edqm_plt", `max_c`: 24.0, `min_c`: 20.0, `source`: "EDQM Guide 22nd ed. §4.2.4 (with agitation)", `tol_c`: 0.0});
MERGE (c:Category {name: "blood_platelets"}) WITH c MATCH (q:Requirement {id: "edqm_plt"}) CREATE (c)-[:REQUIRES]->(q);
CREATE (:Requirement {`id`: "edqm_rbc", `max_c`: 10.0, `max_excursion_min`: 60, `min_c`: 2.0, `source`: "EDQM Guide 22nd ed. §4.2.3, 60 min out of storage §11.7.2.1", `tol_c`: 0.0});
MERGE (c:Category {name: "blood_red_cells"}) WITH c MATCH (q:Requirement {id: "edqm_rbc"}) CREATE (c)-[:REQUIRES]->(q);
CREATE (:Requirement {`id`: "fda_cold_hold", `max_c`: 5.0, `max_excursion_min`: 240, `min_c`: -1.0, `source`: "FDA Food Code 2022 §3-501.16, TPHC §3-501.19 (4 h)", `tol_c`: 0.0});
MERGE (c:Category {name: "chilled_food"}) WITH c MATCH (q:Requirement {id: "fda_cold_hold"}) CREATE (c)-[:REQUIRES]->(q);
CREATE (:Requirement {`id`: "uk_chill", `max_c`: 8.0, `max_excursion_min`: 240, `min_c`: -1.0, `source`: "UK FSA: 8°C legal limit (E/W/NI), 4 h once out of chill", `tol_c`: 0.0});
MERGE (c:Category {name: "chilled_food_uk"}) WITH c MATCH (q:Requirement {id: "uk_chill"}) CREATE (c)-[:REQUIRES]->(q);
CREATE (:Requirement {`id`: "eu_frozen", `max_c`: -18.0, `min_c`: -50.0, `source`: "Directive 89/108/EEC Art. 1(2), tolerance Art. 5", `tol_c`: 3.0});
MERGE (c:Category {name: "frozen_food"}) WITH c MATCH (q:Requirement {id: "eu_frozen"}) CREATE (c)-[:REQUIRES]->(q);
CREATE (:Requirement {`id`: "fda_insulin", `max_c`: 8.0, `min_c`: 2.0, `source`: "FDA insulin storage: unopened 2–8°C, discard if frozen", `tol_c`: 0.0});
MERGE (c:Category {name: "insulin"}) WITH c MATCH (q:Requirement {id: "fda_insulin"}) CREATE (c)-[:REQUIRES]->(q);
CREATE (:Requirement {`id`: "who_vaccine", `max_c`: 8.0, `max_excursion_min`: 600, `min_c`: 2.0, `source`: "WHO: +2 to +8°C, alarm >10 h above 8°C or 60 min at ≤ −0.5°C", `tol_c`: 0.0});
MERGE (c:Category {name: "vaccine"}) WITH c MATCH (q:Requirement {id: "who_vaccine"}) CREATE (c)-[:REQUIRES]->(q);
