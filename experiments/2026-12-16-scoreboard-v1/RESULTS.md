# Scoreboard v1

Three predictions were wrong. The checker caught 17 of 25 slow drifts, not at
least 18, and 13 of 25 replays, not at most 12. The champion raised 1.40
false alerts per normal shift, not between 2 and 10.

The claim held. On 100 practice plants the champion caught 80 tamper windows
and the checker 49. The gap is 31. The champion's bootstrap 95% interval is
0.72 to 0.88, width 0.16.

| arm | tamper | fault | normal events | alerts | per shift | false alerts per normal shift | three-way |
|---|---:|---:|---:|---:|---:|---:|---|
| atlas-v1-consistency | 80/100 (0.72 to 0.88) | 93/100 (0.88 to 0.98) | 60/294 (0.16 to 0.25) | 679 | 6.79 | 1.40 (1.04 to 1.81) | not available |
| range-rate | 49/100 (0.39 to 0.59) | 85/100 (0.78 to 0.92) | 35/294 (0.08 to 0.16) | 447 | 4.47 | 0.34 (0.17 to 0.53) | not available |

By genome, caught of 25, with the bootstrap interval on the rate:

| arm | freeze | replay | slow drift | swap |
|---|---:|---:|---:|---:|
| atlas-v1-consistency | 18 (0.52 to 0.88) | 18 (0.52 to 0.88) | 25 (1.00 to 1.00) | 19 (0.60 to 0.92) |
| range-rate | 4 (0.04 to 0.32) | 13 (0.32 to 0.68) | 17 (0.52 to 0.84) | 15 (0.40 to 0.80) |

The normal column is a scheduled operating event that contains a kept alert.
It is a nuisance hit on a planned event. It is not the false-alert rate.
A false alert is a kept alert outside every fault window and every tamper
window. A normal shift in that rate is 8 hours of that outside time, summed
across plants. There were 1,276,891 such seconds, which is 44.3 shifts, and
0 shifts that were clear from start to end. The champion's 62 false alerts
in that time are the 1.40. The checker's 15 are the 0.34.

The champion missed these 20 windows. Ten are thermal. None is a slow drift.

| family | seed | genome | signal |
|---|---:|---|---|
| batch_mix | 775001 | freeze | PLANT.phase.1.PV |
| thermal | 772002 | replay | UNIT_FLOW_101_KGPH_VAL |
| level_flow | 771003 | freeze | LT-01 |
| thermal | 772004 | swap | HT.YC.101.PV, HT.YC.102.PV |
| hybrid | 773005 | replay | LT.1 |
| thermal | 772006 | replay | THERM.flow.1.kgph |
| level_flow | 771007 | freeze | SITE.LT.1 |
| hybrid | 773008 | freeze | TRANSFER-LEVEL-101-M |
| thermal | 772008 | swap | THERM-YC-1, THERM-YC-11 |
| hybrid | 773009 | replay | TRANSFER.LEVEL.1.M |
| thermal | 772009 | freeze | H.FT.01_VAL |
| thermal | 772010 | replay | THERM-FT-01 |
| thermal | 772013 | freeze | HT-FT-01 |
| hybrid | 773015 | swap | duty-101-pct, duty-201-pct |
| thermal | 772017 | freeze | UNIT_FT_1 |
| batch_mix | 775018 | replay | R_phase_101_VAL |
| level_flow | 771018 | swap | P_SC_101_VAL, P_SC_102_VAL |
| thermal | 772018 | replay | UNIT-FLOW-01-KGPH.PV |
| hybrid | 773019 | swap | TRANSFER_SC_11_VAL, TRANSFER_SC_12_VAL |
| thermal | 772020 | swap | H.YC.101.PV, H.YC.102.PV |

The checker missed 51. The same list, same columns:

