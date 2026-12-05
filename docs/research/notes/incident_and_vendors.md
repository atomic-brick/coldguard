# 2026 European refrigeration-controller attacks: incident timeline, vendor advisories, affected products

Researched Dec 3 to 5, 2026. Every bullet cites a page that was actually opened, unless it is marked **unverified** (seen only in a search snippet or a secondary summary).
Source ranking: **[GOV]** government, CERT or official advisory; **[VENDOR]** vendor advisory or document; **[RES]** security-research primary; **[PRESS]** reputable press; **[WEAK]** blog, aggregator or Wikipedia.

These sites refused automated fetching, so they were **not** used (no retries): danfoss.com (403), ccb.belgium.be (403), lemonde.fr, theguardian.com, dw.com, reuters.com, politico.eu, bbc.com, npr.org (timed out; the same NPR story was read via its OPB syndication). Le Monde, Guardian, Reuters, BBC and DW content appears below only where another opened source reports it.

---

## 1. Primary government and CERT sources (CERT-FR, ANSSI, Paris prosecutor, CCB, NCSC-IE, BSI, CISA)

### Takeaway
CERT-FR's CERTFR-2026-ALE-012 names four product families (Danfoss AK-SM, Danfoss AK-SC, Copeland XWEB, Dixell XWEB). It gives **no CVEs and no technical attack details**. Its main advice is to remove internet exposure and review the configuration, *especially defrost schedules*. The alert ran from Oct 12 to Dec 1, 2026. Ireland, Belgium and Germany later said that updating firmware, changing passwords or turning on Strict mode is **not enough** on its own. The Paris prosecutor's evidence statement (Nov 9) is the only official technical description of the attack: web interfaces were used to start "abnormal, indefinite defrost cycles," and temperature alert sensors were "simultaneously disabled."

