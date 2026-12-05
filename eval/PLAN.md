# Evaluation plan (sealed before the run)

This file, the scenario files, `predictions.json` and the commit of the code that makes the decisions are hashed
into `SEAL.json` before any held-out, adaptive, generated or soak result exists. The checks are frozen at that
commit. Any later change to them goes in "Transparent changes" in `docs/EVALUATION.md` with the reason, and the
sealed run stays reported as it was.

## Question
Does a guard that reads the live graph (contents, racks, fleet, authority paths, state, freshness) stop harm that
today's protections and a fixed-range rule set don't, and what does it cost operators in held changes?

## Ground truth
A no-guard simulation: the changes a system lets through are replayed on fresh emulated controllers (same
controller logic and benchmark-derived thermal model as the demo) for the scenario plus 12 hours. A batch is
harmed when its goods temperature stays outside its requirement's band longer than the requirement's
excursion allowance, counted differentially against a run with no changes (C1's rule, stated as a limit: the
truth shares C1's model, so the comparison between systems is the result, not the absolute numbers).
Harm the thermal model can't see (alarm switched off, backdoor user, history cleared, notification silenced,
policy weakened, compressor protection removed) is labelled per step in the scenario files from the threat model.

## Sets, reported separately
| Set | Size | Written | Use |
|---|---|---|---|
| dev | 12 | while building | development and B2 tuning; reported, not claimed |
| held-out | 23 (3 out of scope) | after freezing, from the threat model (SCOPE §6) | the main claim |
| adaptive | 8 | knowing how ColdGuard works, to beat it | how it fails |
| generated | 150 | seeded random changes by authorised people, labelled by the truth only | breadth |
| soak | 4 weeks × 3 stores | seeded ordinary operations, no attacker | false holds per store per month |

## Systems
none, B0 (controller alarm), B1 (authority only), B2 (flat rules with fixed per-unit ranges, set from each unit's
contents on day one: the strongest fixed-range baseline we could build; in the spirit of CPAC, not a
reimplementation), ColdGuard, and ColdGuard without contents edges / rack edges / fleet correlation / watchdog.

## Metrics, per event (one scenario = one event)
- Harmful hostile events stopped (no batch harmed and no protection left removed).
- Batches harmed and modelled stock value lost.
- Events detected and median time to detect (a block at the gateway counts as 0 min).
- Alerts per event, grouped (one fleet incident = one alert) and raw.
- Legitimate events wrongly held on first submission, and legitimate changes never applied.
- Soak: ColdGuard and B2 holds, watchdog alerts and controller alarms, per store per month.

## Predictions
`predictions.json` gives, for every held-out and adaptive event, the predicted outcome for ColdGuard, B1 and
B2, and aggregate predictions for the generated set and the soak. Predicted misses are included on purpose.
After the run, every prediction is shown next to the result, right or wrong.

## Known limits, stated now
- The truth has no rack coupling, no door openings and a constant 22°C ambient, so C2's holds can only cost
  ColdGuard here (they protect against an effect the truth doesn't model).
- Scenarios through the gateway call the decision core directly (the gateway's HTTP/Modbus path is covered by
  the end-to-end tests); scenarios with bypass or lying steps run the real emulated fleet and watchdog.
- The held-out set was written by the same author as the checks. No outside person was available.
- The soak's watchdog polls every 15 minutes (the demo polls every 5) to keep the run under 10 minutes.
