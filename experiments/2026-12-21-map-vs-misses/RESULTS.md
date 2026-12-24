# Map against misses

There is no relationship. On the 100 practice plants the Spearman rank
correlation between map recall and the champion's tamper catch is **0.020**,
with a bootstrap 95% interval of **-0.161 to 0.196**. The interval includes
0. Mean recall is 0.665 on the 80 caught plants and 0.662 on the 20 missed
plants.

The invented-edge ratio is the same. Spearman against the catch is **0.030**,
interval **-0.161 to 0.212**. Mean ratio is 9.28 on caught plants and 9.11
on missed plants.

| family | misses of 20 | mean recall | mean invented ratio | within-family rho |
|---|---:|---:|---:|---:|
| batch_mix | 2 | 0.816 | 7.12 | not reported, fewer than 3 misses |
| hybrid | 5 | 0.648 | 10.24 | -0.32 |
| level_flow | 3 | 0.675 | 11.78 | -0.27 |
| power | 0 | 0.566 | 8.54 | not reported, no misses |
| thermal | 10 | 0.619 | 8.56 | 0.35 |

Power has the lowest mean recall and no misses. Thermal has a higher mean
recall and 10 misses. The family order of the map is not the family order
of the misses.

Of the 20 missed windows, **18** still have a correct edge for a tampered
signal. The spec names a link for every tampered signal. The two misses
with no correct edge are a replay of `THERM.flow.1.kgph` on thermal seed
772006, and a freeze of `HT-FT-01` on thermal seed 772013. The spec names
a driver for each, and the map did not keep that link.

Per plant:

