# Cold-chain physics and limits for ColdGuard (thermal model, regulatory limits, controller timing)

Research date: Dec 3–5, 2026. Every URL below was opened, except where a value is marked **unverified**, meaning it was seen only in a search snippet. EUR-Lex and legislation.gov.uk returned empty pages to automated fetching, so I took the EU texts from other hosts. Those hosts are named against each value.

## Q1. Larsen et al. 2007 supermarket refrigeration benchmark: equations and parameters

### Takeaway
The model equations are reprinted, in matching form, in two freely available IFAC 2008 papers. The full parameter table is reprinted on the mintOC benchmark wiki, which cites the Larsen/Izadi-Zamanabadi/Wisniewski/Sonntag 2007 HYCON technical report. A 2015 Aalborg paper (Leth, Wisniewski et al.) independently confirms most of the values. The model is a **chilled** display case with air held at 2–5 °C. It has **no ambient coupling**: Q_airload is a constant 3000 W. As published, it cannot reproduce "~50 °C after 6 h" (see Inferences).

### Cited Findings
- **State equations, per display case i.** Sources: [Sarabia & de Prada, IFAC 2008, eqs. 1–8](https://skoge.folk.ntnu.no/prost/proceedings/ifac2008/data/papers/2569.pdf) and [Sonntag, Devanathan & Engell, IFAC 2008, eqs. 5–14](https://skoge.folk.ntnu.no/prost/proceedings/ifac2008/data/papers/3622.pdf). Both credit Larsen et al. 2007.
  - dT_goods/dt = −Q_goods-air / (M_goods·Cp_goods)
  - dT_wall/dt = (Q_air-wall − Q_e) / (M_wall·Cp_wall)
  - dT_air/dt = (Q_goods-air + Q_airload − Q_air-wall) / (M_air·Cp_air)
  - Q_goods-air = UA_goods-air·(T_goods − T_air); Q_air-wall = UA_air-wall·(T_air − T_wall); Q_e = UA_wall-ref(M_ref)·(T_wall − T_e(P_suc))
  - UA_wall-ref(M_ref) = UA_wall-ref,max · M_ref / M_ref,max
  - dM_ref/dt = (M_ref,max − M_ref)/τ_fill if the valve is open; −Q_e/Δh_lg if it is closed. Q_e = 0 once M_ref = 0.
  - Suction manifold: dP_suc/dt = (Σ Q_e,i/Δh_lg + m_ref,const − V_comp·ρ_suc) / (V_suc·dρ_suc/dP_suc), with V_comp = Σ u_comp,i · C_comp,i/100 · η_vol · V_sl.
- **Refrigerant property fits** (P_suc in bar): T_e = −4.3544P² + 29.224P − 51.2005; Δh_lg = (0.0217P² − 0.1704P + 2.2988)·10⁵ J/kg; ρ_suc = 4.6073P + 0.3798; dρ/dP = −0.0329P³ + 0.2161P² − 0.4742P + 5.4817 — [mintOC](https://mintoc.de/index.php/Supermarket_refrigeration_system)
- **Parameter table (day scenario)**, from [mintOC](https://mintoc.de/index.php/Supermarket_refrigeration_system), citing the Larsen et al. 2007 HYCON report:

| Symbol | Value | Unit |
|---|---|---|
| M_goods | 200 | kg |
| Cp_goods | 1000 | J/(kg·K) |
| UA_goods-air | 300 | J/(s·K) |
| M_wall | 260 | kg |
| Cp_wall | 385 | J/(kg·K) |
| UA_air-wall | 500 | J/(s·K) |
| M_air | 50 | kg |
| Cp_air | 1000 | J/(kg·K) |
| UA_wall-ref,max | 4000 | J/(s·K) |
| M_ref,max | 1 | kg |
| τ_fill | 40 | s |
| T_SH (superheat) | 10 | K |
| V_suc | 5 | m³ |
| V_sl | 0.08 (0.095 for the 3-case/3-compressor variant) | m³/s |
| η_vol | 0.81 | – |
| Q_airload | 3000 day / 1800 night (night covers) | W |
| m_ref,const | 0.2 day / 0.0 night | kg/s |
| Air-temperature bounds | 2.0 ≤ T_air ≤ 5.0 | °C |
| P_suc max | 1.7 day / 1.9 night | bar |

- The day/night values, the 2 °C and 5 °C air bounds, two 50 % compressors and the initial states are confirmed in [Sarabia & de Prada 2008 §6](https://skoge.folk.ntnu.no/prost/proceedings/ifac2008/data/papers/2569.pdf). Their initial states are T_goods = 4.0 °C, T_wall = 0 °C, T_air = 5.1/0.0 °C, M_ref = 0/1 kg, P_suc = 1.4 bar. [Sonntag et al. 2008](https://skoge.folk.ntnu.no/prost/proceedings/ifac2008/data/papers/3622.pdf) use 3000 W → 1800 W and 0.2 → 0 kg/s, with compressor capacity levels {0, 30, 60, 100} %.
- Independent cross-check: [Leth, Wisniewski, Rasmussen & Schiøler, EPTCS 174 (2015), Table 1](https://arxiv.org/pdf/1501.06006) gives UA_goods-air = 300, UA_air-wall = 500, M_wall = 260, Cp_wall = 385, Q_load = 3000 J/s, m_r,const = 0.2 kg/s and V_suc = 5 m³, with hysteresis bounds of 0–5 °C. The authors call it a "simplified" system and use **UA_wall-ref,max = 500 J/(s·K)**, not 4000. This is a conflict between variants; the full benchmark uses 4000.
- Traditional control is an air-temperature hysteresis on/off valve per case plus a PI suction-pressure loop that sets the number of compressors. It tends to synchronise the cases, which increases compressor switching — [Sarabia & de Prada 2008 §2](https://skoge.folk.ntnu.no/prost/proceedings/ifac2008/data/papers/2569.pdf)
- The original Larsen et al. ECC 2007 paper itself was **not opened**. No free copy was found.

### Inferences
These come from my own simulation of the equations above with the mintOC parameters, valve closed (cooling off), 1 s Euler step.
- **As published (Q_airload constant at 3000 W):** total heat capacity is about 350 kJ/K, so everything warms at about 31 K/h with no limit. Air reaches 8 °C at 5 min and 50 °C at 85 min; goods reach 8 °C at 13 min. After 6 h the air would be about 190 °C. This is not physical over long horizons, so the model needs an ambient term.
- **Recommended modification:** Q_airload = UA_amb·(T_amb − T_air), calibrated so it equals 3000 W at nominal conditions. That gives UA_amb ≈ 182 W/K at T_amb = 20 °C and ≈ 140 W/K at 25 °C. With cooling simply off, air and goods level off at T_amb within about 3 h. Goods pass 8 °C at about 16–17 min.
- **Calibration to "~50 °C after ~6 h":** only possible with added heat, such as defrost heaters on the evaporator wall. The continuous heater power needed for a 50 °C steady state is Q_h = UA_amb·(50 − T_amb): about **3.5 kW at 25 °C ambient** and about **5.4 kW at 20 °C ambient**. The case then reaches about 46–48 °C in 2 h and about 50 °C by 4–6 h, so "50 °C after 6 h" is consistent with a near-steady state. With Q_h of 1.4, 2.1 and 3.5 kW at 25 °C ambient, the plateaus are 35, 40 and 50 °C.
- The goods time constant, M_goods·Cp_goods/UA_goods-air = 667 s ≈ 11 min, is a lumped value. Real product **cores** lag much more. Treat goods temperature as a near-surface or mean product temperature, and label time-to-harm as conservative (early).

### Gaps
- I did not obtain the original ECC 2007 PDF or the HYCON report. The parameter table rests on mintOC and is partly cross-checked by Leth et al. 2015.
- No benchmark parameters exist for freezer cases. Any frozen-case parameters ColdGuard uses must be labelled illustrative.

## Q2. Empirical warming rates and defrost heater power

### Takeaway
I found no openly accessible measured warming curve for display cases after cooling stops. The sources I tried were bot-blocked or encrypted. Heater power figures came from search snippets only.

### Cited Findings
- **Unverified (search snippet):** open chilled cabinet product temperature rose about 2 °C during a 2 h compressor stop without PCM, and about 1 °C with PCM. Source: INRAE paper, [hal-03278416](https://hal.inrae.fr/hal-03278416/file/S1359431120339351.pdf). The fetch was blocked by Anubis bot protection.
- **Unverified (search snippet):** Hussmann RLNS Innovator frozen reach-in cases list 208 V electric defrost at 1400/2100/2800/3500 W for 2/3/4/5 doors, about 700 W per door. Source: [Hussmann spec sheet](https://www.hussmann.com/ns/Technical-Documents/0551384_F_RLNS_Innovator.pdf). The PDF is AES-encrypted and could not be extracted.

### Inferences
- About 0.7 kW per door × 5 doors ≈ 3.5 kW, which matches the heater power my calibration needs for 50 °C at 25 °C ambient. This makes "forced continuous defrost → ~50 °C" physically plausible. It is unverified because it rests on snippet data.
- Real product mass warms more slowly than the benchmark's lumped goods. The only measured figure seen (about 2 °C in 2 h) suggests core product warms far more slowly than case air.

### Gaps
- A measured product-core warming curve under defrost-heater-on conditions.

## Q3. Defrost and compressor timing from manufacturer manuals

### Takeaway
Danfoss EKC 202 defaults are: defrost every 8 h, maximum 45 min, termination at 6 °C. Compressor minimum on/off times default to **0** (off). Dixell XR60CX defaults are: defrost every 6 h, maximum 30 min, termination at 8 °C, anti-short-cycle 1 min. The setpoint ceilings are notable: **+50 °C on the EKC 202, and 110 °C by default (up to 150 °C) on the XR60CX**.

### Cited Findings
- **Danfoss EKC 202A/B/C** (instructions RI8JV853, 06-2015), shown as min / max / factory default — [Danfoss PDF](https://assets.danfoss.com/documents/28430/AN00008642733201-000801.pdf)
  - Setpoint −50 / 50 / 2 °C; r01 differential 0.1 / 20 / 2 K; r02 max setpoint limit −49 / 50 / **50 °C**
  - c01 min ON time 0 / 30 / **0 min**; c02 min OFF time 0 / 30 / **0 min**
  - d01 defrost method none / EL / gas (default EL); d02 defrost stop temperature 0 / 25 / **6 °C**; d03 defrost interval 0 / 48 / **8 h**; d04 max defrost duration 0 / 180 / **45 min**; d06 drip-off time 0 / 60 / 0 min; d07 fan start delay after defrost 0 / 60 / 0 min; d18 max aggregate refrigeration time between defrosts 0 / 48 / 0 h; t01–t06 six real-time-clock defrost start times
  - A03 temperature alarm delay 0 / 240 / 30 min; A12 alarm delay after defrost 0 / 240 / **90 min**; A13 high alarm limit −50 / 50 / 8 °C; A14 low alarm limit −50 / 50 / −30 °C
- **Dixell XR60CX** (FR manual r1.1, 17.10.2012), shown as range and default — [XR60CX PDF](https://cdn.shopify.com/s/files/1/0516/5393/5266/files/REGULATEUR_DIXELL_XR60CX-0N0C3.pdf)
  - SEt default −5.0 °C; Hy differential 0.1–25.5 °C, default 2.0; LS default −50 °C; US setpoint upper limit SET…150 °C, **default 110 °C**
  - AC anti-short-cycle delay ("interval between compressor stop and restart") 0–50 min, **default 1 min**; Con / CoF compressor on/off during probe failure, default 15 / 30 min; CCt continuous-cycle duration 0–24 h
  - tdF EL (electric) or in (hot gas), default EL; dtE end-of-defrost temperature −55…50 °C, **default 8 °C**; IdF defrost interval 0–120 h, **default 6 h**; MdF max defrost duration 0–255 min, **default 30 min** (this is the fixed duration if there is no evaporator probe); Fdt drip time 0–255 min, default 0; dAd display hold after defrost, default 30 min
  - ALd temperature alarm delay 0–255 min, default 15 min; ALU high alarm up to 110 °C
- The Danfoss AK-CC 550 manual was **not opened**, so no values are given for it.

### Inferences
- A "forced overnight defrost" on these controllers needs termination to be defeated. Normally defrost stops at 6–8 °C evaporator temperature or after 30–45 min. An attack must raise d04/MdF (up to 180/255 min) and d02/dtE (up to 25/50 °C), or re-trigger defrost repeatedly. ColdGuard should treat edits to d02, d04, MdF and dtE, and defrost-trigger rates, as safety-critical.
- The 50 °C (Danfoss) and 110 °C (Dixell) setpoint ceilings match the attack values reported in SCOPE.md. A setpoint raised on a cooling-only controller only stops cooling, so the air tends to ambient (20–25 °C). Readings of 50 °C imply that heaters were on.

## Q4. Regulatory limits

### Takeaway
The key numbers are confirmed in primary texts or authoritative guidance, apart from some EU article and point numbers, which are flagged.

### Cited Findings
- **Quick-frozen foods, Directive 89/108/EEC** (OJ text via the [Turkish EU-accession archive copy](https://www.ab.gov.tr/files/tarama/tarama_files/12/cd/D4_LEGISLATION/QUICK%20FROZEN%20FOODSTUFFS/31989L0108/31989L0108.pdf)):
  - Art. 1(2): quick-frozen foodstuffs are "maintained at a level of -18 °C or lower at all points". Ice cream is excluded.
  - Art. 5(1): "brief upward fluctuations of no more than 3 °C during transport".
  - Art. 5(2): during local distribution and in retail display cabinets, tolerances (a) "shall not exceed 3 °C", and (b) may reach 6 °C in retail display cabinets if the Member State decides.
- **Regulation (EC) 37/2005**, **unverified (search snippet; EUR-Lex not fetchable)**: instruments must meet EN 12830, EN 13485 and EN 13486 from 1 Jan 2006. Records must be "dated and stored … for a period of at least one year". Art. 3 lets retail display cabinets and local distribution use a visible thermometer for air temperature. One snippet listed it as repealed in FAOLEX, so legal status needs checking.
- **Regulation (EC) 853/2004 Annex III**, values from the [FSAI regulatory temperature summary](https://www.fsai.ie/getattachment/f81eeedd-d0cb-418c-bf24-ac17317ebc78/food-bus-temp-req.pdf?lang=en-IE):
  - Ungulate meat 7 °C; offal 3 °C; poultry 4 °C; frozen meat −18 °C
  - Minced meat 2 °C; meat preparations 4 °C; MSM 2 °C or −18 °C
  - Fresh fishery products at a "temperature approaching melting ice"; frozen fishery products −18 °C core, with short fluctuations of < 3 °C in transport
  - Liquid egg 4 °C (< 48 h)
  - Retail poultry under Reg. 543/2008: frozen −12 °C, with brief fluctuations < 3 °C
  - The section, chapter and point numbers are **unverified**. From memory, meat is Sec. I Ch. VII; poultry Sec. II Ch. V; mince Sec. V Ch. III; fish Sec. VIII Ch. VII–VIII.
- **UK (England, Wales, NI):** "Chilled food must be kept at 8°C or below. This is a legal requirement in England, Wales and Northern Ireland. It's recommended in Scotland." Fridges should be set at 5 °C or below. Food out of the fridge "up to 4 hours, then you must throw it away"; if out for less than 4 h it can go back in the fridge — [gov.uk](https://www.gov.uk/food-hygiene-businesses/chilling-and-freezing). The statutory source (Food Hygiene (England) Regs 2013, Sch. 4) was not opened.
- **US FDA Food Code 2022** ([full text copy](https://www.wallingfordct.gov/Customer-Content/www/CMS/files/Wallingford_Health_Department/Food/2022_FDA_Food_Code_w_RegAuthority_013123.pdf)):
  - §3-501.16(A)(2): time/temperature-control-for-safety (TCS) food at 5 °C (41 °F) or less. (B): eggs in equipment with ambient air at 7 °C (45 °F) or less.
  - §3-501.14(A): cooling 57→21 °C within 2 h, and to 5 °C within 6 h total. (B): food from ambient-temperature ingredients cooled to 5 °C within 4 h.
  - §3-501.19 time as a public health control: (B) up to 4 h starting from ≤ 5 °C, marked, then cooked, served or discarded. (C) up to 6 h starting from ≤ 5 °C, and the food must never exceed 21 °C (70 °F); discard if it exceeds 21 °C or at 6 h.
- **Vaccines, WHO** ([Vaccine Management Handbook, WHO/IVB/15.04, July 2015](https://log.logcluster.org/sites/default/files/2022-08/WHO%20-%20How%20to%20Monitor%20Temperatures%20in%20Vaccine%20Supply%20Chain.pdf)):
  - Storage at +2 to +8 °C; frozen storage −15 to −25 °C.
  - 30-day temperature recorder alarms fire at "-0.5°C or below for 60 minutes" or above "+8°C for a continuous period of 10 hours".
  - An excursion is any exposure outside the manufacturer's range. Freeze damage to aluminium-adjuvanted vaccines is irreversible and is checked with the shake test. Vaccine vial monitors show cumulative heat exposure.
- **Blood components, EDQM Guide 22nd ed.** ([PDF](https://data.hnt.no/eqspublic/pasientforlop/docs/doc_2217/attachments/guide-to-the-preparation-use-and-quality-assurance-of-blood-components-22nd-edition.PDF)):
  - §4.2.3: red cells +2 to +6 °C. The Guide cites Directive 2004/33/EC Annex IV for this range. Frozen red cells < −60 °C.
  - §4.2.4: platelets +20 to +24 °C with gentle agitation; frozen platelets < −80 °C.
  - §4.2.5: frozen plasma 36 months at ≤ −25 °C, or 3 months at −18 to −25 °C. "Freezers with automatic defrosting should be avoided" unless low temperature is guaranteed during defrost.
  - §4.2.6: granulocytes +20 to +24 °C, ≤ 24 h.
  - §4.2.8: red cells in transport must stay between +1 and +10 °C for at most 24 h.
  - §11.7.2.1: a unit should not be out of controlled storage for more than 60 minutes if it is to be returned to storage.
  - AABB values were not opened (paywalled).
- **Insulin, FDA** ([FDA page](https://www.fda.gov/drugs/emergency-preparedness-drugs/information-regarding-insulin-storage-and-switching-between-products-emergency)): store unopened in a refrigerator at about 36–46 °F (2–8 °C). Vials or cartridges, opened or not, may be kept at 59–86 °F (15–30 °C) for up to 28 days. Do not use insulin that has been frozen. Discard pump insulin exposed to temperatures above 98.6 °F (37 °C).

## Q5. How discard decisions are made after an excursion

### Takeaway
Food rules use a fixed **time-out-of-range** with a single permitted period: 4 h in the UK; 4 h, or 6 h with a 21 °C cap, in the FDA Food Code. EU frozen food allows only a magnitude tolerance (+3 °C, or +6 °C in cabinets if a Member State allows it). Pharmaceuticals use the manufacturer's stability data, cumulative indicators such as vaccine vial monitors, and alarm durations (vaccines: 10 h continuous above 8 °C, or 60 min at or below −0.5 °C). Blood uses a 60-minute out-of-storage rule and transport bands.

### Cited Findings
- See the gov.uk 4 h rule, FDA §3-501.19, WHO alarms and VVM, and EDQM §11.7.2.1 above.

### Gaps
- USP <1079> mean kinetic temperature and manufacturer excursion tables were not researched.

## Implications for ColdGuard

**Category → allowed range → excursion rule → source**

| Category | Allowed range | Excursion rule (time to harm ends at) | Source |
|---|---|---|---|
| Quick-frozen food (retail cabinet) | ≤ −18 °C product | Product may reach −15 °C (−12 °C if a Member State allows +6 °C); warmer = breach | 89/108/EEC Art. 1(2), 5(2) |
| Frozen meat / fish | ≤ −18 °C | Short fluctuations < 3 °C in transport only | 853/2004 Annex III (via FSAI); points unverified |
| Fresh meat (ungulate) | ≤ 7 °C (offal ≤ 3 °C) | No time tolerance in the EU text | 853/2004 Annex III (via FSAI) |
| Poultry | ≤ 4 °C | none | same |
| Minced meat / meat preparations | ≤ 2 °C / ≤ 4 °C | none | same |
| Fresh fish | melting-ice temperature (~0–2 °C) | none | same |
| Chilled RTE food (UK) | ≤ 8 °C legal, set ≤ 5 °C | One period ≤ 4 h out of chill, then discard | gov.uk chilling guidance |
| TCS food (US) | ≤ 5 °C (41 °F) | 4 h, or 6 h with product ≤ 21 °C, then discard | FDA Food Code 2022 §3-501.16, §3-501.19 |
| Vaccines | +2 to +8 °C | Alarm at > 8 °C for 10 h continuous, or ≤ −0.5 °C for 60 min; any freeze of a freeze-sensitive vaccine = harm | WHO/IVB/15.04 |
| Insulin (unopened stock) | 2–8 °C | ≤ 30 °C tolerated up to 28 days; frozen = discard; > 37 °C = discard (pump) | FDA insulin page |
| Red cells | +2 to +6 °C | ≤ 60 min out of controlled storage; transport +1 to +10 °C for ≤ 24 h | EDQM 22nd §4.2.3, 4.2.8, 11.7.2.1; Dir. 2004/33/EC Annex IV |
| Platelets | +20 to +24 °C, agitated | Agitation pauses ≤ 8 h each, ≤ 24 h total | EDQM §4.2.4, 4.2.9 |
| Frozen plasma | ≤ −25 °C (36 mo) or −18 to −25 °C (3 mo) | Above −18 °C = breach; must stay frozen | EDQM §4.2.5, 4.2.10 |

**Thermal model:** use the Larsen et al. 2007 benchmark parameter table in Q1 (source: mintOC reprint, cross-checked by Sarabia & de Prada 2008, Sonntag et al. 2008 and Leth et al. 2015). Make two documented modifications:
1. Q_airload = UA_amb·(T_amb − T_air), with UA_amb ≈ 140–182 W/K, chosen so it equals 3000 W at nominal conditions.
2. A heater term Q_h on the wall during defrost. About 3.5 kW reproduces ~50 °C at 25 °C ambient; label it "calibrated to the incident".

Freezer, vaccine-fridge and blood-fridge variants are illustrative scalings of this model.

**Emulator timing (realistic defaults):**
- Danfoss-like unit: defrost every 8 h, maximum 45 min, ends at evaporator 6 °C. Alarm delay 30 min, or 90 min after defrost; high alarm 8 °C. Setpoint ceiling 50 °C.
- Dixell-like unit: defrost every 6 h, maximum 30 min, ends at 8 °C. Anti-short-cycle 1 min (range 0–50). Setpoint ceiling 110 °C.
- Benchmark hysteresis: air 2–5 °C, differential 2 K. Evaporator fill time τ_fill = 40 s.
- ColdGuard's own revert rule: enforce a minimum compressor off time before restart. A few minutes is a common practice, but **no manual I opened gives a recommended value**, so state it as a ColdGuard engineering choice. Danfoss ships c01/c02 = 0.

**Contradictions with current assumptions:**
1. The benchmark as published has no ambient term. It overheats without limit (about 31 K/h), so it cannot be "calibrated" without modification.
2. Stopping cooling (raising the setpoint) only drives a case to ambient, about 20–25 °C. 50 °C needs heater power of about 3.5–5.4 kW running continuously, which means defrost termination and maximum-time parameters were also defeated or re-triggered.
3. The 50 °C and 110 °C attack values equal the controllers' own setpoint ceilings (EKC 202 and XR60CX). This is a useful realism detail.
4. Plasma is stored **frozen** (≤ −25 °C). The EFS "plasma fridges" are freezers, so harm for plasma means thawing above −18 °C, not exceeding +6 °C.
5. Controllers ship with no compressor protection by default (Danfoss c01/c02 = 0), so ColdGuard's anti-short-cycle guard adds real value.
6. Benchmark goods respond in about 11 min, much faster than real product cores (the only measured figure seen was about 2 °C in 2 h, unverified). Time-to-harm will be conservative, so state this as a known limitation.
