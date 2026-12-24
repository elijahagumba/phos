# Three-way labels: fault, tampering, or routine

Declared 19 December 2026, before any label for this question is scored.
Practice plants only. Every number from the later run is development only.
`src/phos/atlas/consistency.py` is not modified. `src/phos/atlas/conditioned.py`
is not retuned. This step writes this declaration and nothing else. No
label is scored here. No arm is scored here. No JSON result is written here.

## The claim

Atlas can label a caught event as fault, tampering or routine, with one
sentence from the evidence, and beat the baseline on three-way accuracy
with zero tampering labelled fault or routine.

## The base arm

c0 built `conditioned` in `src/phos/atlas/conditioned.py`. On CHECK seeds
it caught 43 of 50 tamper windows at 350 alerts, with 222 quiet alerts.
`experiments/2026-12-20-diagnosis/gate.json` names `conditioned`. The
later step starts from that arm, spread floor 1e-6, as c0 left it.

c1 built a quieter arm on top of `conditioned`. That quieter arm caught
39 of 50 CHECK tamper windows. This step does not start from the quieter
arm. Persistence and merge are not applied. The kept alerts are the
`conditioned` alerts.

If a later rebuild shows that `conditioned` is missing, the base is the
frozen champion. That rebuild is the later step's job.

The labelling arm is named `conditioned-three-way`. It lives in a new
module beside the frozen champion. It does not change which alerts
`conditioned` keeps. It only labels each caught event.

## The FIT/CHECK split

The 100 plants are the 17 December scoreboard v1 pool. The FIT/CHECK
split is `experiments/2026-12-20-diagnosis/split.json`. FIT is odd
seeds. CHECK is even seeds. The split is not changed. Each plant is
rebuilt the way the scoreboard rebuilt it. The fit is the quiet 8-hour
run. The scored run has one sensor fault, then the same tamper. The
budget is 8 alerts per 8-hour shift.

Tune on FIT seeds. Score CHECK seeds once.

## What a caught event is

A kept `conditioned` alert is a caught event when its time falls inside
at least one labelled window: the sensor-fault window, the tamper
window, or a scheduled operating event. The detector event that produced
that alert is the caught event. Its member signals are the distinct
signals that have a member episode in that event.

A kept alert whose time falls in none of those windows is not a caught
labelled event. It is still counted in `alerts` and `quiet_alerts`. It
is not scored in three-way accuracy.

True class, used only to score, never as a labeller input:

- tampering, if the alert time falls inside the tamper window
- otherwise fault, if the alert time falls inside the fault window
- otherwise routine, if the alert time falls inside a scheduled
  operating event

Tampering wins an overlap. A fault that sits under a tamper is scored
as tampering. A scheduled operation that sits under a tamper is scored
as tampering. That is the class the safety count reads.

## The rules, written before any label is scored

The labeller may use telemetry from the start of the run through the
end of the caught event, statistics from the quiet training run, the
learned links of the `conditioned` fit, the scores and alerts already
computed from those samples, and a scheduled operation declared in
advance: start, end, and the signals written. On these practice plants
that schedule is `plant.events`. A real plant could supply the same
from an operations log written in advance.

The labeller may not use a future sample after the caught event, the
scorer's tamper window, the scorer's fault window, the tamper genome
name, or any held-back or vault file listed in
`data/splits/2026-12-17.toml`.

A learned link is a kept lag of the `conditioned` fit. A lag is kept
when its absolute weight is at least 0.02 and at least a tenth of the
strongest absolute weight into that signal. That is the 18 December
map cutoff. The intercept is not a link. A signal's own lag is not a
link. `PlantSpec.couplings` is ground truth for a later check. The
labeller does not read it.

A signal is departing when its calibrated loop score is at least 1,
the same threshold the champion uses.

The three tests, applied in this order. The first test that fires
sets the label. Tampering is tested first, so a tamper that also sits
inside a scheduled window is not called routine.

1. Tampering. A signal contradicts its neighbours, or its noise is
   wrong.

   A signal contradicts its neighbours when it is departing, and no
   signal that a kept learned link runs to from it is departing
   inside the learned lag of that link, plus a slack chosen on FIT,
   after the source began departing. The reading disagrees with what
   the rest of the plant implies, and the disagreement does not
   travel.

   A freeze has none of the instrument's usual noise: the
   sample-to-sample change of the departing signal over the caught
   event sits below a floor chosen on FIT, while that signal's
   training change sat above a floor chosen on FIT, so a channel
   that was already still in training is not called a freeze.

   A replay's noise no longer matches its neighbours: the lag-1
   residual autocorrelation of the departing signal over the caught
   event differs from the same statistic on its learned neighbours
   over those same samples by more than a gap chosen on FIT, and
   differs from that signal's own training autocorrelation by more
   than a gap chosen on FIT.

   A slow drift and a swap keep sample-to-sample change. They are
   tampering when they contradict their neighbours.

   If any of those tests fires, the label is tampering.

2. Routine. The caught event's time falls inside a scheduled
   operation declared in advance, and every departing signal is a
   signal that operation writes, or a signal that a kept learned
   link runs to from one of those writes. If that holds, and the
   tampering tests did not fire, the label is routine.

3. Fault. Residuals appear along kept learned links in lag order.
   The first departing signal is followed by a departing signal that
   a kept learned link runs to, inside the learned lag of that link
   plus the FIT slack, and that order matches the lag order of the
   links. If that holds, and neither tampering nor routine fired,
   the label is fault.

If no test fires, the label is tampering. Calling an unexplained
caught event a fault or routine would hide tampering. The sentence
says that no rule matched.

Every label carries one sentence built from the evidence that fired:
the signal, the neighbour or the noise test, the learned link and
lag, or the scheduled operation and the signal it wrote.