### Cited Findings
- **[GOV] CERT-FR alert CERTFR-2026-ALE-012**, "Incident de sécurité visant les contrôleurs de froid à distance" ([cert.cyber.gouv.fr](https://cert.cyber.gouv.fr/alerte/CERTFR-2026-ALE-012/); the old cert.ssi.gouv.fr URL now 301-redirects there):
  - Affected products: **Copeland xweb, Danfoss AK-SC series, Danfoss AK-SM series, Dixell xweb**. No versions and no CVEs are listed. Vendor risk is "not specified".
  - CERT-FR says it knows of "numerous compromises" and that campaigns are probably still ongoing. It also says exposing a management interface to the internet goes against good practice.
  - **If not compromised:** (1) remove internet exposure, checking the insurance contract before cutting data uploads to the refrigeration contractor; (2) **review the full configuration, especially defrost schedules**; (3) restore access only via a secure VPN, with source-IP filtering of contractors acceptable as an emergency measure only; (4) apply vendor best practice: update firmware, and for Danfoss set the security level to **Strict** and change default passwords.
  - **If compromised:** remove exposure, **restart the Danfoss device or factory-reset it**, restore access through a VPN only, reconfigure before returning it to service, then apply vendor best practice.
  - Warning: an end-of-life device without security fixes that stays exposed is at very high risk. A factory reset removes persistence but leaves the device open to reinfection.
  - **Version history:** Oct 12, 2026 initial version · Oct 13 "other targeted equipment added" · Oct 16 recommendations updated · **Dec 1, 2026 alert closed**. Closure does not mean the threat has ended.
  - Its only reference is Dixell's XWEB security recommendations PDF (see section 2).
- **[GOV] Paris prosecutor Laure Beccuau** opened a judicial investigation into the head of **Shahid Kaveh** and two deputies, describing the unit as an offensive cyber unit of the IRGC Electronic and Cyber Centre. Evidence cited: use of Persian, IP addresses traced to Iran, remote control of equipment via web interfaces to start **"abnormal, indefinite defrost cycles"**, and temperature alert sensors **"simultaneously disabled"** — [France 24, Nov 9 2026](https://www.france24.com/en/europe/20261109-iran-revolutionary-guards-behind-cyberattacks-on-supermarket-fridges-says-french-fm-barrot) [PRESS reporting an official statement]
- **[GOV] Paris prosecutor (Oct 12):** called it a "large-scale" attack on connected refrigerators at several major food retailers, causing food losses and fires, and opened an investigation — [France 24/AFP, Oct 12](https://www.france24.com/en/france/20261012-french-supermarket-chains-say-cyberattack-shut-down-refrigerators); [BleepingComputer, Oct 12](https://www.bleepingcomputer.com/news/security/cyberattack-shuts-down-refrigerators-at-french-supermarkets/)
- **[GOV] ANSSI** identified the targeted products, considers further attacks a strong possibility, and is focusing on large retailers — [Cybersecurity Dive, Oct 15](https://www.cybersecuritydive.com/news/thousands-refrigerator-devices-exposed-french-cyberattack/833117/). No ANSSI press release was opened (cyber.gouv.fr was not reached), so ANSSI's own wording is a **gap**.
- **[GOV] Ireland NCSC advisory, "New Vulnerabilities in Refrigeration Controllers", 13 Nov 2026, TLP:CLEAR** ([PDF](https://www.ncsc.gov.ie/pdfs/2611130306_New_Vulnerabilities_in_Refrigeration_Controllers.pdf)):
  - It follows an earlier NCSC-IE advisory of **03 Nov 2026**.
  - Attacks began in France on **11 Oct 2026**, with a second wave from **2 Nov 2026**. They involved internet-exposed Danfoss, Dixell xweb and Copeland xweb interfaces. Reported effects: "unwanted defrost cycles, stock destruction and supply disruption".
  - Products: Danfoss AK-SM800A (firmware ≤ 5.3.2), Danfoss AK-SC series, Danfoss AK-SM series, Copeland/Dixell XWEB series. It adds that other vendors' devices with exposed management interfaces may face similar risk.
  - Checks it lists: **temperature setpoints and operating parameters; defrost schedules and intervals; alarm configurations and notification settings; remote access permissions and user accounts.**
  - Remove direct exposure ("only real solution"). It states that **"Updating firmware, changing default passwords, and enabling strict session control are insufficient on their own."**
  - End-of-life equipment should be isolated and "assessed for replacement or additional protective controls". This supports the compensating-control framing.
- **[GOV] Belgium CCB** warned of six new Danfoss vulnerabilities and said updates, password changes and Strict mode are not sufficient alone. The CCB page returned 403. Content comes from [Cooling Post, Nov 12](https://www.coolingpost.com/world-news/belgium-warns-of-new-danfoss-controller-vulnerabilities/) and [The Hacker News, Nov 16](https://thehackernews.com/2026/11/six-unpatched-danfoss-refrigeration.html). Belgium's federal prosecutor opened a criminal investigation, and CCB said perpetrators "may never be determined" — [The Hacker News, Nov 3](https://thehackernews.com/2026/11/second-wave-of-cyberattacks-hits.html)
- **[GOV] Germany BSI press statement, 13 Nov 2026** ([bsi.bund.de](https://www.bsi.bund.de/DE/Service-Navi/Presse/Pressemitteilungen/Presse2026/261113_Kuehlgeraete-Danfoss.html)):
  - AK-SM 800A firmware up to at least 5.3.2 is affected. A same-day correction **withdrew the claim that 5.4.0 is not affected**.
  - No active exploitation of the *new* flaws was known at that time.
  - Do not connect devices to the internet, and use at least a VPN.
  - It links a BSI IT security notice titled "Danfoss AK-SM800A & Copeland XWEB EVO – Zero-Day-Schwachstellen in Kühlungssteuerungen" (not opened).
- **[GOV] CISA / FBI / HHS / USDA / DoT fact sheet, Nov 5 2026**, "Hardening Industrial Refrigeration and Cold Chain Monitoring Systems" ([cisa.gov](https://www.cisa.gov/resources-tools/resources/us-government-partners-urge-hardening-industrial-refrigeration-and-cold-chain-monitoring-systems)):
  - Actors exploit unpatched or internet-accessible controllers to force units into **"continuous heating and defrost cycles"**. Named vectors: authentication bypass, arbitrary code injection, weak configurations.
  - It names a **"denial-of-view"** effect: operators lose visibility of current temperatures.
  - Mitigations include eliminating exposure, a separate VLAN, changing default passwords, MFA, allowlisting, backups and logging. It also says: **"Review setpoint ranges: define reasonable setpoint limits … and alert on deviations."**
  - It names no products or CVEs.
- **[GOV] UK NCSC CEO Richard Horne** called the attacks "the beginning" (Nov 4) — [Wikipedia](https://en.wikipedia.org/wiki/2026_European_refrigerator_hacks) [WEAK; the underlying MSN/press source was not opened]

### Inferences
- The officially documented attacker operations are: start or force defrost (indefinite or continuous), change setpoints and operating parameters, disable temperature alarms or sensors, and (by implication of the checks the advisories list) change users and remote access.
- CERT-FR's advice to factory-reset a compromised unit, plus Midnight Blue's finding that implants could survive a reset, supports an outside guard that does not trust the controller's own state.

### Gaps
- The CCB advisory text and the NCSC-IE Nov 3 advisory were not read directly.
- No ANSSI or CERT-FR technical report on the entry vector was found. The vector stays officially unconfirmed (see section 3).

---

## 2. Vendor and CISA ICS advisories: CVEs, CVSS, patch status

### Takeaway
There are four clusters of flaws:
- **2025 Claroty Team82 AK-SM 800A flaws:** CVE-2025-41450/41451/41452, patched in R4.2 and R4.3.1.
- **2026 Claroty Team82 Copeland XWEB Pro flaws:** 23 CVEs in ICSA-26-057-10, fix available.
- **Midnight Blue's six pre-auth RCEs in AK-SM800A:** tracked as **CVE-2026-129713**, CVSS 9.8, **no patch** until 5.5.x.
- **End-of-life products that get no fixes at all:** AK-SM800 (EOL 2021), AK-SC355 (EOL 2016), XWEB EVO (end of service).

### Cited Findings
**Danfoss AK-SM 8xxA, 2025 (Claroty Team82)**
- **[GOV] CISA ICSA-25-140-03 (Update A)**, first published 2025-05-20; Rev 2 on 2025-08-26 added two CVEs; Rev 3 on **2026-11-18** updated remediation URLs ([cisa.gov](https://www.cisa.gov/news-events/ics-advisories/icsa-25-140-03)):

  | CVE | CWE | CVSS v3.1 | CVSS v4 | Fixed in |
  |---|---|---|---|---|
  | **CVE-2025-41450**: authentication bypass via "datetime-based password generation" | CWE-287 | 8.2 | 7.3 | **R4.2** (SM800A-4.2.4.spk) |
  | **CVE-2025-41451**: OS command injection in alarm-to-mail configuration fields (post-auth RCE) | CWE-77 | 7.6 | 8.7 | **R4.3.1** |
  | **CVE-2025-41452**: post-auth web configuration issue, DoS | CWE-15 | 5.4 | 6.8 | **R4.3.1** |

  The advisory credits Tomer Goldschmidt (Claroty Team82). It reports no known public exploitation.
- **[RES] Claroty Team82, "Freeze the Controller, Defrost the Food"** by Amir Zaltzman, **dated Aug 9, 2026** on the page ([claroty.com](https://www.claroty.com/team82/research/freeze-the-controller-defrost-the-food-uncovering-vulnerabilities-in-danfoss-refrigeration-controllers)):
  - Describes the hidden **"code-of-the-day"** login, where the valid password is derived from the device's current date.
  - Recommends patching to R4.3.1 (Danfoss DSA-2025-08-01).
  - Reports **2,765** exposed AK-SM 800A in a Censys scan; no scan date is given.
  - Lists admin-console functions (see section 4).
  - Note: BleepingComputer says Team82 published a write-up in **Aug 2025** ([BleepingComputer, Oct 12](https://www.bleepingcomputer.com/news/security/cyberattack-shuts-down-refrigerators-at-french-supermarkets/)). The 2026-dated page may be a republication or update; **date conflict**.
- **[RES] Ironhackers (Oct 14, 2026)** reproduced CVE-2025-41450 in a lab and published a key generator and bypass script ([ironhackers.es](https://ironhackers.es/en/danfoss-ak-sm-800a-cve-2025-41450/)):
  - The service path takes an **empty username** and a **five-digit code** derived only from the date, sent to the `getauth` action with a mode parameter.
  - It grants a **full permission mask**, equivalent to the Supervisor user.
  - Ironhackers state that the code-of-the-day path was removed in R4.3.1 and treat the link to the attacks as only a hypothesis.
  - Midnight Blue says public PoCs for CVE-2025-41450 appeared within 48 hours of the first French attacks ([midnightblue.nl](https://www.midnightblue.nl/blog/multiple-rce-danfoss-aksm800a)).
- Danfoss's own advisory DSA-2025-03-01 (Mar 24, 2025, per Wikipedia) and DSA-2025-08-01 are on danfoss.com, which returned 403. They were **not opened**.

**Danfoss AK-SM 8xxA, 2026 (Midnight Blue)**
- **[RES] Midnight Blue, "Multiple RCE in Danfoss AK-SM800A"** by Carlo Meijer, Nov 2026 ([midnightblue.nl](https://www.midnightblue.nl/blog/multiple-rce-danfoss-aksm800a)):
  - **Six pre-auth RCEs**, all stack overflows (CVSS 9.8). At least five are `strcpy()` bugs in an unauthenticated CGI handler. One is in the session-control binary `sm_fcgi_app`, reached through the User-Agent header, so **Strict mode does not close the exposure**.
  - The code runs as root, without stack canaries or PIE. **No secure boot** (based on the i.MX6 OTP fuse check), so persistence that survives a factory reset or firmware update is possible, and so is bricking.
  - Tested on 5.3.2, with a PoC on 3.3.0. All versions up to and including 5.4.0 are affected.
  - Now registered as **CVE-2026-129713**. It references ICSA-26-328-03 and DSA-2026-12-01; the fix is due in **5.5.x**.
  - Advice: "don't prioritise patching". Remove exposure instead, including through integrators' 4G modems.
- **[GOV] CISA ICSA-26-328-03**, released **Nov 24, 2026** ([cisa.gov](https://www.cisa.gov/news-events/ics-advisories/icsa-26-328-03)):
  - Affected: AK-SM8xxA **≤ 5.4.0**.
  - **CVE-2026-129713**, CWE-121: stack overflow in an unauthenticated CGI handler via crafted HTTP/S POST requests. Effects: memory corruption, webserver restart, and potentially RCE.
  - **CVSS v3.1 9.8** (AV:N/AC:L/PR:N/UI:N), **v4 9.3**.
  - **No fix yet**; it will come in 5.5.x. Danfoss will remove the option to disable Strict mode.
  - Interim advice: no direct exposure, VPN, Strict mode, strong passwords.
  - Credits Carlo Meijer (Midnight Blue). CISA has no reports of public exploitation.
- **[PRESS] BleepingComputer (Bill Toulas), Nov 25:** CISA flags a critical unpatched flaw; Danfoss advisory **DSA-2026-12-01 was published Nov 20** — [BleepingComputer](https://www.bleepingcomputer.com/news/security/cisa-warns-of-critical-unpatched-flaw-in-danfoss-refrigeration-controllers/)
- **[PRESS] The Hacker News, Nov 16:** at that date **no CVE was assigned**. Danfoss's 5.4.0 readme mentions no fix — [THN](https://thehackernews.com/2026/11/six-unpatched-danfoss-refrigeration.html). This is now superseded by CVE-2026-129713 (Nov 24).
- **[VENDOR] Danfoss "Step-by-step guide to update AK-SM800A software & Danux"**, Nov 2026, BC576633631268en-000105 ([PDF](https://assets.danfoss.com/documents/latest/615405/BC576633631268en-000105.pdf)):
  - Upgrade path: 3.0.12 → 3.2.6 → 4.0.14 → 4.1.4 → **4.3.1** (Strict mode on by default: HTTPS only, session tokens in the `AKSM-auth` header, credentials no longer accepted in XML payloads) → **5.4.0** (complex passwords enforced).
  - Danux OS (.lpk) and the software package (.spk) must be stepped one version at a time.
  - "The AK-SM800A should not be directly reachable from the public internet … including those with Strict Mode enabled."
  - It defines exposure as any of: a public IP (including a cellular SIM), a port forward, DMZ, UPnP, or DDNS.
- **[VENDOR] Danfoss statement, Oct 12:** "the majority of units affected were legacy products or current products running outdated firmware". It names the **AK-SM800 (EOL 2021)** and the **AK-SC355 (phased out 2016)**, which receive no updates. It did not say how the attackers got in — [Cooling Post, Oct 12](https://www.coolingpost.com/world-news/danfoss-moves-to-mitigate-cyberattack/)
- **[VENDOR] Danfoss spokesperson (Nov wave):** Dutch victims' systems were not on a secure network and **still used default passwords**; the same method as France — [THN, Nov 3](https://thehackernews.com/2026/11/second-wave-of-cyberattacks-hits.html)

**Copeland / Dixell XWEB**
- **[GOV] CISA ICSA-26-057-10**, released **Feb 26, 2026**, covering XWEB 300D PRO, 500D PRO and 500B PRO **≤ 1.12.1** ([cisa.gov](https://www.cisa.gov/news-events/ics-advisories/icsa-26-057-10)):
  - **23 CVEs**. Pre-auth ones include **CVE-2026-21718** (auth bypass leading to pre-auth code execution, **CVSS 10.0**), **CVE-2026-24663** (unauthenticated command injection via the libraries-install route, 9.0), **CVE-2026-25085** (auth bypass, 8.6), CVE-2026-20797 (stack overflow, 4.3) and CVE-2026-22877 (file read, 3.7).
  - The other 18 are post-auth OS command injections (8.0), including the **firmware update** routes (CVE-2026-24517, -25195, -20910, -24689), restore, templates, map upload, and the **Modbus command tool in the debug route** (CVE-2026-25105).
  - **A fix is available** (latest version via Copeland's update page). The advisory credits Amir Zaltzman (Claroty Team82) and reports no known exploitation.
- **[RES/VENDOR-adjacent] Zscaler (Aug 20, 2026):** the XWEB Pro admin password is derived from the date, the hardware (MAC) address and a fixed firmware value — [Zscaler](https://www.zscaler.com/blogs/product-insights/fix-has-been-out-year-controller-still-exposed)
- **[VENDOR] Copeland bulletin "Avis de sécurité relatif aux systèmes de supervision XWEB" (14 Oct 2026) and Dixell France supplement v1.0**, cited by CERT-FR ([PDF](https://dixell.fr/wp-content/uploads/2026/10/Recommandations-pour-une-utilisation-securisee-des-superviseurs-XWEB-v1.0.pdf)):
  - Copeland acknowledges a vulnerability in the **XWEB EVO**, which is discontinued and at **end of service, with no further security patches**. **XWEB PRO** is the supported platform and must not be exposed either.
  - Remove EVO units from the internet immediately: no port forward, no DMZ, no public IP.
  - Recovery steps: restore a pre-intrusion backup; **check users and profiles and delete unknown ones**; change all passwords; **check alarm management** (alarm categories, notification levels, e-mail and SMS recipients, then send a test alarm); **restore device parameters from backup**, or read each device and **check setpoints, alarm thresholds and defrost parameters**.
  - It warns that changed setpoints or alarm thresholds can compromise food safety, so product temperatures should be checked directly in the cases.
  - **The factory account on both XWEB PRO and EVO is "Admin"/"Admin".**
  - If the admin password was changed, Copeland support issues a temporary password from the **XWEB's current date plus MAC address** (shown with CTRL+ALT on the login page).
  - The EVO has no password policy; it locks a login for 5 minutes after 5 failures.
  - Firmware updates via System > Updates can come over the Network (from Copeland's servers), by USB, or by uploading a file from the browser.
- **[VENDOR] Copeland spokesperson:** confirmed a vulnerability in discontinued end-of-life controllers — [Cybersecurity Dive, Oct 15](https://www.cybersecuritydive.com/news/thousands-refrigerator-devices-exposed-french-cyberattack/833117/)
- **[RES] DEF CON 34 / ICS Village:** Amir Zaltzman's talk "Is Your Fridge Running? Then You Better Catch It – State of Security in Refrigeration Systems" was on Sunday 11:00–11:30 (DEF CON ran Aug 6–9, 2026, so likely Aug 9). It covered more than 30 vulnerabilities in controllers from "leading vendors" and included a covert-takeover demo. The listing names no vendors — [icsvillage.com](https://icsvillage.com/defcon-34)
- **[RES] Zscaler** reports a Team82 demo that **held the displayed temperature at the correct value while switching off the cooling fans**, so the screen showed nothing wrong — [Zscaler](https://www.zscaler.com/blogs/product-insights/fix-has-been-out-year-controller-still-exposed)

### Inferences
- In wave 1 the likely entry routes were the default or date-derived credentials on unpatched units, or EOL units that cannot be patched at all. No authority has confirmed which.
- For the AK-SM800A there is now a CVE (CVE-2026-129713, CVSS 9.8) with **no vendor fix** as of Dec 5, 2026. For the AK-SM800, AK-SC355 and XWEB EVO there will never be one. This is the strongest factual basis for a compensating control.

### Gaps
- The Danfoss advisory pages (DSA-2025-03-01, DSA-2025-08-01, DSA-2026-12-01) could not be read directly (403).
- Exact AK-SM800 and AK-SC355 manual function lists were not retrieved.
- The CVE ID CVE-2026-129713 has an unusually long sequence number. It was confirmed on CISA's own page, but NVD was not checked.

---

## 3. What attackers changed, and how attacks were detected

### Takeaway
There were three distinct manipulations:
1. **Forced or indefinite defrost.** This was wave 1 in France and the main mode in Belgium.
2. **Setpoints raised directly**: to 50°C (Sweden, Estonia), 18°C (UK butcher), "extremely high" (EFS), 100°C (Slovenia freezers).
3. **Alarms or temperature-alert sensors disabled**, per the Paris prosecutor.

Detection mostly came from **outside the controller**: an independent monitoring system (EFS), a routine human check (Slovenia), or staff in the morning (France). The 110°C EFS figure is **not confirmed by EFS**; it traces back to Le Canard enchaîné.

### Cited Findings
**Wave 1, France: night of Sun 11 → Mon 12 Oct 2026**
- Store counts by chain: Intermarché 150–200, Coopérative U almost 100, Carrefour 80, Monoprix about 30. Temperatures were forced **up to 50°C overnight**, causing fires and spoiled food — [France 24/AFP, Oct 12](https://www.france24.com/en/france/20261012-french-supermarket-chains-say-cyberattack-shut-down-refrigerators)
- Attackers raised temperatures "by triggering a built-in automatic defrosting system". French outlets reported 250–350 stores. How the controllers were compromised is unknown — [BleepingComputer, Oct 12](https://www.bleepingcomputer.com/news/security/cyberattack-shuts-down-refrigerators-at-french-supermarkets/)
- Foreign Minister Barrot said **700 French sites were targeted** — [France 24, Nov 9](https://www.france24.com/en/europe/20261109-iran-revolutionary-guards-behind-cyberattacks-on-supermarket-fridges-says-french-fm-barrot)
- Prosecutor: "abnormal, indefinite defrost cycles"; temperature alert sensors "simultaneously disabled" — [France 24, Nov 9](https://www.france24.com/en/europe/20261109-iran-revolutionary-guards-behind-cyberattacks-on-supermarket-fridges-says-french-fm-barrot)
- Wikipedia says no alarms triggered, few staff were on site, many fridges reached about **50°C after six hours**, one Normandy store reached 80°C, and some equipment melted or caught fire, with sprinkler water damage — [Wikipedia](https://en.wikipedia.org/wiki/2026_European_refrigerator_hacks) **[WEAK; the "six hours" and "80°C" figures are unverified, since their underlying sources (Le Progrès, BBC) were not opened]**

**Wave 2, multi-country: night into Mon 2 Nov 2026**
- In Belgium, units were **switched to defrost**. An ICA store in Sjöbo, Sweden had fridges and freezers **set to 50°C**. A Selver freezer in Estonia was **set to 50°C** but warmed only 2–3°C before it was fixed within about 10 minutes. A Hove (UK) butcher's fridges were set to 18°C — [THN, Nov 3](https://thehackernews.com/2026/11/second-wave-of-cyberattacks-hits.html)
- Store counts: Delhaize several dozen; Carrefour BE 15; Intermarché BE 10–15; Spar 5; IKEA 1; Coop SE 6–7; SuperValu IE 13; Selver 1; NL at least 17 businesses; Intermarché PT 7; Coop Sicily at least 4 — [THN, Nov 3](https://thehackernews.com/2026/11/second-wave-of-cyberattacks-hits.html)
- Sabcobel reported about 20 units affected among those it manages in Belgium. In Belgium, attackers reached individual stores' systems, not contractors' — [THN, Nov 3](https://thehackernews.com/2026/11/second-wave-of-cyberattacks-hits.html)
- Sabcobel said wave 2 used "the same vulnerability previously seen in the October attacks" — [BleepingComputer, Nov 25](https://www.bleepingcomputer.com/news/security/cisa-warns-of-critical-unpatched-flaw-in-danfoss-refrigeration-controllers/)

**EFS blood banks: night of Nov 1 → 2, 2026**
- Three EFS sites were affected through the supplier **Coolworld Rentals**. Coolworld said attackers exploited a vulnerability in a "third-party component" of its remote monitoring software.
- **Temperature and defrost thresholds were raised to "extremely high levels."**
- **EFS's monitoring and alarm systems quickly detected the change.** Staff repaired equipment or moved products, and no blood products were lost — [BleepingComputer, Nov 4](https://bleepingcomputer.com/news/security/cyberattack-disrupts-blood-storage-refrigeration-systems-in-france)
- The **110°C** figure (setpoint moved from about −30°C) is attributed to *Le Canard enchaîné*. EFS itself said only "very/extremely high" — search snippets only, **unverified**.

**Slovenia: Nov 26, 2026**
- Site: KZ Tolmin, the **Salamerija Alpija** plant.
- Freezer chambers were set to **100°C**. A shop fridge and a slaughterhouse unit were set to **20°C** instead of 2–3°C.
- The technician was **locked out**, and the screen showed a Salvini image with an Italian caption.
- **No alarm fired "because the changes were made in the digital system"**. An employee spotted the setting by chance during a routine check.
- Response: systems were disconnected and temperatures were set manually. About €250k of stock was at risk, and none spoiled.
- Police are investigating; SI-CERT declined to comment. The vendor is not named — [24ur.com, Nov 26](https://www.24ur.com/novice/slovenija/hekerski-napad-na-hladilnike.html) [PRESS]

**Israel food plant (May 2026), per NPR via OPB, Nov 3**
- Attackers in the industrial controllers **changed safety limits, opened gas pressure valves, changed credentials, disabled alerts, destroyed forensic evidence**, and burned out the compressors.
- Operations halted for over a week.
- Profero's Omri Segev Moyal attributes it to "Cyber Isnaad Front" (Iran-linked, **claim**).
- Wiper malware was found on corporate IT systems.
- Source: [OPB/NPR](https://www.opb.org/article/2026/11/03/hackers-target-fridges-in-israel-europe-and-the-u-s/)

**US commissaries (DeCA), late Aug 2026**
- At least six bases or stores were affected (unverified sources say up to a dozen).
- **No cyberattack confirmed.** DCIS, Army CID and Cyber Command are investigating.
- DeCA said the late-September outages at four stores in Germany and England were unrelated equipment failures — [Stars and Stripes, Nov 4](https://www.stripes.com/theaters/us/2026-11-04/cyber-attacks-commissary-freezers-23362522.html)
- Fort Huachuca reported an overnight failure that put freezers into **defrost mode** with no power outage. Danfoss controllers at Fort Irwin and Fort Huachuca were identified as vulnerable. Two anonymous former officials say some evidence points to Iran, but with low confidence — [OPB/NPR](https://www.opb.org/article/2026/11/03/hackers-target-fridges-in-israel-europe-and-the-u-s/)

**Poland and the UK**
- Poland: one confirmed case with an unnamed target. UK: several food production businesses affected — [Wikipedia](https://en.wikipedia.org/wiki/2026_European_refrigerator_hacks) [WEAK; Polskie Radio and ITV not opened]
- A "UK wholesaler" incident was not found in any opened source.

**Attribution (claims only)**
- France (Barrot, Nov 9): IRGC, with the prosecutor naming Shahid Kaveh / IRGC-CEC — [France 24](https://www.france24.com/en/europe/20261109-iran-revolutionary-guards-behind-cyberattacks-on-supermarket-fridges-says-french-fm-barrot)
- Italy's Crosetto (Nov 10): groups in Iran, China and Russia, not necessarily state-directed — [Wikipedia](https://en.wikipedia.org/wiki/2026_European_refrigerator_hacks) [WEAK]
- Midnight Blue warns against assuming a single actor — [midnightblue.nl](https://www.midnightblue.nl/blog/multiple-rce-danfoss-aksm800a)
- Russia appears only as background in France 24's coverage.

### Inferences
- Attackers used **legitimate configuration operations**: defrost command or schedule, setpoint, alarm enable or limits, and user credentials. They did not need exotic exploits once logged in.
- Wherever the alarm lived **inside the compromised controller**, it was silenced: France per the prosecutor, Slovenia, and Israel.
- Detection worked where monitoring was **independent** of the controller (EFS) or a human checked (Slovenia).
- Time to reach 50°C is not reliably sourced. "About six hours" comes only from Wikipedia. Estonia shows that a 50°C setpoint caught within about 10 minutes produced only a 2–3°C rise.

### Gaps
- No primary forensic report covers the exact HTTP operations used.
- The timing figure for the temperature rise is unverified.
- Coolworld's third-party component is unnamed, so it is not proven that EFS used Danfoss or XWEB.

---

## 4. Operations the controllers' web UIs expose remotely

### Takeaway
Through the web UI, both platforms let an authenticated user (or an attacker who bypassed authentication) do all of the following:
- change setpoints and alarm thresholds;
- change defrost schedules and parameters;
- manage users and profiles;
- configure alarm notifications (e-mail, SMS, relays);
- import and export configuration or databases;
- **upload and apply firmware or OS updates and roll back software**.

XWEB Pro also exposes a Modbus command tool in its debug route.

### Cited Findings
- **AK-SM 800A** admin console functions: monitor refrigeration circuits, configure temperature thresholds, review alarm history, adjust schedules, configure notifications, manage users and permissions, remote maintenance — [Claroty Team82](https://www.claroty.com/team82/research/freeze-the-controller-defrost-the-food-uncovering-vulnerabilities-in-danfoss-refrigeration-controllers)
- **AK-SM 800A** after a code-of-the-day login, the admin menu includes **Software Upgrade, Export/Import Database, Operating System (Danux), Software Rollback**, and a **Case Control** screen for refrigeration circuits — [Ironhackers](https://ironhackers.es/en/danfoss-ak-sm-800a-cve-2025-41450/)
- **AK-SM 800A** remote update: Danux (.lpk) and Software Package (.spk) can be installed remotely through **Store View Web or Store View Browser 5** (Menu → Operating System / Software Upgrade), or uploaded as a "Local stored file". Users are managed under Configuration → System → Users. History logs can be cleared under Configuration → History → Clear History Logs. A **third-party XML interface** authenticates with a session token in the `AKSM-auth` header — [Danfoss update guide, Nov 2026](https://assets.danfoss.com/documents/latest/615405/BC576633631268en-000105.pdf)
- **AK-SM 800A:** alarm-to-mail configuration fields are writable (the CVE-2025-41451 injection point), and the Nginx headers config can be uploaded (CVE-2025-41452) — [CISA ICSA-25-140-03](https://www.cisa.gov/news-events/ics-advisories/icsa-25-140-03)
- **XWEB PRO/EVO:**
  - System → Users: create users, assign profiles, set expiry dates.
  - Backup and restore: system, controllers, layout, tools, users.
  - Per-device **Parameters tab** with Read, Import and **Write**, covering setpoints, alarm thresholds and defrost parameters.
  - Alarm categories and notification levels: e-mail, SMS, alarm relays.
  - System → Updates: firmware over Network, USB, or **browser upload**.
  - Mail server and network settings.
  - Source: [Copeland/Dixell XWEB bulletin, Oct 2026](https://dixell.fr/wp-content/uploads/2026/10/Recommandations-pour-une-utilisation-securisee-des-superviseurs-XWEB-v1.0.pdf)
- **XWEB PRO** routes named in CVEs: firmware update / apply, restore, templates, devices, contacts import, map upload, a utility route (OpenSSL, MBird SMS), the **debug route with a Modbus command tool**, API V1 import/restore, Wi-Fi settings, system setup — [CISA ICSA-26-057-10](https://www.cisa.gov/news-events/ics-advisories/icsa-26-057-10)
- What attackers can **demonstrably** do: spoof the displayed temperature while turning off fans — [Zscaler](https://www.zscaler.com/blogs/product-insights/fix-has-been-out-year-controller-still-exposed)

### Inferences
- The supervisor (AK-SM / XWEB) is a front end that writes parameters to field case controllers over a fieldbus. A gateway therefore needs to understand **parameter writes** (setpoint, defrost start or schedule, alarm limit or enable), not just page loads.

### Gaps
- The official AK-SM 800A and AK-SC 355 user manuals (danfoss.com, blocked) and the XWEB user manual were not opened, so exact parameter names (e.g. r00 cutout, d-params for defrost) are not sourced here.

---

## 5. Exposure counts by scan source and date

### Takeaway
Counts range from hundreds to about 6,000 depending on the engine, the query, honeypot filtering and the date. Always cite the engine, the date and what was counted.

### Cited Findings
| Count | What | Source engine | Date | Cited by |
|---|---|---|---|---|
| 2,765 | AK-SM 800A | Censys | not stated | [Claroty](https://www.claroty.com/team82/research/freeze-the-controller-defrost-the-food-uncovering-vulnerabilities-in-danfoss-refrigeration-controllers) |
| 3,726 | Danfoss AK-SM 800A mgmt interfaces | Shodan | **Aug 19, 2026** | [Zscaler, Aug 20](https://www.zscaler.com/blogs/product-insights/fix-has-been-out-year-controller-still-exposed) |
| 2,752 (1,590 in FR) | Danfoss systems | Predicta Lab | Oct 12, 2026 | [BleepingComputer](https://www.bleepingcomputer.com/news/security/cyberattack-shuts-down-refrigerators-at-french-supermarkets/) |
| >4,500 | Danfoss devices | Shodan | ~Oct 12 | [BleepingComputer](https://www.bleepingcomputer.com/news/security/cyberattack-shuts-down-refrigerators-at-french-supermarkets/) |
| 4,980 (2,911 FR) / 4,551 filtered | hosts with Danfoss references | Shodan via International Cyber Digest | **Oct 13, 2026** (article date) | [Cybersecurity News](https://cybersecuritynews.com/danfoss-refrigeration-hack-exposed-hosts/) |
| 4,764 (2,850 FR) | AK-SM panels | Shodan | ~Oct 14 | [Ironhackers](https://ironhackers.es/en/danfoss-ak-sm-800a-cve-2025-41450/) |
| ~350 (from >550 earlier that week) | AK-SM 800A | Shadowserver | ~Oct 14 (the "Wednesday" before Oct 15) | [Cybersecurity Dive](https://www.cybersecuritydive.com/news/thousands-refrigerator-devices-exposed-french-cyberattack/833117/) |
| 1,173 | Copeland XWEB Pro/Evo | Shadowserver | ~Oct 15 | same |
| >2,900 | Danfoss StoreView panel | Censys | ~Oct 14 | same |
| >5,200 on >4,600 IPs | StoreView | SecurityScorecard | ~Oct 15 | same |
| 1,427 credible → 975 credible (raw 2,166 → 4,004) | StoreView titles, honeypots removed | Bitsight | mid-Oct → Nov 3 | [Bitsight, Nov 4](https://www.bitsight.com/blog/supermarket-refrigeration-cyberattacks-data) |
| hundreds Danfoss; >1,000 Copeland/Dixell; hundreds Eliwell | various | Censys | Nov 10–11, 2026 | [Midnight Blue](https://www.midnightblue.nl/blog/multiple-rce-danfoss-aksm800a) |

- Bitsight found that raw counts after the attacks were **inflated by honeypots**. Credible observations fell about 32%, and France fell nearly 40% — [Bitsight](https://www.bitsight.com/blog/supermarket-refrigeration-cyberattacks-data)

### Gaps
- No Shadowserver dashboard figure was opened directly. The "4,980 on Nov 14" in SCOPE comes from the page's "today" banner, not the article date.

---

## 6. Verification of SCOPE.md section 1 claims

| SCOPE claim | Verdict | Correction / source |
|---|---|---|
| Oct 11–12: up to ~700 French supermarkets switched to defrost overnight | **Supported, with nuance** | 700 is Barrot's "sites targeted" figure ([France 24](https://www.france24.com/en/europe/20261109-iran-revolutionary-guards-behind-cyberattacks-on-supermarket-fridges-says-french-fm-barrot)). Press counts of affected stores were 250–350 ([BleepingComputer](https://www.bleepingcomputer.com/news/security/cyberattack-shuts-down-refrigerators-at-french-supermarkets/)). Say "up to 700 targeted (French government); hundreds affected". |
| Temperatures reportedly reached 50°C; food worth millions spoiled | Supported | [France 24/AFP](https://www.france24.com/en/france/20261012-french-supermarket-chains-say-cyberattack-shut-down-refrigerators) ("up to 50°C", fires, spoiled food). The "millions" figure is [Cybersecurity Dive](https://www.cybersecuritydive.com/news/thousands-refrigerator-devices-exposed-french-cyberattack/833117/) ("millions of dollars"); Midnight Blue says "tens of millions of euros". |
| Nov 2: 115+ supermarkets in Belgium, Sweden, Estonia, Ireland, Netherlands, Finland… | Supported | [BleepingComputer, Nov 25](https://www.bleepingcomputer.com/news/security/cisa-warns-of-critical-unpatched-flaw-in-danfoss-refrigeration-controllers/) ("at least 115"); [THN](https://thehackernews.com/2026/11/second-wave-of-cyberattacks-hits.html) lists the countries |
| Some setpoints raised straight to 50°C | Supported | Sjöbo (SE) and Selver (EE) — [THN](https://thehackernews.com/2026/11/second-wave-of-cyberattacks-hits.html) |
| Three EFS sites; attempt to heat to 110°C | **Partly unsupported** | Three sites is confirmed ([BleepingComputer](https://bleepingcomputer.com/news/security/cyberattack-disrupts-blood-storage-refrigeration-systems-in-france)). 110°C comes from Le Canard enchaîné; EFS said "extremely high". Write "reportedly 110°C". |
| Staff stopped it because their monitoring system raised the alarm | Supported | "monitoring and alarm systems quickly detected" — BleepingComputer. Whether that monitoring was *independent* of the compromised controller is not stated; avoid overclaiming. |
| Nov 26: Tolmin salami factory, thwarted | Supported | [24ur](https://www.24ur.com/novice/slovenija/hekerski-napad-na-hladilnike.html). Note that detection came from a **routine human check**, and **no alarm fired**. |
| Many with `admin` / current-date credentials | **Unsupported as stated** | This traces to an International Cyber Digest social-media claim (snippet only). The documented flaw is a **date-derived code-of-the-day** (empty username, five-digit code) on AK-SM 800A < R4.2/4.3.1 ([CISA ICSA-25-140-03](https://www.cisa.gov/news-events/ics-advisories/icsa-25-140-03), [Ironhackers](https://ironhackers.es/en/danfoss-ak-sm-800a-cve-2025-41450/)). XWEB's password is derived from date + MAC ([Zscaler](https://www.zscaler.com/blogs/product-insights/fix-has-been-out-year-controller-still-exposed)), and its factory default is Admin/Admin ([Dixell](https://dixell.fr/wp-content/uploads/2026/10/Recommandations-pour-une-utilisation-securisee-des-superviseurs-XWEB-v1.0.pdf)). Danfoss confirmed default passwords in the Dutch cases ([THN](https://thehackernews.com/2026/11/second-wave-of-cyberattacks-hits.html)). **The entry vector was never officially confirmed.** Rewrite as: "default or date-derived credentials (documented flaws); the exact vector is unconfirmed." |
| CERT-FR CERTFR-2026-ALE-012 names Danfoss AK-SM / AK-SC and Copeland / Dixell XWEB | Supported | [CERT-FR](https://cert.cyber.gouv.fr/alerte/CERTFR-2026-ALE-012/). Update the URL to cert.cyber.gouv.fr, and note the alert was closed Dec 1. |
| ~350 AK-SM 800A (Shadowserver) | Supported (~Oct 14) | [Cybersecurity Dive](https://www.cybersecuritydive.com/news/thousands-refrigerator-devices-exposed-french-cyberattack/833117/) |
| 2,765 (Censys, per Claroty) | Supported (scan date not stated) | [Claroty](https://www.claroty.com/team82/research/freeze-the-controller-defrost-the-food-uncovering-vulnerabilities-in-danfoss-refrigeration-controllers) |
| 3,726 (Shodan, Aug 19, per Zscaler) | Supported | [Zscaler](https://www.zscaler.com/blogs/product-insights/fix-has-been-out-year-controller-still-exposed) |
| 4,980 hosts referencing Danfoss (Shodan, **Nov 14**) | **Wrong date** | The article is dated **Oct 13, 2026**; Nov 14 was the site's banner date at fetch time ([Cybersecurity News](https://cybersecuritynews.com/danfoss-refrigeration-hack-exposed-hosts/)). The source is an International Cyber Digest Shodan search. |
| Midnight Blue six AK-SM800A flaws, **no CVE IDs assigned** | **Outdated** | True on Nov 13–16. Since Nov 24 they are tracked as **CVE-2026-129713**, CVSS 9.8, no patch, fix in 5.5.x ([CISA ICSA-26-328-03](https://www.cisa.gov/news-events/ics-advisories/icsa-26-328-03)). |
| CISA flagged a critical flaw with no patch | Supported | Same advisory; [BleepingComputer, Nov 25](https://www.bleepingcomputer.com/news/security/cisa-warns-of-critical-unpatched-flaw-in-danfoss-refrigeration-controllers/) |
| Claroty's 2025 findings patched in R4.3.1, yet unpatched units hit a year later | **Mostly supported, needs nuance** | CVE-2025-41450 was fixed in **R4.2**; 41451/41452 in R4.3.1 ([CISA](https://www.cisa.gov/news-events/ics-advisories/icsa-25-140-03)). Danfoss confirms affected units were legacy or outdated firmware ([Cooling Post](https://www.coolingpost.com/world-news/danfoss-moves-to-mitigate-cyberattack/)). No official source confirms *which* flaw was used. |
| US Aug 2026 commissaries, "investigated as possible" | Supported | No cyberattack confirmed ([Stars and Stripes](https://www.stripes.com/theaters/us/2026-11-04/cyber-attacks-commissary-freezers-23362522.html)) |
| "Attackers had valid logins" | **Partly supported** | Default passwords (Danfoss, Dutch cases) and authentication bypasses are documented. "Valid logins" holds for default credentials but is not established in general. Prefer: "attackers used legitimate configuration functions, logging in with default or bypassable credentials". |
| SCOPE source list | Fix | The CERT-FR alert URL has moved. The NPR URL timed out; use the OPB syndication. Add the CISA fact sheet, ICSA-25-140-03, ICSA-26-057-10, ICSA-26-328-03 and the NCSC-IE PDF. |

---

## Implications for ColdGuard

**What confirms the design**
- **Attackers used legitimate configuration operations**: defrost, setpoints, alarm disable, user lockout. Authority or credential checks would not have stopped them. Default credentials, date-derived codes and auth bypasses mean "who sent it" is unreliable. This supports C1 (contents limit) and C5 (authority is "necessary, not sufficient").
- **Alarms inside the compromised controller were disabled or never fired** (Paris prosecutor; Slovenia "no alarm fired"; Israel "disabled alerts"; Team82 display spoofing). Detection succeeded where monitoring was outside the controller (EFS) or a human checked (Slovenia). This directly supports **ring 3 (independent sensors) and the watchdog**. The watchdog must not trust temperatures *reported by the controller*.
- **Mass, simultaneous overnight changes** across hundreds of stores support **C6 fleet correlation** and C3 simultaneity.
- **No patch exists, or never will** (CVE-2026-129713, unpatched as of Dec 5; AK-SM800 EOL 2021, AK-SC355 EOL 2016, XWEB EVO end of service). NCSC-IE explicitly recommends "additional protective controls" for EOL gear. CISA asks for "reasonable setpoint limits … and alert on deviations". These support the compensating-control framing and C1.
- **Persistence that survives a factory reset** (Midnight Blue; the CERT-FR reset caveat) supports continuous drift detection plus REVERT rather than one-time cleanup.
- **The firmware update path is remote, chained and an attack surface** (Danfoss remote .spk/.lpk upload; XWEB browser, USB and network update; four XWEB CVEs in firmware-update routes). This supports the **C7 update gate**.

**What contradicts or limits it**
- Every authority's primary fix is **removing internet exposure / VPN**. ColdGuard must present itself as *complementary to* network isolation (ring 1 / C9), not a replacement. Midnight Blue warns specifically against relying on patching; ColdGuard should likewise not claim to fix pre-auth RCE on the controller.
- **Pre-auth RCE as root** (CVE-2026-129713, XWEB CVE-2026-21718/24663) means an attacker who reaches the controller *directly* can bypass any gateway and even falsify the controller's own readings. The gateway helps only if it is the **sole network path** (C9). Otherwise, only the independent-sensor watchdog helps. State this clearly in the threat model.
- EFS was reached through a **third-party remote-monitoring component** (Coolworld), not necessarily the controller web UI. The **vendor / remote-monitoring path** must be modelled as a route, consistent with C9.
- REVERT on a compromised controller may fail if credentials were changed (Slovenia lockout; Israel). The watchdog needs a "cannot revert → escalate to a physical/manual action" outcome.

**Operations the gateway must cover (allow-list and parameter validation)**
1. **Defrost start / forced defrost / defrost schedule and interval / defrost termination parameters.** This was the wave-1 operation, and the CERT-FR "especially defrost schedules" check applies.
2. **Setpoint (cutout/cut-in) writes**, bounded by contents-derived limits. Seen values: 50°C, 100°C, 18–20°C, and reportedly 110°C.
3. **Alarm limits, alarm enable/disable, alarm categories and notification recipients** (e-mail/SMS/relay; XWEB alarm categories; AK-SM alarm-to-mail fields, which are also an injection point for CVE-2025-41451).
4. **User / profile / password management** (lockout of operators was seen in Slovenia and Israel).
5. **Firmware / OS upload, software rollback, update from network** (AK-SM Software Upgrade / Operating System / Software Rollback; XWEB System > Updates) → route to the C7 update gate.
6. **Configuration import/restore / database import, template and map upload** (both platforms; injection routes in XWEB).
7. **Network / mail / Wi-Fi settings, web server headers config** (CVE-2025-41452; XWEB setup routes).
8. **Debug / Modbus command tool and raw fieldbus writes** (XWEB debug route): block by default.
9. **History-log clearing** (AK-SM Configuration > History): treat as evidence destruction (Israel "destroyed forensic evidence").
10. The demo should also model the **"denial-of-view"** effect (CISA) and display spoofing (Team82): the watchdog compares the controller's reported temperature with an independent sensor.

**Citations the README should use (best first)**
- CERT-FR CERTFR-2026-ALE-012: https://cert.cyber.gouv.fr/alerte/CERTFR-2026-ALE-012/
- CISA/FBI/HHS/USDA/DoT fact sheet (Nov 5, 2026): https://www.cisa.gov/resources-tools/resources/us-government-partners-urge-hardening-industrial-refrigeration-and-cold-chain-monitoring-systems
- CISA ICSA-26-328-03 (CVE-2026-129713, unpatched): https://www.cisa.gov/news-events/ics-advisories/icsa-26-328-03
- CISA ICSA-25-140-03 (CVE-2025-41450/41451/41452): https://www.cisa.gov/news-events/ics-advisories/icsa-25-140-03
- CISA ICSA-26-057-10 (Copeland XWEB Pro, 23 CVEs): https://www.cisa.gov/news-events/ics-advisories/icsa-26-057-10
- NCSC Ireland advisory (13 Nov 2026): https://www.ncsc.gov.ie/pdfs/2611130306_New_Vulnerabilities_in_Refrigeration_Controllers.pdf
- BSI press statement (13 Nov 2026): https://www.bsi.bund.de/DE/Service-Navi/Presse/Pressemitteilungen/Presse2026/261113_Kuehlgeraete-Danfoss.html
- Danfoss AK-SM800A update/security guide (Nov 2026): https://assets.danfoss.com/documents/latest/615405/BC576633631268en-000105.pdf
- Copeland/Dixell XWEB security bulletin (Oct 2026): https://dixell.fr/wp-content/uploads/2026/10/Recommandations-pour-une-utilisation-securisee-des-superviseurs-XWEB-v1.0.pdf
- Midnight Blue research: https://www.midnightblue.nl/blog/multiple-rce-danfoss-aksm800a
- Claroty Team82 research: https://www.claroty.com/team82/research/freeze-the-controller-defrost-the-food-uncovering-vulnerabilities-in-danfoss-refrigeration-controllers
- France 24 (attribution and prosecutor's evidence, including alarms disabled): https://www.france24.com/en/europe/20261109-iran-revolutionary-guards-behind-cyberattacks-on-supermarket-fridges-says-french-fm-barrot
- France 24/AFP (wave 1, up to 50°C): https://www.france24.com/en/france/20261012-french-supermarket-chains-say-cyberattack-shut-down-refrigerators
- The Hacker News (wave 2 details, 50°C setpoints): https://thehackernews.com/2026/11/second-wave-of-cyberattacks-hits.html
- BleepingComputer (EFS blood banks, monitoring detected it): https://bleepingcomputer.com/news/security/cyberattack-disrupts-blood-storage-refrigeration-systems-in-france
- 24ur (Slovenia, no alarm fired): https://www.24ur.com/novice/slovenija/hekerski-napad-na-hladilnike.html
- Bitsight (how to count exposure): https://www.bitsight.com/blog/supermarket-refrigeration-cyberattacks-data
- Stars and Stripes (US commissaries, not confirmed): https://www.stripes.com/theaters/us/2026-11-04/cyber-attacks-commissary-freezers-23362522.html
- Keep Wikipedia only as an index, not as a cited fact source; the page itself is tagged for lacking reliable references.
