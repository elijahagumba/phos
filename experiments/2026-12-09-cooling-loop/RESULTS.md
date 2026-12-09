# Cooling loop: result

The documented cooling-loop law does not describe this recording, and it catches none of the
attacks the champion misses: **0 of 7** cooling attacks, and **0 of 52** overall. The champion,
on the same files and the same budget, reproduced **36/52**, 73 alerts, 33 quiet.

HAI 23.05 is seen. This is development only. It is not a held-out result and it is not a new
capability.

## What was declared, and what happened

The loop was taken from the HAI manual (v4.0, May 2023), Figure 8 and the points table:
setpoint `P1_PP04SP`, command `P1_PP04`, tank temperature `P1_TIT03`. Attack labels were not
used to choose it. The fit used only the four training files.

| | training, 896,400 finite rows |
| --- | --- |
| setpoint | 27.05 to 27.98 °C, standard deviation 0.30 |
| command | 0 to 45, median 33.84, exactly 0 on 16.3% of rows, below 1 on 18.7% |
| correlation, command and setpoint | −0.041 |
| identity within 1 unit | 0.50% of rows |
| temperature at or above the setpoint | 51.7% of rows |
| free-gain gate, mean absolute error | 13.72 |
| predicting the median command | 14.31 |
| active-region correlation | −0.094 |
| fit bar (correlation ≥ 0.8 and error ≤ half the median error) | not met |
| planted copy of the figure, recovered by the same fitter | yes, error under 0.5 |

The identity rate, the share of rows with a command of 0 or below 1, and the share of rows
with temperature at or above the setpoint are counts on those same four training files. They
were recomputed after the score, because the first draft of this page said the temperature was
always at or above the setpoint. It is not: 51.7%. The recomputation did not change the
detector. The fit numbers in the other rows are `fit.json`.

The bar was declared before the test labels were opened. It failed, so the score below is not
evidence of a control law. It was still scored once, as the declaration required, and the
detector was not retuned after the score.

## The score

| arm | caught | alerts | quiet |
| --- | --- | --- | --- |
| champion, frozen, every column | 36/52 | 73 | 33 |
| cooling-loop residual | 0/52 | 0 | 0 |

The champion's 16 misses, named from the manual's timetable after a matcher fix disclosed
below, are A112 (P1-FC), A209, A210, A211, A212, A213 (all P1-CC), A215 (P1-TC), A219 (P1-FC),
A220 (P1-LC), A221 (P1-HC), A222 (P1-PC), A223 (P1-CC), A229 (P1-TC and P1-PC), A234 (P1-CC),
A236 (P1-TC), A237 (P1-PC). The seven cooling attacks are all in that list. The law misses
them too. Overlap of catches is empty on both sides of the law: `loop_only` is empty and
`both` is empty. The law's catches are a subset of the champion's because the subset is empty.
That is the kill declared for a redundant column, and it is silence rather than a repeated
catch. The separate kill also fires: the cooling attacks stay invisible.

Inside the seven windows the calibrated score peaks at 0.042, 0.067, 0.061, 0.020, 0.041,
0.130, and 0.606. The threshold is 1. The highest score anywhere on the two test files is
0.606. The silence is not a zeroed column.

## What this contradicts

The hope that a command law copied from the manual would see the cooling attacks the champion
never alerts on. It does not. The setpoint has almost no range, so there is no tracking error
for an attack on the setpoint to open, and the command's ordinary variation already fills the
residual the law would have to call abnormal.

## Confounds, including the matcher

The first overlap pass matched attacks to a 30 second start gate. Two windows stamped to the
minute in the manual begin 33 seconds and 52 seconds later (A235 and A221). The gate was
widened to 90 seconds, one minute plus the manual's rounding, and the score was repeated. The
detector was not changed. The second pass names all 52. The champion still catches 36, the law
still catches 0. A235 is one of the 36. A221 is one of the 16 misses.

The residual's lag-1 autocorrelation on training is 0.9997. The champion's detrend, which this
score reuses, removes a smooth error. A flat bias would be silenced by that step even if the
fit had been good. Here the fit was not good, and the raw command already sits inside the
range the scale treats as normal.

`P1_PP04D` is in the CSV and is not in the manual. It was not added to the loop.
