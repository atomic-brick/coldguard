# Thermal model against real measurements

ColdGuard's time-to-harm figures ("harm in 95 min") come from a lumped thermal model
([coldguard/sim/thermal.py](../coldguard/sim/thermal.py)). The `chiller` preset is a published supermarket
refrigeration benchmark (Larsen et al. 2007). The `freezer`, `blood_fridge` and `plasma_freezer` presets are
illustrative variants. None of them was fitted to measured data. This page compares them with three published
measurements of real cases whose cooling was cut.

```
python tools/validate_thermal.py     # recomputes every model number below; no downloads
pytest tests/test_validation.py      # fails if the model ever warms slower than a measurement
```

Every measured number is quoted, with its page, in [research/quotes.json](research/quotes.json) (ids `val-*`) and
checked against the source by `tools/check_quotes.py`. No parameter was changed after these comparisons.

## Results

| Case | Measured | Model (room 20–24 °C) | Model vs measured |
|---|---|---|---|
| **Open medium-temperature display case**, ORNL lab, 48 product simulators placed to ASHRAE Standard 72, refrigerant cut ([Fricke et al. 2016](https://betterbuildingssolutioncenter.energy.gov/sites/default/files/attachments/Utilizing-thermal-mass.pdf), p. 3). Preset `chiller`. | Product −3.56 → 2.33 °C and air −3.89 → 6.11 °C in 150 min | Product reaches 2.33 °C after 16–18 min; 19–23 °C at 150 min | **8–9× too fast** |
| **Frozen reach-in case in an operating supermarket**, NREL field test, refrigeration off ([Deru et al. 2016](https://www.aceee.org/files/proceedings/2016/data/papers/3_1065.pdf), p. 4). Preset `freezer`. | Product +0.16 °F/min = +5.3 °C/h | +11.3 to +12.5 °C/h from −20 °C | **2.1–2.3× too fast** |
| **Small pharmaceutical (vaccine) refrigerator**, NIST, unplugged ([NIST IR 7900](https://nvlpubs.nist.gov/nistpubs/ir/2012/NIST.IR.7900.pdf), Table 4, p. 12). Preset `blood_fridge`. | Vials above 8 °C after 33 to 145 min | Above 8 °C after 62–79 min from a 4 °C setpoint | **Within the measured range** |

The ORNL paper rounds the product rise to "approximately 5.5°C"; its own start and end values (−3.56 and 2.33 °C)
give 5.89 °C, which is what the comparison uses. The sources don't state the room temperature, so every case
runs at 20, 22 and 24 °C; the conclusion is the same at all three.

## What this means

- **The model is conservative, not accurate.** It never warmed slower than a real case, and in the two supermarket
  cases it warmed 2–9 times faster. Time-to-harm figures are therefore early: real stock would usually last
  longer than ColdGuard says. ColdGuard warns sooner than needed, never later, in every case we could check.
- **The main verdict doesn't depend on it.** A setpoint outside the stock's limits (the stolen-login 20 °C on red
  cells) is blocked because the thermostat would hold the stock there, whatever the timing. The model's timing
  matters for the second part of C1: whether a change that the thermostat would correct, such as a defrost,
  warms the stock past its limit on the way. There, a model that warms too fast holds or blocks some changes
  that a real case would ride out: false alarms, not missed harm.
- **Likely cause (not tested):** the benchmark gives the whole case 200 kg of goods at 1,000 J/kg·K. A full case
  of water-rich product stores several times that heat, so the lumped goods warm too quickly. The model's own
  docstring already said its goods respond faster than a real product core; these measurements put a number
  on it.

## What we did not do, and why

- **No recalibration.** With one measurement per case type, fitting the model to it and then reporting the fit
  would test nothing. A fair recalibration needs a second, independent measurement of the same case type to
  check the fitted model against.
- **The raw ORNL time series** (Sun et al., *Scientific Data* 8:144, 2021,
  [figshare 10.6084/m9.figshare.13232627](https://doi.org/10.6084/m9.figshare.13232627), CC BY 4.0) has
  air temperatures of an open MT case through defrost cycles, sampled every 1 or 3 seconds: the held-out data a
  recalibration would need. Its files returned "403 Forbidden" on 8 Dec 2026 while figshare was being upgraded,
  so it is not used here.
- **Different cases.** The NREL reach-in is a different design from the open benchmark case, and its product
  simulators are not our goods; the NIST units are vaccine refrigerators, not blood bank refrigerators. These are the closest published measurements we
  found, not exact matches.

## Sources searched

Data repositories (Zenodo, figshare, Mendeley Data, IEEE DataPort, Recherche Data Gouv, Kaggle), US national
laboratories (NIST, NREL, ORNL), the EU FRISBEE cold-chain project, and searches in English, German, French,
Spanish, Chinese and Japanese. Not usable: household-fridge datasets without power cuts or with no-derivatives
licences, ultra-low-temperature (−80 °C) biobank freezers, carriers' container telemetry (not public), and
synthetic datasets.
