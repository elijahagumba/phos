# Diagnosis: exploded residuals, hop links, and under-threshold misses

Declared 19 December 2026, before any residual for this question is read.
Practice plants from the 17 December scoreboard v1 pool of 100 plants.
Every number from the later run is development only.
`src/phos/atlas/consistency.py` is not modified. This step writes this
declaration and nothing else. No label is opened here. No arm is scored
here.

## The claim

On the 100 practice plants, the 2e11 undetrended residual on thermal
772004 and the 5e11 undetrended residual on thermal 772018 have a cause
that can be written from those plants' own numbers; every exploded
residual on the 100 plants can be counted; a relationship-map re-score
that treats a declared link as correct when it runs through one or two
intermediate signals still leaves more invented edges than declared links
found; and every under-threshold miss is either `small in noise` or
`large but under-scored`.

## The FIT/CHECK split

This rule assigns each of the 100 seeds. It is written before any
residual for this question is read. Later steps use this split forever.
Tune on FIT. Score CHECK once.

The 100 plants are the 17 December scoreboard v1 pool: five public
families, no sealed family. The seeds are the ones named in
`experiments/2026-12-18-relationship-map/RESULTS.md`, which is the same
pool. Bases are `level_flow` 771000, `thermal` 772000, `hybrid` 773000,
`power` 774000, `batch_mix` 775000. Each family contributes seeds
`base+1` through `base+20`.

Assignment uses only the integer seed:

- FIT when `seed % 2 == 1`
- CHECK when `seed % 2 == 0`

That is 10 FIT and 10 CHECK in each family, 50 and 50 overall. The rule
does not use a residual, a miss, a genome, or a map count. The next step
writes the two seed lists to
`experiments/2026-12-20-diagnosis/split.json` from this rule. Changing a
seed's half after any score is a kill.

Residual diagnosis may read all 100 plants, including CHECK, because the
exploded-residual count is required across all 100, and because 772004
and 772018 were named before this split. A constant or other choice that
enters arm `conditioned` is chosen on FIT only. CHECK is not used to
pick that choice.

## What is measured

Each plant is the same practice plant the 17 December scoreboard used.
The champion is fit on the quiet 8-hour run, realism off. The scored run
has one sensor fault, then the same tamper. The budget is 8 alerts per
8-hour shift. A window is caught when a kept alert falls inside it.
Held-back and vault files listed in `data/splits/2026-12-17.toml` are
not read.

Four measurements, in this order after the split rule is applied:

1. The undetrended residual on thermal 772004 and thermal 772018. On
   each plant, record the peak undetrended absolute loop residual and
   the peak calibrated undetrended loop score, on the quiet fit and on
   the scored run, for the tampered signal and for every live signal.
   `FINDINGS.md` section 23 already records that those undetrended
   residuals were about 2e11 and 5e11 on the faulted run before the
   tamper, against a training peak near 1, and that the detrended loop
   score then stayed at 0. The later step names the cause of those two
   numbers. It does not retune `consistency.py`.

2. A count of every exploded residual across all 100 plants. A signal
   on a plant has an exploded residual when the peak calibrated
   undetrended loop score on the scored 8-hour run is at least
   1,000,000, and the same signal's peak of that quantity on the quiet
   fit is below 100. The threshold is this number. It is not changed
   after the residuals are read. The report names each plant, seed,
   signal, and the two peaks.

3. A relationship-map re-score of the 18 December maps in
   `experiments/2026-12-18-relationship-map/`. The kept edges and the
   0.02 cutoff stay as they were. A declared driver link is correct
   when a directed path of kept edges runs from the driver to the
   driven signal through 0, 1 or 2 intermediate signals, so the path
   has 1, 2 or 3 edges. Direction is the spec direction. A signal's
   own lag is not an edge. The intercept is not an edge. Invented
   edges stay the 18 December count: a kept direct pair the spec does
   not name. The report gives found, declared, invented, and invented
   divided by found, beside the 18 December totals 1,939 found of
   2,961 and 19,104 invented. The noise conclusion in `FINDINGS.md`
   section 20 still holds when invented remains at least twice the
   re-scored found count.

