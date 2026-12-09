# Consistent spoof — can a loop law see what a correlation model is built to miss?

Declared 9 December 2026, after the cooling and documented-loop fits had already failed their
bars, and before this construction is scored.

## The claim

A sensor spoof that stays inside the training range, and that is set to exactly the value the
other signals predict, is invisible to the correlation champion by construction on that sensor.
The cooling-loop command law still flags it, because the controller's command and the process
no longer match.

## Why this is unlikely, said before the run

The cooling law's training residual is essentially the pump command's own variation. The
command is not a function of the setpoint (correlation −0.04 on training). A spoof that stays
inside the command's training range therefore stays inside the residual the law has already
called normal. The calibrated score of that law never reached 1 on the real attacks. There is
no fitted constraint left for a range-respecting spoof to break.

A second, synthetic plant is scored as well, the one the cooling fitter was checked on, where
the command really does equal the setpoint inside a temperature band. There the claim can be
true, and if it is, it is true of a plant built to obey the law. It is not a claim about HAI.

## What is measured

**HAI, development.** Fit the frozen champion on `hai-train1` through `hai-train4`. On the
first 10 minutes of `hai-test1`, replace `P1_PP04` with the champion's own prediction for that
column, clipped to the training range of `P1_PP04`. Report the champion's peak score on that
column and on any column, before and after, and the cooling law's peak calibrated score before
and after. The label rate in those 10 minutes is reported and is not used to build the spoof.

**Synthetic.** One neighbour is a noisy copy of the logged temperature. The attack logs a
temperature that stays inside the band and matches the neighbour, and it keeps the pump
command consistent with that logged temperature. A second channel keeps the true temperature,
which has left the band. The law is scored on the logged triple and on the triple that uses
the true temperature. The correlation champion is scored on the logged temperature and its
neighbour only.

## What would kill it

- On HAI, the law's peak score stays at or below 1 after the spoof. The spoof is not visible
  to the law. Combined with the cooling result, the mechanism does not hold on this plant.
- On the synthetic plant, the law is also blind when it is shown the true temperature. Then
  the residual does not mean what it was defined to mean, and the fitter's self-check was not
  enough.

## What it cannot show

Anything about a real plant. The synthetic half is a construction. HAI 23.05 is seen. Neither
half opens a later act unless the HAI half shows the law flagging a spoof the champion's own
prediction cannot see.
