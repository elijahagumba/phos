# Map against misses: does a worse map mean more missed tampering?

Declared 19 December 2026, before the two records were joined. Practice
plants only. Every number from this run is development only.

## The claim

On the 100 practice plants, a worse relationship map does not go with a
missed tamper window. The rank correlation between map recall and the
champion's catch is between -0.20 and 0.20, and the 95% interval includes 0.

## What is measured

Map recall is found divided by declared, from
`experiments/2026-12-18-relationship-map/summary.json`. The invented-edge
ratio is invented divided by found, from the same file. The champion's
tamper catch is the `atlas-v1-consistency` tampering flag in
`eval_runs/scoreboard/2026-12-17.json`. Plants are joined on family and
seed. No plant is re-simulated for this step. `consistency.py` is not
modified.

The rank correlation is Spearman's rho. The interval is a bootstrap 95%
interval, 1000 resamples of the 100 plants, seed 20261221. The same is
done for the invented-edge ratio against the catch.

Per family, the report gives the mean recall, the mean invented ratio, and
how many of the family's 20 windows were missed. A within-family Spearman
is reported only when the family has at least 3 catches and at least 3
misses. Otherwise the family is too one-sided for a rank correlation.

For each of the 20 missed windows, the map JSON is read. A correct edge
for a tampered signal means the spec names that signal as a driven signal
or as a driver, and at least one of those declared links is a kept edge in
the map, in the declared direction. A swap names two signals. The window
counts as having a correct edge if either signal has one. If the spec
names no link for the signal, the report says so rather than calling the
edge missing.

## The control

The control is the already recorded catch and the already recorded map.
This step adds no detector and changes no alert budget.

## The prediction

Power has the worst family recall, 204 of 395, and the champion's miss
list from 17 December has no power plant. Thermal recall is 510 of 765,
better than power, and thermal accounts for 10 of the 20 misses. So the
family order of recall is not the family order of misses.

Per plant, the Spearman between recall and catch sits between -0.20 and
0.20, and the interval includes 0. The same for the invented-edge ratio.

Of the 20 misses, at least 12 still have a correct edge for a tampered
signal, because the map finds 65% of declared links overall. A miss with
a correct edge means the map was not the reason the window was missed.

The wrong reason would be a correlation produced by one family. The
per-family counts will show that.

## What would kill it

The Spearman between recall and catch is above 0.40, and its interval
excludes 0. That would mean a worse map does go with more misses, and the
claim is false.

Fewer than 20 missed windows are found in the scoreboard record, or the
two records do not name the same 100 plants.

## What it cannot show

These are the generator's own plants. A correlation here is not a
correlation on a real plant, and it is not held-out. It does not show why
a window was missed. It does not move the HAI figures. Twenty misses is a
small count, so a correlation inside the interval can still hide a weak
effect.
