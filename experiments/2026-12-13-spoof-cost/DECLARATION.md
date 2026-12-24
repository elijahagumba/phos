# Spoof cost — how many columns have to be replaced?

Declared 11 December 2026, before any k other than "all" is scored. HAI 23.05 is seen.
Every number is development only.

## The claim

On HAI 23.05 the catch stays at the one-pass spoof's 33 of 52 once 8 or more of the
moved columns are replaced, and it is still 36 of 52 when only 1 column is replaced.

## Why this is not the fixed-point iteration

Eight sweeps of substituting the champion's prediction into every moved column did not
converge, and the catch stayed 33 of 52. There is no fixed point to thin out. This curve
is the one-pass replacement from 10 December, limited to the k moved columns with the
largest robust level shift.

## What is measured

Fit the frozen champion once on `hai-train1` through `hai-train4`. Score `hai-test1` and
`hai-test2` at 8 alerts per 8-hour shift. The loader, the moved-column rule, the single
call to `loop_expectation` on the unmodified recording, the clip, and the alert budget
are `scripts/measure_adaptive_spoof.py`.

For each attack run, rank the columns that rule calls moved by the absolute level shift
divided by the training robust standard deviation. The shift is the window median minus
the same reference `_moved` uses. Take the first k. If the run has fewer than k moved
columns, take all of them. k is 1, 2, 4, 8, 16, and all.

The "all" point has already been scored, on 10 December, at 33 of 52, 72 alerts, 35
quiet. This run has to reproduce that row before the smaller k values are believed. If
it does not, the curve is blocked.

## The prediction, written before the smaller k are scored

| k | caught |
|---|---:|
| 1 | 36 |
| 2 | 35 |
| 4 | 34 |
| 8 | 33 |
| 16 | 33 |
| all | 33 |

"All" is the measured one-pass result, not a new prediction. The other five are.

## What would kill it

The "all" arm does not reproduce 33 of 52 at 72 alerts and 35 quiet. Then this is a
different experiment and the curve is not scored.

The catch at k = 1 is already 33 or below. Then one column does the whole of the damage
the full spoof does, and "you must falsify many columns at once" is the wrong sentence.

## What this cannot show

Development only. The replacement is the champion's own one-pass prediction, clipped to
the training range, written into the log after the fact. It is not a fixed point, and
the fixed-point attempt did not converge.
