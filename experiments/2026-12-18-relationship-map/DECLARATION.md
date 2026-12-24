# Relationship map: does the champion's regression name the plant's drivers?

Declared 17 December 2026, before any weight is read. Practice plants only.
Every number from this run is development only. `consistency.py` is not
modified.

## The claim

On the 100 practice plants from the 17 December scoreboard, at least half of
the declared driver links appear in the champion's kept edges, and the
champion invents at least one edge for every two links it recovers.

## What is measured

The same 100 plants as `eval_runs/scoreboard/2026-12-17.json`: the five
public families, development seeds, no sealed family. Each plant is fit on
one quiet 8-hour run, realism off, the same fit the scoreboard uses. The
weights are `ConsistencyModel.weights` from `fit`. Nothing in
`consistency.py` is edited.

For each live signal the regression predicts it from the other live signals
at each lag in the model's windows, plus an intercept. The signal's own lags
are zero because the fit leaves them out. The intercept is not an edge.

A lag is kept when its absolute weight is at least 0.02 and at least a tenth
of the strongest absolute weight into that signal. A declared link is one
pair `(driven, driver)` in `PlantSpec.couplings`. It is found when any kept
lag runs from that driver to that driven signal. An invented edge is a kept
`(target, source)` pair whose source is not a declared driver of that
target. A signal with no variance is not live, so a coupling that needs it
is not found.

`PlantSpec.connections` links components and does not name signals. It is
not turned into driver links. If a plant's couplings are empty, the report
says "no ground truth" and does not count found or invented for that plant.

Each plant gets a JSON graph and one SVG. The command is
`uv run python scripts/relationship_map.py`.

## The control

There is no second detector. The control is the spec's own couplings. A
kept edge that the spec does not name is an invention, not a credit.

## The prediction

Every one of the 100 plants has at least one coupling, because a spec
refuses to build without one. None is reported as "no ground truth".

The physics that generates a signal is what the regression has to explain,
so at least half of the declared driver links clear the cutoff. The fit also
sees every other live signal at five lags, so it keeps predictors the spec
does not name. Invented edges are at least half as many as the links it
finds.

The wrong reason would be counting a signal's own lag, or the intercept, as
a connection it found. Both are excluded before the count.

## What would kill it

Fewer than 15% of declared driver links are kept.

A plant with no couplings is given a found count or an invented count.

A sealed family or a held-back file is read.

## What it cannot show

These are the generator's own plants. A recovered coupling is not a
recovered pipe on a real plant, and it is not held-out. It does not show
that the weight is the physical gain. It does not show that Atlas can tell
a fault from tampering. It does not move the HAI figures.