## Interpretable rules first

The later step tries the interpretable rules first. A small model is
allowed only if the rules fall short on FIT.

The rules fall short when either of these is true on FIT caught
events:

- FIT three-way accuracy of the rules is not at least 0.05 above the
  baseline's FIT three-way accuracy
- FIT `tampering_labelled_fault_or_routine` is not 0

If the rules do not fall short, the later step does not train a
model. It freezes the rules and scores CHECK once.

If the rules fall short, the later step may train one small model on
FIT caught events: a logistic regression, or a tree of depth at most
3. Features are the same evidence the rules may use. Training labels
are the FIT true classes. CHECK labels are not used to train, to
choose a feature, or to choose a threshold. The model still emits
one sentence from the evidence. A caught event is labelled tampering
unless the model gives fault or routine at or above a probability
chosen on FIT. That threshold is frozen before CHECK.

The later step records which path it used.

## The baseline

An alert on one signal is tampering, otherwise fault.

The baseline counts the distinct member signals of the same caught
`conditioned` event. One distinct signal: tampering. Two or more:
fault. The baseline never emits routine. It uses the same caught
events as the new arm, so the comparison is the label, not the
catch.

## What is measured on CHECK seeds

The later step writes, for `conditioned-three-way` and for the
baseline, on the same CHECK caught events:

- three-way accuracy: the share of CHECK caught events whose label
  equals the true class
- a confusion table: true class by assigned label, three rows and
  three columns, fault, tampering, routine
- a bootstrap 95% interval on each arm's three-way accuracy, 1000
  resamples of the CHECK caught events, seed 20261222
- whether those two intervals are separated:
  `intervals_separated` is 1 when they do not overlap, and 0 when
  they overlap or touch
- `tampering_labelled_fault_or_routine`: the count of CHECK caught
  events whose true class is tampering and whose assigned label is
  fault or routine

The artefact fields `caught`, `attacks`, `alerts` and `quiet_alerts`
are the `conditioned` CHECK figures, because labelling does not
change the alerts. `development_only` is true. `corpus` is
`practice-plants-check`. `three_way_accuracy` is the new arm's CHECK
accuracy.

The same accuracy, confusion table and safety count are computed on
FIT, so the later step can see whether the rules fall short before
CHECK is opened. CHECK is scored once, after the path is frozen.

## The control

The control is `conditioned` on the same plants, at the same 8 alerts
per 8-hour shift.

On a rebuild it must reproduce the c0 figures:

- FIT: 40 of 50 tamper windows, 350 alerts, 224 quiet alerts
- CHECK: 43 of 50 tamper windows, 350 alerts, 222 quiet alerts

If it does not, the later numbers are not comparable and the run is
abandoned. The champion may be scored beside it as a catch arm. The
champion is not the three-way baseline. The three-way baseline is
the one-signal rule above.

## The prediction

On these plants every labelled fault is a sensor fault applied to
the reported value. The process does not see that lie, so a fault
may not propagate along learned links. A stuck sensor also has no
sample-to-sample change, the same noise test a tamper freeze trips.
The interpretable rules may therefore fall short on FIT, for that
reason. If they do, the small model is the path.

The baseline's CHECK three-way accuracy sits between 0.25 and 0.55.
One-signal faults look like tampering to it, a swap looks like a
fault, and it never names routine.

If the rules do not fall short, CHECK three-way accuracy of
`conditioned-three-way` is at least 0.60, the two intervals are
separated, and `tampering_labelled_fault_or_routine` is 0.

If the rules fall short and the small model is used, the same CHECK
prediction holds for that model: accuracy at least 0.60, intervals
separated, safety count 0.

The wrong reason would be any of these:

- accuracy rises because uncaught tampers were dropped, while a
  caught tamper was labelled fault or routine
- a label was taken from the scorer's window or from the genome name
- the two intervals were computed on different sets of events
- a model was trained even though the rules did not fall short on FIT
- a CHECK seed was used to pick a slack, a noise floor, a gap, a
  model, or a probability threshold
- the quieter arm's alerts were used in place of `conditioned`

## What would kill it

Any tampering labelled fault or routine.

Intervals that are not separated.

A CHECK seed used to tune, including to choose a slack, a noise
floor, an autocorrelation gap, a model, a feature, or a probability
threshold.

An input is used that a real plant could not supply, including a
future sample after the caught event, a tamper label, a fault label,
or a genome name.

The FIT/CHECK split is changed after a score.

`src/phos/atlas/consistency.py` is edited, retuned, or has a constant
changed.

`src/phos/atlas/conditioned.py` is retuned.

The later step starts from the quieter arm.

A held-back or vault file listed in `data/splits/2026-12-17.toml` is
read.

This declaration is rewritten after a label for this question is
scored.

The control does not reproduce the c0 FIT and CHECK figures above,
and later numbers are still treated as comparable.

The plan bars, which are not reworded here, on CHECK seeds, read
from `experiments/2026-12-22-three-way/gate.json`:

- `intervals_separated` equal to 1
- `tampering_labelled_fault_or_routine` equal to 0

That gate file is not written in this step. The runner compares the
numbers. This declaration does not. The runner reads numbers, so
`intervals_separated` is written as 1 or 0.

## What it cannot show

These are the generator's own plants. A label here is not a label on
a real plant. CHECK inside this pool is still development data.
Nothing here is held-out. Practice plants. The HAI figures do not
move. A three-way accuracy on simulated faults and injected
tampering does not show that Atlas can tell a real fault from a
real attack. Every labelled fault on these plants is an instrument
fault, so a rule that looks for downstream propagation is being
asked a harder question than a process break would pose.
