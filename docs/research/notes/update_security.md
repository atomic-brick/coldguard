# Securing software/firmware updates, staged rollout, rollback and dual authorization: grounding for ColdGuard's update gate (C7) and self-update design (C11, §16)

Research date: Dec 3, 2026. Every URL below was opened, either directly or as a downloaded PDF whose text was extracted and read. Items seen only in search-result snippets are marked **(unverified)**.

---

## 1. Update-security frameworks (TUF, Uptane, in-toto, SLSA, Sigstore): threats covered, mechanisms used, and whether any judge an update by its operational effect

### Takeaway
TUF and Uptane are compromise-resilient designs. They use role separation, (t, n) threshold signatures, explicit and implicit revocation, offline keys for high-value roles, and freshness and snapshot metadata. Together these defeat rollback, freeze, mix-and-match, malicious-mirror and key-compromise attacks. in-toto, SLSA and Sigstore cover provenance, integrity and the build supply chain. **None of the five frameworks evaluates what an update will do to the system or the physical process it controls.** All of them answer "is this the authentic, intended, untampered artifact from the right party?" They do not ask "is it safe to install here, now?"

### Cited Findings
**TUF (The Update Framework)**
- The TUF security page lists the attacks TUF is designed to prevent:
  - arbitrary software installation
  - endless data (download limited by the expected size in metadata)
  - extraneous dependencies
  - fast-forward (inflated version numbers make legitimate updates look like rollbacks)
  - indefinite freeze (attacker keeps serving files the client has already seen)
  - malicious mirrors preventing updates
  - mix-and-match (files that never existed together in the repository)
  - rollback (older, vulnerable files)
  - vulnerability to key compromise (fewer keys than the threshold)
  - wrong software installation

  — [TUF Security](https://theupdateframework.io/docs/security/)
- The same page states the design principles. Trust should expire if not renewed and should be compartmentalized. Compromise-resilience comes from "fast and secure key replacement and revocation", "minimal trust placed in keys that are at high risk" and "Multiple key usage and a threshold/quorum of signatures". Clients verify their whole view of the repository, not just single files, and never accept files older than ones already seen. — [TUF Security](https://theupdateframework.io/docs/security/)
- Samuel, Mathewson, Cappos and Dingledine, "Survivable Key Compromise in Software Update Systems", ACM CCS '10, Oct 4–8, 2010, Chicago. The abstract says: "Today's software update systems have little or no defense against key compromise." The paper identifies "three classes of information whose authenticity and integrity are critical" and designs TUF to increase "resilience to key compromise". — [CCS 2010 paper PDF](https://theupdateframework.io/papers/survivable-key-compromise-ccs2010.pdf)
- The paper's Table 1 maps three information classes to vulnerabilities:
  - Content of updates → Malicious software
  - Timeliness of updates → Freeze attack
  - Repository state → Metadata inconsistency

  It lists four design principles: responsibility separation (§6.1), multi-signature trust (§6.2), explicit and implicit revocation (§6.3), and minimizing risk with offline keys. — [CCS 2010 paper PDF](https://theupdateframework.io/papers/survivable-key-compromise-ccs2010.pdf)
- On threshold signatures (§6.2): "the signatures of at least t signers are required out of a set of n potential signers. An attacker who compromises t − 1 keys cannot successfully attack any clients." The paper separates two mechanisms. Threshold signatures use several keys within one role. Responsibilities can also be "shared between roles with separate keys". — [CCS 2010 paper PDF](https://theupdateframework.io/papers/survivable-key-compromise-ccs2010.pdf)
- On revocation (§6.3), the paper says "Implicit revocation occurs when trust is revoked automatically when some criteria is met", for example signature expiry. With explicit revocation, the trust-delegating role signs a message withdrawing trust. — [CCS 2010 paper PDF](https://theupdateframework.io/papers/survivable-key-compromise-ccs2010.pdf)
- Precedent that a valid signature does not mean safe content: an attacker "was able to sign multiple malicious versions of the OpenSSH software with the Red Hat signing key". Red Hat believed the key itself was not stolen, but "once the malicious software was signed, there was no secure way to revoke the key or the client's trust". — [CCS 2010 paper PDF](https://theupdateframework.io/papers/survivable-key-compromise-ccs2010.pdf)
- In TUF's framing, "malicious software" is a threat only in the sense of content an unauthorized party injected. The paper's defenses all concern who signed which metadata. None inspects behaviour. (Inference from the paper's structure; the paper never claims to evaluate update behaviour.) — [CCS 2010 paper PDF](https://theupdateframework.io/papers/survivable-key-compromise-ccs2010.pdf)

**Uptane (automotive OTA)**
- Kuppusamy, DeLong and Cappos, "Securing Software Updates for Automotives Using Uptane", USENIX ;login: Summer 2017, Vol. 42, No. 2. — [USENIX ;login: page](https://www.usenix.org/publications/login/summer2017/kuppusamy); [PDF](https://www.usenix.org/system/files/login/articles/login_summer17_12_kuppusamy.pdf)
- Uptane inherits TUF's four principles. Its roles are root, timestamp, snapshot and targets. "a threshold number of signatures may be required to sign a metadata file, so that a single key compromise is insufficient to publish malicious images". Keys are revoked explicitly, or implicitly through expiration timestamps. "offline keys can minimize the risk of a key compromise for high-value roles". — [;login: PDF](https://www.usenix.org/system/files/login/articles/login_summer17_12_kuppusamy.pdf)
- Uptane uses two repositories:
  - The **Image repository** uses offline keys to sign metadata about all images. It "provides compromise-resilience but not on-demand customization".
  - The **Director repository** "uses online keys" to tell each vehicle what to install next, "given information about what they have currently installed".
  - "vehicles install images only if both repositories agree". The Director is "more likely to contain vulnerabilities that can be remotely exploited", so separating the repositories stops an attacker who compromises one repository from distributing malicious images.

  — [;login: PDF](https://www.usenix.org/system/files/login/articles/login_summer17_12_kuppusamy.pdf)
- ECUs verify in one of two ways. Primaries perform **full verification**: Director choices must match the Image repository. **Partial verification** checks only the Director's signatures. An attacker who compromises the Director but not the primaries "may be able to cause both types of ECUs to fail to interoperate", because they control which images go where. The paper notes "it is possible to limit the attackers' choices by including metadata that prevent ECUs from installing incompatible or conflicting images". — [;login: PDF](https://www.usenix.org/system/files/login/articles/login_summer17_12_kuppusamy.pdf)
- The original Uptane paper is Kuppusamy et al., "Uptane: Securing Software Updates for Automobiles", escar Europe 2016. It is hosted at uptane.org/papers/kuppusamy_escar_16.pdf. **(unverified: search snippet only; PDF not opened)** — [uptane.org PDF link](https://uptane.org/papers/kuppusamy_escar_16.pdf)

**in-toto, SLSA, Sigstore**
- in-toto "is designed to ensure the integrity of a software product from initiation to end-user installation". It lets users "verify if a step in the supply chain was intended to be performed" and that "the step was performed by the right actor". The overview page says nothing about evaluating the product's runtime or operational behaviour. — [in-toto: What is in-toto](https://in-toto.io/docs/what-is-in-toto/)
- SLSA v1.0's threat model has these parts:
  - source threats (A–C), which "SLSA v1.0 does not address" except through provenance checks for building from modified source
  - build threats (E–H), covered by the Build track through provenance verification
  - dependency threats, only if dependency provenance is verified
  - availability threats ("SLSA v1.0 does not address availability threats")

  The page does not claim SLSA judges whether software is safe. Provenance only claims an artifact was built a certain way. — [SLSA v1.0 Threats](https://slsa.dev/spec/v1.0/threats)
- Sigstore has three parts:
  - Fulcio issues "a short-lived certificate bound to the provided identity and public key" from an OIDC token.
  - Rekor is "an immutable, append-only ledger".
  - Cosign signs and verifies.

  Verification confirms that an artifact "comes from its expected source and has not been tampered with after its creation". The page does not claim a signature means the software is safe. — [Sigstore overview](https://docs.sigstore.dev/about/overview/)

### Inferences
- All five frameworks secure **authenticity, integrity, freshness and provenance**. Uptane's "both repositories must agree" rule and its compatibility metadata come closest to judging fitness for a target, but the judgement is about software compatibility between ECUs, not physical consequences.
- ColdGuard can honestly claim to add a **consequence or impact dimension**: Update → SETS param → ControllerModel → Controllers → Units → Batches → Requirements. This sits on top of authenticity, so it complements TUF/Uptane rather than competing with them.
- SolarWinds (Orion DLL signed by SolarWinds) and the 2008 Red Hat OpenSSH case are documented examples where a correctly signed update was malicious. They are direct evidence for ColdGuard's line "A signature says who, not what it endangers."

### Gaps
- I did not open the escar 2016 Uptane paper or the current Uptane Standard (v2.x). Citations to it should be marked accordingly, or the ;login: article used instead.
- I did not read the TUF specification itself (only the security page and the CCS paper). Exact spec wording for "consistent snapshots" and "delegations" is not captured here.

---

## 2. SolarWinds (2020): verified facts

### Takeaway
SolarWinds' SEC 8-K (Dec 14, 2020) says about 33,000 active-maintenance Orion customers were notified and that **"fewer than 18,000"** may have installed the affected versions, released **March–June 2020**. FireEye/Mandiant confirmed that the trojanized DLL was **digitally signed by SolarWinds**, with signed trojanized updates posted **March–May 2020**. Orion is network/IT monitoring software. CISA ED 21-01 ordered federal agencies to disconnect or power it down.

### Cited Findings
- 8-K filed Dec 14, 2020 (Item 8.01): "SolarWinds delivered a communication to approximately 33,000 Orion product customers that were active maintenance customers". "SolarWinds currently believes the actual number of customers that may have had an installation of the Orion products [with the vulnerability] … to be fewer than 18,000." The vulnerability "existed in updates released between March and June 2020". Orion is described as "Orion monitoring products". — [SolarWinds Form 8-K, SEC EDGAR](https://www.sec.gov/Archives/edgar/data/1739942/000162828020017451/swi-20201214.htm)
- FireEye (Dec 13, 2020): "SolarWinds.Orion.Core.BusinessLayer.dll is a SolarWinds digitally-signed component of the Orion software framework that contains a backdoor". "Multiple trojanzied [sic] updates were digitally signed from March - May 2020 and posted to the SolarWinds updates website". The file "was signed on March 24, 2020". "After an initial dormant period of up to two weeks, it retrieves and executes commands". A May 2022 update attributes UNC2452 to APT29. — [Mandiant/FireEye SUNBURST blog](https://cloud.google.com/blog/topics/threat-intelligence/evasive-attacker-leverages-solarwinds-supply-chain-compromises-with-sunburst-backdoor)
- CISA Emergency Directive 21-01 (Dec 13, 2020) says "This tactic permits an attacker to gain access to network traffic management systems". It notes Orion's "widespread use to monitor traffic on major federal network systems". Required Action 2: "Affected agencies shall immediately disconnect or power down SolarWinds Orion products". Supplemental guidance v3 narrowed the affected builds to Orion Platform 2019.4 HF5, 2020.2 (no hotfix) and 2020.2 HF1, plus 2020.2 RC1/RC2. It also says the adversary "enjoyed longstanding, covert access to the build process that SolarWinds uses for Orion". CISA has since sunset the directive. — [CISA ED 21-01](https://www.cisa.gov/news-events/directives/ed-21-01-mitigate-solarwinds-orion-code-compromise)

### Inferences
- The SolarWinds compromise happened **in the build process**, so the signature was genuine. TUF-style client checks would have accepted it. Build-integrity frameworks (SLSA, in-toto, reproducible builds) target exactly this gap.
- "A monitoring tool was the attack vector" supports ColdGuard §16 ("who guards the guard?"). The guard's own releases must pass the same gate.

### Gaps
- The 8-K count is the company's own estimate ("fewer than 18,000"). I did not open later SEC filings or CISA documents giving the number of victims actually exploited beyond the backdoor stage.

---

## 3. CrowdStrike, July 19, 2024

### Takeaway
A Rapid Response Content update (Channel File 291) was released at **04:09 UTC** and reverted at **05:27 UTC** on July 19, 2024. Microsoft estimated **8.5 million Windows devices (less than 1% of Windows machines)** were affected. The root cause was a 21-vs-20 input-field mismatch that the Content Validator missed, causing an out-of-bounds read. CrowdStrike committed to **staged deployment with canary testing, deployment rings with bake-in time, rollback on detected problems, and customer control over where and when content is deployed.**

### Cited Findings
- Microsoft (David Weston, July 20, 2024): "we currently estimate that CrowdStrike's update affected 8.5 million Windows devices, or less than one percent of all Windows machines." — [Microsoft Official Blog](https://blogs.microsoft.com/blog/2024/07/20/helping-our-customers-through-the-crowdstrike-outage/)
- CrowdStrike Preliminary PIR: "On Friday, July 19, 2024 at 04:09 UTC, as part of regular operations, CrowdStrike released a content configuration update"; "The defect in the content update was reverted on Friday, July 19, 2024 at 05:27 UTC." That is about 78 minutes later. Rapid Response Content is delivered as configuration content, not code. — [CrowdStrike Preliminary Post Incident Review](https://www.crowdstrike.com/blog/falcon-content-update-preliminary-post-incident-report/)
- PIR commitments:
  - "Implement a staggered deployment strategy for Rapid Response Content in which updates are gradually deployed to larger portions of the sensor base, starting with a canary deployment"
  - "Improve monitoring for both sensor and system performance, collecting feedback during Rapid Response Content deployment to guide a phased rollout"
  - "Provide customers with greater control over the delivery of Rapid Response Content updates by allowing granular selection of when and where these updates are deployed"
  - release notes customers can subscribe to

  — [CrowdStrike PIR](https://www.crowdstrike.com/blog/falcon-content-update-preliminary-post-incident-report/)
- External Technical RCA (Aug 6, 2024): "The new IPC Template Type defined 21 input parameter fields, but the integration code that invoked the Content Interpreter with Channel File 291's Template Instances supplied only 20 input values". The mismatch "evaded multiple layers of build validation and testing", partly because of "the use of wildcard matching criteria for the 21st input". The Content Validator "based its assessment on the expectation that the IPC Template Type would be provided with 21 inputs". The result was "an out-of-bounds memory read … and resulted in a system crash". — [CrowdStrike RCA PDF](https://www.crowdstrike.com/wp-content/uploads/2024/08/Channel-File-291-Incident-Root-Cause-Analysis-08.06.2024.pdf)
- The RCA has six findings:
  1. field count not validated at sensor compile time
  2. missing runtime array bounds check
  3. Template Type testing should cover more matching criteria
  4. a Content Validator logic error
  5. Template Instance validation should include testing within the Content Interpreter
  6. "Template Instances should have staged deployment"

  — [CrowdStrike RCA PDF](https://www.crowdstrike.com/wp-content/uploads/2024/08/Channel-File-291-Incident-Root-Cause-Analysis-08.06.2024.pdf)
- RCA Finding 6 mitigation: "Staged deployment mitigates impact if a new Template Instance causes failures such as system crashes, false-positive detection volume spikes or performance issues. New Template Instances that have passed canary testing are to be successively promoted to wider deployment rings or rolled back if problems are detected. … Promoting a Template Instance to the next successive ring is followed by additional bake-in time, where telemetry is gathered". Also: "Customers can choose where and when Rapid Response Content updates are deployed." — [CrowdStrike RCA PDF](https://www.crowdstrike.com/wp-content/uploads/2024/08/Channel-File-291-Incident-Root-Cause-Analysis-08.06.2024.pdf)
- As of July 29, 5 p.m. PT, "~99% of Windows sensors are online compared to before the content update". — [CrowdStrike RCA PDF](https://www.crowdstrike.com/wp-content/uploads/2024/08/Channel-File-291-Incident-Root-Cause-Analysis-08.06.2024.pdf)

### Inferences
- CrowdStrike's update was **authentic and validly signed vendor content that was operationally harmful**. That is exactly the class ColdGuard's C7 targets. Its post-incident fixes (canary → rings → bake-in → rollback, plus customer control over when and where) are the mechanisms ColdGuard's "1 store → 5% → all" rule encodes.
- "Customer control over where and when" maps directly onto ColdGuard letting the *asset owner's* gate, not the vendor, decide whether a vendor update proceeds.
- The PIR does not explicitly say the July 19 content went to all online sensors at once. The commitment to start "with a canary deployment" implies it did not, but **this is an inference, not a stated fact**.

### Gaps
- I did not open a CrowdStrike figure for the total number of affected hosts, and I found no other primary figure besides Microsoft's 8.5M estimate.

---

## 4. OT patch management: IEC 62443-2-3, NIST SP 800-82r3, NIST SP 800-40r4, CISA guidance; why OT cannot patch quickly

### Takeaway
NIST SP 800-82r3 explicitly says OT updates "cannot always be implemented on a timely basis". OT lifetimes are "often in the order of 10 to 15 years and sometimes longer", and an OT system's lifespan "can exceed 20 years". It recommends **compensating controls**: bump-in-the-wire devices, virtual patching, limiting exposure, and response capability. It warns that a patch "may remove a vulnerability, but it can also introduce a greater risk from a production or safety perspective", and cites a NASA case where a patch reboot caused a fire. SP 800-40r4 defines risk responses (accept / mitigate / transfer / avoid) and an "unpatchable assets" maintenance scenario. CISA's May 2025 fact sheet makes "Remove OT connections to the public internet" the first primary mitigation.

### Cited Findings
**NIST SP 800-82 Rev. 3 (Sept 2023), *Guide to Operational Technology (OT) Security*** — [PDF](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-82r3.pdf)
- Component lifetime (§2, IT vs OT): "Typical IT components have a lifetime on the order of three to five years … the lifetime of the deployed technology is often in the order of 10 to 15 years and sometimes longer." — [SP 800-82r3](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-82r3.pdf)
- "The lifespan of an OT system can exceed 20 years. As a result, many legacy systems may contain hardware and software that are no longer supported by vendors and cannot be patched … When security controls are not supported by the legacy OT system, compensating [controls]" should be used. — [SP 800-82r3](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-82r3.pdf)
- Change management: "Software updates on OT cannot always be implemented on a timely basis. These updates need to be thoroughly tested by both the vendor and the end user … the OT owner must plan and schedule OT outages days or weeks in advance. The OT may also require revalidation as part of the update process." It adds that "Change management is also applicable to hardware and firmware." — [SP 800-82r3](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-82r3.pdf)
- §5.2.5.2 Patching: "Deploying patches to OT environments requires additional considerations … testing and validation to ensure that the patches do not impact operational capabilities or safety." It also says "bump-in-the-wire security devices, can be installed in line with devices that cannot be updated". OT-specific guidance: test on a sandbox, "plan patches and updates during scheduled maintenance windows … and have a recovery plan for the OT component or system being patched." — [SP 800-82r3](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-82r3.pdf)
- §6.2.11 Flaw Remediation and Patch Management: "A patch may remove a vulnerability, but it can also introduce a greater risk from a production or safety perspective." The patch process should cover "how to select compensating controls to limit exposure of the vulnerable system when patching is delayed". "When and how to deploy patches should be determined by knowledgeable OT personnel … Patching should be deployed during planned OT outages." Reference standards: SP 800-40r4, NERC CIP-007 and "ISA 62443-2-3, Patch Management in the IACS Environment". — [SP 800-82r3](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-82r3.pdf)
- SI-2 OT Discussion (overlay): "the organization has no choice but to accept additional risk if no vendor patch is available, if patching requires additional time … or if deployment requires an unacceptable operations shutdown. In these situations, compensating controls should be implemented (e.g., limiting the exposure of the vulnerable system, restricting vulnerable services, implementing virtual patching). Other compensating controls that do not decrease the residual risk but increase the ability to respond may be desirable". — [SP 800-82r3](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-82r3.pdf)
- Vulnerability table: "availability concerns may push patching until the next planned operational downtime … OT exposed to the internet may need to be prioritized for patching." — [SP 800-82r3](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-82r3.pdf)
- Incident example (Appendix): "NASA fire. A security patch was applied to an OT component that controlled a large engineering oven. The patch and associated reboot caused the oven to stop running, which led to a fire that destroyed the spacecraft hardware. The reboot also impeded alarm activation, which allowed the fire to go undetected for 3.5 hours". — [SP 800-82r3](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-82r3.pdf)

**NIST SP 800-40 Rev. 4 (April 2022), *Guide to Enterprise Patch Management Planning: Preventive Maintenance for Technology*, Souppaya & Scarfone** — [CSRC page](https://csrc.nist.gov/pubs/sp/800/40/r4/final); [PDF](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-40r4.pdf)
- The publication frames patching "as a critical component of preventive maintenance". — [CSRC page](https://csrc.nist.gov/pubs/sp/800/40/r4/final)
- §2.1 lists four risk responses:
  - Accept
  - Mitigate (patch, or "deploying additional security controls … using firewalls and network segmentation to isolate vulnerable assets")
  - Transfer
  - Avoid

  — [SP 800-40r4 PDF](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-40r4.pdf)
- Maintenance-plan scenarios: routine patching, emergency patching, emergency mitigation, and **unpatchable assets**, which require "isolation or other methods". Examples include an asset "needing to run uninterrupted for an extended period of time because it provides mission-critical functions". It also notes "a patch might inadvertently disrupt the operation of other software or systems. A patch could even be compromised." — [SP 800-40r4 PDF](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-40r4.pdf)
- On the tradeoff: "Deploying patches more quickly reduces the window of opportunity for attackers but increases the risk of operational disruption because of the lack of testing." And: "Disruptions from patching are largely controllable, while disruptions from incidents are largely uncontrollable." — [SP 800-40r4 PDF](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-40r4.pdf)

**IEC TR 62443-2-3:2015**
- Published 2015-06-30. The abstract says it "describes requirements for asset owners and industrial automation and control system (IACS) product suppliers that have established and are now maintaining an IACS patch management program" and defines an exchange format for security-patch information. — [IEC Webstore](https://webstore.iec.ch/en/publication/22811)
- **(unverified, search snippets only):** the TR discusses the impact poor patch management can have on IACS reliability and operability. It does *not* give guidance on mitigating vulnerabilities between discovery and patch availability. It is adopted nationally, e.g. CAN/CSA-IEC/TR 62443-2-3:17 (R2022). — [JRC EIRIE summary](https://ses.jrc.ec.europa.eu/eirie/en/standard-regulations/security-industrial-automation-and-control-systems-part-2-3-patch-management)

**CISA**
- "Primary Mitigations to Reduce Cyber Threats to Operational Technology" (May 6, 2025; CISA, FBI, EPA, DOE) lists five mitigations:
  1. "Remove OT connections to the public internet"
  2. "Change default passwords immediately"
  3. "Secure remote access to OT networks"
  4. "Segment IT and OT networks"
  5. "Practice and maintain the ability to operate OT systems manually"

  — [CISA fact sheet page](https://www.cisa.gov/resources-tools/resources/primary-mitigations-reduce-cyber-threats-operational-technology)

### Inferences
- With a 10–20+ year lifetime, a supermarket refrigeration controller cannot be assumed patchable on IT timescales. A network-side compensating control (ColdGuard's gateway acts as a "bump-in-the-wire") is exactly what 800-82r3 recommends.
- The NASA oven fire is an authoritative NIST-cited case of a **legitimate security patch causing physical harm**. It is the strongest OT-specific justification for an impact-aware update gate.
- 800-82r3's "plan patches during scheduled maintenance windows" and "have a recovery plan" map to ColdGuard's C4 window check and the fallback-version rule.

### Gaps
- I did not obtain the full text of IEC TR 62443-2-3 (paywalled). Do not quote its internal content beyond the abstract.
- I did not find an authoritative lifetime figure specific to commercial refrigeration controllers. The 10–15 / >20 year figures are generic OT figures from SP 800-82r3.

---

## 5. Staged rollout, canary, automatic rollback; A/B firmware and watchdog/confirmation-based rollback

### Takeaway
There is a well-established pattern with three parts. (a) Canary a small population, compare it with a control, and roll back automatically (Google SRE). (b) Install to an inactive slot and boot it on a **trial** basis. (c) The new image must **confirm itself** after health checks, or the bootloader **reverts** to the old image (MCUboot test/revert, Android A/B `markBootSuccessful`, SWUpdate `recovery_status`, Mender/A-B commit). ColdGuard's "rollback if the self-watchdog heartbeat fails after update" is this confirm-or-revert pattern at application level.

### Cited Findings
- Google SRE Workbook: canarying is "a partial and time-limited deployment of a change in a service and its evaluation". Its principles:
  - compare canary metrics against a control population
  - with a 5% canary and 20% errors, overall errors are about 1%
  - react automatically, i.e. pause and roll back or escalate to a human
  - multi-stage canaries grow the population as confidence increases
  - the goal is to "detect defects as quickly as possible with as little impact to your service as possible"

  — [Google SRE Workbook: Canarying Releases](https://sre.google/workbook/canarying-releases/)
- MCUboot "test" swap: "Boot the contents of the secondary slot by swapping images. Unless the swap is made permanent, revert back on the next boot." The new image can "mark itself 'OK'" through the `image_ok` trailer, which lets firmware "make test swaps permanent only after performing a self-test routine". Otherwise "MCUboot will perform a 'revert' swap during the next boot." Downgrade prevention compares a security counter in trusted non-volatile storage. Images are signature-verified against an embedded key. — [MCUboot design](https://docs.mcuboot.com/design.html)
- Android A/B uses "two sets of partitions referred to as slots". "The bootloader will fallback to the old OS if the new OS fails to boot." `update_verifier` runs checks and the slot is marked successful through `markBootSuccessful()`. If an OTA fails to boot, "the device will reboot back into the old partition and remains usable." — [Android A/B system updates](https://source.android.com/docs/core/ota/ab)
- SWUpdate double-copy: "The duty of SWUpdate is to update the stand-by copy, leaving the running copy of the software untouched". A `recovery_status` variable ("progress"/"failed") makes the bootloader run the old copy if an update did not complete. Single-copy mode has no fallback. — [SWUpdate overview](https://sbabic.github.io/swupdate/overview.html)
- Mender blog (Mar 26, 2025) on A/B: updates go to the inactive partition and should be confirmed "after passing all checks". Otherwise "the system rolls back to the A partition". The bootloader is "a single point of failure". — [Mender blog](https://mender.io/blog/robust-ota-updates-with-partitions-for-linux-devices)
- **(unverified, forum snippets only):** in Mender, the bootloader's U-Boot boot counters detect a failed boot. Once `mender commit` has run, there is historically no official path back to the old partition. — [Mender Hub thread](https://hub.mender.io/t/mender-automatic-fallback/1816)

### Inferences
- ColdGuard's "fallback version kept per store" plus "automatic rollback if heartbeat fails" matches MCUboot/Android semantics: the update is tentative until the integrated health signal confirms it. The §15 heartbeat only beats after the gateway, watchdog and graph all complete a cycle. That is a stronger confirmation criterion than "booted", and it mirrors MCUboot's "permanent only after a self-test".
- ColdGuard's "hold an update that would leave a controller with no fallback version" is the graph equivalent of refusing single-copy updates where A/B is expected.
- The "5% canary" figure in ColdGuard's 1 store → 5% → all rule matches the SRE Workbook's 5% worked example. It can be cited as industry-typical, not as a standard.

### Gaps
- I did not open official Mender docs (docs.mender.io) for exact commit/rollback semantics. I did not open a primary source on hardware watchdog-triggered rollback (e.g. U-Boot bootcount/bootlimit docs). Elecia White's book (SCOPE §15) covers watchdog practice and is already cited by the project.

---

## 6. Dual authorization, separation of duties, break-glass

### Takeaway
NIST SP 800-53r5 AC-3(2) "Dual Authorization" (two-person control) and AC-5 "Separation of Duties" are the canonical control citations. AC-3(2)'s discussion explicitly warns about weighing dual authorization against the need for *immediate* action for public and environmental safety. That tension is exactly what ColdGuard's break-glass resolves. Break-glass practice (Microsoft Entra emergency access, Google Binary Authorization breakglass) centres on **always-logged, alerted, post-reviewed** overrides.

### Cited Findings
- AC-3(2) Dual Authorization: "Enforce dual authorization for [Assignment: organization-defined privileged commands and/or other actions]." Discussion: "Dual authorization, also known as two-person control, reduces risk related to insider threats. Dual authorization mechanisms require the approval of two authorized individuals to execute. To reduce the risk of collusion, organizations consider rotating dual authorization duties." Organizations also weigh the risk of dual authorization where immediate responses are needed to protect public and environmental safety. — [CSF Tools rendering of SP 800-53r5 AC-3(2)](https://csf.tools/reference/nist-sp-800-53/r5/ac/ac-3/ac-3-2/)
- AC-5 Separation of Duties: "Identify and document [Assignment: organization-defined duties of individuals]; and Define system access authorizations to support separation of duties." The OT discussion says "Example compensating controls include providing increased personnel security and auditing" and "The organization carefully considers the appropriateness of a single individual performing multiple critical roles." — [CSF Tools rendering of AC-5](https://csf.tools/reference/nist-sp-800-53/r5/ac/ac-5/)
- Google Binary Authorization breakglass is "an emergency escape hatch that lets you override Binary Authorization policy enforcement". It is invoked with the Pod label `image-policy.k8s.io/break-glass: "true"`. "a breakglass event is automatically logged to Cloud Audit Logs" whether or not the deployment would have passed, and the logs can trigger alerts. — [Binary Authorization: Using breakglass](https://docs.cloud.google.com/binary-authorization/docs/using-breakglass)
- Microsoft Entra emergency access ("break glass") accounts guidance:
  - keep "at least two emergency access accounts"
  - "Configure alerts for every use of an emergency access account"
  - hold a "Post-mortem review" after any use
  - validate accounts "at least every 90 days"
  - store credentials "in secure, fireproof safes that are in secure, separate locations"
  - the device should communicate through "at least two network paths that don't share a common failure mode"
  - keep emergency access for on-prem and cloud "distinct, with no dependency of one on the other"

  — [Microsoft Learn: Manage emergency access admin accounts](https://learn.microsoft.com/en-us/entra/identity/role-based-access-control/security-emergency-access)
- Google BeyondProd: Binary Authorization for Borg is "a deploy-time enforcement check". The example policy requires "changes are reviewed by a second engineer before code is submitted". The build process enforces "a two-person code review and automated testing at build and deployment time", and BAB "verifies this process was followed by validating the signed certificate from the build pipeline". "Direct human intervention to our infrastructure should be by exception, not routine." — [Google Cloud BeyondProd](https://docs.cloud.google.com/docs/security/beyondprod)

### Inferences
- ColdGuard's requirement that the two approvers reach the unit through **independent authority paths** strengthens AC-3(2) in a way that matches AC-3(2)'s own collusion concern. Two people sharing one manager or delegation chain are not independent. Checking path-disjointness in the graph is a concrete, novel way to enforce "independent". Microsoft's "no shared failure mode" and "distinct, with no dependency" language is a close analogy.
- Break-glass must be **logged, alerted and post-reviewed** (Binary Authorization, Entra). ColdGuard's hash-chained `Evaluation` audit already provides the log. Add an alert and a mandatory post-incident review node.
- TUF's (t, n) threshold signatures are the cryptographic analogue of dual authorization. ColdGuard's 2-of-n approvers is a t=2 human threshold.

### Gaps
- I read AC-3(2)/AC-5 through CSF Tools (a reputable mirror), not NIST's own control catalog page. The AC-3(2) discussion's safety sentence was paraphrased by the fetch tool, so verify the exact wording against [NIST SP 800-53r5](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) before quoting it verbatim.
- I found no NIST-specific "break-glass" control text. 800-53 has no control named break-glass. Vendor guidance (Microsoft, Google) is the best primary evidence found.

---

## 7. Precedent for treating "policy-loosening" changes as higher risk

### Takeaway
There is clear production precedent for **comparing a new policy against the current one and treating any widening of access as special**. AWS IAM Access Analyzer's `CheckNoNewAccess` does this, and Kubernetes RBAC's escalation prevention forbids a user from creating or updating roles that grant permissions they do not hold, unless they have the explicit `escalate` verb. BeyondProd and Binary Authorization show deploy-time enforcement of review policy. ColdGuard's C11 (removing a check or widening a limit → RED → two approvers; tightening passes) applies this asymmetric "loosening is privileged" principle to *safety policy*.

### Cited Findings
- AWS IAM Access Analyzer custom policy checks: "You can check whether the updated policy grants new access compared to the existing version." In the console, "If the modified permissions grant new access, the statement will be highlighted". The CLI/API is `check-no-new-access` / `CheckNoNewAccess` ("To check whether new access is allowed for an updated policy when compared to the existing policy"). — [AWS IAM docs: custom policy checks](https://docs.aws.amazon.com/IAM/latest/UserGuide/access-analyzer-custom-policy-checks.html)
- Kubernetes RBAC: "The RBAC API prevents users from escalating privileges by editing roles or role bindings." "You can only create/update a role if … You already have all the permissions contained in the role … [or] You are granted explicit permission to perform the `escalate` verb". The same holds for bindings via the `bind` verb. — [Kubernetes RBAC docs](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- BeyondProd/BAB: deploy-time enforcement that code was reviewed by a second engineer and built by the verified pipeline. — [Google Cloud BeyondProd](https://docs.cloud.google.com/docs/security/beyondprod)

### Inferences
- C11 is a "check-no-new-access" for safety rules. Removing check C2, or widening a temperature limit, is the equivalent of granting new access. The asymmetry, where tightening passes freely and loosening needs dual approval, mirrors Kubernetes' escalate gate.
- I did not find an existing framework that applies this "weakening diff" to **safety or protection rules of a guard's own release**. AWS and Kubernetes apply it to access-control policies. ColdGuard's application to its own detection and safety rule set is a reasonable novelty claim, phrased as "applies the established privilege-escalation-prevention pattern to safety policy".

### Gaps
- I did not open OPA/Conftest documentation. OPA is a policy engine, and I found no OPA-native "policy-loosening" feature, so do not claim OPA provides one. Cite OPA only as a policy-as-code engine if needed, after checking its docs.
- I did not find an ITIL or other change-management source to cite for "high-risk changes need CAB or extra approval" (not opened).

---

## Implications for ColdGuard

### Mechanisms to borrow (and say so in the README)
1. **TUF/Uptane role separation and threshold signing for ColdGuard's own releases.** Model `(Release)-[:SIGNED_BY]->(Key)-[:HOLDS_ROLE]->(Role {threshold})`. Use offline root and targets keys for guard releases, and an online "director-like" key for per-store rollout instructions. A store guard installs only if **both** agree: the release is in the offline-signed catalogue *and* the online rollout plan targets this store at this stage. This is Uptane's "vehicles install images only if both repositories agree", and it means a compromised rollout server alone cannot push a malicious guard. ([;login: PDF](https://www.usenix.org/system/files/login/articles/login_summer17_12_kuppusamy.pdf))
2. **TUF freshness, anti-rollback and anti-freeze as graph rules.** Monotonic version per `(Controller)` and `(GuardInstance)`: refuse older versions unless break-glass. Metadata expiry, i.e. implicit revocation: if the update catalogue is stale, the assessment status is `INCOMPLETE`, which matches ColdGuard's "no guessing". ([TUF Security](https://theupdateframework.io/docs/security/); [CCS 2010](https://theupdateframework.io/papers/survivable-key-compromise-ccs2010.pdf))
3. **CrowdStrike-style rings with bake-in and auto-rollback.** 1 store (canary) → 5% → all. Each promotion waits a bake-in time with telemetry (temps, defrost behaviour, heartbeat). Roll back if problems are detected. Give the **asset owner**, not the vendor, control of "where and when". ([CrowdStrike RCA](https://www.crowdstrike.com/wp-content/uploads/2024/08/Channel-File-291-Incident-Root-Cause-Analysis-08.06.2024.pdf); [SRE Workbook](https://sre.google/workbook/canarying-releases/))
4. **MCUboot/Android-style "trial until confirmed".** A new guard version runs as *test*. It becomes *permanent* only after N heartbeats in which the gateway, watchdog and graph all completed a full cycle. Otherwise revert to the fallback. ([MCUboot](https://docs.mcuboot.com/design.html); [Android A/B](https://source.android.com/docs/core/ota/ab))
5. **Break-glass hygiene.** Two approvers on independent authority paths (AC-3(2) and AC-5), a mandatory written reason, an alert on every use, a post-use review, and a hash-chained log. ([AC-3(2)](https://csf.tools/reference/nist-sp-800-53/r5/ac/ac-3/ac-3-2/); [Entra emergency access](https://learn.microsoft.com/en-us/entra/identity/role-based-access-control/security-emergency-access); [Binary Authorization breakglass](https://docs.cloud.google.com/binary-authorization/docs/using-breakglass))
6. **C11 as "check-no-new-access" for safety policy.** Diff the release's rule set against the current one. Removed checks or widened limits are RED and need two approvers, like the Kubernetes escalate gate. ([AWS CheckNoNewAccess](https://docs.aws.amazon.com/IAM/latest/UserGuide/access-analyzer-custom-policy-checks.html); [K8s RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/))

### Where ColdGuard genuinely goes beyond these frameworks (defensible novelty claims)
- **Impact-aware update gating.** TUF, Uptane, in-toto, SLSA and Sigstore verify *who* produced an update and *that it is untampered*. None evaluates the update's *physical consequence* on the deployed system. Uptane's compatibility metadata is the closest, and it covers software interoperability only. ColdGuard's C7 traverses Update → SETS param → ControllerModel → Controllers → Units → Batches → Requirements and **holds a validly signed update** if the settings it changes would endanger contents within their allowed excursion time. Phrase it as "complements, not replaces, TUF/Uptane: authenticity is necessary, not sufficient".
- **Context-dependent rollout gating:** never during an open `Incident`, within the unit's maintenance `Window`, and accounting for shared-rack neighbours (C2) and simultaneity (C3). Rollout frameworks gate on telemetry *after* deployment. ColdGuard also gates on *predicted harm before* deployment (time-to-harm model).
- **Independence of approvers as a graph property** (disjoint authority paths), rather than simply "two distinct people".
- **Applying privilege-escalation prevention to safety rules in the guard's own releases (C11).** I found no precedent that applies this to a security or safety monitor's own rule set.
- **Do not claim** novelty for staged rollout, canaries, A/B fallback, threshold signing, dual authorization or break-glass logging. These are established, so cite them.

### Exact incident figures to quote (with sources)
- **SolarWinds:** about 33,000 active-maintenance Orion customers notified. "fewer than 18,000" may have installed the affected versions, released "between March and June 2020" ([8-K, Dec 14 2020](https://www.sec.gov/Archives/edgar/data/1739942/000162828020017451/swi-20201214.htm)). The trojanized DLL was "a SolarWinds digitally-signed component", signed March 24, 2020, and signed trojanized updates were posted "March - May 2020" ([FireEye/Mandiant](https://cloud.google.com/blog/topics/threat-intelligence/evasive-attacker-leverages-solarwinds-supply-chain-compromises-with-sunburst-backdoor)). CISA ED 21-01 ordered agencies to "immediately disconnect or power down" Orion ([CISA](https://www.cisa.gov/news-events/directives/ed-21-01-mitigate-solarwinds-orion-code-compromise)).
- **CrowdStrike:** released 04:09 UTC and reverted 05:27 UTC, July 19, 2024 ([PIR](https://www.crowdstrike.com/blog/falcon-content-update-preliminary-post-incident-report/)). "8.5 million Windows devices, or less than one percent of all Windows machines" ([Microsoft](https://blogs.microsoft.com/blog/2024/07/20/helping-our-customers-through-the-crowdstrike-outage/)). Root cause was a 21 vs 20 input-field mismatch, and "Template Instances should have staged deployment" ([RCA](https://www.crowdstrike.com/wp-content/uploads/2024/08/Channel-File-291-Incident-Root-Cause-Analysis-08.06.2024.pdf)).
- **NASA oven fire (NIST-cited):** a security patch and reboot stopped an oven, causing a fire that destroyed spacecraft hardware, undetected for 3.5 hours ([SP 800-82r3](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-82r3.pdf)). This is the best one-line OT example of "a legitimate update can cause physical harm".
- **Red Hat 2008 (via TUF paper):** malicious OpenSSH packages were signed with the Red Hat signing key ([CCS 2010](https://theupdateframework.io/papers/survivable-key-compromise-ccs2010.pdf)).
- **OT lifetimes:** IT 3–5 years versus OT "10 to 15 years and sometimes longer". OT lifespan "can exceed 20 years" ([SP 800-82r3](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-82r3.pdf)).

### Citation list for the README
- Samuel, Mathewson, Cappos, Dingledine. *Survivable Key Compromise in Software Update Systems.* ACM CCS 2010. https://theupdateframework.io/papers/survivable-key-compromise-ccs2010.pdf
- The Update Framework, Security. https://theupdateframework.io/docs/security/
- Kuppusamy, DeLong, Cappos. *Securing Software Updates for Automotives Using Uptane.* USENIX ;login: 42(2), Summer 2017. https://www.usenix.org/publications/login/summer2017/kuppusamy
- (Optional, verify before citing) Kuppusamy et al. *Uptane: Securing Software Updates for Automobiles.* escar Europe 2016. https://uptane.org/papers/kuppusamy_escar_16.pdf
- in-toto. https://in-toto.io/docs/what-is-in-toto/ · SLSA v1.0 threats. https://slsa.dev/spec/v1.0/threats · Sigstore. https://docs.sigstore.dev/about/overview/
- SolarWinds Form 8-K, Dec 14 2020. https://www.sec.gov/Archives/edgar/data/1739942/000162828020017451/swi-20201214.htm
- FireEye/Mandiant SUNBURST analysis, Dec 13 2020. https://cloud.google.com/blog/topics/threat-intelligence/evasive-attacker-leverages-solarwinds-supply-chain-compromises-with-sunburst-backdoor
- CISA ED 21-01. https://www.cisa.gov/news-events/directives/ed-21-01-mitigate-solarwinds-orion-code-compromise
- CrowdStrike Preliminary PIR. https://www.crowdstrike.com/blog/falcon-content-update-preliminary-post-incident-report/
- CrowdStrike External Technical RCA, Aug 6 2024. https://www.crowdstrike.com/wp-content/uploads/2024/08/Channel-File-291-Incident-Root-Cause-Analysis-08.06.2024.pdf
- Microsoft, *Helping our customers through the CrowdStrike outage*, Jul 20 2024. https://blogs.microsoft.com/blog/2024/07/20/helping-our-customers-through-the-crowdstrike-outage/
- NIST SP 800-82r3, *Guide to OT Security* (Sept 2023). https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-82r3.pdf
- NIST SP 800-40r4, *Guide to Enterprise Patch Management Planning* (Apr 2022). https://csrc.nist.gov/pubs/sp/800/40/r4/final
- NIST SP 800-53r5 AC-3(2), AC-5 (via CSF Tools; also cite NIST's catalog). https://csf.tools/reference/nist-sp-800-53/r5/ac/ac-3/ac-3-2/ · https://csf.tools/reference/nist-sp-800-53/r5/ac/ac-5/
- IEC TR 62443-2-3:2015, *Patch management in the IACS environment*. https://webstore.iec.ch/en/publication/22811
- CISA et al., *Primary Mitigations to Reduce Cyber Threats to OT* (May 6 2025). https://www.cisa.gov/resources-tools/resources/primary-mitigations-reduce-cyber-threats-operational-technology
- Google SRE Workbook, *Canarying Releases*. https://sre.google/workbook/canarying-releases/
- MCUboot design. https://docs.mcuboot.com/design.html · Android A/B updates. https://source.android.com/docs/core/ota/ab · SWUpdate. https://sbabic.github.io/swupdate/overview.html · Mender A/B blog. https://mender.io/blog/robust-ota-updates-with-partitions-for-linux-devices
- Google BeyondProd. https://docs.cloud.google.com/docs/security/beyondprod · Binary Authorization breakglass. https://docs.cloud.google.com/binary-authorization/docs/using-breakglass
- Microsoft Entra emergency access accounts. https://learn.microsoft.com/en-us/entra/identity/role-based-access-control/security-emergency-access
- AWS IAM Access Analyzer custom policy checks (CheckNoNewAccess). https://docs.aws.amazon.com/IAM/latest/UserGuide/access-analyzer-custom-policy-checks.html
- Kubernetes RBAC privilege-escalation prevention. https://kubernetes.io/docs/reference/access-authn-authz/rbac/
- Elecia White, *Making Embedded Systems*, 2nd ed. (already in SCOPE §15; not re-verified here)
