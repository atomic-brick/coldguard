# Related work (plain version for the README and JUDGES.md)

> Paste the "Short" block into the README. Use the "Longer" block in JUDGES.md. Keep the wording plain:
> most judges are graph and AI people, not industrial-security researchers.

## Short (README)

**Is this a new idea?** The principle isn't. Judging a command by its physical effect, not only by who sent it,
was shown by CPAC (ACSAC 2016) for power grids and by TSV (NDSS 2014) for controller code. We build on that.

What ColdGuard adds is *where the limits come from*. CPAC protects the plant itself. ColdGuard protects
**what's inside it**, and reads the limits from the Relate graph: Unit → Batch → Product → Category → Requirement.
When the contents change, the limits change with them, with no rule to rewrite.

## Longer (JUDGES.md)

| | CPAC (2016) | ColdGuard |
|---|---|---|
| Protects | The grid itself (no overloaded lines) | The stock inside each unit (red cells, vaccines, food) |
| Limits come from | A physics model plus hand-written rules | The live graph of what each unit holds today |
| When stock changes | Someone edits the rules | Nothing to edit: the graph path changes |
| Reach | One plant | Shared racks and a fleet of sites |
| Answer | Allow or deny | A verdict, the allowed range, time-to-harm, and the graph path as evidence |

**See it yourself:** `python -m coldguard scene restock`. The same person sends the same command (U07 to 12°C)
twice. It's blocked while U07 holds red cells (allowed 3–5°C) and allowed after it's restocked with canned
drinks (allowed 1–24°C). A fixed limit per unit can't give both answers.

**Fair caveat:** CPAC's hand-written rules could encode contents if someone wrote one per unit and updated it at
every delivery. ColdGuard's point is that the graph keeps those limits current automatically.

**References**
- S. Etigowni et al., "CPAC: Securing Critical Infrastructure with Cyber-Physical Access Control", ACSAC 2016. https://www.cise.ufl.edu/~butler/pubs/acsac16.pdf
- S. McLaughlin et al., "A Trusted Safety Verifier for Process Controller Code", NDSS 2014. https://patrickmcdaniel.org/pubs/mpmz14.pdf
