# Fixed-point spoof — does a mutually consistent replacement hide the attack?

Declared 11 December 2026, after the attribution split and before any fixed-point arm is
scored. HAI 23.05 is a seen corpus. Every number is development only. This declaration does
not score an arm.

## The claim

A spoof iterated to a fixed point of the champion's own loop model cuts the catch
substantially further than the one-pass spoof's 33 of 52.

## What the attribution measured, and why it changes the guess

Of the 72 alerts the one-pass spoof keeps, 50 were also kept by the control and sit on a
column the moved-column rule left alone. None of those control-matched alerts sit on a
replaced column. The other 22 were not kept by the control. 10 of those 22 do sit on a
replaced column. The iteration rewrites only the columns the same rule already calls moved.
It can still change the score of an untouched column, because that score is a disagreement
with neighbours the iteration is rewriting.

## What is measured

HAI 23.05 only. Fit the frozen champion on `hai-train1` through `hai-train4`. Score
`hai-test1` and `hai-test2` at 8 alerts per 8-hour shift. An attack counts as caught when a
kept alert falls inside it. The loader, the moved-column rule, the clip, and the scoring
path are `scripts/measure_adaptive_spoof.py`. `src/phos/atlas/consistency.py` is not
modified.

The control is the unmodified recording. It must reproduce **36 of 52**, 73 alerts, 33 quiet,
before the spoof is scored. If it does not, the spoof is not scored.

## The iteration

Inside each labelled attack run only, and only on columns `_moved` selects:

Repeat at most 8 sweeps. On each sweep, call `consistency.loop_expectation` on the current
values. For each moved column, write the prediction back, clipped to that column's training
low and high. Where the prediction is NaN, the logged value stays, and the row is counted
once, as the one-pass arm counted it. Rows outside the run, and columns the rule did not
call moved, stay as logged.

Stop early when the largest absolute change on a moved cell, divided by that column's
training robust standard deviation (1.4826 times the median absolute deviation, and never
below 1e-12, the same scale `_moved` uses), is below 1e-3. Eight sweeps and 1e-3 are fixed
here. They are not changed after a score.

The result is a fixed point only if that test is met. The residual, before and after, is the
mean of absolute (value minus `loop_expectation`) divided by that same robust standard
deviation, over replaced cells whose prediction is finite. Before is the one-pass
replacement. After is the last sweep. One number each, over both test files together.

## The prediction, written before looking

The fixed-point arm catches **19 of 52**.

Fourteen of the 16 catches that are only a control-matched alert on an untouched column
remain, and `hai-test1#14` remains, because those columns are not edited. The 7 catches that
are only budget-moved alerts on replaced columns go, because the iteration is built to quiet
those columns. About half of the 8 budget-only catches on untouched columns remain. That is
14 + 1 + 4.

## What would kill it

The iteration does not meet the 1e-3 test within 8 sweeps. Then there is no fixed point, and
the arm is still written with `converged` false so the number is not hidden.

The catch does not fall below the one-pass 33. Then the one-pass spoof was already as good
as this construction gets, and the inconsistency was not why the catch only fell by 3.

## What this cannot show

The attacker is assumed to hold the fitted model. This is a white-box bound. It is not a
claim about someone who has only the wire. HAI 23.05 is seen. Nothing here is held out. The
edit is still applied to the log after the fact.
