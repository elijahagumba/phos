# Two-way labels: the plant changed, or a reading is wrong

CHECK two-way accuracy of `propagation-two-way` is **0.584** on 137
caught events. The one-signal baseline is **0.555** on the same
events. The two 95% intervals overlap: 0.504 to 0.664 against 0.467
to 0.642. `intervals_separated` is 0. A wrong reading was called a
plant change on **20 of 96** CHECK events, rate 0.208.

Wrong predictions first. CHECK accuracy was predicted to be at least
0.60. It is 0.584. Accuracy was predicted to sit at least 0.05 above
the baseline, or the intervals to separate. The gap is 0.029, and the
intervals overlap. Of 41 caught process-fault events, the propagation
rule named plant change on 4.

The baseline CHECK accuracy of 0.555 sits inside the predicted 0.40
to 0.70. It named plant change on 31 of 41 process-fault events, and
on 51 of 96 wrong-reading events.

The declared kill bars did not fire. CHECK accuracy is above the
baseline. A wrong reading was called a plant change on 20.8% of
those events, below one half.

A constant label of reading-wrong would score 96 of 137, accuracy
0.701, on the same CHECK events. Both scored arms sit below that
constant. The pool has more wrong-reading events than process-fault
events, 96 against 41.

Development only. Practice plants. Scoreboard v2. FIT chose slack 0.
CHECK was scored once after that freeze. The control rebuilt 50 CHECK
plants: 12 process fault, 12 instrument fault, 13 tampering, 13
normal. Conditioned caught 11, 12, 10 and 0 of those plants.

| arm | half | caught events | accuracy | interval | wrong reading called plant change |
|---|---|---:|---:|---|---:|
| propagation-two-way | FIT | 126 | 0.659 | 0.579 to 0.738 | 25 of 100 |
| one-signal-baseline | FIT | 126 | 0.381 | 0.302 to 0.468 | 72 of 100 |
| propagation-two-way | CHECK | 137 | 0.584 | 0.504 to 0.664 | 20 of 96 |
| one-signal-baseline | CHECK | 137 | 0.555 | 0.467 to 0.642 | 51 of 96 |

CHECK confusion, true class by assigned label, propagation arm:

| true \ assigned | plant_changed | reading_wrong |
|---|---:|---:|
| plant_changed | 4 | 37 |
| reading_wrong | 20 | 76 |

CHECK confusion, baseline:

| true \ assigned | plant_changed | reading_wrong |
|---|---:|---:|
| plant_changed | 31 | 10 |
| reading_wrong | 51 | 45 |

## Path

FIT scored 126 caught events. Slack 0, 5, 15, 30 and 60 were tried.
Slack 0 had the highest FIT accuracy, 0.659. CHECK used that slack
and was scored once.

On CHECK the propagation rule named plant change on 24 of 137
events. Most caught process faults did not show a neighbour
departing along a learned link inside the learned lag.

## Limits

These are the generator's own plants. The two-way score does not
tell an instrument fault from tampering. Normal plants do not enter
the accuracy. Nothing here is held-out. The HAI figures do not move.
A later rule that always says reading-wrong would beat both arms on
this CHECK set, so accuracy alone is a weak score while process
faults stay the smaller class.

Reproduce FIT with `uv run python scripts/score_two_way.py fit`.
Reproduce CHECK with `uv run python scripts/score_two_way.py check`.
