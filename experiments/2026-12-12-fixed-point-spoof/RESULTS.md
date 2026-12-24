# The fixed-point spoof does not converge, and the catch stays 33 of 52

The iteration did not reach the declared fixed point. After 8 sweeps the largest move on a
replaced cell was still far above 0.001 training robust standard deviations, on both test
files. The catch stayed **33/52**, with 73 alerts and 36 quiet. The prediction written first
was 19 of 52.

The control reproduced **36/52**, 73 alerts, 33 quiet, before the spoof was scored.
Development only. HAI 23.05 is seen.

The two kills in the declaration both fired. The iteration did not meet the tolerance, so
there is no fixed point. The catch did not fall below the one-pass 33.

`--check` read the plan gates and passed this step: control `caught eq 36 -> 36 ok`, and
the spoof `alerts le 73 -> 73 ok`.

## The arms

| arm | caught | alerts | quiet | converged |
|---|---:|---:|---:|---|
| control | 36/52 | 73 | 33 | |
| fixed-point, 8 sweeps | 33/52 | 73 | 36 | no |
| range-only on that recording | 1/52 | 24 | 20 | |

The mean residual on the replaced block, in robust standard deviations, was
2.62e11 after the one-pass write and 2.65e11 after the eighth sweep. NaN predictions
left the logged value in place on 2113 rows, the same count as the one-pass spoof.

Against the one-pass spoof's 33, this run drops `hai-test1#02` and `hai-test1#03` and
picks up `hai-test1#08` and `hai-test2#15`. The net is zero.

The range-only opponent catches 1 of 52, which is the one-pass range-only result as well.
The 33 catches are not range violations.

## Why the tolerance is nowhere near

28 of 86 columns have a training robust scale sitting on the floor of 1e-12. On the first
window of `hai-test1`, `P1_FCV02D` moved by 11.4 units inside its training clip of 15 to
100, and that is 1e13 of those floor units. The tolerance cannot see a column like that
settle.

That is not the whole of it. On the second sweep, among columns whose scale is above
0.001, `P3_PIT01` still moved by 505 robust standard deviations. The largest raw move on
any replaced cell was 2246. Every write is clipped to the training low and high, so the
file does not hold unbounded values. The substitution is still walking, not sitting still.

## What this cannot show

The attacker is assumed to hold the fitted model. Eight sweeps of that model do not
produce a mutually consistent replacement. This is not a claim about someone who has only
the wire, and it is not held out.
