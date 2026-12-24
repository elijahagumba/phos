# Scoreboard baseline: does the champion see a freeze the range checker cannot?

Declared 15 December 2026, before the first full scoreboard run. Practice plants
only. Every number from this run is development only.

## The claim

On the 15 published development plants, one eight-hour shift each, at 8 alerts
per shift, the frozen champion catches at least 12 of the 15 tamper windows,
and the range-and-rate checker catches at most 8 of them. Both arms report
three-way accuracy as the words "not available".

## What is measured

The 15 seeds in `data/development-pool.json`. Each plant is drawn, run for 8
hours with realism sensor faults set to 1, and then one tamper genome is
applied to the reported readings. The genomes rotate freeze, replay, slow
drift, swap. A swap with no two signals of the same unit becomes a freeze.
The fit is a quiet run of the same plant and the same seed, with realism off.
An event is caught when a kept alert falls inside its start and end, both ends
included. The command is `uv run python scripts/scoreboard.py`. It writes
`eval_runs/scoreboard/2026-12-15.json`. `src/phos/atlas/consistency.py` is not
modified.

## The control

The range-and-rate checker is the control. It keeps a per-signal training
minimum, maximum, and maximum absolute step. It has no cross-signal term.
Both arms are capped at 8 alerts per shift.

## The prediction

Fifteen plants in pool order give four freezes, four replays, four slow
drifts, and three swaps, before any swap falls back to a freeze.

The checker misses every freeze and every replay. The held value and the
replayed window sit inside the training range and do not step faster than
training. It catches every slow drift, because the ramp reaches a quarter of
the signal's engineering span. It catches a swap only when the two signals do
not share a range. So the checker catches between 4 and 7 of the 15 tamper
windows.

The champion catches at least 12 of the 15. A frozen, replayed, drifted or
swapped signal stops agreeing with the signals it normally moves with. The
misses, if any, are a slow drift that stays inside the learned band, or a
swap of two signals that already move together.

One sensor fault is placed on each plant, either stuck at mid-span or offset
by at most 8 percent of span. The checker misses the stuck faults. The
champion catches most faults. No number is predicted for faults. If the
champion's tamper count is carried by a fault that overlaps the tamper window
on the same signal, that is the wrong reason, and the per-plant rows will
show it.

Three-way accuracy is the words "not available" on both arms. Neither arm
names a fault or a tamper.

Alerts per shift stay at or under 8. The champion's mean is at least 4. The
checker's mean is lower, because freeze and replay give it nothing to raise.

## What would kill it

The checker catches 12 or more of the 15 tamper windows.

The champion catches 7 or fewer of the 15 tamper windows.

Either arm reports a number for three-way accuracy.

## What it cannot show

These are the generator's own plants and the generator's own labels. A catch
here is not a catch on a real plant, and it is not held-out. It does not show
that Atlas can tell a fault from tampering. It does not move the HAI figures.
