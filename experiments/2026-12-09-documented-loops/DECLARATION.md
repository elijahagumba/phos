# Documented loops — is cooling the only loop, or the only one that fails?

Declared 9 December 2026, after the cooling-loop fit was written and before this experiment reads a
test label. The cooling fit is already known: the command does not track the setpoint
(`experiments/2026-12-09-cooling-loop/fit.json`, fit bar not met). This experiment does not reopen
that fit.

## The claim

The cooling loop is a special case because its logged setpoint barely moves. On the other loops
the HAI manual names, where the recording actually contains the points the manual names, the
documented relation fits on attack-free data, and violations of it catch attacks the champion
misses.

This is false if those other relations also fail the same kind of fit bar, or if they fit and
their catches are a subset of the champion's.

## Which loops the manual names

Source: *HAI Dataset Technical Details* v4.0, printed pages 7-11 and the data-points table on
pages 12-15. Figure 8 was read from the page image, not from the text extractor. No loop was
added because two columns correlate.

| loop | manual statement | triple the manual names | in HAI 23.05? |
|---|---|---|---|
| P1-PC | PCV01D and PCV02D hold PIT01 at B2016 | setpoint `P1_B2016`, commands `P1_PCV01D` `P1_PCV02D`, reading `P1_PIT01` | setpoint absent |
| P1-LC | LCV01D holds LIT01 at B3004 | `P1_B3004`, `P1_LCV01D`, `P1_LIT01` | setpoint absent |
| P1-FC | FCV03D holds FT03 at B3005 | `P1_B3005`, `P1_FCV03D`, `P1_FT03` | setpoint absent |
| P1-TC | FCV01D and FCV02D hold TIT01 at B4022 | `P1_B4022`, `P1_FCV01D` `P1_FCV02D`, `P1_TIT01` | setpoint absent |
| P1-CC | pump PP04 at PP04SP when TIT03 is in range | already scored | present, does not fit |
| P2-SC | speed SIT01 held at AutoSD; figure 11 draws SCO as the controller output | `P2_AutoSD`, `P2_SCO`, `P2_SIT01` | all three present |
| P3-LC | LCV01 and LCP01 hold the upper-tank level; the table names `P3_LIT01` as `(LT01)`, between high setpoint `P3_LH01` and low setpoint `P3_LL01` | `P3_LH01`, `P3_LL01`, `P3_LCV01D`, `P3_LCP01D`, `P3_LIT01` | all present |

The four boiler setpoints are not renamed into the `x100*` columns by anything the manual says.
The manual never mentions those column names. They are not used.

P1-PC, P1-LC, P1-FC and P1-TC are therefore not scored. A missing setpoint is not filled in
from a neighbour. That is the cooling experiment's rule, applied to the loops that cannot
be closed.

## What is measured

Attack-free fit on `hai-train1` through `hai-train4`. Labels opened only after each loop's fit
is written.

**P2-SC.** The prose law, not a fitted PID: `P2_SIT01` tracks `P2_AutoSD`. Lag chosen from
{0, 1, 5, 15, 30, 60} seconds by training absolute error. No gain and no bias: the manual says
the speed is held at the setpoint, so the prediction is the setpoint itself. `P2_SCO` is
reported (range, fraction at a rail) and is not given an equation the manual does not state.
Fit bar: tracking absolute error at most half the error of predicting the speed by its median,
and correlation of speed and setpoint at least 0.8.

**P3-LC.** The band the table states: `P3_LIT01` lies between `P3_LL01` and `P3_LH01`. No
searched threshold. Fit quality is the fraction of training rows inside the band, and the
absolute error of the rows that fall outside, in the level's own units. The band is kept as a
law only if at least 99% of training rows are inside it. Otherwise normal operation already
breaks it and it is not a detector.

Score, for a loop whose fit bar is met, with the same budget path as the cooling experiment:
residual scaled by the training 0.9999 quantile, detrended, `events`, `budget_alerts`,
`_score_detector`. One column. The champion arm is the cooling experiment's champion if that
run reproduced 36/52; it is not refit to move the number. Overlap is attack by attack, using
the same manual timetable. A P2 attack is one whose controller contains P2-SC. A P3 attack is
one whose controller contains P3-LC.

If a fit bar fails, that loop is still scored once, and the number is not evidence of a law.
Same rule as cooling.

## The prediction

Cooling failed because the cooler setpoint has almost no range in normal operation, so a
command cannot be a function of it. P2's speed setpoint is a demand the HIL moves on purpose.
The prediction is that speed tracks it closely enough to meet the bar, and that a speed attack
which leaves the setpoint (AP27's sensor hold, and AP30's command-plus-sensor) opens a residual
the champion missed, if the champion missed it. A pure setpoint attack that the speed follows
stays quiet.

P3's band either holds on nearly every normal row, or it does not. There is no middle claim.

## What would kill it

- P2 tracking error is not clearly smaller than predicting the median. Then no scored loop on
  this plant obeys the relation the manual states, and cooling was not a special case. The
  mechanism does not hold on this recording.
- P2 meets the bar and every catch is one the champion also catches. A redundant column.
- P3's band is broken on more than 1% of normal rows. It is not a law of this plant's normal
  operation.
- More than 8 alerts per 8-hour shift.

## What it cannot show

Development only, on a seen corpus. It does not recover a loop the manual did not name. It
does not replace the missing boiler setpoints. It does not transfer to another plant.
