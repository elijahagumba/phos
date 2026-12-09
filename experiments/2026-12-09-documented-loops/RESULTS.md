# Documented loops: result

The cooling failure is not a special case of one bad loop. Of the seven loops the manual
names, four cannot be closed because their setpoints are absent from HAI 23.05, and the two
that can be closed do not hold on attack-free data. Scored once each, they catch **0 of 52**,
with 0 alerts. The champion on these files is the 36/52 already reproduced in the cooling
experiment. It was not refit.

HAI 23.05 is seen. Development only.

## Which loops were scored

| loop | triple the manual names | in the 23.05 file | scored |
| --- | --- | --- | --- |
| P1-PC | B2016, PCV01D and PCV02D, PIT01 | setpoint absent | no |
| P1-LC | B3004, LCV01D, LIT01 | setpoint absent | no |
| P1-FC | B3005, FCV03D, FT03 | setpoint absent | no |
| P1-TC | B4022, FCV01D and FCV02D, TIT01 | setpoint absent | no |
| P1-CC | PP04SP, PP04, TIT03 | yes | scored in the cooling experiment, 0/52 |
| P2-SC | AutoSD, SCO, SIT01 | yes | this file |
| P3-LC | LL01 and LH01, LIT01 | yes | this file |

No `x1001*` / `x1002*` / `x1003*` column was used in place of a missing setpoint. Those names
are not in the manual.

## Fit, before any test label

| loop | what the manual says | what training shows | bar |
| --- | --- | --- | --- |
| P2-SC | speed held at the setpoint | speed 746 to 967, setpoint 100.7 to 129.4, correlation 0.105, tracking error 786.6 against 18.5 for the median speed | not met |
| P3-LC | level kept between 30 and 70 percent | level 7,969 to 19,757, so 0 of 896,400 rows sit inside the band | not met |

Both bars were declared before this score. A failed bar's detection number is not evidence
that a law works. It was scored because the declaration said to score once and then stop.

| arm | caught | alerts |
| --- | --- | --- |
| P2-SC, absolute tracking error | 0/52 | 0 |
| P3-LC, distance outside the percent band | 0/52 | 0 |

## The unit confound

On HAI 20.07 train1 the attack column is 0 on all 309,600 rows. `P3_LT01` has median 59.4 and
sits inside the 10 to 70 percent band on 95.0% of rows. On 23.05 the level column is no longer
in percent, so a band score on 23.05 is a unit error. The 0 alerts are what a constant gap looks
like after the champion's calibration: the gap is large on every training row, so it is normal.
The same 20.07 file has `P2_SD01` constant at 20 and `P2_SIT01` median 814, tracking error 794.
The speed mismatch is already in the earlier edition. It is not an accident of 23.05.

The 20.07 file also contains `P1_B2016`, `P1_B3004`, `P1_B3005`, and `P1_B4002`. They were not
scored. The declared corpus is 23.05, and those setpoints are not in that file.

## What this does not show

It does not show that loop violation fails on every plant. It shows that on this file the
laws the manual states are either missing their setpoint or not present in the numbers. That
is the same observability finding as the cooling loop, on the rest of the documented loops.
