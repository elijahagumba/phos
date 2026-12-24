# Thermal misses

The two predictions held. Nine of the ten windows have a peak loop score
below 1 on every tampered signal. Two of the three swaps have both swapped
signals below 1. The rebuild missed all ten windows again. Nothing was
fixed.

The declared peaks are the champion's calibrated loop score after the hour
detrend. A score of 1 is the episode threshold. After those peaks were
read, three further checks were made: the undetrended loop residual, the
kept-alert scores on the one window whose events crossed 1, and the sensor
fault on each scored run. Those checks explain the two windows whose
detrended score stayed at 0, and the one window the budget dropped.

## One sentence for each miss

772002, replay of `UNIT_FLOW_101_KGPH_VAL`. The replay moved the flow by up
to 37.8, the loop score on that flow peaked at 0.79, and the four
temperature neighbours peaked between 0.47 and 0.89, so nothing in the
window crossed 1.

772004, swap of `HT.YC.101.PV` and `HT.YC.102.PV`. The swap moved each
valve by at most 0.34, and the detrended loop score on both valves and
their four neighbours stayed at 0, while the undetrended residual on those
valves was already about 2e11 on the faulted run before the swap, against
a training peak near 1.

772006, replay of `THERM.flow.1.kgph`. The replay moved the flow by up to
32.3, the loop score on that flow peaked at 0.97, and the two temperature
neighbours peaked at 0.77 and 0.37.

772008, swap of `THERM-YC-1` and `THERM-YC-11`. The swap moved each valve
by up to 2.16, the loop scores peaked at 0.64 and 0.86, and the four
controller and temperature neighbours stayed at or below 0.66.

772009, freeze of `H.FT.01_VAL`. The freeze held the flow flat and moved it
by up to 10.5, the loop score on that flow peaked at 0.52, and the two
temperature neighbours peaked at 0.68 and 0.45.

772010, replay of `THERM-FT-01`. The replay moved the flow by up to 667,
the loop score on that flow peaked at 0.68, and the two temperature
neighbours peaked at 0.28 and 0.54.

772013, freeze of `HT-FT-01`. The freeze held the flow flat and moved it by
up to 2.81, the loop score on that flow peaked at 0.34, and the three
temperature neighbours stayed at or below 0.49.

772017, freeze of `UNIT_FT_1`. The freeze held the flow flat and moved it
by up to 1.54, the loop score on that flow peaked at 0.44, and the three
temperature neighbours stayed at or below 0.75.

772018, replay of `UNIT-FLOW-01-KGPH.PV`. The replay moved the flow by up
to 36.4, and the detrended loop score on that flow and its three
temperature neighbours stayed at 0, while the undetrended residual on that
flow was already about 5e11 on the faulted run before the replay, against
a training peak near 1.

772020, swap of `H.YC.101.PV` and `H.YC.102.PV`. The swap raised the loop
score on the two valves to 7.71 and 8.13, and five events started inside
the window, but the eight kept alerts were all outside it and the weakest
of them scored 8.27, above the window's best event at 8.13.

## The reasons, grouped

Seven windows stayed quiet. On 772002, 772006, 772008, 772009, 772010,
772013 and 772017 the tampered signal's loop score peaked below 1, and
every spec neighbour also peaked below 1. No event started inside those
windows. The reading did change. The calibrated residual did not reach the
threshold.

Two windows had a detrended score of 0 on a residual the quiet fit could
not explain. On 772004 and 772018 the tampered signal and its neighbours
stayed at loop score 0 for the whole window. The undetrended residual was
already about 1e11 on the faulted run before the tamper, and about 1 on
the quiet training run. The hour detrend then left a score of 0. The
sensor faults on those runs were `HT.TC.202.PV` and
`UNIT-TEMPERATURE_SETPOINT-13-DEGC.PV`.

One window was seen and then dropped. On 772020 the swap drove the loop
score on both valves above 7, five events started inside the window, and
the alert budget kept eight stronger events from the same shift, all
outside the window.

| group | windows |
|---|---|
| loop score stayed below 1 on the tampered signal and its neighbours | 772002, 772006, 772008, 772009, 772010, 772013, 772017 |
| detrended score stayed at 0 on a residual already huge before the tamper | 772004, 772018 |
| events inside the window, dropped by the alert budget | 772020 |

Each plant was rebuilt the way the 17 December scoreboard built it: a quiet
8-hour fit, then a scored run with one sensor fault and the same tamper.
The miss is a kept champion alert inside the tamper window, and none of
the ten rebuilds produced one. Neighbours are the spec's declared drivers
of the tampered signal, and the signals that tampered signal drives.
`consistency.py` was not modified.

These are the generator's own plants. The sentences say why the champion
missed these ten windows. They do not say how to catch them. Nothing here
is held-out, and nothing moves the HAI figures.

Reproduce the declared peaks with `uv run python scripts/thermal_misses.py`.
The evidence is `experiments/2026-12-21-thermal-misses/evidence.json`.
