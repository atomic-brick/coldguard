# Evaluation methodology for a security guard: ICS/CPS practice, testbeds, pre-registration, mutation testing, tamper-evident logging, secure-design principles

Researched Dec 3, 2026. Labels used below:
- **Verified**: I opened the URL, and the claim is in the opened text.
- **"(unverified: search snippet only)"**: I saw the claim only in a search-result summary, because the primary page refused fetching or was unreachable. Check these before putting them in the README.
- Several PDFs came back as binary. I extracted their text locally with `pdftotext`. That applies to Crosby & Wallach, Sommer & Paxson, Schneier & Kelsey and Xu & Shrestha. Quotes from these papers come from that extracted text of the PDF at the cited URL.

---

## Q1. How ICS/CPS attack-detection research is evaluated (datasets, testbeds, metrics, baselines)

### Takeaway
Reviewers in this field know the evaluation norms are weak, and they have measured how weak. A 609-paper SoK finds:
- papers use 1.3 datasets on average
- 89.8% of reported metrics are point-based
- 95.4% of papers are not compared against even one other detector
- 157 papers report no quantitative metrics at all

The SoK recommends several datasets, time-aware metrics (including detection delay), public artifacts, and "thinking beyond alerting" (mitigation, recovery and the cost of false alarms). ColdGuard is preventive and acts on its own, so it can beat this bar if it reports event-level, time and impact metrics against several baselines.

### Cited Findings

