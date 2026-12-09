# Cooling-loop law — does the documented command path catch what the champion misses?

Declared 9 December 2026, before any fit and before any test label was read for this question.

## The claim

On HAI 23.05, the cooling loop the manual names obeys a command law on attack-free data, and a
detector that alerts when that law breaks catches attacks the frozen champion misses, at the same
budget of 8 alerts per 8-hour shift.

This can be false in two different ways, and they are not the same result. The law can fail to
describe the attack-free plant. Or it can describe the plant and still only catch attacks the
champion already catches.

## Where the loop comes from

The loop was read from *HAI Dataset Technical Details*, document version 4.0, May 2023, file
`data/hai-docs/hai_dataset_technical_details.pdf`. It was not read from a correlation, and not
from which attacks the champion misses.

Printed page 8, section "P1-CC: Cooling Control", and Figure 8:

> P1-CC drives frequency (PP04) of the cooling water pump. This activates the pump operation at
> the set point (PP04SP) when the water temperature (TIT03) in the main water tank is in the
> operation range.

Figure 8 draws PP04SP through a saturation block to PP04, and draws TIT03 into an activation
block. It does not draw a PID, a rate limiter, or an integrator. Those blocks are drawn on the
other boiler loops and are not imported onto this one.

The data-points table (printed pages 12-13) names the three columns and their ranges:

| role in the sentence | column | table description | stated range |
|---|---|---|---|
| setpoint | `P1_PP04SP` | Cooler temperature setpoint | 0 to 100 °C |
| actuator command | `P1_PP04` | Control out of the cooler pump | 0 to 100 % |
| activation input | `P1_TIT03` | Temperature of the main water tank | -50 to 150 °C |

All three columns are present in `data/hai-23.05/`. `P1_PP04D` is in that file and is not in the
manual, so it is not in the loop.

The operation range is not a number in the manual. The gain is not a number either, and the table
gives the setpoint in °C and the command in percent, so identity is not guaranteed by the units.
Both are fit parameters. The saturation limits are the table's stated 0 and 100 percent, not fit.

## What is measured

Fit on `hai-train1.csv` through `hai-train4.csv` only. Those files are the normal recordings. No
label file is opened until the fit has been written to `fit.json`.

The scored law, chosen on training only:

- Command at time t is predicted from the setpoint at time t−lag.
- Lag is chosen from {0, 1, 5, 15, 30, 60} seconds by training error.
- With the gate: when `P1_TIT03` is inside a fitted interval, the command is the setpoint scaled
  by a fitted gain and bias, then clipped to [0, 100]. Outside the interval the command is a
  fitted constant.
- The interval is the contiguous 1 °C bin-range with the lowest training absolute error, among
  ranges that cover between 5% and 95% of training rows. Selection uses every 5th training
  second, the champion's own fit step. The reported error is then recomputed on every training
  second.
- The gate is kept only if its training error is below 90% of the error of the same command law
  with no gate. Otherwise the scored law is the ungated command law. Two extra thresholds have
  to earn their place on attack-free data.
- An integrator is not in the scored law. Figure 8 does not draw one. The lag-1 autocorrelation
  of the training residual is reported, and left as a report.

Fit bar, fixed before looking. The law describes the plant only if all three hold on the training
rows the scored law calls active (every row, if the gate is not kept):

- correlation of command and setpoint at least 0.8
- absolute error at most half the error of predicting the active-set median
- absolute error on all training rows at most half the error of predicting the global median

If the bar fails, the detection number is still computed and is not evidence for a control law.

Score on `hai-test1.csv` and `hai-test2.csv` with their label files, after the fit is written.
One column, the absolute command residual. It is scaled by the training 0.9999 residual quantile,
detrended, and calibrated with the champion's own functions (`_detrend`, episode peaks,
`events`, `budget_alerts`), then counted by the same `_score_detector` path `scripts/run_arms.py`
uses. A catch is a kept alert inside an attack window. Budget is 8 alerts per 8-hour shift.

Control arm: the frozen champion on every HAI 23.05 signal column, same files, same path. It
must reproduce 36/52. If it does not, the run is abandoned.

Overlap is attack by attack. The 52 windows are matched to the manual's attack timetable
(printed pages 31-32) by start time. A cooling-loop attack is one whose manual target controller
is P1-CC: A209, A210, A211, A212, A213, A223, A234. That list is the manual's, not a cluster
found in the residuals.

## The prediction

The champion caught none of those seven, and missed them with no alert at all. Any cooling-loop
catch is therefore disjoint from the champion.

Command attacks (A209, A210, A211, A212, and the internal-function attack A223 if it moves the
logged command) should open a residual, because the command leaves the setpoint. The two
long setpoint attacks (A213, A234) should stay quiet if the pump follows the logged setpoint,
because the law still holds. Those two are the misses section 6 already called physically
legitimate. Catching them would mean the logged setpoint is not the setpoint the pump followed.

The failure mode that would make a higher total meaningless: the law catches attacks the
champion already catches, and none of the seven.

## What would kill it

- The manual had not named the triple. It did. This bar is already passed, and it is recorded
  so it cannot be quietly replaced by a correlation.
- The fit uses a label or an attack row. The run is invalid.
- The fit bar above fails. The mechanism is not in this recording.
- Every catch is an attack the champion also catches. A redundant column.
- The kept-alert count exceeds 8 per 8-hour shift. Not earned.
- None of the seven cooling-loop attacks is caught. The law is the wrong instrument for the
  attacks that motivated it.

## What it cannot show

HAI 23.05 is a seen corpus. The number is development only. It says nothing about another
plant, another edition, or a real plant. It does not derive the loop from telemetry. It does
not test a spoof. Those are later experiments, and they are not started by this declaration.
