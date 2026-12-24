# Thermal misses: why did the champion miss these ten windows?

Declared 19 December 2026, before any residual on these windows is read.
Practice plants only. Every number from this run is development only.
`consistency.py` is not modified. Nothing is fixed.

## The claim

Each of the 10 thermal tamper windows the champion missed on 17 December
has a reason that can be written in one sentence from the champion's
residuals on the tampered signal and its neighbours.

## What is measured

The ten thermal misses in `eval_runs/scoreboard/2026-12-17.json`:

- 772002 replay `UNIT_FLOW_101_KGPH_VAL`
- 772004 swap `HT.YC.101.PV`, `HT.YC.102.PV`
- 772006 replay `THERM.flow.1.kgph`
- 772008 swap `THERM-YC-1`, `THERM-YC-11`
- 772009 freeze `H.FT.01_VAL`
- 772010 replay `THERM-FT-01`
- 772013 freeze `HT-FT-01`
- 772017 freeze `UNIT_FT_1`
- 772018 replay `UNIT-FLOW-01-KGPH.PV`
- 772020 swap `H.YC.101.PV`, `H.YC.102.PV`

Each plant is rebuilt the way the scoreboard built it. The champion is fit
on the quiet 8-hour run. The scored run has one sensor fault, then the same
tamper genome. The miss is reproduced when no kept champion alert falls
inside the tamper window.

On that scored run, inside the tamper window, the report records:

- the peak calibrated loop score and the peak range score on each tampered
  signal
- the same peaks on the spec neighbours: declared drivers of the tampered
  signal, and signals the tampered signal drives
- the largest absolute change the tamper made to the reading
- whether any champion event, before the alert budget, starts inside the
  window
- whether a kept alert falls inside the window

A neighbour is a signal the spec names. The 18 December map is not used as
the neighbour list.

## The control

The control is the 17 December miss list. If a window is caught on this
rebuild, the rebuild is wrong and the sentences are not written.

## The prediction

At least 6 of the 10 windows have a peak loop score below 1 on every
tampered signal, so the miss is a quiet residual and not a budget that
dropped an alert.

At least 2 of the 3 swaps have both swapped signals with a peak loop score
below 1, because the two readings still agree with each other after the
swap.

The wrong reason would be a sentence that names the genome and does not
cite the residual.

## What would kill it

A rebuilt window is caught.

A sentence is written without the peak loop score on the tampered signal
and on a neighbour.

A sealed family or a held-back file is read. `consistency.py` is modified.

## What it cannot show

These are the generator's own plants. A residual on a practice plant is not
a residual on HAI, and it is not held-out. The sentences do not say how to
catch the window. Nothing is fixed. The HAI figures do not move.