**SoK on industrial IDS evaluations: scale and datasets**
- Citation: O. Lamberts, K. Wolsing, E. Wagner, J. Pennekamp, J. Bauer, K. Wehrle, M. Henze, "SoK: Evaluations in Industrial Intrusion Detection Research," *Journal of Systems Research (JSys)* 3(1), 2023, doi:10.5070/SR33162445, arXiv:2311.02929 — [arXiv abs](https://arxiv.org/abs/2311.02929)
- It analysed the evaluation methods of 609 publications. The field produced 130 new detection approaches in 2021 alone, and papers evaluate "only 1.3 datasets on average". — [arXiv abs](https://arxiv.org/abs/2311.02929)
- Dataset counts (§4.2):
  - 509 of 609 papers use a single dataset. Only 7 use datasets from two different origins.
  - 33.3% of papers evaluate at least one public dataset.
  - Usage shares: Morris-Gas 11.8%, SWaT 9.0%, BATADAL 1.6%, WADI 1.0%, HAI 1.1%.
  - 16 of the 35 public datasets are used only once.
  - [SoK full text](https://arxiv.org/html/2311.02929)

**SoK: metrics and comparability**
- Metric statistics (§5.1–5.3):
  - Point-based metrics are 89.8% of all metrics reported.
  - Accuracy, precision, recall and F1 together are 59.1%. Only 82 of the 354 papers that use one of these four report all four.
  - Detection delay appears in 48 papers. Time-series-aware metrics appear in only 16.
  - 157 papers report no quantitative metrics.
  - Point-based metrics are skewed for time-dependent ICS data. For example, SWaT attacks last hours and their effects lag behind the attack.
  - [SoK full text](https://arxiv.org/html/2311.02929)
- Detection delay is defined (Appendix B.2.2) as the time between the start of an attack and its first detection. — [SoK full text, part 2](https://arxiv.org/html/2311.02929)
- Comparability (§5.4.2):
  - Papers actually compare against 0.5 related approaches on average. They compare "theoretically" (in text only) against 6.0.
  - 95.4% of papers are not compared against even one other IIDS.
  - Only 21 papers clearly point to their source code.
  - [SoK full text, part 2](https://arxiv.org/html/2311.02929)

**SoK: recommendations (§6)**
- R1: evaluate on more and more varied datasets.
- R2: dataset creators should combine network and process data and provide high-quality labels.
- R3: use standardized, accessible metrics, combining common metrics with time-series-aware ones (dataset creators should predefine them, as HAI does).
- R4: publish implementations, or at least the raw detection outputs, so metrics can be recomputed.
- R5: build continuous feedback loops with operators.
- R6: "Think Beyond Alerting". Consider what follows an alert (fewer false alerts, localization, mitigation, recovery, forensics) and the cost of false alarms.
- Source for all six: [SoK full text, part 2](https://arxiv.org/html/2311.02929)

**iTrust (SUTD) datasets**
- Datasets listed: SWaT, WADI, EPIC, IoT, BATADAL, Blaq_0, CISS.
- Testbeds are "often run non-stop for several days, with and without attacks".
- Data is free to researchers, through a request form that can take up to three working days.
- Since 1 July 2022 iTrust provides no follow-up support for the datasets.
- Source: [iTrust datasets page](https://www.sutd.edu.sg/itrust/itrust-labs/datasets/)
- The old itrust.sutd.edu.sg URL now redirects. — [iTrust page](https://www.sutd.edu.sg/itrust/)

**HAI dataset (ETRI, South Korea)**
- A HIL-augmented ICS testbed with four parts:
  - boiler (Emerson Ovation DCS)
  - turbine (GE Mark VIe)
  - water treatment (Siemens S7-300)
  - dSPACE HIL simulation of steam-turbine and pumped-storage generation
- Versions 20.07, 21.03, 22.04 and 23.05 (HAIEnd).
- HAI 1.0 had 38 attacks.
- The maintainers "strongly recommend" eTaPR (enhanced time-series-aware precision and recall) so that comparisons are fair.
- Papers to cite: HAI 1.0 (USENIX CSET 2020); "Two ICS Security Datasets and Anomaly Detection Contest…" (CSET '21); eTaPR (ACM SAC '22).
- Source: [HAI GitHub](https://github.com/icsdataset/hai)

**Point-adjust inflates scores**
- Citation: S. Kim, K. Choi, H.-S. Choi, B. Lee, S. Yoon, "Towards a Rigorous Evaluation of Time-series Anomaly Detection," arXiv:2109.05257. The arXiv page lists no peer-reviewed venue.
- Under the common "point adjustment" (PA) protocol, even a random anomaly score can become state of the art.
- An untrained model performs comparably to published methods even without PA.
- Source: [arXiv abs](https://arxiv.org/abs/2109.05257)
- The AAAI 2022 venue and the name "PA%K" for their protocol are unverified, because the abs page does not state them.

**GRFICS: an OpenPLC-based virtual ICS testbed**
- Citation: D. Formby, M. Rad, R. Beyah, "Lowering the Barriers to Industrial Control System Security with GRFICS," *2018 USENIX Workshop on Advances in Security Education (ASE 18)*, Baltimore — [USENIX page](https://www.usenix.org/conference/ase18/presentation/formby)
- It virtualizes a whole ICS network, from the operator interface down to a physical process shown in a 3D game engine. — [USENIX page](https://www.usenix.org/conference/ase18/presentation/formby)
- Three VMs: simulation, PLC and HMI.
- The README says "The PLC VM is a modified version of OpenPLC". It uses "an older version of the libmodbus library with known buffer overflow vulnerabilities" on purpose.
- The simulated process is a chemical reaction.
- Source: [GRFICS GitHub](https://github.com/djformby/GRFICS)

**Building-automation (HVAC) testbeds**
- Citation: G. Li, Z. Yang, Y. Fu, L. Ren, Z. O'Neill, C. Parikh, "Development of a hardware-In-the-Loop (HIL) testbed for cyber-physical security in smart buildings," arXiv:2210.11234, presented at the 2023 ASHRAE Winter Conference — [arXiv abs](https://arxiv.org/abs/2210.11234)
- Design:
  - a real-time Modelica emulator of the building and its HVAC
  - real HVAC controllers
  - a BAS server reached over BACnet
  - support for both attack/fault-free and attack/fault-injection experiments
  - [arXiv abs](https://arxiv.org/abs/2210.11234)
- Other HVAC/BAS testbeds (unverified: search snippet only):
  - NREL BUILD-SOS, which uses Alfalfa building simulation plus emulated OT
  - a PNNL HIL testbed that tells DoS attacks apart from physical faults such as a stuck cooling-coil valve
  - a Lucerne (Switzerland) BACS test environment

**Sommer & Paxson on evaluation**
- Sound evaluation "turns out to be more difficult than building the detector itself".
- The primary goal is insight: "What can it detect, and why? What can it not detect, and why not? … Where does it break?"
- Failing to explore these questions is the "#1 reason" anomaly-detection submissions fail.
- Source: [Sommer & Paxson PDF](https://www.icir.org/robin/papers/oakland10-ml.pdf)

### Inferences
- ColdGuard checks are specification-based, not learned. So time-series metrics (point-F1, PA, eTaPR) apply only loosely. The transferable lessons are:
  1. score per attack event, not per sample
  2. report detection delay as the SoK defines it
  3. report impact prevented (SoK R6)
  4. compare against several baselines that are actually run (SoK §5.4.2)
  5. publish raw per-scenario outputs (R4)
- SWaT, WADI, HAI, EPIC and BATADAL are water, power and boiler datasets, not refrigeration. Reviewers will accept their absence if the README says why: there is no public refrigeration attack dataset, so the work uses a published thermal model plus a real runtime. The README should also name these datasets as the standard ones in the field.
- The planned water-treatment example (SCOPE §11) could use SWaT's process stages as its topology, to tie into the field's best-known testbed. This is an inference, not a requirement.
- GRFICS shows that deliberately vulnerable OpenPLC-based testbeds are accepted practice at USENIX workshops. That backs ColdGuard's planted-bug design.

### Gaps
- I found no published security testbed or dataset for supermarket or cold-chain refrigeration controllers. This held for searches on HVAC/BAS testbeds; none covered refrigeration.
- iTrust's per-dataset details (durations, attack counts) are on sub-pages I did not open.

---

## Q2. Critiques of evaluation (Arp et al.; Sommer & Paxson; ICS-specific critiques)

### Takeaway
The canonical critiques name pitfalls that ColdGuard's current plan partly falls into:
- **Sampling bias and data snooping**: the authors write both the scenarios and the checks.
- **Base-rate fallacy**: false holds measured on about 20 benign scenarios, not on realistic volumes.
- **Lab-only evaluation.**
- **Inappropriate threat model**: no adaptive attacker against the guard itself.

Erba & Tippenhauer show that ICS detectors fail against concealment attacks the authors never considered. Sommer & Paxson insist on ground truth gathered by a mechanism orthogonal to the detector.

### Cited Findings

**Arp et al.**
- Citation: D. Arp, E. Quiring, F. Pendlebury, A. Warnecke, F. Pierazzi, C. Wressnegger, L. Cavallaro, K. Rieck, "Dos and Don'ts of Machine Learning in Computer Security," *31st USENIX Security Symposium*, 2022, pp. 3971–3988 — [USENIX page](https://www.usenix.org/conference/usenixsecurity22/presentation/arp)
- They reviewed 30 papers from top security venues over 10 years and found the pitfalls "widespread". — [USENIX page](https://www.usenix.org/conference/usenixsecurity22/presentation/arp)
- The ten pitfalls (all from [dodo-mlsec.org](https://dodo-mlsec.org/)):
  1. sampling bias
  2. label inaccuracy
  3. data snooping
  4. spurious correlations
  5. biased parameter selection (thresholds that depend on the test set)
  6. inappropriate baseline
  7. inappropriate performance measures (ignoring imbalance or the need for low false-positive rates)
  8. base rate fallacy
  9. lab-only evaluation
  10. inappropriate threat model (attacks on the system itself)
- Per-pitfall prevalence appears only in charts, not in the page text.

**Sommer & Paxson**
- Citation: R. Sommer, V. Paxson, "Outside the Closed World: On Using Machine Learning For Network Intrusion Detection," *IEEE Symposium on Security and Privacy*, 2010 — [PDF](https://www.icir.org/robin/papers/oakland10-ml.pdf)
- Challenges named:
  - a very high cost of errors
  - lack of training data
  - a semantic gap between results and what they mean to an operator
  - enormous variability in input
  - fundamental difficulty of sound evaluation
  - the adversarial setting
  - [PDF](https://www.icir.org/robin/papers/oakland10-ml.pdf)
- On false positives: "even a very small rate of false positives can quickly render an NIDS unusable" (citing Axelsson). "limiting false positives must be a top priority". — [PDF](https://www.icir.org/robin/papers/oakland10-ml.pdf)
- On ground truth: "One must collect ground-truth via a mechanism orthogonal (unrelated) to how the detector works". A last-resort compromise is to inject a set of attacks deemed representative. — [PDF](https://www.icir.org/robin/papers/oakland10-ml.pdf)
- Examine false positives by hand and explain them in the semantics of the domain, not in detector terms such as "activity exceeded the distance metric's threshold". Also inspect true positives and true negatives (the "tank vs cloudy sky" story). — [PDF](https://www.icir.org/robin/papers/oakland10-ml.pdf)
- Comparisons with other systems need fair treatment. A comparative study should first reproduce the "foreign" system's reported results. — [PDF](https://www.icir.org/robin/papers/oakland10-ml.pdf)
- On threat models: "operators can make informed decisions only when a system's threat model is clearly stated." — [PDF](https://www.icir.org/robin/papers/oakland10-ml.pdf)
- The paper's footnote separates specification-based detection, which defines allowed activity and flags everything else, from anomaly detection. That is ColdGuard's category. — [PDF](https://www.icir.org/robin/papers/oakland10-ml.pdf)

**Erba & Tippenhauer**
- Citation: A. Erba, N. O. Tippenhauer, "No Need to Know Physics: Resilience of Process-based Model-free Anomaly Detection for Industrial Control Systems," arXiv:2012.03586 (v1 2020, v2 2023)
- Updated version: "Assessing Model-free Anomaly Detection in Industrial Control Systems Against Generic Concealment Attacks," *ACSAC 2022*, doi:10.1145/3564625.3564633
- Findings:
  - three of four detectors from top venues were vulnerable to "Synthetic Sensor Spoofing", which lowered their recall
  - the authors call for more complete attack datasets and more critical evaluation of these detectors
- Source: [arXiv abs](https://arxiv.org/abs/2012.03586)

**Kim et al. on point-adjust**
- See Q1: random scores become state of the art under point adjustment. — [arXiv abs](https://arxiv.org/abs/2109.05257)

### Inferences
These are the pitfalls in the current ColdGuard plan, each mapped to its source:
1. **Circularity (Arp P1, P3, P5).** The same people write the scenarios, the checks, the thresholds and the oracle. A 40/40 score can mean "we tested what we built". Fixes:
   - freeze the checks before writing a held-out scenario set
   - use procedurally generated random fleets and scenarios
   - report held-out results separately
2. **Base-rate fallacy (Arp P8; Sommer & Paxson "high cost of errors").** About 20 benign scenarios cannot estimate an operational false-hold rate. Add a long benign soak: weeks of simulated fleet operations with thousands of legitimate changes. Report false holds per store per month, not as a percentage of scenarios.
3. **Ground truth (Sommer & Paxson).** "Attack succeeded" or "harm" should be labelled by the thermal simulation run with no guard (did any batch pass its limit?). It should not be labelled by the checks' logic, and not only by the plain-Python oracle written from the same spec.
4. **Adaptive attacker (Arp P10; Erba & Tippenhauer).** Add scenarios that target ColdGuard's own assumptions:
   - spoofing the independent sensor while also attacking the controller (declared out of scope, but test and report it as a known miss)
   - drift kept just under thresholds
   - mimicking legitimate change windows
   - replaying a valid approval
5. **Inappropriate baseline (Arp P6; SoK §5.4.2).** Tune B2's thresholds with the same effort as ColdGuard's, and say so. Add a "no guard" row so impact is measured against nothing.
6. **Lab-only (Arp P9).** Running unmodified OpenPLC plus a physical rig partly answers this. Still state it in the limits section.

### Gaps
- I did not read Arp et al.'s per-pitfall prevalence numbers (charts only) or their full recommendation list.
- I did not find Erba et al.'s exact recall reductions.
- The phrase "others on SWaT" turned up survey snippets (Wu & Keogh's dataset-flaw critique; SWaT label discrepancies) that I did not open. Treat those as unverified.

---

## Q3. OpenPLC as a research platform

### Takeaway
OpenPLC is an established research and teaching PLC:
- GRFICS builds on a modified OpenPLC
- security theses and papers attack it (control-logic injection) and harden it ("OpenPLC Aqua")

OpenPLC Runtime v3 itself is now end-of-life and archived, replaced by v4. That fits ColdGuard's "legacy controller" framing, but ColdGuard must pin a commit and say so.

### Cited Findings
- The OpenPLC_v3 README:
  - describes it as a low-cost industrial automation and research platform used in industrial cybersecurity research
  - covers installs for Windows (Cygwin), Linux, Raspberry Pi and Docker (`docker build -t openplc:v3 .`, port 8080)
  - says the project "has reached end of life", is no longer maintained, and is replaced by OpenPLC Runtime v4
  - the repository is archived and read-only
  - the Docker run command uses `--privileged`
  - Source: [OpenPLC_v3 GitHub](https://github.com/thiagoralves/OpenPLC_v3)
- The README did not state the default credentials. The `openplc/openplc` default in SCOPE needs its own source.
- GRFICS's PLC VM is "a modified version of OpenPLC". — [GRFICS GitHub](https://github.com/djformby/GRFICS)
- C. Kim, "Security Issues on the OpenPLC project and corresponding solutions," Master's thesis, arXiv:2509.22664, 2025:
  - threat modelling, vulnerability analysis, and an advanced control-logic injection attack that changes the user program
  - proposes the hardened "OpenPLC Aqua"
  - the abstract names no specific CVEs
  - [arXiv abs](https://arxiv.org/abs/2509.22664)
- Unverified (search snippet only):
  - Alves, Buratto, de Souza, Rodrigues, "OpenPLC: An open source alternative to automation," *IEEE GHTC 2014*, pp. 585–589, doi:10.1109/GHTC.2014.6970342. The bibliography site refused the connection.
  - Alsabbagh, Kim, Langendörfer, IEEE Access 2024, doi:10.1109/ACCESS.2024.3356051, on OpenPLC vulnerabilities and OpenPLC Aqua.

### Inferences
- Cite Alves et al. 2014 for OpenPLC itself, GRFICS for OpenPLC as a testbed, and Kim 2025 / Alsabbagh et al. 2024 for OpenPLC as an attack target. Verify the two unverified entries on IEEE Xplore first.
- End-of-life status strengthens the framing: "an unmaintained controller that will never be patched is exactly the case for a compensating control."
- Avoid `--privileged` in the judges' compose file unless it is needed.

### Gaps
- I did not check NVD for the OpenPLC CVE IDs. That is another researcher's scope, per SCOPE §14.

---

## Q4. Refrigeration or HVAC simulation in security research

### Takeaway
HVAC and building-automation security testbeds exist: Modelica HIL with real BACnet controllers, and simulators plus emulated OT. I found none for commercial refrigeration. ColdGuard's thermal-model-plus-real-runtime setup is closest in spirit to these HIL testbeds and to GRFICS. It can claim to be a first for its domain, worded cautiously ("we found no public…").

### Cited Findings
- The HIL BAS testbed (Modelica HVAC emulator, real controllers, BACnet BAS server, attack/fault injection) is the closest verified analogue. — [arXiv 2210.11234](https://arxiv.org/abs/2210.11234)
- NREL BUILD-SOS and the PNNL HIL testbed (unverified: search snippet only).

### Inferences
- In the README, place ColdGuard's emulated stores as "a simulation-in-the-loop testbed in the tradition of GRFICS and building-HVAC HIL testbeds". Say that every result is labelled with whether it came from a real OpenPLC store or an emulated one, as SCOPE §14 already plans.

### Gaps
- I did not verify any refrigeration-specific security simulation. I did not look into the Larsen et al. 2007 refrigeration benchmark (outside this brief).

---

## Q5. Pre-registration, committed predictions, and ablations

### Takeaway
Pre-registration separates confirmatory claims, which were planned, from exploratory ones, which were found after the fact. Its accepted rules are:
- deviations are allowed if they are disclosed (a "plan, not a prison")
- changes made after seeing results are labelled exploratory

Security venues have no registered-report track that I could verify. Software engineering (MSR) has pioneered registered reports (unverified: snippet). So a sealed-prediction file is unusual and strong in a security hackathon, but only if the seal is externally timestamped and the deviation rules are written in advance.

### Cited Findings
- From the Center for Open Science:
  - preregistration is submitting the research plan to a registry before collecting or analysing data, to separate planned from unplanned work
  - confirmatory analysis minimizes false positives; exploratory analysis is allowed but must be labelled
  - each preregistration needs at least one confirmatory test
  - "your preregistration is a plan, not a prison"
  - before results are seen, updating the plan is acceptable; changes after initial results become exploratory
  - deviations go into a "Transparent Changes" document that the results reference
  - Source: [COS Preregistration](https://www.cos.io/initiatives/prereg)
- The COS page links "The Preregistration Revolution" (PNAS). Nosek, Ebersole, DeHaven, Mellor, PNAS 2018, doi:10.1073/pnas.1708274114 is unverified: PNAS returned 403.
- Lipton & Steinhardt, "Troubling Trends in Machine Learning Scholarship," arXiv:1807.03341 (ICML 2018 Debates):
  - names "failure to identify the sources of empirical gains" as a troubling trend
  - example: emphasizing architectural changes "when gains actually stem from hyper-parameter tuning"
  - this is the standard motivation for ablations
  - [arXiv abs](https://arxiv.org/abs/1807.03341)
- Unverified (search snippet only):
  - registered reports in software engineering were first introduced at MSR (Ernst & Baldassarre, EMSE editorial, doi:10.1007/s10664-022-10277-5; Springer redirected to a login)
  - T. Groß pre-registered meta-research on cyber-security user studies on OSF (2020)

### Inferences
Sealed-prediction protocol for ColdGuard:
1. `predictions.json` includes, for every scenario and every compared system (B0, B1, B2, ColdGuard, each ablation):
   - the verdict
   - batches past limit
   - minutes to harm
   - time to detect
2. Also commit:
   - a hash of the scenario corpus
   - the git commit of the checks under test
   - the scoring script
   - the deviation policy
3. Commit the analysis plan with it: metrics, thresholds for "correct", and how ties and partial credit are scored.
4. Anchor the hash outside the repo. A git commit timestamp is author-controlled and can be rewritten. See Q7.
5. After the run, publish a "Transparent Changes" section listing every scenario or check edited after sealing. Any new scenarios are reported separately as exploratory.
6. Ablations:
   - remove exactly one component each time
   - predict each ablation's effect in advance too
   - report per-scenario deltas, not only totals, so "which graph link does the work" is visible

### Gaps
- I found no verified registered-report track at USENIX Security, S&P, CCS or NDSS.
- I found no peer-reviewed paper on ablation methodology in security specifically.

---

## Q6. Mutation testing of security policies and checks; fault injection; property-based testing

### Takeaway
Mutation analysis is the established way to judge whether a test suite for access-control policies finds faults:
- seed faults with a defined set of mutation operators
- a mutant is "killed" if at least one test fails
- mutation score = killed / non-equivalent mutants
- equivalent mutants are reported separately

XACML research gives a ready-made operator set that maps directly onto ColdGuard's Cypher checks. Reported mutation scores for XACML testing methods vary widely, from 26% to 100%. That makes the mutation score a meaningful, non-trivial number to publish.

### Cited Findings
- Citation: D. Xu, R. Shrestha, "Towards a Theory on Testing XACML Policies," *SACMAT '22*, New York, doi:10.1145/3532105.3535031 — [NSF PAR PDF](https://par.nsf.gov/servlets/purl/10376450)
- Mutation analysis as defined there:
  - mutants are made "by seeding faults into the policy according to a fault model"
  - "A mutant is said to be killed if at least one test fails"
  - a live mutant is either a real gap or "functionally equivalent" (an equivalent mutant)
  - mutation score = killed / total non-equivalent mutants
  - [NSF PAR PDF](https://par.nsf.gov/servlets/purl/10376450)
- Mutation scores of existing XACML testing methods:
  - Cirg 30–60%
  - X-CREATE 75–96%
  - rule-coverage testing 50–63.6%
  - decision coverage 62.5–96.6%
  - MC/DC 97.7–100%
  - some policies score as low as 26% under rule coverage
  - [NSF PAR PDF](https://par.nsf.gov/servlets/purl/10376450)
- XACML 3.0 mutation operators include:
  - PTT (set policy target to true)
  - CRE (change rule effect)
  - RTT (set rule target to true)
  - RER (remove a rule)
  - CRC (change rule-combining algorithm)
  - RPTE (remove a policy-target element)
  - [NSF PAR PDF](https://par.nsf.gov/servlets/purl/10376450)
- Detecting a fault requires a test that meets reachability, necessity and propagation constraints. — [NSF PAR PDF](https://par.nsf.gov/servlets/purl/10376450)
- Unverified (search snippet only):
  - E. Martin, T. Xie, "A Fault Model and Mutation Testing of Access Control Policies," *WWW 2007*, the origin of policy mutation testing. The WWW'07 site and the NCSU tech-report server were unreachable.
  - J. Hwang, T. Xie, F. Chen, A. X. Liu, "Systematic Structural Testing of Firewall Policies," *IEEE SRDS 2008*, pp. 105–114. Packet sets with higher structural (rule, predicate, clause) coverage found more injected faults. dblp blocked automated access.
- Property-based testing: D. R. MacIver, Z. Hatfield-Dodds et al., "Hypothesis: A new approach to property-based testing," *JOSS* 4(43):1891, 2019, doi:10.21105/joss.01891, tagged "test-case generation" and "test-case reduction" — [JOSS](https://joss.theoj.org/papers/10.21105/joss.01891)

### Inferences
Map XACML operators to ColdGuard checks, so the mutation tests follow a published fault model instead of ad-hoc "break it":

| XACML operator | ColdGuard mutant |
|---|---|
| CRE | flip a check's verdict (HOLD becomes ALLOW) |
| RER | delete a check, or one `MATCH` path, such as the rack edge |
| RTT/PTT | delete a `WHERE` guard, so the check applies to every unit/command |
| CRC | change how verdicts combine (any-RED to majority) |
| Boundary mutants (classic) | off-by-one on limits and time windows; `<` to `<=` |
| Path-length mutants | change a quantified path pattern's `{1,3}` to `{1,1}` |

- Report the mutation score as killed / non-equivalent. List equivalent mutants explicitly, with the reason each is equivalent.
- Run the mutants against three test sources and show which source kills which mutant:
  1. the scenario corpus
  2. the differential oracle on random fleets (Hypothesis-generated)
  3. property tests
- C11 (the policy-weakening check) is itself a mutation detector: removing a check or widening a limit is exactly a CRE, RER or RTT mutant. ColdGuard can therefore run its own mutation operators as "malicious guard releases". That is a neat closed loop for the demo.
- Planted bugs are fault injection at the system level. Report them in a containment matrix:
  - rows: bug
  - columns: direct-to-controller result vs through ColdGuard
  - outcome: unreachable / not forwarded / caught and reverted / missed
  - include at least one bug ColdGuard is expected not to contain, so the matrix is not trivially all green

### Gaps
- I could not open Martin & Xie 2007 or Hwang et al. 2008. Verify those citations on ACM DL / IEEE Xplore manually.
- I did not verify the original QuickCheck paper (Claessen & Hughes, ICFP 2000).

---

## Q7. Tamper-evident logging: what hash chains do and don't guarantee

### Takeaway
A plain hash chain proves internal consistency only relative to a head value you already trust. On its own it does not stop:
- **truncation**: drop the tail
- **tail rewrite**: recompute the chain after the edit point
- **wholesale replacement**: rebuild the whole log

All three classic sources agree on the fix:
- commit the chain's current state regularly to a party or place the logger does not control
- audit against those commitments

Crosby & Wallach add that hash-chain proofs grow linearly with the log, and that commitments must be gossiped to stop forked (split) views. CT (RFC 9162) uses Merkle trees with inclusion and consistency proofs. It still admits that a log can show different views to different clients unless something outside it catches that.

### Cited Findings

**Schneier & Kelsey**
- Citation: B. Schneier, J. Kelsey, "Secure Audit Logs to Support Computer Forensics," *ACM Transactions on Information and System Security* 1(3), 1999, pp. 159–176 — [Schneier.com page](https://www.schneier.com/academic/archives/1999/05/secure_audit_logs_to.html)
- Guarantee: entries made before the logging machine is compromised are unreadable to the attacker, and "impossible to undetectably modify or destroy". — [PDF](https://www.schneier.com/wp-content/uploads/2016/02/paper-auditlogs.pdf)
- Limits:
  - after compromise, an attacker can write anything to the log
  - "no cryptographic method can be used to actually prevent the deletion of log entries". That takes write-once hardware (WORM, paper).
  - cryptography can only detect deletion, "assuming U eventually manages to communicate with T" (the trusted machine)
  - [PDF](https://www.schneier.com/wp-content/uploads/2016/02/paper-auditlogs.pdf)
- Mechanism:
  - each entry's authentication key is hashed forward and the old key erased
  - each entry carries a hash-chain element that authenticates all earlier entries
  - the log starts by irrevocably committing A0 to the trusted machine T
  - an attacker "can delete a block of entries or the entire log file" but cannot forge entries, and T will see that entries were deleted
  - [PDF](https://www.schneier.com/wp-content/uploads/2016/02/paper-auditlogs.pdf)
- The truncation problem, explicitly: without extra measures it is impossible to tell a log from a system that crashed at 12:10 from one taken over at 2:00 whose records since 12:10 were truncated. Their fix is a pre-written "Abnormal Shutdown" entry in nonvolatile storage. Otherwise "an attacker can silently truncate the log." — [PDF](https://www.schneier.com/wp-content/uploads/2016/02/paper-auditlogs.pdf)
- Cross-linking: cross-authenticating logs across several machines makes back-alteration impractical, because each machine "keeps having to commit to its log's current state on other uncompromised machines." — [PDF](https://www.schneier.com/wp-content/uploads/2016/02/paper-auditlogs.pdf)

**Crosby & Wallach**
- Citation: S. A. Crosby, D. S. Wallach, "Efficient Data Structures for Tamper-Evident Logging," *18th USENIX Security Symposium*, 2009 — [PDF](https://www.usenix.org/legacy/event/sec09/tech/full_papers/crosby.pdf)
- Threat model: an untrusted logger, kept honest by auditors. "Tamper-evidence requires auditing. If the log is never examined, then tampering cannot be detected." — [PDF](https://www.usenix.org/legacy/event/sec09/tech/full_papers/crosby.pdf)
- Without extra mechanisms, "an untrusted logger is free to have different snapshots make inconsistent claims about the past". A dishonest logger may roll back the log and create a new fork. This is caught only if auditors hold earlier commitments and demand incremental (consistency) proofs. — [PDF](https://www.usenix.org/legacy/event/sec09/tech/full_papers/crosby.pdf)
- Commitments must be redistributed to auditors right away ("such as a gossip protocol"), or the logger can publish them publicly so every auditor sees the same one. — [PDF](https://www.usenix.org/legacy/event/sec09/tech/full_papers/crosby.pdf)
- Classic hash chains (C_i = H(C_{i-1} || X_i)):
  - proofs must include every intermediate event
  - they are "only feasible with low event volumes"
  - for 80M events, a history tree gives a ~3 KB proof where a chain needs ~40M hashes
  - [PDF](https://www.usenix.org/legacy/event/sec09/tech/full_papers/crosby.pdf)
- They distinguish the weaker "forward integrity" threat model (Bellare & Yee 1997; Schneier & Kelsey). There the logger is honest until a Byzantine failure. Even so, incremental auditing is still needed to prevent rollback and forking. — [PDF](https://www.usenix.org/legacy/event/sec09/tech/full_papers/crosby.pdf)

**Certificate Transparency (RFC 9162)**
- Citation: B. Laurie, E. Messeri, R. Stradling, "Certificate Transparency Version 2.0," RFC 9162 (Experimental), Dec 2021. It obsoletes RFC 6962. — [RFC Editor](https://www.rfc-editor.org/rfc/rfc9162.html)
- What it provides:
  - Merkle trees give the append-only property
  - inclusion proofs show a leaf is in the tree
  - consistency proofs "prove the append-only property", showing an older tree head is a prefix of a newer one
  - logs periodically produce Signed Tree Heads
  - [RFC Editor](https://www.rfc-editor.org/rfc/rfc9162.html)
- What it admits: auditing "can be circumvented by a misbehaving log that shows different, inconsistent views of itself to different clients". Clients "SHOULD also verify consistency between the provided STH and an STH it knows about". Monitors "MUST at least inspect every new entry". — [RFC Editor](https://www.rfc-editor.org/rfc/rfc9162.html)

### Inferences
What ColdGuard's planned chain does and does not show:
- **Detects:** edits to any entry before a head hash the verifier already trusts.
- **Does not detect:**
  - truncation of the tail
  - rewriting the tail and recomputing hashes (no secret is needed for an unkeyed SHA-256 chain)
  - replacing the whole `.rl` file, unless the head or count was recorded somewhere outside the attacker's control
- **Replay** proves the decision is deterministic. It does not prove the log is authentic.

### Gaps
- I did not verify external timestamping services (OpenTimestamps, RFC 3161 TSAs, Sigstore Rekor).

---

## Q8. Saltzer & Schroeder principles and ColdGuard's three rings

### Takeaway
The eight classic principles, plus the paper's two extra ones ("work factor" and "compromise recording"), map cleanly onto ColdGuard's rings. Citing them gives the threat-model section a recognized structure.

### Cited Findings
- Citation: J. H. Saltzer, M. D. Schroeder, "The Protection of Information in Computer Systems." The opened page notes:
  - presentation at the 4th ACM SOSP (Oct 1973)
  - a revised version in CACM 17(7) (July 1974)
  - manuscript received Oct 11, 1974 and revised Apr 17, 1975, which matches the *Proceedings of the IEEE* 63(9), Sept 1975 version
  - "Proc. IEEE 63(9):1278–1308" was not shown on the opened text and is unverified
  - [UVA copy](https://www.cs.virginia.edu/~evans/cs551/saltzer/)
- Definitions (all from the [UVA copy](https://www.cs.virginia.edu/~evans/cs551/saltzer/)):
  - Economy of mechanism: "Keep the design as simple and small as possible."
  - Fail-safe defaults: "Base access decisions on permission rather than exclusion."
  - Complete mediation: "Every access to every object must be checked for authority."
  - Open design: "The design should not be secret."
  - Separation of privilege: "a protection mechanism that requires two keys to unlock it is more robust and flexible…"
  - Least privilege: "…operate using the least set of privileges necessary to complete the job."
  - Least common mechanism: "Minimize the amount of mechanism common to more than one user and depended on by all users."
  - Work factor: "Compare the cost of circumventing the mechanism with the resources of a potential attacker."
  - Compromise recording: mechanisms "that reliably record that a compromise of information has occurred" can stand in for more elaborate ones.

### Inferences
Principle-to-ring mapping, for the README threat-model section:

| Principle | Ring 1: can't reach | Ring 2: can't trigger | Ring 3: can't cause harm |
|---|---|---|---|
| Complete mediation | Gateway is the only path. C9 proves there is no Internet-to-Controller route that avoids the Gateway. | Every command is checked, including vendor updates (C7) and ColdGuard's own updates (§16). | Watchdog re-checks the physical state continuously, not only at command time. |
| Fail-safe defaults | Default-deny network segment | Allow-list of about 6 commands, field bounds, unknown means reject. Guard down means fail closed. | On doubt, revert to the last safe settings. Compressor restart delay. |
| Economy of mechanism | One small proxy | Rebuild a clean request instead of parsing and forwarding raw traffic | One small revert action |
| Least privilege | Per-controller routes only | `ALLOWED_FOR` per controller model. MCP and UI open the store read-only. | Watchdog can only REVERT, not issue arbitrary writes (if designed so) |
| Separation of privilege | — | RED changes and policy changes need two approvers with independent authority paths | Independent sensor that is not on the same controller ("two keys" to believe a state) |
| Least common mechanism | Store-local guard (edge-first U4), so one store's failure is not shared | — | Sensor path separate from the control path |
| Open design | Published checks, published eval, sealed predictions | | |
| Compromise recording | | | Hash-chained, externally anchored Evaluation log, and replay |
| Work factor | Attacker must defeat gateway + allow-list + independent sensor, which is the stated out-of-scope combination | | |

### Gaps
- I did not verify the exact Proc. IEEE page numbers from an opened page.

---

## Implications for ColdGuard

### A. Concrete changes to the evaluation plan (SCOPE §6, §12 U3/U6, §13)

**1. Fix the circularity pitfall (Arp P1/P3/P5).** Split the corpus:
- **Dev set:** the ~40 hand-written scenarios.
- **Held-out set:** written after the checks are frozen and sealed. Ideally the author has not seen the Cypher, for example a separate person or session given only the threat model.
- **Generated set:** random fleets and attacks from Hypothesis strategies.

Report the three separately. A drop from dev to held-out is the honest, credible number. Freeze thresholds before running the held-out set, and say so (Arp P5, "biased parameter selection").

**2. Ground truth independent of the checks (Sommer & Paxson).** Label each scenario as harmful or harmless by running the thermal model with no guard: did any batch pass its limit, and when? Keep the plain-Python oracle as a differential test of the implementation, not as ground truth. Both share the spec, so they can share errors. Say this in the README.

**3. Add a benign soak to beat the base-rate fallacy (Arp P8).** Simulate N store-weeks of normal operations (defrosts, restocks, staged firmware, seasonal tweaks) with thousands of legitimate changes. Report false holds per store per month and operator-minutes per false hold. Hand-inspect every false hold and explain it in operator terms (Sommer & Paxson).

**4. Metrics to add or define precisely.** Score per attack event, not per poll sample (SoK; Kim et al. on point-adjust). Define these in the sealed plan:
- **Time to detect**: attack start to first HOLD or alert (SoK App. B.2.2).
- **Time to revert**: attack start to restored safe state.
- **Physical impact**:
  - peak product temperature
  - degree-minutes above limit
  - batches past limit
  - modelled stock value lost
  Each is reported for no guard, B0, B1, B2, ColdGuard and the ablations. This is SoK R6 "think beyond alerting".
- **Alerts per incident.**
- **False holds per store-month.**
- **Mutation score** = killed / non-equivalent.
- **Containment matrix** for planted bugs.

Publish per-scenario raw outputs as CSV/JSON (SoK R4).

**5. Baselines (SoK §5.4.2; Arp P6).** Keep B0–B2 and add a **"no guard"** row. Give B2 the same threshold tuning effort, and document it. Optionally reuse an existing open-source detector as a baseline, but only if it can be run fairly.

**6. Adaptive-attacker and known-miss scenarios (Arp P10; Erba & Tippenhauer).** Include attacks designed to beat ColdGuard:
- sub-threshold drift
- attacks inside approved windows
- replayed approvals
- sensor spoofing plus controller tampering (declared out of scope)
- a slow multi-store campaign under the C6 correlation threshold

Predict them as misses where appropriate. A sealed prediction that says "we will miss this" and then does is very credible.

**7. Ablations.** Remove one component at a time (rack edges, contents, fleet correlation). Add predictions per ablation to the sealed file, and report per-scenario deltas (Lipton & Steinhardt on sources of gains).

**8. Pre-registration hygiene (COS).** The sealed bundle contains:
- `predictions.json`
- `analysis_plan.md` (metrics, scoring rules, partial credit)
- the scenario-corpus hash
- the checks' commit hash
- the scoring-script hash

After the run, publish a "Transparent Changes" list. Anything added after sealing is labelled exploratory.

**9. Mutation tests follow a published fault model.** Use the XACML operators adapted to Cypher (CRE, RER, RTT/PTT, CRC) plus boundary and path-length mutants. Report equivalent mutants. Show which test source kills each mutant. Reuse the same operators as C11's "malicious guard release" demo.

**10. Planted bugs.** Report a containment matrix per bug, split into unreachable / not forwarded / caught and reverted / missed. Cite GRFICS's intentionally vulnerable libmodbus as precedent. Include at least one bug outside the threat model to show the boundary.

**11. Label provenance.** Every result row says real OpenPLC / emulated / physical rig (already planned in §14). This guards against the "lab-only" critique.

**12. OpenPLC v3.** It is end-of-life and archived:
- pin the exact commit
- cite the archival notice as evidence of the "unpatchable legacy" problem
- avoid `--privileged` in compose if possible
- find a separate source for the `openplc/openplc` default, since the README does not state it

### B. How to anchor the hash chain
The goals are to make truncation, tail rewrite and wholesale replacement detectable, and to make the sealed predictions' timestamp credible.

1. **Keyed, forward-evolving entries (Schneier & Kelsey).**
   - Each Evaluation record holds `seq`, `prev_hash`, `entry_hash`, and an HMAC under a key that is hashed forward and the old value erased after each entry.
   - The initial key K0 / A0 is committed to a trusted party (an offline key file held by the user, or the fleet node).
   - Then an attacker who takes the gateway host later cannot forge earlier entries. They can only delete, and deletion is detectable.
2. **Periodic signed checkpoints** `{store_id, seq, head_hash, timestamp}`:
   - signed with an Ed25519 key that is not on the controller network
   - pushed to places the store host cannot rewrite:
     - (a) the fleet graph: other stores cross-sign each other's checkpoints, Schneier & Kelsey's cross-authentication
     - (b) a public GitHub commit or issue comment, so a third party timestamps it
     - (c) optionally a public timestamping service (OpenTimestamps / RFC 3161; not verified here)
   - Verification checks `seq` monotonicity and that every anchored checkpoint is a prefix of the current log. This is a consistency check in RFC 9162 terms.
   - Result: truncation below the last anchored `seq` is detected.
3. **Abnormal-shutdown marker (Schneier & Kelsey).**
   - Pre-write a "pending" marker so that crashes can be told apart from truncation.
   - At least record a clean-close entry, and treat a missing close as "possible truncation" in `coldguard replay`.
4. **Optional upgrade: Merkle tree with inclusion and consistency proofs** (RFC 9162 / Crosby & Wallach).
   - `replay` can then prove that one decision is in the log, and that today's log extends yesterday's checkpoint, without shipping the whole chain.
   - Hackathon-scale event counts make a linear chain acceptable. Crosby & Wallach say chains are "only feasible with low event volumes", which is ColdGuard's case. State that trade-off.
5. **Seal the predictions with the same machinery.**
   - Put the SHA-256 of the sealed bundle in a public, third-party-timestamped place (a GitHub issue/release or Devpost update) before the run, not only in a local git commit, because commit dates are author-set.
6. **State the residual risk in the README.**
   - Entries written after the last anchor, on a fully compromised gateway host, can be dropped or rewritten. That host is already out of scope (SCOPE §13).
   - `replay` proves that decisions are reproducible from logged inputs. Only the anchors prove the log is authentic.

### C. Citations for the README

**Evaluation section**
- Arp et al., "Dos and Don'ts of Machine Learning in Computer Security," USENIX Security 2022, pp. 3971–3988. https://www.usenix.org/conference/usenixsecurity22/presentation/arp (pitfall checklist: say which pitfalls you address and how)
- Sommer & Paxson, "Outside the Closed World: On Using Machine Learning for Network Intrusion Detection," IEEE S&P 2010. https://www.icir.org/robin/papers/oakland10-ml.pdf (orthogonal ground truth, cost of false positives, explain FPs semantically, fair comparison)
- Lamberts et al., "SoK: Evaluations in Industrial Intrusion Detection Research," JSys 3(1), 2023, doi:10.5070/SR33162445. https://arxiv.org/abs/2311.02929 (detection-delay definition, comparability, R1–R6)
- Erba & Tippenhauer, "Assessing Model-free Anomaly Detection in ICS Against Generic Concealment Attacks," ACSAC 2022, doi:10.1145/3564625.3564633 (arXiv:2012.03586). https://arxiv.org/abs/2012.03586 (why adaptive-attacker scenarios are included)
- Kim et al., "Towards a Rigorous Evaluation of Time-series Anomaly Detection," arXiv:2109.05257. https://arxiv.org/abs/2109.05257 (why event-level scoring, not point-adjust)
- Datasets and testbeds named for context:
  - iTrust SWaT/WADI/EPIC/BATADAL, https://www.sutd.edu.sg/itrust/itrust-labs/datasets/
  - HAI, https://github.com/icsdataset/hai
- Testbeds:
  - Formby, Rad, Beyah, "Lowering the Barriers to ICS Security with GRFICS," USENIX ASE 2018, https://www.usenix.org/conference/ase18/presentation/formby
  - Li et al., HIL testbed for smart-building cyber-physical security, arXiv:2210.11234, https://arxiv.org/abs/2210.11234
- OpenPLC:
  - Alves et al., IEEE GHTC 2014, doi:10.1109/GHTC.2014.6970342 *(verify)*
  - OpenPLC_v3 repo (EOL notice), https://github.com/thiagoralves/OpenPLC_v3
  - Kim, arXiv:2509.22664, https://arxiv.org/abs/2509.22664
- Mutation testing:
  - Xu & Shrestha, "Towards a Theory on Testing XACML Policies," SACMAT '22, doi:10.1145/3532105.3535031, https://par.nsf.gov/servlets/purl/10376450
  - Martin & Xie, "A Fault Model and Mutation Testing of Access Control Policies," WWW 2007 *(verify)*
  - Hwang, Xie, Chen, Liu, "Systematic Structural Testing of Firewall Policies," SRDS 2008 *(verify)*
- Property-based testing: MacIver, Hatfield-Dodds et al., "Hypothesis: A new approach to property-based testing," JOSS 4(43):1891, 2019. https://joss.theoj.org/papers/10.21105/joss.01891
- Pre-registration:
  - Center for Open Science, Preregistration, https://www.cos.io/initiatives/prereg
  - Nosek et al., "The preregistration revolution," PNAS 2018, doi:10.1073/pnas.1708274114 *(verify)*
- Ablations: Lipton & Steinhardt, "Troubling Trends in Machine Learning Scholarship," arXiv:1807.03341. https://arxiv.org/abs/1807.03341

**Threat-model and design section**
- Saltzer & Schroeder, "The Protection of Information in Computer Systems," Proc. IEEE 63(9), 1975 *(verify pages: 1278–1308)*. https://www.cs.virginia.edu/~evans/cs551/saltzer/ (principle-to-ring table above)
- Schneier & Kelsey, "Secure Audit Logs to Support Computer Forensics," ACM TISSEC 1(3):159–176, 1999. https://www.schneier.com/academic/archives/1999/05/secure_audit_logs_to.html
- Crosby & Wallach, "Efficient Data Structures for Tamper-Evident Logging," USENIX Security 2009. https://www.usenix.org/legacy/event/sec09/tech/full_papers/crosby.pdf
- Laurie, Messeri, Stradling, RFC 9162 "Certificate Transparency Version 2.0," 2021 (obsoletes RFC 6962). https://www.rfc-editor.org/rfc/rfc9162.html
- Sommer & Paxson 2010 again, for "operators can make informed decisions only when a system's threat model is clearly stated."
