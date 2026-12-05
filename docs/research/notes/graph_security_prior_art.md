# Graph-based prior art for OT/ICS security, authorization and safety/impact reasoning (for ColdGuard)

Research date: Dec 3, 2026. Verification convention: a source linked in "Cited Findings" was opened and read unless the line is tagged **[unverified: search snippet only]**. Two PDFs (Zanzibar, Paul et al. 2024) were downloaded and their text extracted locally. Quotes from them are taken from that text.

## Q1. Knowledge graphs, attack graphs and analogues for ICS/CPS security (ATT&CK for ICS, CPS KGs, digital twins, MulVAL, NetSPA, CyGraph, BloodHound)

### Takeaway
Attack graphs (MulVAL, CyGraph) and identity attack-path graphs (BloodHound) are long-established, and CyGraph already ran on Neo4j with a "mission dependency" layer for impact. ICS knowledge graphs exist but are mostly ontology/threat-intel work. The closest academic neighbour, Paul et al. (RICSS '24), models `Attack -compromises-> sensor/actuator` and `Attack -causesViolation-> SafetyProperty`. It is offline threat inference, not a per-change gate.

### Cited Findings
- **MulVAL.** Xinming Ou, Sudhakar Govindavajhala, Andrew W. Appel. "MulVAL: A Logic-based Network Security Analyzer." *14th USENIX Security Symposium*, Baltimore, July 2005. It encodes bug specs, configuration, OS privilege models and reasoning rules in **Datalog** to find multihost, multistage attack paths. The authors report it covers ~84% of Red Hat OVAL bugs, runs "in seconds" on networks with thousands of machines, and found a real policy violation that admins then fixed. — [USENIX](https://www.usenix.org/conference/14th-usenix-security-symposium/mulval-logic-based-network-security-analyzer)
- **CyGraph (MITRE, on Neo4j).** Written by Steven Noel (MITRE), Oct 15, 2015, on the Neo4j blog. CyGraph is a property graph in Neo4j, with data normalised in MongoDB first. It has layers for "network infrastructure, cyber defensive posture and threats, mission dependencies". Relationships run within and across layers. It correlates intrusion alerts with known vulnerability paths, prioritises exposed vulnerabilities by mission-critical assets, and supports forensics. Mission dependencies, built from MITRE's Cyber Command System and Crown Jewels Analysis, show "how a cyber event affects dependent mission elements". Queries use Neo4j's native pattern-matching language. The post grew out of an earlier non-database prototype, Cauldron. — [Neo4j blog (Noel 2015)](https://neo4j.com/blog/cygraph-cybersecurity-situational-awareness/). Caveat: this is vendor-hosted material. I did not open a peer-reviewed CyGraph paper. A book chapter (Noel et al., "CyGraph: Graph-Based Analytics and Visualization for Cybersecurity", *Handbook of Statistics* vol. 35, 2016) is known to exist but is **[unverified: not opened]**.
- Neo4j customer-story pages repeat the CyGraph claims: model extensions need "no schema changes", and graph queries let analysts "pinpoint vulnerabilities and target responses". — **[unverified: search snippet only]** [Neo4j MITRE case study](https://neo4j.com/case-studies/mitre/)
- **BloodHound.** It "uses graph theory to reveal hidden and often unintended relationships within Active Directory and Entra ID". The OpenGraph feature extends it to other identity platforms. Attack Path Management is "a framework designed to help organizations measure and remediate the risk created by attack paths." — [BloodHound docs](https://bloodhound.specterops.io/get-started/introduction). The intro page does not say which database backs BloodHound. Its historic use of Neo4j is common knowledge but **[unverified here]**.
- **NetSPA** (Lippmann/Ingols et al., MIT Lincoln Lab, ACSAC 2006, "Practical attack graph generation for network defense"). **[unverified: not opened; cited from background knowledge only. Verify before citing.]**
- **ICS ontology / KG with safety properties.** Jainta Paul, Lawrence Ponce, Mu Zhang, Luis Garcia. "Towards Cross-Physical-Domain Threat Inference for Industrial Control System Defense Adaptation." *Proc. 2024 Workshop on Re-design Industrial Control Systems with Security (RICSS '24)*, Salt Lake City, Oct 2024, ACM, 8 pp. https://doi.org/10.1145/3689930.3695210. Key points:
  - It argues that ATT&CK for ICS TTPs "fall short in assessing the physical impact on operational technology".
  - It extends the W3C SSN/SOSA sensor ontology with `SafetyProperty` and `Attack` classes. An Attack "compromises" a FeatureOfInterest (a sensor or actuator) and "causesViolation" of a SafetyProperty, for example the water level of tank T101 staying within a range.
  - It observes that prior KG work mainly maps "intrusions on the IT infrastructure rather than the impact on the operational technology".
  - It validates on three ICS testbeds, including SWaT water treatment.
  — [NSF PAR full text](https://par.nsf.gov/servlets/purl/10639463)
- **BRIDG-ICS** (arXiv 2512.12112) is an LLM-built "Industrial Security Knowledge Graph" linking assets, vulnerabilities and adversary behaviours from CVE/CWE/CAPEC/ATT&CK. — **[unverified: search snippet only]** [arXiv](https://arxiv.org/html/2512.12112v1)
- A digital-twin paper maps ICS telemetry to ATT&CK for ICS with "evidence-driven dependency reasoning" and treats ATT&CK for ICS as a semantic layer between observations and adversary behaviour. — **[unverified: search snippet only]** [arXiv 2610.02955](https://arxiv.org/pdf/2610.02955)
- MITRE released ATT&CK for ICS in January 2020. — **[unverified: search snippet only]** [MITRE press release](https://mitre.org/news-insights/news-release/mitre-releases-framework-cyber-attacks-industrial-control-systems)

### Inferences
- "Attack path in a graph" is a well-known pattern from MulVAL (2005), CyGraph (2015, Neo4j) and BloodHound. ColdGuard should present its reachability edges and C8 exposure triage as borrowing this pattern, not as new.
- CyGraph's "mission dependency" layer is the closest prior art to ColdGuard's contents-derived harm path. The two differ in purpose. CyGraph's layer gives *situational awareness* of what an exploited host affects. ColdGuard uses Batch→Category→Requirement to *gate an individual change*.
- Paul et al.'s `Attack -causesViolation-> SafetyProperty` is structurally parallel to ColdGuard's `Category -REQUIRES-> Requirement`. Both attach safety limits as graph nodes that a physical-process change can violate. This is the best academic citation for "safety requirements as graph nodes".

### Gaps
- I did not open a peer-reviewed CyGraph paper or the NetSPA paper. Neither should be cited with page numbers until it is checked.
- I found no ICS knowledge graph that models *stored goods* (perishable contents) as the source of a safety limit.

## Q2. Graph-based authorization (Zanzibar/ReBAC, SpiceDB, OpenFGA, Neo4j), path proofs, separation of duties / two-person rule

### Takeaway
Zanzibar formalises authorization as recursive reachability over relation tuples ("pointer chasing"). Its Expand API returns a userset tree with union, intersection and exclusion nodes. That is the established way to model ColdGuard's `Person→Role→MAY_CHANGE→Unit` path with delegation. Neo4j entitlement graphs are an existing Cypher-native version of the pattern. I found no verified source for a graph-encoded two-person rule.

### Cited Findings
- **Zanzibar.** Ruoming Pang, Ramon Caceres, Mike Burrows, Zhifeng Chen, Pratik Dave, Nathan Germer, Alexander Golynski, Kevin Graney, Nina Kang, Lea Kissner, Jeffrey L. Korn, Abhishek Parmar, Christina D. Richards, Mengzhi Wang. "Zanzibar: Google's Consistent, Global Authorization System." *2019 USENIX Annual Technical Conference (ATC '19)*, Renton WA, July 2019, pp. 33–46. It handles trillions of ACLs and millions of checks per second, with p95 latency < 10 ms and > 99.999% availability over 3 years. — [USENIX page](https://www.usenix.org/conference/atc19/presentation/pang), [PDF](https://www.usenix.org/system/files/atc19-pang.pdf)
  - Relation tuples look like `doc:readme#viewer@group:eng#member` ("members of group:eng are viewers of doc:readme") and `doc:readme#parent@folder:A#...` (Table 1). — [PDF](https://www.usenix.org/system/files/atc19-pang.pdf)
  - Check is defined recursively: CHECK(U, ⟨object#relation⟩) holds if a direct tuple exists, or a tuple to a userset U′ exists such that CHECK(U, U′). The paper calls this "pointer chasing" (§3.2.3). — [PDF](https://www.usenix.org/system/files/atc19-pang.pdf)
  - "Group membership can be considered as a reachability problem in a graph, where nodes represent groups and users and edges represent direct membership" (§3.2.4, Leopard). — [PDF](https://www.usenix.org/system/files/atc19-pang.pdf)
  - Userset rewrites (`computed_userset`, `tuple_to_userset`) define object-agnostic derived relations, for example editor ⊂ viewer, or viewer inherited from the parent folder (§2.3.1). — [PDF](https://www.usenix.org/system/files/atc19-pang.pdf)
  - Expand returns "a userset tree whose leaf nodes are user IDs or usersets … and intermediate nodes represent union, intersection, or exclusion operators". It is "crucial for our clients to reason about the complete set of users and groups that have access" (§2.4.5). — [PDF](https://www.usenix.org/system/files/atc19-pang.pdf)
  - The "new enemy" problem: an ACL check that ignores update ordering, or applies old ACLs to new content, can wrongly grant access. Zanzibar fixes this with snapshot tokens ("zookies"). A *content-change check* is evaluated at the latest snapshot (§2.2, §2.4.4). — [PDF](https://www.usenix.org/system/files/atc19-pang.pdf)
- **OpenFGA.** A relationship tuple is "a base tuple/triplet consisting of a user, relation, and object". Check returns allowed true/false. **Contextual tuples** "only exist within the context of that particular request and are not persisted". **Conditions** are CEL expressions on tuples. The model syntax "closely follows the original syntax in the Zanzibar Paper". — [OpenFGA concepts](https://openfga.dev/docs/concepts)
- **SpiceDB.** It calls Zanzibar tuples "Relationships" and separates stored Relations from computed Permissions. It uses ZedTokens as its zookie equivalent against the New Enemy problem. It adds LookupResources/LookupSubjects because Zanzibar's Expand tree "can be awkward" for applications. ExpandPermissionTree returns a tree. — [SpiceDB Zanzibar concepts](https://authzed.com/docs/spicedb/concepts/zanzibar). The page I read does not confirm a per-check "why" debug trace.
- **Neo4j entitlement graphs.** Kenny Bastani's GraphGist models `administrator-MEMBER_OF->group-ALLOWED_INHERIT|ALLOWED_DO_NOT_INHERIT|DENIED->company-CHILD_OF->company`, with employees and accounts below. Cypher answers "which resources can this admin manage", "does admin X have access to Y" and "who can manage resource Z". Separate typed relationships were "nearly twice as fast" as one permission relationship with properties. Some queries `RETURN paths`, but the gist does not frame paths as audit evidence. — [Neo4j GraphGist](https://neo4j.com/graphgist/entitlements-and-access-control)
- Neo4j's own RBAC material says roles can implement separation of duties. Its limitations page warns that a DENY whose criteria are unmet fails open under a broader GRANT. — **[unverified: search snippet only]** [Neo4j RBAC video page](https://neo4j.com/videos/25-role-based-access-control-rbac-in-neo4j/), [limitations](https://neo4j.com/docs/operations-manual/current/authentication-authorization/limitations/)

### Inferences
- ColdGuard's C5 is a Zanzibar-style check. The relation tuples are `Person#HAS_ROLE@Role`, `Role#MAY_CHANGE@Unit|Rack|Store` and `Person#DELEGATED_BY@Person{until}`. `MAY_CHANGE` on a Store should flow down to its Racks and Units, which is Zanzibar's `tuple_to_userset` (parent inheritance).
- OpenFGA's *contextual tuples* match ColdGuard's write-proposal-in-transaction-then-roll-back pattern: facts that exist only for one decision. ColdGuard can cite this as the authorization-world precedent.
- Zanzibar's "new enemy" problem and content-change check match ColdGuard's second transaction, which is guarded by a store revision and refuses stale decisions. Citing it makes that design look deliberate rather than ad hoc.
- A two-person rule can be expressed as an *intersection* userset: two distinct Persons, each with a valid authority path, both attached to the same Change. Zanzibar supports intersection nodes, but I found no source that applies this to dual control.

### Gaps
- I found no published, verified graph model of the two-person rule or four-eyes approval (the Neo4j search returned nothing specific).
- I did not verify whether SpiceDB or OpenFGA expose a "why allowed" path trace. Do not claim they do or don't.

## Q3. Graph-based impact / blast-radius analysis (CMDB, dependency graphs, food traceability, cyber-physical impact)

### Takeaway
Impact propagation over dependency graphs is mainstream. CMDB service maps, food recall traceability on Neo4j and power-grid cyber-physical impact studies all do it. None that I found computes harm from the *current contents* of a physical container against those contents' regulatory limits, per proposed change.

### Cited Findings
- The CyGraph mission-dependency layer propagates the effect of a compromised host to dependent mission elements. — [Neo4j blog (Noel 2015)](https://neo4j.com/blog/cygraph-cybersecurity-situational-awareness/)
- ServiceNow Service Mapping/Dependency Views map the configuration items behind business services for impact analysis and change management. The Now Assist CMDB MCP server has a `get_server_impact_graph` tool. — **[unverified: search snippet only]** [ServiceNow Dependency Views](https://www.servicenow.com/docs/r/Ir~NPf1dr8MGFXQE6QlBoQ/kuiVgJVuooYk80ZYv3zqNw), [Service Mapping](https://www.servicenow.com/docs/r/Tm19yM2Ui3~uN9XFBacppg/gL4qz7yVUBSoLF8mtAl81w)
- Transparency-One (Trace One) built food supply-chain traceability on Neo4j after a relational attempt failed. It finds every product affected by a raw-material or facility issue across thousands of products, for example "tomato, in any recipe … to a finished item". — **[unverified: search snippet only]** [Neo4j case study](https://neo4j.com/case-studies/transparency-one/). I found no Neo4j case study for cold-chain temperature monitoring.
- Semertzis et al. (TU Delft, 2022) combine attack graphs (likelihood) with a digital twin that simulates cascading power-system failures (physical impact). — **[unverified: search snippet only]** [TU Delft repository](https://repository.tudelft.nl/record/uuid:77b5490c-92b6-47a6-90e2-c0274fa6f771)
- Hacker et al., "Graph-based Impact Analysis of Cyber-Attacks on Behind-the-Meter Infrastructure" (arXiv 2502.02357). — **[unverified: search snippet only]** [arXiv](https://arxiv.org/pdf/2502.02357)

### Inferences
- ColdGuard's C7 update blast radius (Update→ControllerModel→Controllers→Units→Batches) and C2 shared rack are standard dependency-graph impact queries. The pattern is proven. What's new is the endpoint: batches with value and temperature requirements.
- Recall traceability (ingredient → products) runs in the opposite direction to ColdGuard's (unit → batch → product → category → requirement). Both cite the same "variable-depth traversal is awkward in SQL" argument.

### Gaps
- The CMDB, Transparency-One and power-grid items are from snippets only. Open them before quoting in the README.
- I found no prior system that gates OT setpoint/defrost changes on the contents' regulatory temperature limits.

## Q4. Graph query results as explanations or proofs (provenance, "why" queries)

### Takeaway
Database provenance theory separates *why*-provenance (which source facts justify a result) from *where*-provenance. A returned Cypher path plays the role of a why-provenance witness. In authorization, Zanzibar's Expand tree is the closest thing to a structured justification. Batfish-style verification returns concrete counterexamples.

### Cited Findings
- Buneman, Khanna, Tan. "Why and Where: A Characterization of Data Provenance." *ICDT 2001*, LNCS, pp. 316–330. "Why" provenance is the source data that influenced a result's existence; "where" provenance is the locations the data was copied from. — **[unverified: search snippet only]** [Penn repository](https://repository.upenn.edu/cis_papers/210), [Springer](https://link.springer.com/chapter/10.1007/3-540-44503-X_20)
- Zanzibar Expand returns a userset tree (union, intersection and exclusion nodes) for clients to "reason about" access. — [Zanzibar PDF](https://www.usenix.org/system/files/atc19-pang.pdf)
- Fogel et al. (NSDI '15): operators query logical relations "to understand errors and their provenance", and the system produces "actual packets that violate checked properties". — [USENIX NSDI '15](https://www.usenix.org/conference/nsdi15/technical-sessions/presentation/fogel)

### Inferences
- ColdGuard's `(Evaluation)-[:CITES]->(nodes on evidence path)` is, in effect, persisted why-provenance for a decision. Allow decisions cite an authority path. Deny decisions cite a harm path, which is a counterexample in the Batfish sense. The hash chain adds tamper evidence. I found no verified prior system that stores graph-path citations in a hash-chained audit graph, but my search for this was narrow.

### Gaps
- I did not open the Buneman paper or the Cheney/Chiticariu/Tan survey. I did not search "explainable access control" (e.g., XACML obligations) for path-based audit evidence.

## Q5. Graph/logic-based policy and configuration verification (Batfish, safety-property checking)

### Takeaway
Pre-deployment "what-if" checking of a proposed configuration against declarative properties is established (Batfish lineage, MulVAL). ColdGuard's propose-in-transaction, check, roll back is the same "analyse before applying" idea, applied to refrigeration setpoints.

### Cited Findings
- Ari Fogel, Stanley Fung, Luis Pedrosa, Meg Walraed-Sullivan, Ramesh Govindan, Ratul Mahajan, Todd Millstein. "A General Approach to Network Configuration Analysis." *NSDI '15*, Oakland, May 2015, pp. 469–483. It finds errors "before the configuration is applied", answers "what if" questions, derives the data plane the configuration would produce using declarative logical relations, and found misconfigurations in two large university networks that operators confirmed. — [USENIX](https://www.usenix.org/conference/nsdi15/technical-sessions/presentation/fogel). Note: this paper is widely known as the Batfish paper, but the page I opened does not use the name "Batfish".
- MulVAL uses Datalog reasoning rules over configuration and vulnerability facts. — [USENIX](https://www.usenix.org/conference/14th-usenix-security-symposium/mulval-logic-based-network-security-analyzer)
- Paul et al. define a SafetyProperty as "any type of safety requirement typically used as a premise for safety verification and validation, anomaly detection". — [NSF PAR](https://par.nsf.gov/servlets/purl/10639463)

### Inferences
- The "before vs after" diff (risks introduced vs. pre-existing) corresponds to Batfish's what-if analysis. ColdGuard should borrow the vocabulary: *property*, *counterexample*, *what-if*.

### Gaps
- I did not survey formal model checking of PLC/ICS logic (e.g., PLC verification tools).

## Q6. Embedded / edge graph databases for on-device decisions

### Takeaway
Relate is explicitly built for in-process and on-device use, with a working set in RAM, a single writer, durability via a WAL, and WASM support. I found no prior published OT/ICS system that makes per-change safety decisions with an embedded graph database. This is an evidence gap, not proof of absence.

### Cited Findings
- Relate (Neo4j Labs, Apache 2.0, Rust) is a graph database "in a single binary". Key properties:
  - The Python package is "a native extension module, no server, no subprocess".
  - It speaks the Cypher 25 dialect with quantified path patterns.
  - It is durable via "fsync'd write-ahead log and Parquet checkpoints".
  - It runs in WASM.
  - Intended uses include on-device/embedded deployment.
  - Limits: the working set must fit in RAM, one graph per store, one writer per process.
  - The page does not describe transaction or rollback semantics.
  — [Neo4j Labs Relate](https://neo4j.com/labs/genai-ecosystem/relate/)
- The Relate hackathon runs Nov 11 to Dec 11, 2026 on Devpost, with the theme "Context, Connected". — **[unverified: search snippet only]** [Neo4j blog](https://neo4j.com/blog/news/meet-relate-by-neo4j-an-embedded-database-for-ai-agents/)

### Inferences
- The SCOPE relies on transaction rollback for propose-check-rollback, and the Labs page does not document rollback. The team should confirm rollback in Relate's own docs or tests before claiming it in the README.
- The hackathon dates in the snippet (end Dec 11) differ slightly from the project memory's deadline (Dec 12, 7:30 AM IST). These are probably the same moment in a US time zone. Confirm on Devpost.

### Gaps
- I did not search for academic work on embedded graph databases in OT/edge gateways.

## Q7. Where is ColdGuard's combination new, and where is it a known pattern?

### Takeaway
Each ingredient is known. The novelty is the *conjunction per change*: a Zanzibar-style authority path is necessary but not sufficient, and must be paired with the absence of a harm path. That harm path is derived from what is physically inside the unit and its neighbours (contents → category → requirement), plus fleet and update context. The decision is persisted with the cited paths as evidence, in an embedded graph at the edge.

### Cited Findings
- Authority as graph reachability is known: [Zanzibar](https://www.usenix.org/system/files/atc19-pang.pdf), [OpenFGA](https://openfga.dev/docs/concepts), [Neo4j GraphGist](https://neo4j.com/graphgist/entitlements-and-access-control).
- Attack paths and exposure in graphs are known: [MulVAL](https://www.usenix.org/conference/14th-usenix-security-symposium/mulval-logic-based-network-security-analyzer), [CyGraph](https://neo4j.com/blog/cygraph-cybersecurity-situational-awareness/), [BloodHound](https://bloodhound.specterops.io/get-started/introduction).
- Impact via dependency layers is known: [CyGraph mission dependencies](https://neo4j.com/blog/cygraph-cybersecurity-situational-awareness/).
- Safety properties as graph nodes that an attack violates are known in ontology form: [Paul et al. 2024](https://par.nsf.gov/servlets/purl/10639463).
- What-if checking of a config before applying it is known: [Fogel et al. 2015](https://www.usenix.org/conference/nsdi15/technical-sessions/presentation/fogel).

### Inferences
- **Known patterns:** authorization graphs, attack/exposure graphs, dependency blast radius, what-if verification, safety-property nodes.
- **Apparently new (within what I found):**
  1. Combining an authorization check and a physical-harm check in one graph query per OT change. Zanzibar-family systems answer only "may this subject act", and attack and impact graphs answer only "what could be harmed". None I found uses the second to veto an authorized action.
  2. Deriving the safety limit from *current perishable contents* (Batch→Category→Requirement), which change daily. Prior ICS KGs attach safety properties to fixed process equipment (e.g., tank level).
  3. Cross-unit harm through a shared compressor rack, and fleet-wide simultaneity, evaluated for each change.
- These claims rest on ~20 sources, many of them snippets. Phrase them as "we found no prior system that…", not "first ever".

### Gaps
- I did not systematically search commercial OT security products (Claroty, Nozomi, Dragos) for asset graphs with change gating. Their marketing may claim similar "context-aware" change control.

---

### Implications for ColdGuard
*(Kept as a sub-section, per the three-section format.)*

**Modelling patterns to borrow**
1. **Zanzibar relation tuples and parent inheritance for C5.** Treat `HAS_ROLE`, `MAY_CHANGE` and `DELEGATED_BY` as relation tuples. Implement Store→Rack→Unit inheritance of `MAY_CHANGE` the way Zanzibar does `tuple_to_userset`. In Cypher this is a single variable-length match, e.g. `(p)-[:HAS_ROLE]->(:Role)-[:MAY_CHANGE]->(scope)-[:HAS_RACK|COOLS*0..2]->(u)`, with delegation checked by `until`. Cite Zanzibar §2.3.1/§3.2.3.
2. **Contextual tuples = the proposal written in a rolled-back transaction.** Name it that way and cite OpenFGA.
3. **New-enemy / content-change check = the revision-guarded commit.** Cite Zanzibar §2.2/§2.4.4.
4. **Expand-style evidence tree.** Return the authority path(s) and each harm path as a small tree: the allow branch, plus deny branches as counterexamples. This mirrors Zanzibar Expand and Batfish counterexample packets.
5. **Two-person rule as intersection.** For safety-parameter or firmware changes, require two `Change-[:APPROVED_BY]->Person` edges from distinct persons, each with an independent authority path and not in the same `DELEGATED_BY` chain. Present it as Zanzibar's intersection operator applied to dual control. State that you found no prior graph SoD paper.
6. **Attack-path query for C8.** Use BloodHound/MulVAL-style shortest paths from `internet_exposed` controllers to high-value Batches, ranked by value. Cite MulVAL and CyGraph.
7. **Typed relationships over property-filtered generic edges.** The Neo4j GraphGist reported typed relationships ~2x faster. This supports keeping `HAS_RACK|COOLS|HOLDS` distinct.
8. **Safety requirement as a node.** `Category-[:REQUIRES]->Requirement` parallels Paul et al.'s `causesViolation -> SafetyProperty`. Cite it as academic precedent.

**Honest novelty claim (1–2 sentences)**
> Authorization graphs (Zanzibar) and attack/impact graphs (MulVAL, CyGraph, BloodHound) are well established. ColdGuard's contribution is to require both for each OT change: a valid authority path *and* the absence of any harm path derived from what is physically stored in the affected unit, its rack-mates and the fleet, with the deciding paths stored as the decision's evidence. Among the sources we reviewed, we found no system that uses contents-derived physical harm to veto an otherwise authorized control-system change.

**Citations for the README "why a graph" section** (all opened, except those marked)
- Pang et al., "Zanzibar: Google's Consistent, Global Authorization System", USENIX ATC 2019, pp. 33–46. https://www.usenix.org/conference/atc19/presentation/pang
- Ou, Govindavajhala, Appel, "MulVAL: A Logic-based Network Security Analyzer", USENIX Security 2005. https://www.usenix.org/conference/14th-usenix-security-symposium/mulval-logic-based-network-security-analyzer
- Noel, "CyGraph: Cybersecurity Situational Awareness That's More Scalable, Flexible & Comprehensive", Neo4j blog, Oct 2015. https://neo4j.com/blog/cygraph-cybersecurity-situational-awareness/ (a MITRE project on Neo4j; useful because it is directly on-brand for a Neo4j hackathon)
- Fogel et al., "A General Approach to Network Configuration Analysis" (Batfish), NSDI 2015, pp. 469–483. https://www.usenix.org/conference/nsdi15/technical-sessions/presentation/fogel
- Paul, Ponce, Zhang, Garcia, "Towards Cross-Physical-Domain Threat Inference for ICS Defense Adaptation", RICSS '24, ACM. https://doi.org/10.1145/3689930.3695210
- OpenFGA Concepts (contextual tuples, conditions). https://openfga.dev/docs/concepts
- BloodHound introduction (attack paths via graph theory). https://bloodhound.specterops.io/get-started/introduction
- Neo4j Labs, Relate. https://neo4j.com/labs/genai-ecosystem/relate/
- Optional, after verification: Buneman, Khanna, Tan, "Why and Where", ICDT 2001 (provenance framing). Transparency-One Neo4j case study (food traceability).
