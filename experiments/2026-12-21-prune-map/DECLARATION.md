# Prune the map: can the invented edges be cut to one per link found?

Declared 19 December 2026, before any edge is dropped. Practice plants only.
Every number from this run is development only. `consistency.py` is not
modified.

## The claim

One of the three prunes below brings the 18 December map to at most one
invented edge for each declared link found, and still finds at least 60% of
the declared links.

## What is measured

The same 100 practice plants as `eval_runs/scoreboard/2026-12-17.json`. Each
plant is fit on one quiet 8-hour run, the same fit the relationship map used.
The starting graph is the 18 December kept edges: absolute weight at least
0.02 and at least a tenth of the strongest weight into that signal.

Found and invented stay pair counts, as in `FINDINGS.md` section 20. A
declared link is found when any kept lag runs from that driver to that
driven signal. An invented edge is a kept `(target, source)` pair the spec
does not name. The bar is invented divided by found at most 1, and found
divided by declared at least 0.60. The 18 December totals are the control:
1,939 found of 2,961, and 19,104 invented.

The three arms, in this order. The run stops at the first arm that clears
the bar. Every arm that is tried is reported.

**(a) Stable across time windows.** Split the quiet 8-hour run into four
contiguous windows of two hours. Fit the champion on each window with the
same `windows_for_period`. An edge from the 18 December map is kept when
the same `(target, source, lag)` clears the same cutoff on at least 3 of
the 4 window fits, and the window weight has the same sign as the full-fit
weight on each of those windows. No edge is added that the full fit did
not keep.

**(b) Strongest lag per signal pair.** From the 18 December edges, keep
only the lag with the largest absolute weight for each `(target, source)`
pair. A tie keeps the smaller lag.

**(c) Significance test on each coefficient.** Rebuild the champion's
design: standardized live signals, the model's lags, an intercept, own lags
left out, fit rows every `fit_step`. The coefficient is the champion's own
ridge weight. Its standard error uses the ridge covariance
`s^2 (X'X + I)^{-1} X'X (X'X + I)^{-1}`, with `s^2` the mean squared ridge
residual on the fit rows. A kept edge stays only when the two-sided normal
p-value is below 0.05 divided by the number of non-own coefficients for
that target.

Pruned graphs are written beside the original plant JSON files.

## The control

The control is the 18 December map, unchanged. This step adds no detector
and changes no alert budget.

## The prediction

Arm (a) cuts inventions and still finds at least 60% of declared links, but
invented-to-found stays above 1. A correlation that lasts the whole shift
also lasts each two-hour window, so a shared mode survives the stability
check.

Arm (b) leaves found and invented unchanged. The 18 December graphs already
count 21,043 pairs, which is 1,939 found plus 19,104 invented. Dropping a
weaker lag does not drop the pair. The ratio stays 9.85.

Arm (c) cuts harder than (a). The prediction is that found falls below 60%
before invented-to-found reaches 1, so no arm clears the bar.

The wrong reason for a clear would be scoring lag-edges instead of pairs,
which would let arm (b) look like a prune when the pair counts did not move.

## What would kill it

The first arm that meets both numbers kills the prediction that no arm
clears. An arm that meets the invention bar by finding fewer than 60% of
declared links does not clear.

A sealed family or a held-back file is read. `consistency.py` is modified.

## What it cannot show

These are the generator's own plants. A pruned edge is not a pipe on a real
plant, and it is not held-out. Clearing the bar does not show that the
champion catches more tampering. Step 1 already found no relationship
between the unpruned map and the misses. It does not move the HAI figures.
