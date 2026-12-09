# E-0025 follow-up — which pairs does the loop actually use?

Status: **development only.** Corrects the mechanism claimed in `RESULTS.md`. The champion was not
modified. HAI 23.05 / HAIEnd 23.05 remain seen tier.

## The one thing to take away

**The 36→48 gain is not carried by (measurement, controller-logic) bridges.** When the ridge is
restricted so every signal may only be predicted by partners in its own family, the combined
recording still catches **47 of 52**. When it is restricted to cross-family partners only, it
collapses to **36 of 52**, the same catch count as the process-only champion. The earlier claim that
the detector "sees relationships that exist only between a process measurement and a controller
block output" does not survive the operational test.

## What was asked

`RESULTS.md` closed by saying the productive question was which (measurement, logic) pairs the loop
exploits. Four stages answered it without changing the scoring rule:

1. Fit the combined arm once, keep every budgeted alert and the ridge weights
   (`pairs_fit.py` → `pairs-model.npz`, `pairs-alerts.npz`).
2. Name the firing column of each alert and the partners its coefficients lean on
   (`pairs_analyse.py` → `pairs.json`).
3. Check for exact and affine duplicates across families (`pairs_duplicates.py` →
   `pairs-duplicates.json`).
4. Refit with the ridge restricted to same-family predictors, and separately to cross-family
   predictors, on the same Gram matrix the champion accumulates (`pairs_restricted.py` →
   `pairs-restricted.json`). Arm A (unrestricted) must reproduce 48/52 or the copy of the fit is
   refused.

Stage 4 is the decisive one. Stages 2 and 3 describe one fitted object; a joint ridge can split one
physical relation across near-collinear predictors, so coefficient magnitudes alone are not a
mechanism.

## The restricted-ridge result

Same budget, same windows, same calibration. Only the allowed predictors change.

| arm | predictors a signal may see | caught | alerts | quiet |
|---|---|---:|---:|---:|
| **A** all | every other live signal | **48/52** | 73 | 17 |
| **B** same-family | measurements↔measurements, logic↔logic | **47/52** | 74 | 17 |
| **C** cross-family | measurements↔logic only | **36/52** | 63 | 17 |

Arm A reproduces the recorded combined row, so the copy of the fit is faithful. B loses one attack
relative to A. C loses the entire gain.

## What the alerts were already saying

Of 73 budgeted alerts on the combined arm, 56 fall inside an attack and 17 are quiet. Of the 56
inside attacks, **37 land on a logic column and 19 on a measurement**. Of 22 distinct firing
signals, **18 have no cross-family partner in their top coefficients**; only 4 do. The signals that
recur across the most recovered windows (`1004.12-OUT1`, `1004.37-OUT`, …) are predicted entirely by
other logic outputs.

There are **0 affine copies across families** in the stacked non-constant training columns, and 3
exact duplicate groups, all within logic. The families are not literal renamings of each other.

## How this revises `RESULTS.md`

What still stands:

- Combined HAIEnd catches 48/52; measurement-only 29; logic-only 32; union 45. Those arms were
  scored before this follow-up and are unchanged.
- The confound bound against `simple-minmax` is unchanged.
- The recording's effective-dimensionality table still describes the geometry of the columns. It
  does not, by itself, name the edges the detector uses.

What does not stand:

- "Cross-signal consistency fitted over both families together sees relationships that exist only
  *between* a process measurement and a controller block output." Arm C forbids every other kind of
  relationship and catches 36. Arm B forbids every cross-family relationship and catches 47. The
  catches are within-family.

The right reading of the 29 / 32 / 48 pattern is therefore: **adding the logic family adds many
within-logic consistency checks (and a smaller set of within-measurement ones), with a shared
calibration and live set.** Fitting on either family alone is a smaller plant. Fitting on both and
then throwing away cross-family edges barely hurts. Fitting on both and keeping only cross-family
edges throws the gain away.

## What this means for a plant

A named (measurement, controller-computed value) law was the hoped-for transferable object. This
follow-up does not produce one, and it gives a reason not to expect one from this gain: the catches
do not require that bridge. What might transfer is denser within-family instrumentation of the same
kind the logic columns provide here, which is a different claim and untested outside this testbed.

## What this cannot show

- Not held out. Seen corpora only.
- Not generalisation. One edition pair.
- Not that cross-family edges never matter on another plant. Only that they are not what carries
  *this* 12-attack gain.
- Stage 4 was designed after stages 2 and 3 showed mostly same-family partners. On a held-out
  corpus that ordering would matter; here it is disclosed, and every number stays development only.

## Reproduce

```bash
uv run python experiments/2026-12-08-haiend-internal/pairs_fit.py
uv run python experiments/2026-12-08-haiend-internal/pairs_analyse.py
uv run python experiments/2026-12-08-haiend-internal/pairs_duplicates.py
uv run python experiments/2026-12-08-haiend-internal/pairs_restricted.py
```

Requires `data/haiend-23.05`. Evidence files: `pairs-*.json`, `pairs-*.npz`, `pairs.json`.
