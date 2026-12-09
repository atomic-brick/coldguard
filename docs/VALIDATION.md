# Thermal model against a real measurement

ColdGuard's time-to-harm figures ("harm in 95 min") come from a lumped thermal model
([coldguard/sim/thermal.py](../coldguard/sim/thermal.py)). Its equations follow the structure of a published
supermarket refrigeration benchmark (Larsen et al. 2007); every parameter value is our own. None of the presets
was fitted to measured data. This page compares the medical-fridge preset with a published measurement of a real
fridge whose power was cut.

```
python tools/validate_thermal.py     # recomputes every model number below; no downloads
pytest tests/test_validation.py      # fails if the model ever crosses 8 °C later than the measured fridge
```

The measured numbers are quoted, with their page, in [research/quotes.json](research/quotes.json) (ids `val-*`) and
checked against the source by `tools/check_quotes.py`. No parameter was changed after this comparison.

## Result

| Case | Measured | Model (room 20–24 °C) | Model vs measured |
|---|---|---|---|
| **Small pharmaceutical (vaccine) refrigerator**, NIST, unplugged ([NIST IR 7900](https://nvlpubs.nist.gov/nistpubs/ir/2012/NIST.IR.7900.pdf), Table 4, p. 12). Preset `blood_fridge`. | Vials above 8 °C after 33 to 145 min | Above 8 °C after 62–79 min from a 4 °C setpoint | **Within the measured range** |

The source doesn't state the room temperature, so the case runs at 20, 22 and 24 °C; the result is the same at
all three. Measurement republished courtesy of the National Institute of Standards and Technology.

## What this means

- **The medical fridge is plausible, not accurate.** It crosses 8 °C inside the range NIST measured, so "harm in
  95 min" for the red cells is of the right order. A NIST vaccine fridge is not a blood bank refrigerator; it is
  the closest published measurement we found.
- **The supermarket presets are not validated.** `chiller` and `freezer` use our own assumed values, chosen so
  the goods respond quickly (an early, cautious estimate), but no measurement we may republish checks them. Their
  time-to-harm figures are illustrative.
- **The main verdict doesn't depend on it.** A setpoint outside the stock's limits (the stolen-login 20 °C on red
  cells) is blocked because the thermostat would hold the stock there, whatever the timing. The model's timing
  matters for the second part of C1: whether a change that the thermostat would correct, such as a defrost,
  warms the stock past its limit on the way.

## What we did not do, and why

- **No recalibration.** With one measurement, fitting the model to it and then reporting the fit would test
  nothing.
- **Supermarket measurements we found and don't use.** Published measurements of display cases with their
  cooling cut exist, but their terms don't clearly allow us to republish their numbers, so this page no longer
  compares against them (Dec 9, licence clean-up; the earlier comparison is in the git history).