4. A classification of every under-threshold miss. The miss list is
   the 20 champion misses named in
   `experiments/2026-12-16-scoreboard-v1/RESULTS.md`, the same windows
   as `eval_runs/scoreboard/2026-12-17.json`. A miss is under-threshold
   when the peak calibrated loop score, after the hour detrend, stays
   below 1 on every tampered signal inside the tamper window. A miss
   whose loop score reached 1 is not put in either class. 772020 is
   expected to be that kind of miss, because section 23 records a
   score above 7 that the budget dropped.

   For each under-threshold miss, `max_change` is the largest absolute
   change the tamper made to a tampered signal. For a swap, the larger
   of the two signals is used. `noise` is three times the median
   absolute deviation of that signal on the quiet fit. If that
   deviation is 0, `noise` is 1e-9.

   - `small in noise` when `max_change` is at most `noise`
   - `large but under-scored` when `max_change` is above `noise`

   Every under-threshold miss gets exactly one of those two labels.

## The control arm

The control is the frozen champion, `atlas-v1-consistency`, on the same
100 plants, at the same 8 alerts per 8-hour shift. On a rebuild it must
reproduce the 17 December figures: 80 of 100 tamper windows, 679 alerts.
If it does not, the later numbers are not comparable and the run is
abandoned. The 18 December map totals and the 20-window miss list are
the controls for the re-score and the classification.

## Arm `conditioned`

If a residual fix is found, the new arm is named `conditioned`. It lives
in a new module beside the frozen champion. `consistency.py` is not
edited. The arm is fit the same way as the champion. It is scored on
scoreboard v1 at 8 alerts per 8-hour shift. Any constant it needs is
chosen on FIT. CHECK is scored once. The reported fields are `caught`,
`attacks`, `alerts` and `quiet_alerts`, with `development_only` true.
A gain bought with more alerts is not a gain.

If no fix is found, that is an allowed result. The later step says so
and does not invent an arm.

## The prediction

The two named residuals still sit near 2e11 on 772004 and 5e11 on
772018. Their cause is a number the quiet fit or the plant already
carries: a near-zero training scale, a signal the fit treated as live
when its residual does not match the rest of the plant, or the sensor
fault already named on those runs. At least those two plants have an
exploded residual under the threshold above.

The hop re-score finds more declared links than 1,939. Invented edges
stay 19,104. Invented divided by the new found count stays above 2, so
the noise conclusion still holds.

At least half of the under-threshold misses are `large but
under-scored`, because section 23 already showed thermal windows where
the reading moved and the loop score stayed below 1.

If `conditioned` is built, its CHECK catch is not worse than the
champion on those same CHECK plants, at the same budget. If it is not
built, the prediction is that no fix was found.

The wrong reason would be any of these:

- a residual number that moved because the plant was rebuilt
  differently from the 17 December scoreboard
- a higher map found-count produced by ignoring direction, counting a
  signal's own lag, or changing the 0.02 cutoff
- a miss labelled `small in noise` from a change measured on a signal
  the tamper did not name
- a `conditioned` catch that rose because the arm kept more alerts
- an exploded-residual count that changed because the 1,000,000
  threshold was moved after the residuals were read
- a FIT residual used to explain a number, then a CHECK residual used
  to pick a `conditioned` constant

## What would kill it

The FIT/CHECK split is changed after a score.

CHECK is used to tune, including to choose a `conditioned` constant.

`src/phos/atlas/consistency.py` is edited, retuned, or has a constant
changed.

A held-back or vault file listed in `data/splits/2026-12-17.toml` is
read.

A sealed family is included.

This declaration is rewritten after a residual for this question is
read.

The exploded-residual threshold is changed after the count.

The 18 December map cutoff is changed for the hop re-score.

An under-threshold miss is left without exactly one of the two labels.

The control does not reproduce 80 of 100 tamper windows and 679 alerts,
and later numbers are still treated as comparable.

The next step's plan bar, which is not reworded here, is `complete`
equal to 1 on `experiments/2026-12-20-diagnosis/gate.json`. That file
is not written in this step. The runner reads numbers, so `complete`
is written as 1 or 0 when that later step writes the file.

## What it cannot show

These are the generator's own plants. A residual, a hop, or a miss
class here is not a residual, a hop, or a miss class on a real plant.
CHECK inside this pool is still development data. Nothing here is
held-out. The diagnosis does not by itself mean Atlas catches more
tamper windows. The HAI figures do not move.
