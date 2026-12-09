# E-0027 — Atlas against modern multivariate baselines, same budget

Declared 2026-12-08, before any baseline score was produced. `RESEARCH.md` item 6, limit L1.

## The limitation

Every published Atlas number is above three threshold rules from Wolsing et al., ESORICS 2022
(min-max, steady-time, histogram). Those opponents are weak, and that is recorded as L1. A reviewer
who asks "what about PCA reconstruction, Hotelling's T², Isolation Forest, k-NN distance?" has no
committed answer. Without that answer Atlas's lead is only a lead over a thin field.

## The claim under test

**H1.** At the same alert budget the champion is scored at (8 alerts per 8-hour shift; an attack
counts as caught if a kept alert falls inside it), `atlas-v1-consistency` catches strictly more
attacks on HAI 23.05 than each of four modern multivariate baselines run at their documented
defaults:

| name | method |
|---|---|
| `pca-spe-reconstruction` | PCA reconstruction Q-statistic (Jackson & Mudholkar 1979), 95% variance kept |
| `mahalanobis-window` | Hotelling T² of a 10-sample trailing window, covariance shrinkage 0.05 |
| `isolation-forest-window` | Isolation Forest on the same window, 100 trees, seed fixed |
| `knn-window-distance` | mean distance to 5 nearest training windows |

**H2.** The champion's control row on this machine still reproduces **36/52**. If it does not, the
table is not comparable and the run is void.

## What would kill it

- The champion fails to reproduce 36/52 on the control arm. Then the harness is wrong, not the
  baselines.
- Any one of the four baselines catches strictly more than the champion at the same budget. Then
  L1 is not a weak-opponent complaint; the champion loses to a method a reviewer would expect.
- Every baseline ties the champion. Then the lead over simple rules does not generalise to this
  field, and the comparison must be reported as a tie rather than a win.

## What is fixed before looking

- Corpora: HAI 23.05 control arm only for the first look (`hai-train1..4` → `hai-test1,2`). HAIEnd
  combined is a second look if the first look completes, declared here so it is not invented after
  seeing HAI numbers.
- Budget, catch rule, and scoring path: identical to the champion's published path
  (`phos.eval.baseline_table._score_detector`).
- No hyperparameter search on the test set. Defaults are those recorded in
  `phos.evaluation.modern_baselines.MODERN_BASELINES`.
- Deterministic seeds where a method is stochastic.

## What this cannot show, whatever it finds

- **Not held out.** HAI 23.05 is seen tier. Development only.
- **Not deep learning.** USAD, TranAD, GDN, Anomaly Transformer are absent; each needs a schedule
  and a threshold search to reproduce honestly, and a badly tuned version would let a favourable
  result be explained away.
- **Not generalisation.** One corpus, one edition.
- Three of the four baselines see a 10-sample window; PCA sees one sample. A gap between PCA and
  the rest is partly temporal context.

## Prediction, written before scores

1. The champion reproduces 36/52.
2. PCA and Mahalanobis land well below the champion, because the earlier joint Mahalanobis model
   already lost to a simple min-max on later HAI editions.
3. Isolation Forest and k-NN may do better than PCA but still below the champion, because neither
   models the cross-signal residual the champion does.
4. If any baseline approaches the champion, it will be Mahalanobis-window, which is the closest
   classical cousin of the champion's own arithmetic.
