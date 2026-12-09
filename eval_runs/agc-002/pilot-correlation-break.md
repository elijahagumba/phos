# AGC-002 Stage IX pilot: reference baselines on a challenge family

- **Generated:** 2026-12-06T18:15:30.889940+00:00 (UTC)
- **Commit:** `d9b01d458e434dfdf21030fd845b3e6e16cde0a2`
- **Seeds:** 1, 2, 3, 4, 5
- **Levels:** easy, moderate, hard, adversarial

## `correlation-break-fixed-marginals`

| Level | Detector | Mean AUC | 95% CI over seeds | n judged | n abnormal |
|---|---|---:|---|---:|---:|
| easy | `reference-per-signal-robust-z` | 0.425 | [0.404, 0.446] | 800 | 400 |
| easy | `reference-windowed-covariance-kl` | 0.988 | [0.980, 0.996] | 800 | 400 |
| moderate | `reference-per-signal-robust-z` | 0.462 | [0.449, 0.476] | 800 | 400 |
| moderate | `reference-windowed-covariance-kl` | 0.976 | [0.961, 0.991] | 800 | 400 |
| hard | `reference-per-signal-robust-z` | 0.490 | [0.479, 0.501] | 800 | 400 |
| hard | `reference-windowed-covariance-kl` | 0.950 | [0.924, 0.975] | 800 | 400 |
| adversarial | `reference-per-signal-robust-z` | 0.504 | [0.493, 0.516] | 800 | 400 |
| adversarial | `reference-windowed-covariance-kl` | 0.852 | [0.798, 0.907] | 800 | 400 |

## What this measurement supports

It supports a statement about the **challenge**: that the family carries a signal a windowed covariance detector can see and a per-signal detector cannot, at the levels shown. That is what makes the challenge usable.

## What it does not support

- It is **not** a detection result for Atlas. Atlas was not run here. A pilot measures the examination, not the candidate.
- It is **not** evidence about a real plant. The data are a declared generator's output and the departure is the generator's own construction.
- It does **not** show that a baseline is worse than Atlas. The reference detectors here are instruments for proving the challenge discriminates, not opponents.

## Reproducing

```bash
uv run python scripts/evaluate_agc002_pilot.py --family correlation-break-fixed-marginals --seeds 1,2,3,4,5 --report <path>
```
