# Deep baselines — USAD, TranAD, GDN, Anomaly Transformer

Declared 11 December 2026, before any of the four models is trained and before any score
on HAI 23.05 is read. This is `RESEARCH.md` item 6, the part limit L1 still leaves open.
The classical comparison in `experiments/2026-12-08-modern-baselines/` is not this
experiment and is not re-scored. HAI 23.05 is a seen corpus. Every number is development
only.

## The claim

At 8 alerts per 8-hour shift, how many of the 52 HAI 23.05 attacks each of USAD, TranAD,
GDN and the Anomaly Transformer catches, beside a control that reproduces 36 of 52.

## What is measured

HAI 23.05 only. Fit on the attack-free training files `hai-train1.csv` through
`hai-train4.csv`. Score `hai-test1.csv` and `hai-test2.csv` against `label-test1.csv` and
`label-test2.csv`. That is 52 attacks, 14 in the first test file and 38 in the second.

The budget is 8 alerts per 8-hour shift. An attack counts as caught when a kept alert
falls inside it. A detector that catches more by alerting more has not earned the
comparison.

## The scoring path

Reuse `phos.evaluation.modern_baselines`. Each model returns one score per row, higher
meaning more anomalous. `alerts` keeps the strongest sample of each 60-row block when
that peak clears the training threshold that targets eight alerts per shift. The kept
list is then scored by `phos.eval.baseline_table`. Do not write a second alert budget.
Do not use a paper's point-adjust rule, and do not use a paper's anomaly-ratio
threshold.

A row's score is the score of the window that ends on that row. Rows before the first
full window raise no alert. This is the same rule for all four, and it is not changed
after a score.

## The control

The frozen champion, through `champion_rows`, on the same files. It must reproduce
**36 of 52**, 73 alerts, 33 quiet, before any deep model is trusted. If it does not, the
harness is wrong, the status is blocked, and no model is trained. Do not modify
`src/phos/atlas/consistency.py`.

The classical rows already scored on this corpus, and not re-run here, are PCA 20/52,
Mahalanobis-window 18/52, k-NN 14/52 and Isolation Forest 4/52.

## Published defaults

HAI is not in any of the four papers. Where a paper publishes a separate row for SWaT,
that row is the one used, because SWaT is the industrial plant they published. Do not
interpolate a HAI-sized model. Do not take a number from a GitHub file when it disagrees
with the paper. Do not tune on the test labels. Do not shrink a model that does not fit
in memory: a model that cannot be trained at the published size is blocked, with one
sentence, and it is not a catch count.

- **USAD** (Audibert et al., KDD 2020). SWaT row: window 12, latent dimension 40, 70
  epochs. Adam at PyTorch's default learning rate 0.001. Encoder and both decoders as
  appendix A.4 of the paper. The two-phase training loss is Algorithm 1 of the paper.
  Do not downsample. The paper's factor of 5 was a speed choice on their sets, and the
  alert budget here is defined on HAI's own clock.
- **TranAD** (Tuli, Casale, Jennings, PVLDB 2022). Window 10. One transformer encoder
  layer, two feed-forward layers, 64 hidden units, dropout 0.1. AdamW, learning rate
  0.01, meta learning rate 0.02, step scheduler with step size 0.5. Attention heads
  equal the number of columns, which is the paper's only dataset-specific choice.
  Early stop when validation loss rises, on an 80/20 split of the attack-free training
  rows. Do not use the released code's 5 epochs or its learning rate of 0.0001.
- **GDN** (Deng and Hooi, AAAI 2021). SWaT row: window 5, embedding 64, top-k 15,
  hidden width 64. Adam, learning rate 0.001, betas 0.9 and 0.99, at most 50 epochs,
  early stopping patience 10. No candidate-relation prior. Do not use the repository
  script's top-k of 5.
- **Anomaly Transformer** (Xu et al., ICLR 2022). Window 100, non-overlapping, as the
  paper states for every dataset. 3 layers, d_model 512, 8 heads, lambda 3. Adam,
  learning rate 0.0001, batch 32, early stop within 10 epochs.

Seed every stochastic step, and record the seed.

## The prediction, written before any training

The champion reproduces 36 of 52, 73 alerts, 33 quiet.

| model | caught |
|---|---:|
| USAD | 22/52 |
| TranAD | 17/52 |
| GDN | 28/52 |
| Anomaly Transformer | 12/52 |

USAD is a reconstruction residual over a window of 12. PCA, which sees one sample,
caught 20 on this corpus, so a short window should add a little and should not turn a
reconstruction error into the champion's cross-signal residual. TranAD sees a window of
10, the same length as the windowed classical field, which landed at 18 and 14, and one
encoder layer should sit inside that band. GDN is the only one that learns which sensors
predict which. Top-k 15 on this plant's columns drops neighbours the champion uses, and
the window is 5, so it should lead the four and still miss 36. The Anomaly Transformer
writes a score only on the row a non-overlapping window of 100 ends on, so an attack
that contains no such row cannot be caught, and the score is an association discrepancy
rather than a cross-signal residual.

## What would kill it

- The control does not reproduce 36 of 52, 73 alerts and 33 quiet. Then nothing else in
  the table is trusted.
- A model is trained at a width, a window, or an epoch budget that is not the one above.
  That run is not this experiment.
- A model that cannot be trained at the published size is replaced by a smaller one. The
  honest outcome is blocked, not a catch count from a model the paper did not publish.

## What this cannot show

Development only. One seen corpus. No held-out claim, and no claim that a result
transfers to another plant. The classical four are already scored and are not part of
this comparison's new evidence.
