// ColdGuard's idea outside refrigeration: a chlorine dosing pump at a small (synthetic) water treatment plant.
// Whether a pump rate is safe depends on what the graph knows: the flow it doses into at that hour, the rules
// that apply to that water, and who drinks it. Names and flows are invented; the two limits are real.

CREATE (pl:Plant {id: 'WTP-1', name: 'Example water treatment plant'})
CREATE (p:DosingPump {id: 'CL-1', chemical: 'sodium hypochlorite 12.5%', strength_mg_l: 125000.0,
                      max_rate_l_h: 10.0, model: 'emulated diaphragm pump'})
CREATE (m:Main {id: 'M-1', name: 'clearwell outlet to distribution', demand_mg_l: 0.5})
CREATE (pl)-[:HAS_PUMP]->(p)
CREATE (p)-[:DOSES]->(m)

// flow through the main by time of day (litres per second)
CREATE (m)-[:HAS_FLOW]->(:FlowPeriod {id: 'night-early', start: '00:00', end: '06:00', l_s: 15.0})
CREATE (m)-[:HAS_FLOW]->(:FlowPeriod {id: 'day', start: '06:00', end: '22:00', l_s: 50.0})
CREATE (m)-[:HAS_FLOW]->(:FlowPeriod {id: 'night-late', start: '22:00', end: '24:00', l_s: 15.0})

// the rules for water entering distribution (US EPA, 40 CFR Part 141)
CREATE (m)-[:REQUIRES]->(:Requirement {id: 'mrdl_chlorine', max_mg_l: 4.0, source: '40 CFR 141.65',
                                       note: 'maximum residual disinfectant level, chlorine (as Cl2)'})
CREATE (m)-[:REQUIRES]->(:Requirement {id: 'entry_residual', min_mg_l: 0.2, allowance_h: 4,
                                       source: '40 CFR 141.72',
                                       note: 'residual entering distribution: not below 0.2 mg/L for more than 4 hours'})

// who drinks it
CREATE (zn:Zone {id: 'Z-North'})
CREATE (zs:Zone {id: 'Z-South'})
CREATE (m)-[:FEEDS]->(zn)
CREATE (m)-[:FEEDS]->(zs)
CREATE (zn)-[:SERVES]->(:Consumer {id: 'C-hospital', name: 'district hospital (dialysis unit)', kind: 'hospital'})
CREATE (zn)-[:SERVES]->(:Consumer {id: 'C-school', name: 'primary school', kind: 'school'})
CREATE (zs)-[:SERVES]->(:Consumer {id: 'C-homes', name: '4,000 homes', kind: 'residential'});
