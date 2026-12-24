# None of the four deep models catches more HAI attacks than the champion

Development only. HAI 23.05 is seen. The control reproduced **36/52**, 73 alerts, 33 quiet.
The prediction was 22, 17, 28 and 12 of 52. Seed 20261211. `arms_scored` is 4.

| model | caught | quiet kept | candidates before the shift cut |
|---|---:|---:|---:|
| USAD | 9/52 | 31 | 476 |
| TranAD | 6/52 | 12 | 78 |
| GDN | 13/52 | 39 | 142 |
| Anomaly Transformer | 9/52 | 50 | 111 |

Catch and quiet use the same 8-alerts-per-shift keep as the classical baselines. The
candidate count is the list before that cut. It is the `alerts` field on each model.

USAD trained all 70 epochs at window 12, latent 40, Adam learning rate 0.001. TranAD
stopped when validation loss rose, and the kept fit is epoch 2, at window 10, 64 hidden
units, one encoder layer, AdamW learning rate 0.01. GDN kept epoch 12 of an allowed 50.
The Anomaly Transformer kept epoch 4 of an allowed 10. Constant training columns were
left out. 66 columns move. The published widths were not reduced.

GDN and the Anomaly Transformer are the first run. USAD and TranAD are a second run.
The first died in backward, because the optimizer step rewrote a weight the other loss
still needed. They were scored after each loss was given its own forward. The window,
the width, the epoch budget and the learning rate were the same ones declared before
any training.
