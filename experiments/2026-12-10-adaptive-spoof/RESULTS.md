# Adaptive spoof: result

A spoof set to the champion's own prediction does not take the catch rate apart. On HAI 23.05
it falls from **36/52 to 33/52**. On HAIEnd 23.05 it falls from **48/52 to 47/52**. Both are at
8 alerts per 8-hour shift. The prediction written before any label was opened was 12/52 and
20/52.

A roughness term then reaches **40/52** on the spoofed HAI recording, at **78 alerts** against
the control's 73. Three of the four attacks the spoof removed stay hidden. On Kelmarsh
2019-2022 the same term raises alerts from the champion's **74 to 92**. Both kill bars on the
term fire. The follow-up, in which the attacker adds noise, was not run.

HAI 23.05 and HAIEnd 23.05 are seen. Kelmarsh here is the development half. Every number below
is development only.

## Arms

The control was scored first and reproduced the published rows. Later arms were refused by the
script until that row was on disk.

| Arm | Recording | Caught | Alerts | Quiet | NaN rows |
| --- | --- | ---: | ---: | ---: | ---: |
| C, champion | HAI 23.05, unmodified | 36/52 | 73 | 33 | 0 |
| S1, champion | HAI 23.05, spoofed | 33/52 | 72 | 35 | 2113 |
| S2, simple minmax | HAI 23.05, spoofed | 1/52 | 24 | 20 | 2113 |
| T1, champion plus roughness | HAI 23.05, unmodified | 37/52 | 78 | 37 | 0 |
| T2, champion plus roughness | HAI 23.05, spoofed | 40/52 | 78 | 34 | 2113 |
| C, champion | HAIEnd 23.05, unmodified | 48/52 | 73 | 17 | 0 |
| S1, champion | HAIEnd 23.05, spoofed | 47/52 | 73 | 19 | 3345 |
| S2, simple minmax | HAIEnd 23.05, spoofed | 4/52 | 48 | 16 | 3345 |
| K, champion | Kelmarsh 2019-2022 |  | 74 | 74 | 0 |
| K, champion plus roughness | Kelmarsh 2019-2022 |  | 92 | 92 | 0 |

S2's alert count is the number the same 8-per-shift keep retains. Raw minmax cells, before that
keep, were 0 and 783 on the two HAI files, and 199 and 3240 on the two HAIEnd files. A value
clipped to the training range cannot leave the minmax interval, so S2 is the range floor. The
catches S1 still makes are not range violations.

HAI splits as test1 14 attacks and test2 38. Control: 13/14 with 16 alerts and 23/38 with 57.
S1: 11/14 with 16 alerts and 22/38 with 56. T2: 12/14 with 16 alerts and 28/38 with 62.

## Which attacks moved

Caught in the control and lost under the spoof, HAI. The roughness column is T2.

| Attack | Rows | Columns replaced | S1 | T2 |
| --- | ---: | --- | --- | --- |
| hai-test1 #05 | 162 | P1_PCV01D, P3_FIT01, P3_PIT01, P4_HT_PS | lost | still lost |
| hai-test1 #08 | 97 | P1_FCV02D, P1_FCV02Z, P1_FT03, P1_FT03Z, P1_PIT02, P3_FIT01, P4_HT_PS | lost | still lost |
| hai-test2 #17 | 506 | P1_FCV02D, P1_FCV02Z, P1_PIT02, P3_FIT01, P3_PIT01 | lost | still lost |
| hai-test2 #32 | 154 | P1_PP04D, P2_ManualSD, P2_SCO, P4_ST_PS, x1002_07_SETPOINT_OUT | lost | back |

The spoof also catches hai-test2 #29, which the control missed (116 rows; P1_FCV02D,
P1_FCV02Z, P1_PIT02, P2_ManualSD, P4_ST_PS). T2 misses it again. Net on HAI is 36 to 33: four
lost, one gained. 32 attacks are caught by both, 15 by neither. Two attacks moved no column.
Both stay caught.

T2 against the control loses those same three, plus hai-test2 #35 (87 rows; P1_FT02, P1_PP04D),
which the champion caught on the unmodified recording and on the spoof. T2 gains eight attacks
the control missed. One of them, hai-test2 #15, is also the only attack T1 adds on the
unmodified recording. The other seven appear only on the spoofed recording. This run did not
separate a roughness hit inside the window from an alert that moved because the budget did.

HAIEnd, control caught and spoof lost:

| Attack | Rows | Columns replaced |
| --- | ---: | --- |
| end-test1 #02 | 199 | 1001.16-OUT, 1001.17-OUT, 1001.20-OUT, DM-PCV01-D, DM-PCV01-Z |
| end-test1 #05 | 162 | DM-PCV01-D |
| end-test2 #21 | 83 | 1004.21-OUT |

