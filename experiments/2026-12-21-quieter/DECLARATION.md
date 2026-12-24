# Quieter alerts: fewer false alarms on the best c0 arm

Declared 19 December 2026, before any quieter arm is scored. Practice
plants only. Every number from the later run is development only.
`src/phos/atlas/consistency.py` is not modified. `src/phos/atlas/conditioned.py`
is not retuned. This step writes this declaration and nothing else. No
arm is scored here. No JSON result is written here.

## The claim

The simplest changes cut false alarms without losing more than two
tamper windows on CHECK seeds.

## The base arm

c0 built `conditioned` in `src/phos/atlas/conditioned.py`. On CHECK seeds
it caught 43 of 50 tamper windows at 350 alerts. The frozen champion
caught 40 of 50 at 337 alerts. `experiments/2026-12-20-diagnosis/gate.json`
names `conditioned`. That catch is the higher of the two c0 arms, so
`conditioned` is the best arm from c0 and it is the base.

The extra CHECK catches came with 13 extra alerts. The 8-per-shift cap
was the same. This quieter step starts from `conditioned` as c0 left it:
spread floor 1e-6, chosen on FIT, unchanged here.

If a later rebuild shows that `conditioned` is missing, the base is the
frozen champion. That rebuild is the later step's job.

## The three ideas, simplest first

Each idea is a new arm beside the frozen champion and beside
`conditioned`. The later step tries them in this order. It stops at the
first idea that meets the three FIT bars named below, then scores that
arm once on CHECK. If none meets them, it scores the best FIT arm once
on CHECK and leaves the numbers as they are.

Best FIT arm, when none meets the bars: the arm with the lowest
`false_alerts_per_normal_shift` on FIT among arms that lose at most two
FIT tamper windows against the base. A tie goes to the lower
`scheduled_hit_ratio_vs_base`. A remaining tie goes to the simpler idea.

1. Persistence. A departure becomes an alert only after the score has
   stayed high for a minimum number of samples. The constant is chosen
   on FIT. Inputs are scores at the current sample and earlier samples.

2. Merging alerts that are one event. Kept alerts whose times fall
   inside one declared merge window count as one alert. One of those
   original alert times is kept. The merge window is chosen on FIT.
   Inputs are the alert times and scores already raised.

3. Treating a change that coincides with a scheduled operation declared
   in advance as context rather than an alarm. A kept alert whose time
   falls inside a declared operation window is context. The window, its
   start, its end, and the signals written come from the plant's own
   event schedule, known before the run starts. On these practice plants
   that schedule is `plant.events`. A real plant could supply the same
   from an operations log written in advance.

The later step may apply a later idea on top of a simpler idea that
failed the FIT bars. It does not add a fourth idea.

## Only inputs a real plant could supply

Allowed inputs:

- Telemetry up to the current sample
- Statistics from the quiet training run
- Scores and alerts already computed from those samples
- A scheduled operation declared in advance: start, end, and the
  signals written

A scheduled operation is known because it was declared in advance. The
detector may read that declaration for the whole run, the way an
operator knows today's planned work before the shift starts.

Forbidden inputs:

- A future sample, used to decide whether the current change is routine
- The scorer's tamper window
- The scorer's fault window
- Any held-back or vault file listed in `data/splits/2026-12-17.toml`

Using the scorer peeking at a future sample to suppress an alarm is a
kill.

## What is measured

The 100 plants are the 17 December scoreboard v1 pool. The FIT/CHECK
split is `experiments/2026-12-20-diagnosis/split.json`. FIT is odd
seeds. CHECK is even seeds. The split is not changed. Each plant is
rebuilt the way the scoreboard rebuilt it. The fit is the quiet 8-hour
run. The scored run has one sensor fault, then the same tamper. The
budget is 8 alerts per 8-hour shift. A tamper window is caught when a
kept alert falls inside it.

Tune on FIT seeds. Score CHECK seeds once.

On CHECK seeds the later step writes three numbers, spelled exactly
like this:

- `false_alerts_per_normal_shift`. Same scoreboard v1 definition. A
  false alert is a kept alert outside every fault window and every
  tamper window. A normal shift is 8 hours of that outside time, summed
  across CHECK plants. The rate is false alerts divided by those normal
  shifts. Diagnosis `quiet_alerts` count a kept alert outside the tamper
  window only, so that count is a different number.

