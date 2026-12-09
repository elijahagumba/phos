# E-0027 — result

Status: **development only.** HAI 23.05 and HAIEnd 23.05 are seen. The champion was not modified.
L1 is no longer "never compared"; it is compared against these four methods on these two arms.

## The one thing to take away

**At the same catch rule, `atlas-v1-consistency` beats all four modern multivariate baselines on
both the HAI 23.05 control arm and the HAIEnd combined arm.** The strongest opponent on control is
PCA reconstruction at 20/52 against the champion's 36/52. On combined, PCA again leads the field of
baselines at 20/52 against the champion's 48/52. No baseline approaches the champion.

## The table

Budget intent: 8 alerts per 8-hour shift. Catch = a kept alert falls inside an attack window.
Champion rows reproduce the known figures (36/52 and 48/52), so the harness matches the published
path.

| arm | detector | signals | caught | alerts | quiet |
|---|---|---:|---:|---:|---:|
| control | **atlas-v1-consistency** | 86 | **36/52** | 73 | 33 |
| control | pca-spe-reconstruction | 86 | 20/52 | 244 | 29 |
| control | mahalanobis-window | 86 | 18/52 | 201 | 38 |
| control | isolation-forest-window | 86 | 4/52 | 192 | 34 |
| control | knn-window-distance | 86 | 14/52 | 143 | 24 |
| combined | **atlas-v1-consistency** | 225 | **48/52** | 73 | 17 |
| combined | pca-spe-reconstruction | 225 | 20/52 | 127 | 21 |
| combined | mahalanobis-window | 225 | 11/52 | 131 | 55 |
| combined | isolation-forest-window | 225 | 3/52 | 40 | 8 |
| combined | knn-window-distance | 225 | 10/52 | 130 | 56 |

Raw logs: `control-run.txt`, `combined-run.txt`.

## Kill criteria, applied

- Champion fails to reproduce 36/52 on control: **does not fire** (36/52 exact). Combined also
  reproduces 48/52.
- Any baseline catches strictly more than the champion: **does not fire**.
- Every baseline ties the champion: **does not fire**.

H1 stands on both declared arms. Development only.

## Fairness note on alert volume

The champion applies an explicit test-time budget (`consistency.budget_alerts`). The baselines set
a threshold from attack-free training block peaks aimed at eight alerts per shift, then emit every
test block above that threshold. On control they therefore spent **more** alerts than the champion
(143–244 against 73) and still caught fewer attacks. That direction favours the baselines on alert
count and still loses, so the lead is not an artefact of starving them. On combined, Isolation
Forest under-spent (40 alerts) and caught 3; the other three still spent more than 73 and stayed
well below 48.

A future run that forces every baseline through the same `_keep_top` budget cut would tighten the
comparison further. It is not required to read the present table: the champion wins under the
looser baseline allowance too.

## Predictions, checked

1. Champion reproduces 36/52: **yes**.
2. PCA and Mahalanobis well below: **yes** (20 and 18 on control; 20 and 11 on combined).
3. Isolation Forest and k-NN below the champion: **yes**, and Isolation Forest is the weakest.
4. Mahalanobis-window as closest cousin: **no** on these arms; PCA led the baseline field both
   times.

## What this does to L1

L1 said Atlas had never been compared with a modern baseline. That absence is closed for these four
classical multivariate methods on these two seen arms. L1 is not closed for deep detectors (USAD,
TranAD, GDN, Anomaly Transformer), which remain absent for the reason in the declaration.

## What this cannot show

- Not held out.
- Not deep learning.
- Not generalisation beyond HAI 23.05 / HAIEnd 23.05.
- Not that the champion's lead is a cross-signal residual lead rather than a temporal-context lead
  against PCA; three baselines see ten samples and PCA sees one.

## Reproduce

```bash
uv run python -m phos.evaluation.modern_baselines \
  --arms experiments/2026-12-08-modern-baselines/arms.toml --arm control
uv run python -m phos.evaluation.modern_baselines \
  --arms experiments/2026-12-08-modern-baselines/arms.toml --arm combined
```