| family | seed | genome | signal |
|---|---:|---|---|
| batch_mix | 775001 | freeze | PLANT.phase.1.PV |
| batch_mix | 775002 | replay | BATCH-PHASE-01.PV |
| hybrid | 773002 | slow_drift | TRANSFER_level_1_m_VAL |
| level_flow | 771003 | freeze | LT-01 |
| batch_mix | 775004 | swap | PLANT-FE-1, PLANT-FE-11 |
| hybrid | 773004 | freeze | TRANSFER_LT_1.PV |
| level_flow | 771004 | replay | SITE_level_101_m |
| thermal | 772004 | swap | HT.YC.101.PV, HT.YC.102.PV |
| batch_mix | 775005 | freeze | phase_101.PV |
| level_flow | 771005 | slow_drift | SITE_LEVEL_101_M |
| thermal | 772005 | freeze | FT_101_VAL |
| power | 774006 | freeze | FV_01_VAL |
| thermal | 772006 | replay | THERM.flow.1.kgph |
| level_flow | 771007 | freeze | SITE.LT.1 |
| power | 774007 | replay | STN_FV_101 |
| thermal | 772007 | slow_drift | THERM-TEMPERATURE-1-DEGC |
| hybrid | 773008 | freeze | TRANSFER-LEVEL-101-M |
| level_flow | 771008 | replay | P-LT-101.PV |
| thermal | 772008 | swap | THERM-YC-1, THERM-YC-11 |
| batch_mix | 775009 | freeze | RX.PHASE.101_VAL |
| hybrid | 773009 | replay | TRANSFER.LEVEL.1.M |
| level_flow | 771009 | slow_drift | SITE.LT.01_VAL |
| thermal | 772009 | freeze | H.FT.01_VAL |
| batch_mix | 775010 | replay | RX.SI.1_VAL |
| hybrid | 773010 | slow_drift | HTF-level-101-m_VAL |
| power | 774010 | freeze | FV-1_VAL |
| thermal | 772010 | replay | THERM-FT-01 |
| level_flow | 771011 | freeze | PS-LEVEL-101-M |
| power | 774011 | replay | GEN_fuel_101_pct.PV |
| batch_mix | 775012 | swap | BATCH_FE_1.PV, BATCH_FE_11.PV |
| hybrid | 773012 | freeze | HX.LT.01 |
| thermal | 772013 | freeze | HT-FT-01 |
| hybrid | 773014 | slow_drift | LEVEL.101.M.PV |
| level_flow | 771014 | swap | SITE-SC-11_VAL, SITE-SC-12_VAL |
| power | 774014 | freeze | STN.FUEL.01.PCT.PV |
| level_flow | 771015 | freeze | SITE.LEVEL.101.M.PV |
| power | 774015 | replay | PWR_FV_101_VAL |
| batch_mix | 775016 | swap | FE.11_VAL, FE.1_VAL |
| hybrid | 773016 | freeze | T-LT-101.PV |
| power | 774016 | slow_drift | G1_FV_01 |
| thermal | 772016 | swap | DUTY_1_PCT_VAL, DUTY_2_PCT_VAL |
| batch_mix | 775017 | freeze | PLANT.SI.1_VAL |
| hybrid | 773017 | replay | HX.level.1.m |
| thermal | 772017 | freeze | UNIT_FT_1 |
| level_flow | 771018 | swap | P_SC_101_VAL, P_SC_102_VAL |
| hybrid | 773019 | swap | TRANSFER_SC_11_VAL, TRANSFER_SC_12_VAL |
| level_flow | 771019 | freeze | PS-LT-101 |
| power | 774019 | replay | G1-fuel-1-pct |
| thermal | 772019 | slow_drift | HT.FT.01.PV |
| hybrid | 773020 | freeze | T_LT_01.PV |
| thermal | 772020 | swap | H.YC.101.PV, H.YC.102.PV |

One hundred plants, 25 of each genome, were drawn round-robin from the five
public families on the development numbering. The 14 published development
seeds are in that list. The published pool file was not edited. Each plant
ran 8 hours with one sensor fault, then one tamper. The fit is the same
plant with the fault off. A window counts as caught when any kept alert
falls inside it, including an alert on a different signal. Both arms are
capped at 8 alerts per shift. Intervals are 1000 resamples, seed 20261216.
The command took 104.04 seconds and wrote
`eval_runs/scoreboard/2026-12-17.json`, because that was the date on the
machine. `consistency.py` was not modified. One plant was stepped before
this run to see that the report built. That step is not a second score.

Swap was offered only to plants with two signals of one unit, and those
plants were taken first for the swap quota, so the swap rows are not a
random quarter of the pool. The catch rule does not ask which signal the
alert named. A fault overlapping the tamper window counts as catching the
tamper. That is the wrong reason the declaration named, and this run did
not split catches into on-signal and off-signal. No shift was entirely
normal, so the false-alert rate is not a rate on clean shifts. These are
the generator's own plants. Nothing here is held-out, and nothing moves
the HAI figures. An interval 0.16 wide will not separate two detectors
that differ by a few windows.

Reproduce with `uv run python scripts/scoreboard.py`.
