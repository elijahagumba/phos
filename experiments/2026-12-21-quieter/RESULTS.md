# Quieter alerts on the conditioned arm

No idea met the three FIT bars. The best FIT arm, 30 seconds of
persistence plus a 30 second merge, was scored once on CHECK. On CHECK
it caught 39 of 50 tamper windows at 300 alerts. False alerts per normal
shift were 0.65. The scheduled-hit ratio against the base was 0.41. Four
tamper windows were lost, all of them power plants.

Two CHECK bars sit outside the written numbers: false alerts per normal
shift at most 0.5, and tamper windows lost at most 2. The scheduled-hit
ratio is 0.41, inside 0.5.

Wrong predictions first. The first idea to meet the FIT bars was
predicted to be the scheduled-operation idea. No idea met them. On FIT,
treating a declared operation as context cut scheduled hits from 24 to 0
and lost 5 tamper windows, while false alerts per normal shift stayed
0.94. Persistence of 60 seconds brought FIT false alerts to 0.47 and lost
4 tamper windows. Merging alone left FIT false alerts at 0.89.

Development only. Practice plants. The control reproduced the c0
figures: FIT 40 of 50, 350 alerts, 224 quiet; CHECK 43 of 50, 350 alerts,
222 quiet.

| arm | half | caught | alerts | quiet | false alerts | false per normal shift | scheduled hits | lost |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| conditioned | FIT | 40/50 | 350 | 224 | 21 | 0.98 | 24/137 | 0 |
| persist 30s | FIT | 38/50 | 333 | 198 | 14 | 0.66 | 21/137 | 2 |
| persist 60s | FIT | 36/50 | 310 | 180 | 10 | 0.47 | 21/137 | 4 |
| merge 30s | FIT | 40/50 | 339 | 218 | 19 | 0.89 | 24/137 | 0 |
| persist 30s + merge 30s | FIT | 38/50 | 321 | 192 | 12 | 0.56 | 21/137 | 2 |
| context | FIT | 35/50 | 288 | 181 | 20 | 0.94 | 0/137 | 5 |
| conditioned | CHECK | 43/50 | 350 | 222 | 39 | 1.70 | 34/157 | 0 |
| persist 30s + merge 30s | CHECK | 39/50 | 300 | 181 | 15 | 0.65 | 14/157 | 4 |

Quiet alerts are kept alerts outside the tamper window. A false alert is
a kept alert outside every fault window and every tamper window. Lost
counts tamper windows the base caught and this arm did not.

## What was tried

The base is `conditioned` from c0, spread floor 1e-6, unchanged.
Persistence, merge, and scheduled context were applied in that order.
Constants were chosen on FIT. CHECK was scored once, after FIT.

A 30 second persistence is one sample on a 79 second scan, so it does
nothing on the slowest plants. On a 3 second scan it is 10 samples. The
two FIT windows persistence lost are level_flow 771015 and power 774015.
Merge alone lost none.

Of the 21 FIT false alerts on the base, 1 sat inside a declared operation
window and 20 sat outside. Dropping alerts inside those windows therefore
barely moved the false-alert rate. Five of the lost context windows
overlap a long scheduled event: hybrid 773001, 773003 and 773013, thermal
772005, and level_flow 771017.

The best FIT arm among arms that lost at most two FIT tamper windows is
persist 30s plus merge 30s. Its FIT false-alert rate is 0.56 and its
scheduled-hit ratio is 0.88. On CHECK the four lost windows are power
774002, 774010, 774014 and 774018.

`consistency.py` was not modified. The FIT/CHECK split was not changed.
CHECK seeds were not used to pick a persistence length, a merge window,
or a schedule rule.

These are the generator's own plants. A quieter rate here is not a
quieter rate on a real plant. CHECK inside this pool is still
development data. Nothing here is held-out. Cutting false alarms does
not show that Atlas can tell a fault from tampering. The HAI figures do
not move.

Reproduce the FIT score with `uv run python scripts/score_quieter.py fit`.
Reproduce the CHECK score with `uv run python scripts/score_quieter.py check`.