- `scheduled_hit_ratio_vs_base`. A scheduled-event hit is a scheduled
  operating event that contains a kept alert. This is the scoreboard
  normal column. The ratio is this arm's scheduled-event hits divided
  by the base arm's. If the base has zero scheduled-event hits, the
  ratio cannot be formed and the later step says so.

- `tamper_windows_lost`. The count of CHECK tamper windows the base
  caught and this arm did not.

The artefact fields `caught`, `attacks`, `alerts` and `quiet_alerts`
are written beside those three numbers. `development_only` is true.
`corpus` is `practice-plants-check`.

The same three quieter numbers are computed on FIT, against the base
on FIT, so the later step can see whether an idea meets the bars
before CHECK is opened.

## The control

The control is the best arm from c0, `conditioned`, on the same plants,
at the same 8 alerts per 8-hour shift.

On a rebuild it must reproduce the c0 figures:

- FIT: 40 of 50 tamper windows, 350 alerts, 224 quiet alerts
- CHECK: 43 of 50 tamper windows, 350 alerts, 222 quiet alerts

If it does not, the later numbers are not comparable and the run is
abandoned. The champion may be scored beside it. The champion is not
the control unless `conditioned` is missing.

c0 did not record `false_alerts_per_normal_shift` for `conditioned`.
The later step measures the base on FIT and on CHECK and uses those
measured base numbers for the ratio and the lost-window count. The 17
December champion false-alert rate of 1.40 per normal shift on all 100
plants is context. It is not the control for this step.

## The prediction

Persistence alone is unlikely to bring CHECK false alerts per normal
shift to 0.5. The champion already opens an episode only while a score
stays above 1, and many false alerts last longer than a one-sample
spike.

Merging is unlikely to reach that 0.5 by itself. The champion already
groups episodes whose onsets chain within 300 samples, spanning at
most 600.

Treating a declared scheduled operation as context is the idea most
likely to cut scheduled-event hits in half. On the 17 December
scoreboard the champion hit 60 of 294 scheduled events.

The first idea that meets the FIT bars is therefore predicted to be
the scheduled-operation idea, alone or on top of a simpler idea that
failed. On CHECK that arm has `false_alerts_per_normal_shift` at most
0.5, `scheduled_hit_ratio_vs_base` at most 0.5, and
`tamper_windows_lost` at most 2.

The wrong reason would be any of these:

- false alerts fall because tamper windows were dropped
- scheduled hits fall because alerts were moved, rather than treated
  as context from a declaration made in advance
- persistence drops a short tamper window and the false-alert cut is
  that lost catch
- a merge keeps an alert outside the tamper window and drops the one
  that sat inside it
- a CHECK seed was used to pick a persistence length, a merge window,
  or a schedule rule

## What would kill it

A CHECK seed is used to tune, including to choose a persistence
length, a merge window, or a schedule rule.

An input is used that a real plant could not supply, including a
future sample, a tamper label, or a fault label.

More than two tamper windows are lost on CHECK against the base.

The FIT/CHECK split is changed after a score.

`src/phos/atlas/consistency.py` is edited, retuned, or has a constant
changed.

A held-back or vault file listed in `data/splits/2026-12-17.toml` is
read.

This declaration is rewritten after a quieter score is seen.

The control does not reproduce the c0 FIT and CHECK figures above, and
later numbers are still treated as comparable.

The plan bars, which are not reworded here, all on CHECK seeds, all
read from `experiments/2026-12-21-quieter/gate.json`:

- `false_alerts_per_normal_shift` at most 0.5
- `scheduled_hit_ratio_vs_base` at most 0.5
- `tamper_windows_lost` at most 2

That gate file is not written in this step. The runner compares the
numbers. This declaration does not.

## What it cannot show

These are the generator's own plants. A quieter rate here is not a
quieter rate on a real plant. CHECK inside this pool is still
development data. Nothing here is held-out. Cutting false alarms does
not show that Atlas can tell a fault from tampering. The HAI figures
do not move. Practice plants only.
