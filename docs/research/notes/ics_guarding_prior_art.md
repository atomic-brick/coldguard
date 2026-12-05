# Prior art: guarding, validating and filtering commands to PLCs and building/refrigeration controllers (ColdGuard novelty and positioning)

Research date: Dec 3-5, 2026. Source ranking used: peer-reviewed papers and standards > vendor documentation > blogs and news. "Opened" means the page or PDF was fetched and its text read. Anything known only from search snippets is marked **(unverified)**.

## 1. Academic command and PLC-code verification: the closest research neighbours

### Takeaway
Research has already built (a) bump-in-the-wire verifiers that block unsafe *PLC code* before it runs (TSV), (b) access control that denies an operator's *actuation request* when a physics model says it would push the plant past a limit (CPAC), (c) in-PLC digital twins that predict whether a *command packet* would violate a safety variable (EPPIPS), and (d) physics-based detectors for stealthy attacks (Cárdenas 2011, Urbina 2016, Hadžiosmanović 2014, SAIN 2024). The safety limits in all of them come from the *process* (pressure, line load, tank level), written by engineers. None derives the limit from *what is stored* in the controlled space, and none works across a fleet.

### Cited Findings
**Trusted Safety Verifier (TSV).** S. McLaughlin, S. Zonouz, D. Pohly, P. McDaniel, "A Trusted Safety Verifier for Process Controller Code," NDSS 2014 (DOI 10.14722/ndss.2014.23043). [NDSS page](https://www.ndss-symposium.org/ndss2014/programme/trusted-safety-verifier-process-controller-code/); [PDF](https://patrickmcdaniel.org/pubs/mpmz14.pdf)
- TSV is a minimal TCB. No controller code may run until it passes TSV's physical safety checks, and a violation produces a counterexample test case for operators. It was built on a Raspberry Pi as a bump-in-the-wire that intercepts all controller-bound code. Checks take under 3 minutes on average and under 6 minutes worst case. — [PDF](https://patrickmcdaniel.org/pubs/mpmz14.pdf)
- Safety properties are linear temporal logic (LTL) formulas "previously supplied by process engineers". — [PDF](https://patrickmcdaniel.org/pubs/mpmz14.pdf)
- Stated limits: TSV cannot defend against false data injection (forged sensor data) or PLC firmware exploitation, and it is not secure against a privileged insider with physical access. It assumes a secured channel for uploading properties (e.g. a USB key) and a narrow secure alarm channel. It proposes a physical bypass switch for emergencies, "similar to the emergency stop buttons". — [PDF](https://patrickmcdaniel.org/pubs/mpmz14.pdf)
- Its related work cites Mohan et al. as "a monitor that dynamically checks the safety of plant behavior", a runtime counterpart. — [PDF](https://patrickmcdaniel.org/pubs/mpmz14.pdf)

**CPAC (closest academic neighbour in spirit).** S. Etigowni, D. Tian, G. Hernandez, S. Zonouz, K. Butler, "CPAC: Securing Critical Infrastructure with Cyber-Physical Access Control," ACSAC 2016, Los Angeles, DOI 10.1145/2991079.2991126. [PDF](https://www.cise.ufl.edu/~butler/pubs/acsac16.pdf)
- CPAC "tries to authorize each operation request from legal users" rather than focusing on authentication. It argues that SELinux-style host controls and network firewalls "ignore the underlying physics". — [PDF](https://www.cise.ufl.edu/~butler/pubs/acsac16.pdf)
- From a physical grid model it computes allowed value ranges for each actuation point (a policy boundary margin M = |u* − u0|), and "requests that exceed the calculated range are denied", per operator. Context policies are written in Prolog, e.g. blocking rules triggered by a generator-failure event. — [PDF](https://www.cise.ufl.edu/~butler/pubs/acsac16.pdf)
- Policy checking for a nation-wide grid takes under 150 ms. Prototype on Bachmann PLCs. The threat model covers careless operators and insiders. — [PDF](https://www.cise.ufl.edu/~butler/pubs/acsac16.pdf)

**EPPIPS (digital twin inside the PLC).** A. W. Werth, T. H. Morris, "A digital twin internal to a PLC to detect malicious commands and ladder logic that potentially cause safety violations," *Journal of Cyber Security Technology* 7(2):53–82, 2023, DOI 10.1080/23742917.2023.2171538. — [ORNL record](https://impact.ornl.gov/en/publications/a-digital-twin-internal-to-a-plc-to-detect-malicious-commands-and/)
- It inspects incoming command packets and programs, predicts their effect with a process model, and decides whether a safety violation would occur for critical variables. Tested on virtual water-tank and pipeline testbeds, with 98% and 96% classification accuracy. The abstract says it "can potentially prevent or limit the harm" and does not clearly say it blocks. — [ORNL record](https://impact.ornl.gov/en/publications/a-digital-twin-internal-to-a-plc-to-detect-malicious-commands-and/)

**Cárdenas et al. 2011.** A. A. Cárdenas, S. Amin, Z.-S. Lin, Y.-L. Huang, C.-Y. Huang, S. Sastry, "Attacks against process control systems: risk assessment, detection, and response," ACM ASIACCS 2011, pp. 355–366, DOI 10.1145/1966913.1966959. [PDF](https://users.soe.ucsc.edu/~alacarde/papers/asiaccs11.pdf)
- They argue that anomaly detection focused on the physical system, rather than software or network models, can detect well "with negligible false alarm rates". — [PDF](https://users.soe.ucsc.edu/~alacarde/papers/asiaccs11.pdf)
- They study whether automatic attack response could itself drive the system into an unsafe state. — [PDF](https://users.soe.ucsc.edu/~alacarde/papers/asiaccs11.pdf)
- Time-to-harm precedent: in the Tennessee-Eastman model, a sensor attack took about 20 hours to drive the plant unsafe. "for physical processes with slow-dynamics", operators "may have enough time" to react. A 20-hour DoS never pushed pressure past 2900 kPa (limit 3000 kPa). — [PDF](https://users.soe.ucsc.edu/~alacarde/papers/asiaccs11.pdf)

**Urbina et al. 2016.** D. I. Urbina, J. Giraldo, A. A. Cárdenas, N. O. Tippenhauer, J. Valente, M. Faisal, J. Ruths, R. Candell, H. Sandberg, "Limiting the Impact of Stealthy Attacks on Industrial Control Systems," ACM CCS 2016, pp. 1092–1105, DOI 10.1145/2976749.2978388. [NIST record](https://csrc.nist.gov/pubs/conference/2016/10/24/limiting-the-impact-of-stealthy-attacks-on-ics/final); [PDF](https://users.soe.ucsc.edu/~alacarde/papers/ccs16.pdf)
- Many existing detectors do not limit the impact of stealthy attackers, who inject "just enough" false data to stay hidden. The paper proposes measuring impact against a fixed false-alarm upper bound. — [NIST record](https://csrc.nist.gov/pubs/conference/2016/10/24/limiting-the-impact-of-stealthy-attacks-on-ics/final)
- Findings: stateful tests such as CUSUM beat stateless residual tests at the same false-alarm level. The control algorithm matters as well as the detector. Undetected actuator attacks are harder than undetected sensor false-data injection. — [PDF](https://users.soe.ucsc.edu/~alacarde/papers/ccs16.pdf)

**Process-aware ("semantic") IDS.** D. Hadžiosmanović, R. Sommer, E. Zambon, P. H. Hartel, "Through the Eye of the PLC: Semantic Security Monitoring for Industrial Processes," ACSAC 2014, pp. 126–135, DOI 10.1145/2664243.2664277. — [TU Delft record](https://repository.tudelft.nl/record/uuid:211e8141-9065-44fe-b962-a919ce1d838a)
- A passive, specification-agnostic detector. It extracts process-variable updates from network traffic and builds a prediction model per variable. It was evaluated on traffic from two operational water treatment plants serving about one million people. It is detection only. — [TU Delft record](https://repository.tudelft.nl/record/uuid:211e8141-9065-44fe-b962-a919ce1d838a)

**SAIN (state-aware invariants and PLC runtime monitor).** S. G. Abbas, M. O. Ozmen, A. Alsaheel, A. Khan, Z. B. Celik, D. Xu, "SAIN: Improving ICS Attack Detection Sensitivity via State-Aware Invariants" (USENIX Security 2024 per the authors' file name; venue not confirmed in the text read). — [PDF](https://www.cs.purdue.edu/homes/dxu/pubs/USENIXSec24-SAIN.pdf)
- State-agnostic invariants give "loosely bounded detection thresholds" that stealthy attackers exploit. SAIN derives per-state bounds and enforces them with a PLC-based runtime monitor. Against 17 attacks it showed a 2% false positive rate and 3% overhead. — [PDF](https://www.cs.purdue.edu/homes/dxu/pubs/USENIXSec24-SAIN.pdf)

**RISK (time-to-harm / recovery margin, Sept 2026 preprint).** S. G. Abbas, G. Wang, D. Xu, "RISK: Auditing Industrial Control Systems for Too-Late-to-Recover Vulnerabilities," arXiv 2609.38528, 2026 (preprint; venue not stated). — [arXiv PDF](https://arxiv.org/pdf/2609.38528)
- It defines "too-late-to-recover" (TLTR) attacks, which stay inside control and safety limits yet "drain the available recovery margin before being detected". The paper reports 392 confirmed TLTR attacks across three testbeds, plus one validated at a real fertilizer plant. At detection, the median remaining recovery margin was only 5 to 18 seconds. — [arXiv PDF](https://arxiv.org/pdf/2609.38528)

**Bump-in-the-wire for legacy SCADA.** P. P. Tsang, S. W. Smith, "YASIR: A Low-Latency, High-Integrity Security Retrofit for Legacy SCADA Systems," Proc. IFIP TC-11 SEC 2008, IFIP vol. 278, Springer, pp. 445–459. — [PDF](https://sws.cs.dartmouth.edu/pubs/yasir-sec08.pdf)
- A bump-in-the-wire for serial links that adds authenticity and freshness (optionally privacy) with at most 18 byte-times of overhead. The authors argue retrofit is needed because replacing 20–50-year equipment is "economically infeasible, if not technically impossible". It secures the *channel* and does not judge command semantics. — [PDF](https://sws.cs.dartmouth.edu/pubs/yasir-sec08.pdf)

**Pre-write gating (non-peer-reviewed, recent).** S. Das, "A Setpoint Write Is Not Actuation: Finality for ICS, Grid, and Robot Command," IETF individual Internet-Draft draft-das-ot-actuation-finality-00, Aug 27, 2026. It is informational with no IETF standing. — [IETF datatracker](https://datatracker.ietf.org/doc/html/draft-das-ot-actuation-finality-00)
- A write stays a candidate until an enforcement domain checks the principal, value envelope, mode, interlock and permit-to-work. It then issues single-use authority that the "actuation sink" verifies. The draft targets protocol-valid writes "below the SIS trip threshold" and treats the SIS as the physical backstop. — [IETF datatracker](https://datatracker.ietf.org/doc/html/draft-das-ot-actuation-finality-00)

### Inferences
- The idea "authority is necessary but not sufficient; judge the request by its physical consequence" is **not new**. CPAC (2016) states it directly for power grids, and TSV and EPPIPS do the same for code and commands. ColdGuard must cite these and not claim the general principle.
- ColdGuard's time-to-harm idea has precedent in Cárdenas 2011 (slow dynamics give defenders time) and RISK 2026 (recovery margin). ColdGuard can frame its thermal model as computing a recovery margin per batch.
- TSV checks code, not runtime writes. CPAC, EPPIPS and SAIN check runtime actions. ColdGuard does both kinds of thing: it checks runtime writes (gateway) and updates (update gate), and its watchdog corrects drift after the fact.

### Gaps
- I did not open Mohan et al. (S3A/Simplex) or VetPLC, so they are not cited here.
- I did not read the full EPPIPS paper, so whether it actively drops packets is unconfirmed.
- The SAIN venue is inferred from the URL only.

## 2. Commercial OT firewalls, virtual patching, monitoring and diodes: what each actually blocks

### Takeaway
DPI firewalls such as Tofino block by **protocol allow-list** (function code, register range, unit ID). TXOne blocks inline by signature and per-asset baseline. Nozomi-style platforms are **passive** and alert only. Waterfall diodes block **all** inbound commands in hardware. None of the vendor documents I opened describes checking a written *value* against a physical or contents-derived limit.

### Cited Findings
- **Tofino Xenon Modbus TCP Enforcer LSM (Belden/Hirschmann).** It checks "every Modbus command and response against a list of 'allowed' commands". It is deny-by-default: any function code or register/coil address not on the list "is automatically blocked and reported". Per-connection options are permitted function codes, address range, unit IDs, sanity check, state tracking, and TCP reset or Modbus exception on block. It has a Test mode (all traffic allowed, alerts only) and an Operational mode (traffic filtered). **Lifecycle: Discontinued, last order date 2025-12-31.** — [Belden datasheet](https://catalog.belden.com/techdata/EN/TOFINOXENONModbusTCPLSM_techdata.pdf)
- Press and product-page snippets say Tofino could enforce read-only access to Safety Instrumented Systems and block firmware upgrades while allowing HMI traffic **(unverified)**. — [Automation.com](https://www.automation.com/article/byres-security-adds-modbus-to-tofino-enforcer)
- **TXOne EdgeIPS.** "Deploy inline to block threats", or offline on a SPAN port to watch. It offers "Virtual patching for legacy systems" using ZDI-backed vulnerability signatures and an AI-built per-asset "baseline allowlist". It inspects Modbus, EtherNet/IP, CIP, S7Comm and 180+ other protocols. The product page does not mention function-code allow-listing or value-range checks. — [TXOne EdgeIPS](https://www.txone.com/products/network-defense/edgeips/)
- The 2021 EdgeIPS admin guide's table of contents lists protocol filter profiles that specify allowed ICS commands and Modbus/CIP advanced settings **(unverified, seen in a search snippet only)**. — [EdgeIPS 1.2 AG](https://docs.trendmicro.com/all/ent/txone-eips/1.0/en-us/eips_1.2_ag.pdf)
- **Nozomi Guardian.** It "passively observes and analyzes local network traffic" from mirrored ports or taps. It routes threats into workflows and playbooks, and the page mentions no blocking. — [Nozomi Guardian](https://www.nozominetworks.com/products/guardian)
- **Claroty and Dragos.** Their pages were not opened (the Dragos page returned 404), so I make no claim about their blocking behaviour.
- **Waterfall unidirectional gateways.** Hardware lets data flow one way only, so no inbound command path exists. Remote-control exceptions are HERA (hardware-enforced remote access), WF-Flip (scheduled direction reversal) and WF-Secure Bypass (emergency interactive access). These are vendor claims. — [Waterfall](https://waterfall-security.com/ot-insights-center/ot-cybersecurity-insights-center/unidirectional-security-gateways/)
- NIST confirms the category: OT-specific firewalls "provide built-in parsers for common OT protocols, such as DNP3, CIP, and Modbus, allowing for deep packet inspection"; data diodes "cannot be programmed to allow data to flow in both directions". — [NIST SP 800-82r3, App. E.1](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-82r3.pdf)

### Inferences
- A protocol allow-list can say "writes to register 40012 allowed from the HMI". It cannot say "50°C is unsafe today because unit 7 holds insulin". ColdGuard's command allow-list matches what Tofino and TXOne already do. Its novelty lies in the value check, the contents-derived limits, and the fleet/rack context.
- A diode would have stopped the 2026 attacks but also all legitimate remote management. ColdGuard's position is to keep remote management and judge each write.
- Tofino being discontinued is a useful fact for the README: the classic Modbus DPI enforcer is end-of-life.

### Gaps
- I found no vendor document claiming value-range or setpoint-bound enforcement. That means "not found", not "does not exist".
- Fortinet's OT DPI, Claroty xDome and Dragos were not checked.

## 3. Building automation, HVAC, refrigeration and cold chain

### Takeaway
BAS security research covers BACnet attacks, setpoint and false-data injection, and ML or physics-based detection. Refrigeration and cold-chain security is nearly absent from the academic literature I found. The closest refrigeration art is a patent that uses food thermal properties for *alarms*, not command gating.

### Cited Findings
- G. Li, L. Ren, Y. Fu, Z. Yang, V. Adetola, J. Wen, Q. Zhu, T. Wu, K. S. Candan, Z. O'Neill, "A critical review of cyber-physical security for building automation systems," *Annual Reviews in Control*, 2023, DOI 10.1016/j.arcontrol.2023.02.004. It summarizes attack impacts as signal corruption, delaying and blocking, and covers detection, defense and resilient control. A text search of the extracted PDF found no occurrence of "refrigerat". — [PDF](https://par.nsf.gov/servlets/purl/10482644)
- US 9,752,810 B1, "Refrigeration unit temperature alarm using thermal properties of food to eliminate false alarms" (Jacobson and Lingerfelt; Versid Inc.; granted 2017-09-05, lapsed 2021). It estimates the time until the food spoils and the time until it recovers from the food's thermal properties, and alarms only if spoilage would come first. It is alarm and notification only, with no command blocking. — [Google Patents](https://patents.google.com/patent/US9752810B1/en)
- Other snippet-only items **(unverified)**: patents on spoilage-likelihood per product type (US 12328525) and on compressor control predicting temperature alarms (US 10731906); an INL consequence-driven cyber-informed engineering (CCE) case study on a fictional cheese producer; and news commentary after the 2026 attacks recommending independent temperature alarms that do not depend on the controller (LRQA, Dark Reading, ARC). — [search results: USPTO / INL / LRQA](https://www.lrqa.com/en/insights/articles/when-the-freezer-becomes-the-attack-surface/)

### Inferences
- Contents-aware thermal reasoning exists in refrigeration *alarm* patents. ColdGuard should cite US 9,752,810 honestly and claim the step from alarm to pre-execution gating plus revert, not the idea of a product thermal model.

### Gaps
- I found no peer-reviewed paper on cyberattacks against supermarket or cold-chain refrigeration controllers.
- I did not open the INL cheese CCE study (the URL returned HTML, not a PDF).

## 4. Standards: compensating controls, independent protection layers, and ColdGuard's independent sensor

### Takeaway
NIST SP 800-82r3 explicitly endorses compensating controls for unpatchable legacy OT, and even names DPI firewalls as an example. The SIS/IPL tradition requires protection layers that are independent of the control system and of each other. That maps directly to ColdGuard's sensor that is not on the same controller.

### Cited Findings
- The lifespan of an OT system "can exceed 20 years". When legacy OT cannot support controls, "compensating controls should be considered", for example "a firewall with a deep packet inspection capability that can monitor and block advanced threats". — [NIST SP 800-82r3 §3](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-82r3.pdf)
- Patch management should cover "how to select compensating controls to limit exposure of the vulnerable system when patching is delayed". — [NIST SP 800-82r3](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-82r3.pdf)
- Compensating controls "are not considered exceptions or waivers". The organization must document why the baseline control could not be implemented, how the compensating control gives equivalent capability, and the residual risk accepted. — [NIST SP 800-82r3, App. F](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-82r3.pdf)
- An SIF brings the system "to a safe state when predetermined thresholds are violated". An SIS "is often independent from all other control systems" so that a BPCS failure does not affect it, and it is designed per IEC 61511. — [NIST SP 800-82r3 §2](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-82r3.pdf)
- The IPL concept assumes the BPCS, alarms, operator action, SIS and other layers act independently, "without failures that would potentially disable two or more of the protection layers" (common-cause faults). — [ABB value paper](https://library.e.abb.com/public/f3038ff4f251587585257658006fc0e7/1730%20Layers%20of%20protection%20VP.pdf)
- IEC 62443-3-3 lets a security requirement be met "directly or by a compensating countermeasure", with documentation. The standard text was not opened **(unverified, preview and snippets only)**. — [ISA 62443-3-3 preview](https://www.isa.org/getmedia/d73509e9-b626-4709-a406-be6fc7616b79/ISA-62443-3-3_Preview.pdf)

### Inferences
- ColdGuard's README can map itself to 800-82r3's compensating-control documentation triple: why the baseline control can't be applied (no patch exists), how ColdGuard provides equivalent protection, and what residual risk remains (the honest limits section).
- Ring 3 (independent sensor, `MONITORED_BY` a sensor not on the same controller) is an IPL-style independence requirement. ColdGuard is **not** an IEC 61511 SIS and must say so, but it can borrow the vocabulary: independent, specific, auditable, and free of common-cause failure with the controller.

### Gaps
- I did not open the IEC 61511 text, and the clause numbers are unverified. I also did not open the IEC 62443-3-3 §4.3 wording.

## 5. Novelty check: does prior work judge a command by its consequences for the specific *contents*?

### Takeaway
I found no prior work that gates a controller command by the physical consequence for the *specific stored contents* (batch → product → category → requirement → time to harm), across shared racks and a fleet. The nearest neighbours each have one piece: CPAC has physics-derived per-request deny, EPPIPS predicts consequences per command, RISK reasons about recovery margin, and Versid's patent uses food thermal properties for alarms.

### Cited Findings
- CPAC derives allowed actuation ranges from a grid physics model and denies requests outside them. Its limits come from *process* safety (e.g. line overload) and privacy, not from contents. — [CPAC PDF](https://www.cise.ufl.edu/~butler/pubs/acsac16.pdf)
- EPPIPS predicts whether a command violates limits on "critical variables in the physical system", evaluated on a water tank and a pipeline. — [ORNL record](https://impact.ornl.gov/en/publications/a-digital-twin-internal-to-a-plc-to-detect-malicious-commands-and/)
- TSV's LTL properties are static and supplied by process engineers. — [TSV PDF](https://patrickmcdaniel.org/pubs/mpmz14.pdf)
- US 9,752,810 uses food thermal properties to compare time to spoilage with time to recover, but only to raise alarms. — [Google Patents](https://patents.google.com/patent/US9752810B1/en)
- RISK quantifies the recovery margin consumed before detection. It is an offline audit tool, not a gate. — [arXiv](https://arxiv.org/pdf/2609.38528)
- A targeted search for "consequence-aware command filtering" with refrigeration or spoilage returned only alarm patents and the INL CCE material **(search-level, unverified)**.

### Inferences
- A defensible novelty claim is the *combination*:
  1. Limits derived dynamically from the contents graph, which change as stock changes.
  2. Shared-rack and fleet context that is not in the request itself.
  3. One decision engine across three ways in: gateway, watchdog-revert and update gate.
  4. Graph-path evidence attached to every verdict.
  5. Applied to legacy refrigeration.
- Do not claim the general principle that a command should be judged by its physical consequences, rather than only by who sent it.

### Gaps
- Commercial cold-chain monitoring vendors (e.g. those selling HACCP sensor suites) were not surveyed. Some may offer setpoint-change alerts.

## 6. Known weaknesses of command filtering

### Takeaway
The literature names four recurring failure modes: false positives and alarm fatigue, stealthy attacks below thresholds, bypass via firmware or physical access, and unsafe automatic responses.

### Cited Findings
- Stealthy attackers stay just under thresholds. Loose, state-agnostic bounds are exploitable, and per-state bounds (SAIN) cut false positives to about 2%. — [Urbina PDF](https://users.soe.ucsc.edu/~alacarde/papers/ccs16.pdf); [SAIN PDF](https://www.cs.purdue.edu/homes/dxu/pubs/USENIXSec24-SAIN.pdf)
- Attacks can remain within limits and still drain the recovery margin before detection ("too late to recover"). — [RISK](https://arxiv.org/pdf/2609.38528)
- Firmware exploitation bypasses verified logic, and forged sensor data defeats code checks. Physical insiders are out of scope. An emergency bypass is needed. — [TSV PDF](https://patrickmcdaniel.org/pubs/mpmz14.pdf)
- Automatic response can itself drive a plant unsafe and must be analysed. — [Cárdenas PDF](https://users.soe.ucsc.edu/~alacarde/papers/asiaccs11.pdf)
- NIST warns that normal OT behaviour can look like intrusion and asks organizations to tune and reduce "false positive and nuisance alarms". It also notes that fail-safe events can be triggered by mere loss of communications. — [NIST SP 800-82r3](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-82r3.pdf)
- The 2026 attacks used a *standard* defrost command, which does not trip alarms **(unverified, search snippet)**. — [Dark Reading](https://darkreading.com/ics-ot-security/fresh-european-fridge-attacks-cold-chain-security)

### Inferences
- Slow-drift attacks (one unit a night, small setpoint creep inside limits) are ColdGuard's main stealth risk. They should be an explicit scenario, judged by cumulative time-to-harm and not per-command deltas.
- Watchdog REVERT is an automatic response. Per Cárdenas, it needs its own safety analysis. The planned compressor restart delay and the iced-coil break-glass are the right answers, and the README should say why.

### Gaps
- I did not find an operator-trust or alarm-fatigue study specific to OT command blocking.

## Implications for ColdGuard

### Closest prior art, with a one-line difference for each
| Prior work | One-line difference from ColdGuard |
|---|---|
| TSV (McLaughlin et al., NDSS 2014) | TSV verifies *PLC code* against static engineer-written LTL properties before upload. ColdGuard judges *runtime writes and updates* against limits derived from current contents, and reverts drift. |
| CPAC (Etigowni et al., ACSAC 2016) | Closest in spirit: CPAC denies requests outside physics-derived ranges, but limits come from grid process safety in one plant. ColdGuard's come from what each unit holds, plus rack and fleet context, with graph-path evidence. |
| EPPIPS (Werth & Morris, JCST 2023) | EPPIPS predicts per-command safety on one PLC's process variables. ColdGuard sits outside unmodifiable legacy controllers, reasons across a fleet, and also gates vendor updates. |
| Cárdenas et al. (ASIACCS 2011) and Urbina et al. (CCS 2016) | Detection-centric physics models of sensor and actuator attacks. ColdGuard blocks before execution and uses detection (watchdog) only as the second layer. |
| Hadžiosmanović et al. (ACSAC 2014), SAIN (2024) | Passive or invariant-based monitors learned from traces. ColdGuard's bounds are declared from contents requirements, not learned, so they change the day stock changes. |
| RISK (Abbas et al., arXiv 2026) | An offline audit of recovery margin. ColdGuard computes a per-batch time-to-harm at decision time. |
| YASIR (Tsang & Smith, SEC 2008) | Secures the *channel* (authenticity, freshness). ColdGuard judges the *meaning* of an authenticated command. |
| Tofino / TXOne / Nozomi / Waterfall | Protocol allow-list and signature blocking, passive alerting, or a hard one-way path. None of the documents opened checks written values against contents-derived limits. |
| US 9,752,810 (Versid, 2017) | Uses food thermal properties for spoilage-time *alarms*. ColdGuard uses the same idea to *gate and revert* commands. |

### Ideas to borrow
- **From TSV:** emit a *counterexample* with every BLOCK. ColdGuard's graph path plus the batch and time-to-harm is the analogue, so present it that way. Also borrow TSV's secured property channel (policy changes need two approvers) and its emergency physical bypass, which matches break-glass.
- **From CPAC:** report the *allowed range* for each request ("setpoint allowed up to 4°C for unit 7 today"), not only a yes or no. That helps operators and reduces false holds.
- **From Urbina:** use a stateful, cumulative statistic (CUSUM-like) on the watchdog to catch slow drift, and report impact at a fixed false-alarm budget in the evaluation.
- **From SAIN:** use per-state bounds (cooling, defrost, drip states from the C10 transition graph) rather than one global bound.
- **From RISK and Cárdenas:** frame time-to-harm as a *recovery margin*. HOLD is only safe if the margin exceeds the human review time, so add that as an explicit rule.
- **From Tofino:** deny by default, offer Test (alert-only) and Operational modes for rollout, and return a protocol-correct Modbus exception on block.
- **From NIST 800-82r3:** document the compensating-control triple (why, equivalence, residual risk) in the README.
- **From the IPL tradition:** independence and no common cause for the ring-3 sensor.

### Weaknesses to address in the design or README
1. **Slow drift and stealthy below-threshold attacks.** Judge cumulative time-to-harm, and include a drift scenario. ([Urbina](https://users.soe.ucsc.edu/~alacarde/papers/ccs16.pdf), [RISK](https://arxiv.org/pdf/2609.38528))
2. **Firmware compromise and forged sensors defeat gateway-side checks.** This is why ring 3 must be an independent sensor. State that tampering with both the controller and its sensor is out of scope. ([TSV](https://patrickmcdaniel.org/pubs/mpmz14.pdf))
3. **Automatic REVERT can cause harm**, through compressor short-cycling or fighting a legitimate emergency defrost. Keep the restart delay and break-glass, and analyse them. ([Cárdenas](https://users.soe.ucsc.edu/~alacarde/papers/asiaccs11.pdf))
4. **False holds and nuisance alarms.** Report the false-hold rate honestly (already planned), offer a test mode, and return allowed ranges. ([NIST 800-82r3](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-82r3.pdf))
5. **Bypass paths around the gateway** (vendor modems, flat VLANs, physical access). C9 reachability covers the network side, and physical access stays out of scope.
6. **The contents graph is itself an attack surface.** If stock records are wrong or tampered with, the limits are wrong. Use INCOMPLETE on stale data and protect inventory writes.
7. **Not a safety system.** Say explicitly that ColdGuard is not an IEC 61511 SIS, only borrowing the IPL independence idea.

### Five to eight citations for the README's related-work section
1. S. McLaughlin, S. Zonouz, D. Pohly, P. McDaniel. "A Trusted Safety Verifier for Process Controller Code." NDSS 2014. https://patrickmcdaniel.org/pubs/mpmz14.pdf
2. S. Etigowni, D. Tian, G. Hernandez, S. Zonouz, K. Butler. "CPAC: Securing Critical Infrastructure with Cyber-Physical Access Control." ACSAC 2016. https://www.cise.ufl.edu/~butler/pubs/acsac16.pdf
3. A. A. Cárdenas, S. Amin, Z.-S. Lin, Y.-L. Huang, C.-Y. Huang, S. Sastry. "Attacks against process control systems: risk assessment, detection, and response." ASIACCS 2011. https://users.soe.ucsc.edu/~alacarde/papers/asiaccs11.pdf
4. D. I. Urbina et al. "Limiting the Impact of Stealthy Attacks on Industrial Control Systems." ACM CCS 2016. https://users.soe.ucsc.edu/~alacarde/papers/ccs16.pdf
5. D. Hadžiosmanović, R. Sommer, E. Zambon, P. H. Hartel. "Through the Eye of the PLC: Semantic Security Monitoring for Industrial Processes." ACSAC 2014. https://repository.tudelft.nl/record/uuid:211e8141-9065-44fe-b962-a919ce1d838a
6. A. W. Werth, T. H. Morris. "A digital twin internal to a PLC to detect malicious commands and ladder logic that potentially cause safety violations." J. Cyber Security Technology 7(2), 2023. https://impact.ornl.gov/en/publications/a-digital-twin-internal-to-a-plc-to-detect-malicious-commands-and/
7. P. P. Tsang, S. W. Smith. "YASIR: A Low-Latency, High-Integrity Security Retrofit for Legacy SCADA Systems." IFIP SEC 2008. https://sws.cs.dartmouth.edu/pubs/yasir-sec08.pdf
8. K. Stouffer et al. NIST SP 800-82 Rev. 3, "Guide to Operational Technology (OT) Security," Sept 2023 (compensating controls for legacy OT; SIS independence). https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-82r3.pdf

Optional, if space allows: RISK (arXiv 2026, recovery margin), SAIN (2024, state-aware invariants), and US 9,752,810 (food-thermal spoilage alarms) as the refrigeration-specific neighbour.
