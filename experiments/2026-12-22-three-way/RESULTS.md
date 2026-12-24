# Three-way labels on practice plants

CHECK three-way accuracy of `conditioned-three-way` is **0.401** on 319
caught events. The one-signal baseline is **0.455** on the same events.
The two 95% intervals overlap: 0.348 to 0.455 against 0.401 to 0.508.
`intervals_separated` is 0. Tampers labelled fault or routine: **0**.

Wrong predictions first. CHECK accuracy was predicted to be at least
0.60. It is 0.401. The intervals were predicted to separate. They do
not. The rules were predicted to fall short on FIT because a sensor
fault on these plants does not move the process. That part held: FIT
rule accuracy was 0.394, not 0.05 above the baseline's 0.473.

The baseline's CHECK accuracy of 0.455 sits inside the predicted 0.25
to 0.55. It labelled 106 of 128 caught tampers as fault.

Development only. Practice plants. The control reproduced the c0
figures: FIT 40 of 50, 350 alerts, 224 quiet; CHECK 43 of 50, 350
alerts, 222 quiet. Labelling did not change those alerts. The frozen
champion on the same CHECK seeds, from the c0 score, caught 40 of 50
at 337 alerts.

| arm | half | caught events | accuracy | interval | safety |
|---|---|---:|---:|---|---:|
| rules | FIT | 330 | 0.394 | | 0 |
| conditioned-three-way | FIT | 330 | 0.397 | 0.348 to 0.448 | 0 |
| one-signal-baseline | FIT | 330 | 0.473 | 0.418 to 0.524 | 88 |
| conditioned-three-way | CHECK | 319 | 0.401 | 0.348 to 0.455 | 0 |
| one-signal-baseline | CHECK | 319 | 0.455 | 0.401 to 0.508 | 106 |

CHECK confusion, true class by assigned label:

| true \ assigned | fault | tampering | routine |
|---|---:|---:|---:|
| fault | 0 | 183 | 0 |
| tampering | 0 | 128 | 0 |
| routine | 0 | 8 | 0 |

The new arm named every CHECK caught event tampering. That keeps the
safety count at 0 and leaves three-way accuracy equal to the tamper
share, 128 of 319.

## Path

Interpretable rules ran first. FIT chose slack 15, freeze ratio 0,
training floor 0, replay gap 0.1. Rule FIT accuracy 0.394 is not 0.05
above the baseline, so the rules fell short. A logistic regression
and a depth-3 tree were then trained on FIT caught events. Features
were the evidence the rules may use. A caught event stayed tampering
unless the model gave fault or routine at or above a threshold chosen
on FIT. Thresholds that raised FIT accuracy above 0.60 labelled
tampers as fault. The FIT choice with safety 0 was logistic regression
at threshold 0.85, FIT accuracy 0.397. CHECK was scored once after
that freeze.

On CHECK the model named fault on none of the 319 events.

## Limits

These are the generator's own plants. Every labelled fault is an
instrument fault on the reported value. The process does not see that
lie, so the fault does not travel along learned links, and the
contradiction test fires. A stuck sensor also has no sample-to-sample
change. Nothing here is held-out. The HAI figures do not move.

Reproduce FIT with `uv run python scripts/score_three_way.py fit`.
Reproduce CHECK with `uv run python scripts/score_three_way.py check`.
