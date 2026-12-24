# Prune the map

No arm cleared the bar. The prediction that stability would still find at
least 60% of declared links was wrong. Stability found **1,264 of 2,961**,
42.7%. Invented-to-found was **6.80**, still above 1.

The other two arms also missed. Strongest lag left the map unchanged:
**1,939 of 2,961** found, **19,104** invented, ratio **9.85**. Significance
found **1,223 of 2,961**, 41.3%, with **10,067** invented, ratio **8.23**.
The bar was invented-to-found at most 1, and at least 60% of declared links
found. The control is the 18 December map: 1,939 found, 19,104 invented.

| arm | found | recall | invented | invented per found | clears |
|---|---:|---:|---:|---:|---|
| control, 18 December | 1939 | 0.655 | 19104 | 9.85 | no |
| stability, 3 of 4 windows | 1264 | 0.427 | 8596 | 6.80 | no |
| strongest lag per pair | 1939 | 0.655 | 19104 | 9.85 | no |
| significance, Bonferroni | 1223 | 0.413 | 10067 | 8.23 | no |

Stability by family:

| family | found | declared | invented | ratio |
|---|---:|---:|---:|---:|
| batch_mix | 305 | 481 | 1736 | 5.69 |
| hybrid | 254 | 680 | 1865 | 7.34 |
| level_flow | 253 | 640 | 2240 | 8.85 |
| power | 125 | 395 | 595 | 4.76 |
| thermal | 327 | 765 | 2160 | 6.61 |

Significance by family found 361 of 481 on batch_mix, 251 of 680 on hybrid,
257 of 640 on level_flow, 148 of 395 on power, and 206 of 765 on thermal.
Strongest lag matched the control in every family, because found and
invented are pair counts and dropping a weaker lag does not drop the pair.

The prediction that no arm would clear held. The prediction that strongest
lag would leave the counts unchanged held. The prediction that stability
would keep at least 60% found did not.

Each plant was refit on the same quiet 8-hour run as the 18 December map.
The refit kept the same edges. Stability split that run into four windows
of two hours and kept an edge only when the same lag and sign cleared the
cutoff on at least 3 windows. Significance tested the champion's ridge
coefficient with the declared ridge covariance and a Bonferroni normal
threshold. Found and invented stayed pair counts. `consistency.py` was not
modified.

The first run printed the three totals. A second run wrote the family rows.
The three totals matched. No arm was added after the totals were seen.

No arm cleared, so the graphs beside the originals are the last arm tried,
significance. They sit next to the 18 December plant JSON files as
`*.pruned.json`.

These are the generator's own plants. Nothing here is held-out, and nothing
moves the HAI figures. A prune that misses this bar does not say whether a
stricter window rule, or a different cutoff, would clear it. Those were not
declared, and they were not tried.

Reproduce with `uv run python scripts/prune_map.py`.
