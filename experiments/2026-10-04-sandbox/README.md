# Sandbox experiment, 4 October 2026 — what one agent did to Atlas's budget score

**Exploratory. Not a v1 result, not a frozen row, not appended to `eval_runs/log.jsonl`.**
The record is ADR 0096.
Every file here is kept byte for byte as it was scored, so this folder is excluded from lint.

## What was run

One agent, in its own git worktree, was asked to maximise attacks caught on **HAI 20.07** within
8 alerts per 8-hour shift. It never received test labels, could not see HAI 21.03, used one
global configuration and was limited to 25 scored runs (it used 7). The final candidate was
then scored **once** on **HAI 21.03**, held out. Two controls were declared in
[`controls/DECLARATION.md`](controls/DECLARATION.md) before they were run, and each was scored
once on HAI 21.03.

## Results (recall within budget, the G1 table's headline, computed by the lab's own functions)

| Detector | HAI 20.07 (development; tuned against) | HAI 21.03 (held out; scored once) |
| --- | ---: | ---: |
| G1 Atlas, ungated Mahalanobis (ADR 0095) | 9 / 38 | 7 / 50 |
| G1 MinMax, checked opponent | 15 / 38 | 14 / 50 |
| **Sandbox candidate** (`candidate.py`) | 37 / 38 | **42 / 50** |
| Control A: MinMax's range rule through the same event grouping | 34 / 38 | **41 / 50** |
| Control B: the candidate without its loop model | 34 / 38 | 41 / 50 |
| Random alerts, 8 per shift (500 draws) | — | mean 2.8, max 9 |

The harness reproduces the published G1 numbers exactly (9/38, 15/38, 7/50, 14/50) before
anything else was scored.

## What it means

Almost all of the gain is **alert grouping**: spending each of a shift's 8 alerts on a different
event instead of on consecutive seconds of one moment. MinMax's own rule, grouped the same way,
catches 41 of 50 held out. The loop model (each signal predicted from the rest of the plant at
several lags) adds one held-out attack on top. On the development file it added three, but that
file shaped the design.

## Files

- `candidate.py` — the agent's final detector (worktree commit `6e7c665`).
- `controls/` — the two declared controls and their declaration.
- `harness/` — scorer, runner, cache builder and the two reference candidates. Paths are absolute
  to the build container (`/home/user/...`); `score_holdout.py` is the private copy that alone can
  read HAI 21.03.
- `dev-runs-hai-20.07.jsonl` — every development run (the agent's 7, then the two controls).
- `holdout-runs-hai-21.03.jsonl` — every held-out run: two reference checks, the candidate, two
  controls. Five lines; nothing was scored there twice.