| family | seed | recall | invented ratio | champion |
|---|---:|---:|---:|---|
| batch_mix | 775001 | 0.769 | 3.40 | missed |
| hybrid | 773001 | 0.350 | 13.36 | caught |
| level_flow | 771001 | 0.444 | 11.42 | caught |
| power | 774001 | 0.370 | 14.80 | caught |
| thermal | 772001 | 0.818 | 2.56 | caught |
| batch_mix | 775002 | 0.795 | 9.48 | caught |
| hybrid | 773002 | 0.675 | 10.81 | caught |
| level_flow | 771002 | 0.744 | 11.16 | caught |
| power | 774002 | 0.667 | 4.50 | caught |
| thermal | 772002 | 0.696 | 10.71 | missed |
| batch_mix | 775003 | 0.923 | 10.22 | caught |
| hybrid | 773003 | 0.600 | 8.28 | caught |
| level_flow | 771003 | 0.714 | 11.65 | missed |
| power | 774003 | 0.333 | 8.33 | caught |
| thermal | 772003 | 0.824 | 3.21 | caught |
| batch_mix | 775004 | 0.923 | 6.88 | caught |
| hybrid | 773004 | 0.575 | 12.48 | caught |
| level_flow | 771004 | 0.750 | 14.20 | caught |
| power | 774004 | 0.222 | 12.00 | caught |
| thermal | 772004 | 0.435 | 10.30 | missed |
| batch_mix | 775005 | 0.923 | 4.00 | caught |
| hybrid | 773005 | 0.700 | 11.04 | missed |
| level_flow | 771005 | 0.714 | 12.00 | caught |
| power | 774005 | 0.833 | 4.30 | caught |
| thermal | 772005 | 0.394 | 12.23 | caught |
| batch_mix | 775006 | 0.808 | 6.38 | caught |
| hybrid | 773006 | 0.767 | 14.20 | caught |
| level_flow | 771006 | 0.800 | 4.00 | caught |
| power | 774006 | 0.682 | 8.33 | caught |
| thermal | 772006 | 0.591 | 5.15 | missed |
| batch_mix | 775007 | 0.769 | 5.90 | caught |
| hybrid | 773007 | 0.650 | 7.85 | caught |
| level_flow | 771007 | 0.793 | 10.22 | missed |
| power | 774007 | 0.727 | 7.62 | caught |
| thermal | 772007 | 0.783 | 9.54 | caught |
| batch_mix | 775008 | 0.885 | 8.48 | caught |
| hybrid | 773008 | 0.675 | 10.67 | missed |
| level_flow | 771008 | 0.694 | 14.60 | caught |
| power | 774008 | 0.148 | 24.50 | caught |
| thermal | 772008 | 0.091 | 29.00 | missed |
| batch_mix | 775009 | 0.769 | 4.10 | caught |
| hybrid | 773009 | 0.700 | 7.14 | missed |
| level_flow | 771009 | 0.733 | 7.73 | caught |
| power | 774009 | 0.545 | 10.75 | caught |
| thermal | 772009 | 0.667 | 6.86 | missed |
| batch_mix | 775010 | 0.846 | 10.33 | caught |
| hybrid | 773010 | 0.800 | 7.38 | caught |
| level_flow | 771010 | 0.789 | 6.13 | caught |
| power | 774010 | 0.750 | 3.33 | caught |
| thermal | 772010 | 0.636 | 4.86 | missed |
| batch_mix | 775011 | 0.846 | 6.14 | caught |
| hybrid | 773011 | 0.625 | 12.12 | caught |
| level_flow | 771011 | 0.375 | 15.07 | caught |
| power | 774011 | 0.364 | 9.00 | caught |
| thermal | 772011 | 0.794 | 6.96 | caught |
| batch_mix | 775012 | 0.718 | 11.43 | caught |
| hybrid | 773012 | 0.767 | 10.78 | caught |
| level_flow | 771012 | 0.452 | 17.53 | caught |
| power | 774012 | 0.833 | 2.70 | caught |
| thermal | 772012 | 0.674 | 7.61 | caught |
| batch_mix | 775013 | 0.564 | 17.05 | caught |
| hybrid | 773013 | 0.750 | 6.87 | caught |
| level_flow | 771013 | 0.900 | 4.33 | caught |
| power | 774013 | 0.636 | 8.64 | caught |
| thermal | 772013 | 0.294 | 6.00 | missed |
| batch_mix | 775014 | 0.808 | 8.14 | caught |
| hybrid | 773014 | 0.567 | 15.68 | caught |
| level_flow | 771014 | 0.464 | 23.54 | caught |
| power | 774014 | 0.455 | 8.20 | caught |
| thermal | 772014 | 0.797 | 6.33 | caught |
| batch_mix | 775015 | 0.846 | 3.36 | caught |
| hybrid | 773015 | 0.800 | 5.38 | missed |
| level_flow | 771015 | 0.800 | 9.21 | caught |
| power | 774015 | 0.706 | 6.83 | caught |
| thermal | 772015 | 0.804 | 8.07 | caught |
| batch_mix | 775016 | 0.667 | 12.00 | caught |
| hybrid | 773016 | 0.550 | 9.36 | caught |
| level_flow | 771016 | 0.800 | 6.92 | caught |
| power | 774016 | 0.407 | 10.09 | caught |
| thermal | 772016 | 0.455 | 4.80 | caught |
| batch_mix | 775017 | 0.923 | 4.00 | caught |
| hybrid | 773017 | 0.800 | 5.94 | caught |
| level_flow | 771017 | 0.729 | 18.33 | caught |
| power | 774017 | 0.588 | 7.30 | caught |
| thermal | 772017 | 0.647 | 11.12 | missed |
| batch_mix | 775018 | 0.923 | 3.25 | missed |
| hybrid | 773018 | 0.275 | 18.36 | caught |
| level_flow | 771018 | 0.808 | 8.38 | missed |
| power | 774018 | 0.545 | 9.92 | caught |
| thermal | 772018 | 0.765 | 9.64 | missed |
| batch_mix | 775019 | 0.692 | 3.11 | caught |
| hybrid | 773019 | 0.725 | 9.28 | missed |
| level_flow | 771019 | 0.558 | 17.79 | caught |
| power | 774019 | 0.750 | 4.22 | caught |
| thermal | 772019 | 0.409 | 8.11 | caught |
| batch_mix | 775020 | 0.923 | 4.83 | caught |
| hybrid | 773020 | 0.600 | 7.83 | caught |
| level_flow | 771020 | 0.429 | 11.33 | caught |
| power | 774020 | 0.750 | 5.33 | caught |
| thermal | 772020 | 0.812 | 8.14 | missed |

The join reads `experiments/2026-12-18-relationship-map/summary.json` and
`eval_runs/scoreboard/2026-12-17.json`. Recall is found divided by declared.
The invented ratio is invented divided by found. Spearman uses average
ranks for ties. The interval is 1000 resamples of the 100 plants, seed
20261221. No resample was dropped. A correct edge means the spec names the
tampered signal as a driven signal or as a driver, and the map kept that
declared link. A swap counts if either signal has one. No plant was
re-simulated. `consistency.py` was not modified.

The within-family correlations are small counts, 3 to 10 misses, and they
do not agree in sign. They are not the pooled result. These are the
generator's own plants. Nothing here is held-out, and nothing moves the
HAI figures. Twenty misses cannot show a weak effect that this interval
still covers.

Reproduce with `uv run python scripts/map_vs_misses.py`.
