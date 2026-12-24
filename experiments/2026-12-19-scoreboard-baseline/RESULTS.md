# Scoreboard baseline

The prediction was wrong. The pool has 14 plants, not 15, and the champion
caught 11 of 14 tamper windows, not at least 12 of 15. Five of those 11 are
an alert on a different signal during the same minutes. On the tampered
signal itself the champion caught 6 of 14.

| arm | tamper | fault | normal | alerts | alerts per shift | three-way accuracy |
|---|---:|---:|---:|---:|---:|---|
| atlas-v1-consistency | 11/14 | 13/14 | 6/28 | 102 | 7.29 | not available |
| range-rate | 6/14 | 13/14 | 3/28 | 73 | 5.21 | not available |

The same run, read again afterwards for which signal the alert named:

| arm | alert on a tampered signal | alert only on some other signal | no alert in the window |
|---|---:|---:|---:|
| atlas-v1-consistency | 6 | 5 | 3 |
| range-rate | 3 | 3 | 8 |

The three windows with no champion alert are a replay of `UNIT_FLOW_101_KGPH_VAL`
(thermal, seed 772002), a replay of `HTF_level_101_m.PV` (hybrid, seed 773003),
and a freeze of `PLANT.phase.1.PV` (batch_mix, seed 775001).

Each of the 14 published development seeds was drawn, run for eight hours
with one realism sensor fault, and then given one tamper genome in rotation:
freeze, replay, slow drift, swap. The fit is the same plant and seed with
the fault off. An event counts as caught when any kept alert falls inside
its start and end. Both arms are capped at 8 alerts per shift. The command
took 17.58 seconds. `consistency.py` was not modified. The on-signal split
was computed after the run, from the same plants, and is not a second score.

The catch rule does not ask which signal the alert is about, so a fault on
another tag that overlaps the tamper window counts as catching the tamper.
That is how the checker "caught" the thermal freeze and two of the replays.
The one replay it caught on the tampered signal (level_flow 771002) is the
step where the pasted window is joined on, 8.2 times the training rate, and
the pasted samples themselves are inside the training range. The champion's
mean of 7.29 alerts per shift is under the cap of 8. Neither arm decides
fault from tampering, so three-way accuracy stays the words "not available".
These are the generator's own plants. Nothing here is held-out, and nothing
here moves the HAI figures.

```bash
uv run python scripts/scoreboard.py
```
