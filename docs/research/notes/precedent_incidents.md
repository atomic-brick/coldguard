# Precedent incidents and legacy-technology statistics for the ColdGuard README

Research date: 2026-12-03. Each figure below cites a URL that was actually opened, unless it is marked **(unverified: search snippet only)**. Where a PDF was fetched, its text was extracted locally and quoted from that text.

Sites that refused automated fetching (HTTP 403 or timeout) and were not retried: wired.com, commerce.senate.gov (both the report PDF and the press release), darkreading.com, csmonitor.com, eweek.com, npr.org (both the 2021 Oldsmar story and the 2026 fridge story). NPR's 2026 fridge story was read through the OPB syndicated copy instead.

---

## Q1. Vehicles: Jeep Cherokee 2015 and Kia 2024

### Takeaway
The Jeep recall is real and large: NHTSA 15V-461, with a final recall population of 1,416,832 vehicles. It was a precautionary software recall prompted by researchers, not a response to criminal attacks. The 2024 Kia flaw was in Kia's web and dealer back end, not in the cars. It allowed remote commands using only a licence plate, was fixed before disclosure, and Kia says it was never exploited.

### Cited Findings
- **NHTSA recall number:** 15V-461 (FCA recall R40), "Radio Software Security Vulnerabilities", manufacturer Chrysler (FCA US LLC). Owner notification ran Aug 25, 2015 to Jun 12, 2017. — [NHTSA Recall Quarterly Report 15V-461](https://static.nhtsa.gov/odi/rcl/2015/RCLQRT-15V461-7296.PDF)
- **Recall population:** 1,416,376 in the first quarterly report (Oct 2015), rising to 1,416,832 in the last report (Jul 19, 2017). By then 1,397,612 were remedied. — [NHTSA RCLQRT 15V-461](https://static.nhtsa.gov/odi/rcl/2015/RCLQRT-15V461-7296.PDF)
- **Affected vehicles:** 2013–2015 RAM trucks and Dodge Viper; 2014–2015 Dodge Durango, Jeep Grand Cherokee and Jeep Cherokee; 2015 Dodge Challenger, Dodge Charger, Chrysler 200 and Chrysler 300. **Defect wording:** systems "may be at risk of unauthorized and/or unlawful access, which can result in undesired vehicle behavior(s)". **Remedy:** a radio software update, done by the owner from a download, by a dealer, or from a USB drive mailed to the owner. — [NHTSA owner notice, RIONL-15V461](https://static.nhtsa.gov/odi/rcl/2015/RIONL-15V461-0202.pdf)
- **Recall date and no confirmed attacks (unverified: search snippet only):** Chrysler opened the recall on Jul 23–24, 2015. NHTSA then opened recall query RQ15-004 to check the remedy, and its records reportedly showed no confirmed hacking incidents. — carcomplaints.com summary of NHTSA data (snippet only). The Wired article on Miller & Valasek's demonstration was not opened because wired.com refused the fetch.
- **Researchers' own estimate (unverified: search snippet only):** the researchers said only about 400,000 vehicles were actually vulnerable, against 1.4M recalled. — Dark Reading snippet (fetch refused).
- **Kia, researchers and dates:** Neiko Rivera, Sam Curry, Justin Rhinehart, Ian Carroll and Kenneth Lugo. Kia said it had remediated the flaw on 08/14/24, and it was disclosed publicly on 09/26/24. — [samcurry.net/hacking-kia](https://samcurry.net/hacking-kia)
- **Kia, how it worked:** researchers registered as a "dealer" on `kiaconnect.kdealer.com`, looked up the owner's details, and reassigned ownership of the vehicle to an attacker account. They could then lock or unlock, start or stop, honk and track the car using only its licence plate. The post says the attack "could be executed remotely on any hardware-equipped vehicle in about 30 seconds", whether or not the car had an active Kia Connect subscription. It covers model years 2014–2025 ("pretty much any Kia vehicle made after 2013"). — [samcurry.net](https://samcurry.net/hacking-kia)
- **Kia, exploitation:** "the Kia team has validated this was never exploited maliciously"; no proof-of-concept tool was released. — [samcurry.net](https://samcurry.net/hacking-kia)

### Inferences
- Accurate README framing: "precautionary recall of ~1.4M vehicles after a researcher demo." Avoid "1.4M cars hacked."
- The Kia case is a cloud and back-end authorisation failure, not a legacy-hardware problem. It fits ColdGuard's "fleet / remote command" theme, but not the "can't afford to replace" theme. The Jeep case does fit both: the fix needed a USB stick or a dealer visit for each vehicle.

### Gaps
- No primary FCA or NHTSA text opened that says "no known real-world exploitation." The Wired, Dark Reading, CSMonitor and eWeek fetches were all refused.

---

## Q2. Water: Unitronics/Aliquippa 2023, Oldsmar 2021, and the 2026 Iran-linked PLC attacks

### Takeaway
CISA AA23-335A confirms that IRGC-affiliated CyberAv3ngers compromised at least 75 Unitronics devices, at least 34 of them in US water and wastewater. The affected devices had a default password or none and were reachable from the internet. Oldsmar 2021 must be worded as "reported intrusion, later disputed": the FBI says it could not confirm a targeted cyber intrusion. In 2026 a new joint advisory, AA26-097A, describes Iranian-affiliated actors altering PLC logic at US water and energy sites. In "a few cases" this caused disruption, and in one case the changes disabled shutdown and alarm logic.

### Cited Findings
- **AA23-335A actor and devices:** the IRGC-affiliated "CyberAv3ngers" targeted Israeli-made Unitronics Vision Series PLCs and HMIs. Starting Nov 22, 2023 they accessed multiple US water and wastewater facilities. The devices "either had a default password in place or no password". The actors authenticated over default TCP port 20256. They defaced HMIs, erased or replaced ladder logic, and disabled upload/download. — [CISA AA23-335A](https://www.cisa.gov/news-events/cybersecurity-advisories/aa23-335a)
- **AA23-335A scale:** "The actors compromised at least 75 devices, including at least 34 in the WWS Sector in the United States." — [CISA AA23-335A](https://www.cisa.gov/news-events/cybersecurity-advisories/aa23-335a)
- **Aliquippa:** the advisory body text does not name Aliquippa; it appears only in reference titles. The commonly cited default password "1111" does not appear in the advisory either. — [CISA AA23-335A](https://www.cisa.gov/news-events/cybersecurity-advisories/aa23-335a). To name Aliquippa in the README, use a secondary news source; none was opened here.
- **Oldsmar, the original government description:** "On February 5, 2021, unidentified cyber actors obtained unauthorized access to the supervisory control and data acquisition (SCADA) system" at a US drinking water facility and tried to increase the sodium hydroxide dose. Staff reversed the change, so treatment was unaffected. CISA said desktop-sharing software "such as TeamViewer, may have been used," and pointed to poor password security and Windows 7. The advisory remains published but is marked "Archived Content." — [CISA AA21-042A](https://www.cisa.gov/news-events/cybersecurity-advisories/aa21-042a)
- **Oldsmar, the 2023 reversal:** former city manager Al Braithwaite called it a "nonevent" that may have been caused by a mistake by the same employee who caught it. FBI spokesperson: "the FBI was not able to confirm that this incident was initiated by a targeted cyber intrusion of Oldsmar." The sheriff's office said the case was "still open and active." Original headlines said 15,000 residents were put in jeopardy, and the lye level was described as "100 times more than normal." — [WUSF, Apr 13 2023 (reporting Tampa Bay Times)](https://www.wusf.org/local-state/2023-04-13/official-hack-oldsmar-city-water-treatment-plant-2021)
- **Oldsmar figure (unverified):** the specific "100 ppm to 11,100 ppm" numbers were not found in any page opened (the NPR fetch timed out).
- **2026, AA26-097A:** "Iranian-Affiliated Cyber Actors Exploit Programmable Logic Controllers Across US Critical Infrastructure." Published Apr 7, 2026 and updated Jul 22, 2026. Authors: FBI, CISA, NSA, EPA, DOE, CNMF and Treasury. Targets were Rockwell/Allen-Bradley CompactLogix and Micro850, Schneider Modicon M340 and Siemens S7-1200 PLCs ("Potentially all internet exposed PLCs") in water, energy and local government. "In a few cases, this activity caused operational disruption and financial loss." In one case "the changes disabled critical shutdown and alarm logic, allowing systems to enter unsafe conditions without notifying operators." The advisory gives no device or facility count for 2026. It links the activity to earlier CyberAv3ngers work but does not explicitly attribute the 2026 campaign to them. — [CISA AA26-097A](https://www.cisa.gov/news-events/cybersecurity-advisories/aa26-097a)
- **2026, further reporting:** Censys cites a CISA alert of Jul 30, 2026 and a joint FBI/EPA advisory naming Rockwell MicroLogix 1100/1400 controllers, with incidents "across at least seven states." — [Censys, Sep 8 2026](https://censys.com/?p=11187). NPR, in the OPB copy, says experts linked "a series of disruptive attacks on U.S. water treatment plants in August 2026" to Iran, without further detail. — [OPB/NPR, Nov 3 2026](https://www.opb.org/article/2026/11/03/hackers-target-fridges-in-israel-europe-and-the-u-s/)
- **Unverified (search snippets only):** "more than 100 US water systems targeted in July 2026" (thebrief.news); "loss of water pressure and flooding" as reported effects (waterverge); The Register, Dec 1 2026; Unit 42, Nov 30 2026. These pages were not opened and the AA26-097A text does not mention pressure loss or flooding, so **do not publish them**.

### Inferences
- Safe README wording for water: "2023: Iran-linked actors took over internet-exposed Unitronics controllers at US water utilities, at least 34 devices, using default or no passwords (CISA AA23-335A). 2026: a joint FBI/CISA/NSA/EPA advisory reports PLC logic changes that in one case disabled shutdown and alarm logic (AA26-097A)."
- For Oldsmar, use either "reported 2021 intrusion (FBI later could not confirm a cyber intrusion)" or drop it. AA26-097A is a stronger and cleaner precedent.

### Gaps
- No primary count of 2026 US water facilities affected. No opened source for "1111" or for naming Aliquippa in a CISA text.

---

## Q3. Refrigeration specifically (2026): Israeli food plant, French supermarkets, US commissaries

### Takeaway
2026 produced the closest precedent ColdGuard could ask for. Attackers took over refrigeration controllers, changed safety limits and credentials, disabled alerts, and destroyed food or compressors. This happened at an Israeli food plant (May 2026, per Profero), at hundreds of French supermarkets (Oct 2026, with temperatures pushed to 50°C), and in at least seven more European countries (Nov 2026). Danfoss said the attacked systems sat on insecure networks with a default password. Some older Danfoss units from the mid-2000s can no longer be updated.

### Cited Findings
- **Israel food plant (May 2026), per NPR in the OPB copy:** attackers broke into the industrial controllers managing the freezers. They "adjusted safety limits, opened gas pressure valves, changed credentials, disabled alerts" and destroyed forensic evidence. Compressors "were not repairable" and operations halted for over a week while parts came from abroad. Profero's Omri Segev Moyal is "confident" the attackers are the Iranian-military-linked "Cyber Isnaad Front." — [OPB/NPR, Nov 3 2026](https://www.opb.org/article/2026/11/03/hackers-target-fridges-in-israel-europe-and-the-u-s/)
- **France (Oct 12, 2026):** Intermarché said "150 of its stores were impacted." Hackers "remotely manipulated temperature controls to reach 50℃, or 122℉." Losses were reported at hundreds of thousands of euros. France's C4 later linked the attacks to refrigeration systems at "700 retail supermarkets and other victims" and attributed them to the IRGC's Shahid Kaveh unit. Danfoss said the attacked systems "were not on secure networks and were protected with a default password." CERT-FR also reported "numerous compromises" of Copeland/Dixell XWEB platforms. — [Claroty blog, Oct 12 2026, updated Nov 9 2026](https://claroty.com/blog/france-supermarket-hacks-expose-risks-of-internet-facing-refrigeration-systems)
- **Europe (Nov 2, 2026):** attacks were reported in at least seven more countries: Belgium, Estonia, Ireland, Finland, Luxembourg, the Netherlands and Sweden. An ICA store in Sweden said its freezers were reset to 50℃ and "everything was destroyed" (via The Guardian). — [Claroty blog](https://claroty.com/blog/france-supermarket-hacks-expose-risks-of-internet-facing-refrigeration-systems). NPR's list of six countries is slightly different; it omits Finland. — [OPB/NPR](https://www.opb.org/article/2026/11/03/hackers-target-fridges-in-israel-europe-and-the-u-s/)
- **US military commissaries (Aug 2026):** the Pentagon described a "possible refrigeration disruption" at multiple commissaries and has not confirmed hacking. At least nine locations were reported by an independent blogger. Former officials say investigators treat it as a cyberattack, with "not high confidence" in Iran attribution. Danfoss systems are reportedly used at Fort Irwin and Fort Huachuca, and "some older units, including mid-2000s models, can no longer be updated." — [OPB/NPR](https://www.opb.org/article/2026/11/03/hackers-target-fridges-in-israel-europe-and-the-u-s/)
- **Claroty Team82 Danfoss research (Aug 9, 2026):** Danfoss AK-SM 800A supermarket system managers have three CVEs: CVE-2025-41450 (authentication bypass, CVSS 8.2), CVE-2025-41451 (command injection leading to RCE, 7.6) and CVE-2025-41452 (5.4). The fix is firmware R4.3.1. A Censys scan found 2,765 exposed devices. The admin interface controls temperature thresholds and schedules. — [Claroty Team82](https://claroty.com/team82/research/freeze-the-controller-defrost-the-food-uncovering-vulnerabilities-in-danfoss-refrigeration-controllers). **Caveats:** the dates are internally inconsistent (2025 CVE IDs, and a fix described elsewhere as from Aug 2025). Claroty says the CVEs have not been officially tied to the French attacks. Claroty is a vendor that sells OT security.
- **Unverified (search snippets only):** "4,980 Danfoss hosts exposed (2,911 in France)" (cybersecuritynews.com); "350 controllers exposed" (shattered.io).

### Inferences
- This is ColdGuard's strongest "why now": real attacks on refrigeration controllers, with safety limits changed and alarms disabled. The mitigation Danfoss offered (update the firmware) is not available for older units.
- For the README, attribute everything carefully: "per NPR / Profero", "per Claroty / Intermarché". Attribution to Iran is official in France (C4) but not confirmed for the US commissaries.

### Gaps
- Profero's own write-up was not found or opened, so the Israeli details come only from the NPR copy. The original npr.org URL timed out; the OPB copy is the same story. The Ynet piece on blood banks in France and Israel was not opened, so blood-bank claims are **unverified**.

---

## Q4. Hospitals: WannaCry 2017 (NAO)

### Takeaway
The NAO confirms that at least 81 of 236 English trusts and 603 primary-care and other organisations (595 of them GP practices) were affected. There were 6,912 recorded cancelled appointments, with about 19,000 estimated in total. Infected organisations had unpatched or unsupported Windows. The NAO gave **no** cost figure.

### Cited Findings
- "In total at least 81 out of 236 trusts across England were affected". 603 primary care and other NHS organisations were infected, including 595 GP practices. — [NAO, Investigation: WannaCry cyber attack and the NHS (Oct 27, 2017)](https://www.nao.org.uk/reports/investigation-wannacry-cyber-attack-and-the-nhs/)
- NHS England recorded 6,912 cancelled appointments and estimated more than 19,000 in total. Five A&E departments diverted patients. — [NAO](https://www.nao.org.uk/reports/investigation-wannacry-cyber-attack-and-the-nhs/)
- "no NHS organisation paid the ransom". The Department did not know the cost. Infected organisations had unpatched or unsupported Windows. — [NAO](https://www.nao.org.uk/reports/investigation-wannacry-cyber-attack-and-the-nhs/)

### Inferences
- The often-quoted "£92m" cost comes from a later DHSC estimate, not from the NAO. Do not cite it unless that source is opened.

### Gaps
- The DHSC £92m figure was not verified.

---

## Q5. HVAC: Target 2013

### Takeaway
Target's 2013 breach began with access held by its HVAC contractor, Fazio Mechanical Services. It exposed about 40M payment cards and the personal information of about 70M customers.

### Cited Findings
- 40 million payment cards and the personal information of 70 million customers were compromised in Nov–Dec 2013. The two sets share at least 12 million people, giving a maximum of 98 million customers. — [CRS R43496, "The Target Data Breach: FAQ" (Apr 2014)](https://digital.library.unt.edu/ark:/67531/metadc306542/m1/1/high_res_d/R43496_2014Apr22.pdf)
- "Fazio Mechanical Services, which provided heating, ventilation, and air conditioning (HVAC) services for Target, has said it was used to breach Target's payment system." A Fazio computer authorised to submit contract billing and project-management information was reportedly compromised, according to media reports via a phishing email. — [CRS R43496](https://digital.library.unt.edu/ark:/67531/metadc306542/m1/1/high_res_d/R43496_2014Apr22.pdf)
- The CRS report cites the Senate Commerce Committee report as "A 'Kill Chain' Analysis of the 2013 Target Data Breach: Majority Staff Report for Chairman Rockefeller, March 26, 2014." — [CRS R43496](https://digital.library.unt.edu/ark:/67531/metadc306542/m1/1/high_res_d/R43496_2014Apr22.pdf). The Senate PDF itself returned 403. Its URL for citation is https://www.commerce.senate.gov/services/files/24d3c229-4f2f-405d-b8db-a3a67f183883 (not opened).
- Target's press release (Dec 19, 2013) said about 40M accounts were affected between Nov 27 and Dec 15. **(unverified: search snippet only)** — corporate.target.com.

### Inferences
- Precise wording: "attackers got in using access held by Target's HVAC contractor". The vendor's access was to billing and project-management systems, not to the HVAC controllers themselves. Popular retellings often say "hacked through the HVAC system," which overstates it.

### Gaps
- Kill-chain report text not opened directly (403).

---

## Q6. Grid: Ukraine 2015 and 2016

### Takeaway
On Dec 23, 2015, attackers remotely operated breakers at three Ukrainian distribution companies, cutting power to about 225,000 customers. They also wiped systems with KillDisk and bricked serial-to-Ethernet converters. On Dec 17, 2016, Industroyer/CrashOverride cut power to part of Kyiv for about an hour.

### Cited Findings
- 2015: "impacting approximately 225,000 customers" across three regional distribution companies (Oblenergos), with attacks "within 30 minutes of each other." "Malicious remote operation of the breakers was conducted by multiple external humans". Attackers "rendered Serial-to-Ethernet devices at substations inoperable by corrupting their firmware". KillDisk erased files and corrupted the MBR. "The role of BE [BlackEnergy] in this event remains unknown pending further technical analysis." — [CISA ICS alert IR-ALERT-H-16-056-01 (Feb 2016)](https://www.cisa.gov/news-events/ics-alerts/ir-alert-h-16-056-01)
- ESET gives the 2015 figure as about 250,000 households, which conflicts slightly with CISA's ~225,000 customers. — [ESET](https://www.eset.com/blog/en/research/industroyer-biggest-threat-industrial-control-systems-since-stuxnet)
- 2016: Industroyer "deprived part of its capital, Kiev, of power for an hour" on Dec 17, 2016. It has payloads for IEC 60870-5-101, IEC 60870-5-104, IEC 61850 and OPC DA. These protocols were "designed decades ago" and "not designed with security in mind." There are "no apparent similarities in code between BlackEnergy and Industroyer." — [ESET (Jun 2017)](https://www.eset.com/blog/en/research/industroyer-biggest-threat-industrial-control-systems-since-stuxnet)
- The FBI says KillDisk and Industroyer "each caused blackouts in Ukraine in 2015 and 2016, respectively," attributed to Russian actors. — [FBI PIN 20220324-001](https://www.ic3.gov/CSA/2022/220325.pdf)

### Inferences
- A common retelling says BlackEnergy3 "caused the blackout." More precisely, BlackEnergy was used for access, and the outage came from attackers operating breakers through the utilities' own control systems.

### Gaps
- The E-ISAC/SANS joint report (Mar 2016) was not opened, so its details are not verified here.

---

## Q7. Industrial safety: Triton/Trisis 2017

### Takeaway
In June and August 2017, TRITON malware targeted Schneider Electric Triconex safety controllers at a Middle East petrochemical facility. A bug tripped the plant into a safe shutdown, which exposed the attack. The US attributes TRITON to Russia's TsNIIKhM. The FBI notes that older, vulnerable Tricon versions "remain in use."

### Cited Findings
- "In June and again in August 2017, TRITON malware (also known as TRISIS and HatMan) was used against a Middle East-based petrochemical facility's safety controllers." It targeted the Schneider Electric Triconex SIS. "The facility automatically entered a safe state after several of the Triconex ICS safety controllers detected an anomaly, caused by software bugs in the TRITON malware." It was attributed to TsNIIKhM, a Russian government-controlled institute. — [FBI PIN 20220324-001 (Mar 24, 2022)](https://www.ic3.gov/CSA/2022/220325.pdf)
- **Legacy point:** Schneider fixed the flaw in Tricon v11.3 (June 2018), "however, older versions of the controller remain in use and are vulnerable to a similar attack." The FBI called it "the first attack designed to allow physical damage, environmental impact, and loss of life." — [FBI PIN](https://www.ic3.gov/CSA/2022/220325.pdf)
- Mandiant, Dec 14, 2017: "some SIS controllers entered a failed safe state, which automatically shutdown the industrial process"; the activity is "consistent with a nation state preparing for an attack." — [Mandiant/Google Cloud](https://cloud.google.com/blog/topics/threat-intelligence/attackers-deploy-new-ics-attack-framework-triton/)
- **Victim identity:** "Saudi Arabia" and "Petro Rabigh" appear only in secondary sources. A DTIC study says no victim has been confidently identified. **(unverified: search snippet only)** Use "Middle East petrochemical plant" (the FBI wording).

### Gaps
- The CISA MAR-17-352-01 (HatMan) and Dragos TRISIS reports were not opened.

---

## Q8. Legacy-technology statistics

### Takeaway
NIST says OT components typically last 10 to 15 years, against 3 to 5 for IT, and that OT may run unsupported operating systems. In healthcare, 83% of imaging devices ran unsupported operating systems (Unit 42, 2018–19 data). About 134,000 ICS hosts were exposed on the internet in early 2026, about 70% of them on consumer or mobile networks. A full HFC-compliant supermarket refrigeration overhaul can cost more than $1M per store.

### Cited Findings
- **OT lifetime:** "Typical IT components have a lifetime on the order of three to five years... For OT... the lifetime of the deployed technology is often in the order of 10 to 15 years and sometimes longer." Table 1 also says "OT may use OSs that are no longer supported." — [NIST SP 800-82 Rev. 3, Sept 2023, §2 / Table 1](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-82r3.pdf)
- **Longer vendor and academic figures (unverified: search snippet only):** Rockwell 15–20+ years, Keyfactor 15–25+ years, a university course 15–30 years. Prefer the NIST figure.
- **Refrigeration controllers in particular:** "some older units, including mid-2000s models, can no longer be updated" (Danfoss, as reported). — [OPB/NPR](https://www.opb.org/article/2026/11/03/hackers-target-fridges-in-israel-europe-and-the-u-s/)
- **Medical:** "83% of medical imaging devices are running on unsupported operating systems". This was a "56% jump from 2018" (a year-on-year change, not a share on Windows 7) due to Windows 7's end of life. Also "57% of IoT devices are vulnerable to medium- or high-severity attacks" and "98% of all IoT device traffic is unencrypted". Based on 1.2M IoT devices, US enterprise and healthcare, 2018–2019. — [Unit 42 2020 IoT Threat Report](https://unit42.paloaltonetworks.com/iot-threat-report-2020/) (vendor source; data now 7 years old).
- **ICS exposure:** "an average of 134,000 distinct hosts running ICS services... exposed on the Internet in early 2026, up roughly 4% from about 129,000 in 2024." About 70% are on consumer or mobile networks. — [Censys, Sep 8 2026](https://censys.com/?p=11187). Censys counts exposure, not confirmed vulnerability. Earlier counts were inflated by honeypots **(unverified: SC Media snippet)**.
- **Default credentials in practice:** in the 2023 Unitronics attacks, devices had "a default password in place or no password" ([CISA AA23-335A](https://www.cisa.gov/news-events/cybersecurity-advisories/aa23-335a)). Danfoss said the 2026 supermarket systems were "protected with a default password" ([Claroty blog](https://claroty.com/blog/france-supermarket-hacks-expose-risks-of-internet-facing-refrigeration-systems)).
- **Refrigeration replacement cost:** "Switching to an HFC-free cooling system can cost retailers more than $1 million per store" (FMI's Carol Abel). — [Grocery Dive, May 16 2023](https://www.grocerydive.com/news/phasing-out-hfc-refrigerants-poses-a-major-cost-dilemma-for-grocers/647762/). There are more than 21,500 US independent grocery stores (NGA, same article).
- **Smaller projects (unverified: search snippet only):** single rack replacements of $234,800 and $265,000 (borgensystems.com).

### Inferences
- NIST's 10–15+ years, plus Danfoss units from the mid-2000s still in service and unpatchable in 2026 (about 20 years), supports the claim that controllers outlive their vendor support.
- There is no opened source giving the cost of replacing a refrigeration **controller** alone, as opposed to a whole system. The $1M+ figure is for a full refrigerant or system transition.

### Gaps
- Cynerio and Claroty healthcare reports were not opened. There is no opened, authoritative share of internet-exposed ICS devices with *known CVEs*. There is no controller-only replacement cost and no refrigeration-specific lifetime study.

---

## Implications for ColdGuard

### Takeaway
The README's "verify before publishing" table can now be filled with sourced wording. The 2026 refrigeration-controller attacks (France, Europe, Israel) should replace or supplement the hospital row, because they are the direct precedent. Oldsmar should be dropped or explicitly qualified.

### Cited Findings: ready-to-paste table

| Area | Precedent (accurate wording) | Key figure | Source |
|---|---|---|---|
| Food / cold chain | 2026: attackers took over internet-exposed supermarket refrigeration controllers in France and later in at least seven other European countries, pushing cases to 50°C. Danfoss said affected systems were on insecure networks with a default password. France attributed the attacks to Iran's IRGC. | Intermarché: 150 stores; French C4: ~700 supermarkets and other victims | https://claroty.com/blog/france-supermarket-hacks-expose-risks-of-internet-facing-refrigeration-systems |
| Food plant | 2026 (per Profero, via NPR): attackers changed freezer safety limits and credentials and disabled alerts at an Israeli food plant. | Halted for over a week; compressors not repairable | https://www.opb.org/article/2026/11/03/hackers-target-fridges-in-israel-europe-and-the-u-s/ |
| Hospitals | WannaCry 2017 disrupted NHS England; infected organisations ran unpatched or unsupported Windows. | ≥81 of 236 trusts; ~19,000 appointments cancelled (est.) | https://www.nao.org.uk/reports/investigation-wannacry-cyber-attack-and-the-nhs/ |
| Water treatment | 2023: IRGC-affiliated CyberAv3ngers took over internet-exposed Unitronics PLCs at US water utilities that had default or no passwords. 2026: a joint US advisory reports PLC logic changes that in one case disabled shutdown and alarm logic. | ≥75 devices, ≥34 in US water (2023) | https://www.cisa.gov/news-events/cybersecurity-advisories/aa23-335a ; https://www.cisa.gov/news-events/cybersecurity-advisories/aa26-097a |
| Building systems (HVAC) | Target 2013: attackers entered using network access held by Target's HVAC contractor. | 40M cards; 70M customer records | https://digital.library.unt.edu/ark:/67531/metadc306542/m1/1/high_res_d/R43496_2014Apr22.pdf |
| Power grid | Ukraine 2015: attackers remotely opened breakers at three distribution companies. 2016: Industroyer blacked out part of Kyiv for about an hour. | ~225,000 customers (2015) | https://www.cisa.gov/news-events/ics-alerts/ir-alert-h-16-056-01 ; https://www.eset.com/blog/en/research/industroyer-biggest-threat-industrial-control-systems-since-stuxnet |
| Industrial safety | Triton 2017: malware targeted Triconex safety controllers at a Middle East petrochemical plant. Older vulnerable versions "remain in use" (FBI). | Plant tripped to safe shutdown (2 attacks, Jun and Aug 2017) | https://www.ic3.gov/CSA/2022/220325.pdf |
| Farms | No verified attack precedent found. Leave as "—" or cite the 2026 food-plant row. | — | — |
| Research labs | Equipment failures, not attacks (unchanged; not researched here). | — | — |
| Vehicle fleets | Jeep 2015: precautionary recall after a researcher demo of remote control. Kia 2024: a dealer-portal flaw let researchers control cars by licence plate; fixed and never exploited. | 1,416,832 vehicles (NHTSA 15V-461); ~30 seconds per Kia | https://static.nhtsa.gov/odi/rcl/2015/RCLQRT-15V461-7296.PDF ; https://samcurry.net/hacking-kia |

Optional water footnote, if kept: "Oldsmar, FL (2021) was first reported as a remote lye-dose change. The FBI later said it could not confirm a cyber intrusion." — https://www.wusf.org/local-state/2023-04-13/official-hack-oldsmar-city-water-treatment-plant-2021

### Best statistics for "Safety shouldn't depend on what you can afford to replace"
1. **Controllers outlive support:** OT component lifetime is "often in the order of 10 to 15 years and sometimes longer," against 3 to 5 for IT, and "OT may use OSs that are no longer supported" ([NIST SP 800-82r3](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-82r3.pdf)). Concrete case: some mid-2000s Danfoss refrigeration units "can no longer be updated" ([NPR via OPB](https://www.opb.org/article/2026/11/03/hackers-target-fridges-in-israel-europe-and-the-u-s/)).
2. **Replacement is expensive:** "Switching to an HFC-free cooling system can cost retailers more than $1 million per store" ([Grocery Dive / FMI](https://www.grocerydive.com/news/phasing-out-hfc-refrigerants-poses-a-major-cost-dilemma-for-grocers/647762/)).
3. **Unsupported equipment is the norm in hospitals:** 83% of medical imaging devices ran unsupported operating systems ([Unit 42, 2020](https://unit42.paloaltonetworks.com/iot-threat-report-2020/); vendor source, 2018–19 data). Alternative: about 134,000 ICS hosts exposed online in early 2026 ([Censys](https://censys.com/?p=11187)).

### Inferences
- Lead the README with the 2026 refrigeration row. It shows exactly the failure ColdGuard compensates for: setpoints and safety limits changed, and alarms disabled, on controllers that can't be patched.
- Wording discipline: the Jeep recall was "precautionary," Oldsmar was "disputed," Target was "vendor access," not "HVAC hacked," and Triton was a "Middle East plant," not "Saudi." Kia was "never exploited." 2026 US water: cite AA26-097A's "a few cases," not "100+ systems."
- Name vendor bias: Claroty, Unit 42 and Censys all sell security products or services.

### Gaps
- Not verified: the Aliquippa name in a primary source, the Oldsmar ppm figures, the WannaCry £92m cost, Profero's primary write-up, US commissary attribution, the size of the 2026 US water campaign, and a controller-only replacement cost.
