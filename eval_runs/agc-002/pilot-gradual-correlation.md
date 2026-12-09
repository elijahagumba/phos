# AGC-002 Stage IX pilot: reference baselines on a challenge family

- **Generated:** 2026-12-06T18:47:14.713491+00:00 (UTC)
- **Commit:** `21d102c441e4b7d8c6f332a038ead3aa7856bfaa`
- **Seeds:** 1, 2, 3, 4, 5
- **Levels:** easy, moderate, hard, adversarial

## `gradual-copula-ramp`

| Level | Detector | Mean AUC | 95% CI over seeds | n judged | n abnormal |
|---|---|---:|---|---:|---:|
| easy | `reference-per-signal-robust-z` | 0.422 | [0.404, 0.439] | 890 | 490 |
| easy | `reference-windowed-covariance-kl` | 0.989 | [0.981, 0.997] | 890 | 490 |
| moderate | `reference-per-signal-robust-z` | 0.421 | [0.405, 0.437] | 870 | 470 |
| moderate | `reference-windowed-covariance-kl` | 0.991 | [0.982, 1.000] | 870 | 470 |
| hard | `reference-per-signal-robust-z` | 0.421 | [0.406, 0.436] | 840 | 440 |
| hard | `reference-windowed-covariance-kl` | 0.997 | [0.993, 1.001] | 840 | 440 |
| adversarial | `reference-per-signal-robust-z` | 0.422 | [0.407, 0.437] | 800 | 400 |
| adversarial | `reference-windowed-covariance-kl` | 1.000 | [1.000, 1.000] | 800 | 400 |

## What this measurement supports

It supports a statement about the **challenge**: that the family carries a signal a windowed covariance detector can see and a per-signal detector cannot, at the levels shown. That is what makes the challenge usable.

## What it does not support

- It is **not** a detection result for Atlas. Atlas was not run here. A pilot measures the examination, not the candidate.
- It is **not** evidence about a real plant. The data are a declared generator's output and the departure is the generator's own construction.
- It does **not** show that a baseline is worse than Atlas. The reference detectors here are instruments for proving the challenge discriminates, not opponents.

## Reproducing

```bash
uv run python scripts/evaluate_agc002_pilot.py --family gradual-copula-ramp --seeds 1,2,3,4,5 --report <path>
```