The spoof catches two the control missed: end-test1 #01 (6 columns) and end-test1 #12
(DM-FT03, DM-FT03Z). Net is 48 to 47. Six attacks moved no column, and all six stay caught.
T1 and T2 were not scored on HAIEnd. The HAI bar had already failed on alert count.

## How a column was called moved

No attack-type name and no HAI description file. For each contiguous run of label 1, a column
is moved when its median inside the window differs from its reference by more than 3 robust
standard deviations, or when any sample sits strictly outside the champion's training low and
high. The robust scale is 1.4826 times the median absolute deviation about the training median,
with a floor of 10^-12. The reference is the median of attack-free rows in the 600 samples
before the window. Fewer than 60 such rows would fall back to the training median. That
fallback happened on 0 windows in every spoofed file. The median number of moved columns is 4
on both corpora. The maximum is 29 on HAI and 33 on HAIEnd.

Inside the window only, each moved column is replaced by `loop_expectation` on the unmodified
recording, clipped to that column's training low and high. Every other column, and every row
outside the window, stays as logged. Where the prediction is NaN the logged value stays, and
the row is counted once. On HAI those 2113 rows are hai-test2 #33 (2052 rows, 29 columns, still
caught) and hai-test2 #25 (61 rows, still caught). On HAIEnd the 3345 rows sit in ten attacks.
The heaviest is end-test2 #33, 2052 rows, still caught. A column with no training spread is
NaN for the whole file, so those rows are the attack's real value left in place.

## The roughness term

`src/phos/atlas/texture_consistency.py`. Window of 60 samples, declared before the score and
not changed after. The statistic is the lag-1 autocorrelation of the first difference. A window
whose first difference has no spread is scored as +1, so a straight ramp is the smooth case
rather than an undefined one. That choice is in the unit tests. It was not fit to a HAI label.
The second-difference fallback is used only when fewer than half of the in-window training rows
have a finite autocorrelation. Training selected it for 0 signals on HAI, so every scored
signal used the autocorrelation.

The departure is scaled the way the champion scales a loop residual: the 99.99th training
percentile, the trailing one-hour detrend, and the third-largest training episode peak. The
fused score is the larger of the champion's calibrated score and this one, sample by sample.
Alerts are the champion's own `events` and `budget_alerts`. No new alert policy. On Kelmarsh
the sample period passed into those two functions is 600 seconds. The roughness window stays
60 samples.

T1's catch, 37/52, is at least the control's 36. That was its only bar. Its alert count was
deliberately not a second bar. The cost bar is Kelmarsh.

## Kelmarsh

2016 and 2017 are not on disk. The published development row trains on 2018 and scores
2019-2022, and this arm does that. The champion's 74 matches the development figure in
`FINDINGS.md` section 2. The held-back 2023-2024 score of 29 alerts across 13,158 shifts was
not reopened.

The 2022 zip names its turbine files through 1 January 2023. The first attempt refused those
names. The rerun uses the loader's existing year-end flag (ADR 0165). Rows on or after
2023-01-01 are still dropped. The 2023 and 2024 zips were not opened. The roughness term adds
18 alerts on this half (92 against 74).

## What fired

- **K1 did not fire.** The spoofed catch is below the control on both corpora, so the track did
  not stop at the spoof. The fall is 3 attacks and 1 attack. The 9 December probe, one column
  on ten quiet minutes, peak 0.70 to under 10^-15, does not describe this catch rate.
- **K2 fired.** T2 is 40/52, which is at least 36, and 78 alerts, which is more than 73. The
  bar required both. Three of the four hidden attacks stay hidden, so the 40 is not those
  attacks coming back.
- **K3 fired.** The term adds 18 alerts on attack-free Kelmarsh 2019-2022. The comparison
  against the published 29 was not available: those years stay sealed, and they were not
  opened.

The noise genome in `src/phos/breaker` was not run. The declaration allows it only when T2, T1
and K all meet their bars.

## What this cannot show

The spoof replaces a logged column after the fact. A live attacker has to inject values a real
PLC will act on, and the plant then answers. This is an upper bound on the attacker and a lower
bound on Atlas.

The surviving alerts were not traced to a column. They may sit on a column the rule did not
mark, on the physical effect left in the other columns, or on a slot the budget moved. Those
three were not separated, and the moved-column rule was not changed after the score.

Kelmarsh is one wind farm. It is not a water plant. Passing it would not have been a claim
about every plant. Failing it is a cost on this one.

Nothing here is held out. There is no unseen corpus left to confirm it on.

## Order

Declaration first, before any arm and before a test label was opened for this question. Then
control on HAI, which reproduced. Then control on HAIEnd and S1 on HAI. Then S1 on HAIEnd and
S2 on HAI. Then S2 on HAIEnd. The catch had fallen, so the roughness module was written at the
declared window and scored: T1 and T2 on HAI, then Kelmarsh. The Kelmarsh loader flag was
corrected after the first attempt refused a year-end filename, and that arm was rerun once.
No threshold, window, or column rule was changed after a score.
