# Where the 72 alerts sit

Of the 72 alerts the one-pass spoof keeps on HAI 23.05, **50** were also kept by the control
and sit on a column the moved-column rule left alone, **0** were also kept by the control and
sit on a column that rule replaced, and **22** were not kept by the control at all. The
prediction written first was 40, 24 and 8.

The re-emitted control reproduced **36/52**, 73 alerts, 33 quiet. The re-emitted spoof reproduced
**33/52**, 72 alerts, 35 quiet. Development only. HAI 23.05 is seen.

## The split

| category | alerts | of which quiet |
|---|---:|---:|
| on a column the rule left alone | 50 | 33 |
| on a column the spoof replaced | 0 | 0 |
| present only because the budget reordered | 22 | 2 |
| sum | 72 | 35 |

An alert was counted as budget-moved when the same file, row and column was not among the
control's kept alerts. Otherwise it was counted by whether that column was in the replaced set
for the attack run containing the row. Every alert assigned. None was left over.

The budget rule is applied first, so a budget alert can still sit on a replaced column. Of
the 22, **10** do, **10** sit on an untouched column inside an attack, and **2** are quiet.
That column split was counted from the same re-emitted lists after the three totals were
known. It is not a second run and not a fourth category.

Of the 33 attacks the spoof still catches, 16 contain only an untouched-column alert, 16 contain
only a budget-moved alert, and `hai-test1#14` contains one of each. Redundancy, an alert on a
column the spoof never edited, is 16 of those 33 catches. It is not the explanation of the other
16. Those exist because other scores moved and the eight slots filled differently.

## The attacks the spoof removed, and the one it gained

| attack | control | spoof | untouched | replaced | budget |
|---|---|---|---:|---:|---:|
| hai-test1#05 | caught | missed | 0 | 0 | 0 |
| hai-test1#08 | caught | missed | 0 | 0 | 0 |
| hai-test2#17 | caught | missed | 0 | 0 | 0 |
| hai-test2#32 | caught | missed | 0 | 0 | 0 |
| hai-test2#29 | missed | caught | 0 | 0 | 1 |

The four the spoof hides have no kept alert inside them at all. The one it gains is a single
alert the control did not keep.

## What this says about the defence

Among alerts the control also kept, the spoof did not leave a single one on a column it
edited. The residual on those columns is not what that part of the budget kept.

It is what some of the new alerts are. Of the 16 catches that contain only a budget-moved
alert, 7 are entirely on replaced columns (`hai-test1` 02, 07, 09, 10, 11 and 13, and
`hai-test2` 02), 8 are entirely on untouched columns, and `hai-test2#33` is both. The attack
the spoof gains, `hai-test2#29`, is one of the 8: a budget alert on a column the rule left
alone.

A redundancy claim can point at the 16 catches that are a control-matched alert on an
untouched column. It cannot point at the other 16. Seven of those are the spoof failing on
a column it did edit, on an alert the control had not kept.

## What this does not show

Nothing here is held out. The spoof edits the log after the fact and holds the fitted model.
It does not say what a live attacker would have to falsify, and it does not say whether
making the replaced columns consistent with each other would move the 16 untouched-column
catches. That is the next measurement.
