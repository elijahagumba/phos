# Consistent spoof: result

On HAI the spoof is invisible to the cooling law. The absolute error after the spoof peaks at
**0.55** times the training 0.9999 quantile of that error, so it sits inside the training tail.
The champion's score on the spoofed column falls from 0.70 to under 10^-15, because the
replacement is the champion's own prediction. That is the result the gate asked for, and it
does not open a later act.

The synthetic half is the opposite, and only when the law is shown a temperature the attacker
did not log. Mean absolute error on that true temperature is **33.3**, against 0 on normal
rows. On the logged triple the error stays 0. This is a plant built to obey the figure. It is
not a result about HAI.

HAI 23.05 is seen. Development only. Nothing here is a real-plant claim.

## HAI

First 600 rows of `hai-test1`. Labelled attack fraction 0.0, reported after the window was
chosen as the start of the file, not because of that rate. `P1_PP04` replaced by the frozen
champion's prediction, clipped to the training range of the command. 540 of the 600 rows had
a finite prediction. The lag at the start has none.

The law column is the absolute error divided by the training 0.9999 quantile of that error.
It is not the full alert path. That path also detrends and divides by the third-largest
training episode, and it was not re-run on the spoof. On the real attacks it peaked at 0.61
and raised no alert. A spoof whose error is half the training tail is inside the range that
path already treats as normal.

| | before | after |
| --- | --- | --- |
| champion, peak on `P1_PP04` | 0.697 | under 10^-15 |
| champion, peak on any column | 1.178 | 1.179 |
| law, error / training 0.9999 quantile | 0.604 | 0.553 |

The any-column peak does not move. The spoof does not open a new correlation alarm in this
window, and the law does not cross 1. The law's training residual is the command's own
ordinary variation, because the setpoint does not determine the command (correlation −0.04,
fit bar not met). A value inside the training range of the command cannot break a constraint
the fit never found.

## Synthetic

Temperature uniform from 10 to 40, setpoint uniform from 0 to 100, command equal to the
setpoint when the temperature is in [20, 30) and 0 otherwise. The attack, rows 2000 to 2499,
replaces the logged temperature with a draw from [22, 28) and sets the command to the
setpoint, which is what a controller following the spoof would do. A neighbour is the logged
temperature plus noise of standard deviation 0.05. The law is fit on the other rows.

| | value |
| --- | --- |
| fit recovers the gate, training error | yes, 0 |
| logged triple, attack error | 0 |
| true temperature, attack error | 33.3 |
| correlation, logged temperature and neighbour, normal | 0.99998 |
| same correlation during the attack | 0.9996 |

The logged loop still obeys the law, and the neighbour correlation does not move. The law
sees the attack only on the channel the attacker left alone. A detector that is shown only
the spoofed triple is as blind as the correlation model. Erba and Tippenhauer
(arXiv:2012.03586, `FINDINGS.md` section 9) already argued that a process detector dies when
the spoof is built to keep its own statistic inside the normal range. This construction is
that argument, on a plant small enough to check by hand.
