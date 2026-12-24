# Scoreboard v1: is 100 windows enough to judge a change?

Declared 16 December 2026, before the v1 run. Practice plants only. Every
number from this run is development only.

## The claim

On 100 eight-hour practice plants, 25 of each tamper genome, at 8 alerts per
shift, the frozen champion catches at least 15 more tamper windows than the
range-and-rate checker, and the champion's tamper catch rate has a bootstrap
95% interval no wider than 0.20.

## What is measured

Every public synth family: `batch_mix`, `hybrid`, `level_flow`, `power`,
`thermal`. No sealed family. Seeds continue the published development
numbering, so the 14 seeds in `data/development-pool.json` are included and
nothing is added to that file. Plants are taken in round-robin family order
until 25 windows of each genome are placed. A swap is placed only on a plant
with two signals of one engineering unit. A plant that cannot take a genome
that is still short is skipped. The cap is 160 draws. If a genome is still
short, the run says so and does not invent windows.

Each kept plant is run for 8 hours with realism sensor faults set to 1, then
one tamper genome is applied. The fit is the same plant and seed with realism
off. An event is caught when any kept alert falls inside it, including an
alert on a different signal. Both arms are capped at 8 alerts per shift.
`src/phos/atlas/consistency.py` is not modified.

The report gives, per arm:

- catch by class and by genome, each with a bootstrap 95% interval, 1000
  resamples of the windows, seed 20261216
- false alerts per normal shift
- every missed tamper window, with family, seed, signal and genome

A false alert is a kept alert outside every fault window and every tamper
window. A normal shift is `SHIFT_SECONDS` of that outside time, summed across
plants and divided by 8 hours. It is not a shift that was clean from start to
end. The "normal" column is a different thing: a scheduled operating event
that contains a kept alert. It is a nuisance hit on a planned event, not a
false-alert rate.

The command is `uv run python scripts/scoreboard.py`. It writes
`eval_runs/scoreboard/2026-12-16.json`.

## The control

The range-and-rate checker. It keeps a per-signal training minimum, maximum,
and maximum absolute step. It has no cross-signal term. Same budget.

## The prediction

The 15 December run caught 11 of 14 tamper windows with the champion and 6 of
14 with the checker. Scaled to 100 windows that is about 79 and 43.

The champion catches 75 to 88 of 100 tamper windows. The checker catches 35
to 55. The gap is at least 15. The champion's bootstrap interval is no wider
than 0.20 and its low end is above 0.60.

Faults: both arms catch at least 85 of 100. The 15 December run was 13 of 14
for both.

By genome, out of 25:

- slow drift: both arms at least 18, because the ramp reaches a quarter of
  the signal's span
- freeze: champion at least 15, checker at most 12
- replay: champion at least 12, checker at most 12
- swap: champion at least 15, checker at most 15

False alerts per normal shift: champion between 2 and 10, checker lower,
because the checker raises fewer alerts. Three-way accuracy stays the words
"not available". Alerts per shift stay at or under 8. The run finishes in
under 300 seconds.

The wrong reason would be tamper catches that are only an alert on some other
signal during the same minutes. The miss list names the signal that was
tampered with. It does not say the alert was on that signal.

## What would kill it

The champion catches fewer than 60 of the tamper windows, or its interval is
wider than 0.25.

The checker is within 10 tamper windows of the champion.

Either arm reports a number for three-way accuracy.

Fewer than 100 tamper windows or 100 fault windows are produced.

A public family is missing, or a sealed family is included.

## What it cannot show

These are the generator's own plants and the generator's own labels. A catch
here is not a catch on a real plant, and it is not held-out. It does not show
that Atlas can tell a fault from tampering. It does not move the HAI figures.
An interval this wide cannot separate two detectors that differ by a handful
of windows.
