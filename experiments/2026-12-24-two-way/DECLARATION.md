# Two-way labels: the plant changed, or a reading is wrong

Declared 19 December 2026, before any two-way label is scored.
Practice plants only. Every number from the later run is development
only. `src/phos/atlas/consistency.py` is not modified. The three-way
CHECK of 22 December is not rerun. This file is the declaration. No
label is scored here.

## The claim

On scoreboard v2, a labeller that asks whether a departure travelled
along learned links can tell "the plant changed" from "a reading is
wrong", and beat the one-signal baseline on two-way accuracy.

"The plant changed" is a process fault. "A reading is wrong" is an
instrument fault or tampering.

## What is measured

The pool is `experiments/2026-12-24-two-way/pool.json`. It uses the
same 100 seeds and the same FIT/CHECK split as
`experiments/2026-12-20-diagnosis/split.json`. FIT is odd seeds.
CHECK is even seeds. Each plant carries one class: process fault,
instrument fault, tampering, or normal. There are 25 plants of each
class. FIT has 50 plants. CHECK has 50.

Each plant is run for 8 hours. The fit is the quiet run of the same
seed. The scored run carries that plant's one class. The alert arm is
`conditioned`, spread floor 1e-6, at 8 alerts per 8-hour shift. The
labeller does not change which alerts are kept.

A caught event is a kept `conditioned` alert whose time falls inside
the plant's labelled window. Normal plants have no such window, so
they do not enter two-way accuracy. An alert outside the window is
not a caught labelled event.

True class, used only to score:

- plant_changed, if the plant's class is process_fault
- reading_wrong, if the plant's class is instrument_fault or tampering

The labeller may use telemetry through the end of the caught event,
the quiet training run, and the learned links of the `conditioned`
fit. It may not use the pool class, the genome name, a future sample,
or any held-back or vault file.

A learned link is a kept lag of the `conditioned` fit, same cutoff as
the 18 December map. A signal is departing when its calibrated loop
score is at least 1.

The propagation rule: if the first departing signal is followed by a
departing neighbour along a learned link, inside the learned lag plus
a slack chosen on FIT, the label is plant_changed. Otherwise the
label is reading_wrong.

The baseline is the one-signal rule. One distinct member signal is
reading_wrong. Two or more is plant_changed.

Tune slack on FIT from 0, 5, 15, 30, 60 samples. Choose the slack
with the highest FIT two-way accuracy. A tie goes to the smaller
slack. Freeze that slack. Score CHECK once.

Reported numbers: two-way accuracy with a bootstrap 95% interval,
the confusion table, and how often a wrong reading is called a plant
change.

## Control

The pool rebuilds to 100 plants, 25 of each class, on the declared
split. `conditioned` is the alert source and is not retuned.

## Prediction

CHECK two-way accuracy of the propagation rule is at least 0.60, and
at least 0.05 above the one-signal baseline, or the two CHECK
intervals separate.

The baseline CHECK accuracy sits between 0.40 and 0.70. A process
fault that moves several signals will often give the baseline two
members. An instrument fault or a freeze often sits on one signal.

Wrong predictions first in the report.

## What would kill it

CHECK two-way accuracy of the propagation rule is not above the
baseline, or a wrong reading is called a plant change on more than
half of the caught reading-wrong events.

## What it cannot show

Nothing here is held-out. These are the generator's plants. The
two-way score does not tell an instrument fault from tampering. The
HAI figures do not move. A normal plant is not part of this two-way
question.
