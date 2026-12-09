# E-0026 — result

Status: **refuted** as an operator-facing standard output. Development only on both corpora.
Nothing here is held out. The champion was not modified.

## The one thing to take away

**A per-signal blind-spot map derived from the champion's fit is not ready to become a standard
output.** On HAI 23.05 it beats the two control rules on overall accuracy, but the cell that
matters for an operator — "I promise Atlas would see this" — is the largest cell and is wrong most
of the time (`promise_kept` 0.196). On HAIEnd 23.05 it loses to the magnitude-only rule outright
(0.346 against 0.445). Both kill criteria in the declaration fire.

## The numbers

Unit: one (attack window, departing signal) pair. Four cells, both directions counted. Controls
scored on the identical pairs.

| corpus | rule | seen | over_promised | under_promised | blind | accuracy | promise_kept |
|---|---|---:|---:|---:|---:|---:|---:|
| HAI 23.05 | **map** | 257 | **1056** | 59 | 826 | **0.493** | 0.196 |
| HAI 23.05 | noise | 267 | 1278 | 49 | 604 | 0.396 | 0.173 |
| HAI 23.05 | magnitude | 275 | 1438 | 41 | 444 | 0.327 | 0.161 |
| HAIEnd 23.05 | map | 554 | **1462** | 25 | 231 | 0.346 | 0.275 |
| HAIEnd 23.05 | noise | 550 | 1534 | 29 | 159 | 0.312 | 0.264 |
| HAIEnd 23.05 | **magnitude** | 479 | 1160 | 100 | 533 | **0.445** | 0.292 |

Champion rows in the same runs: HAI 36/52 (73 alerts, 33 quiet), HAIEnd 48/52 (73 alerts, 17 quiet).
Those reproduce the known figures; the map did not change them.

## What the declaration predicted, and what landed

1. `over_promised` would be the smallest cell. **Wrong.** It is the largest on both corpora.
2. `blind` would be the largest. **Wrong** once over_promised is counted; on HAIEnd blind is the
   smallest of the four.
3. The map would beat noise-only by a small margin. **Partly.** On HAI the lift is real (0.493
   against 0.396). On HAIEnd it is thin (0.346 against 0.312) and loses to magnitude.
4. `effective_partners` would be weakly related once the floor is known. Not decisive here; the
   kill criteria already decide the claim.
5. Attacks whose departing signals are mostly predicted invisible should be the ones the champion
   misses. `window_agreement` matched the champion's caught count on both corpora (36 and 48) and
   does not separate the misses usefully enough to salvage the operator claim.

## Kill criteria, applied

- **Map not better than magnitude-only.** Fires on HAIEnd (0.346 < 0.445). Survives on HAI alone.
- **Full map and noise-only agree on every cell.** Does not fire; the matrices differ.
- **`over_promised` is the largest cell.** Fires on both corpora.
- **`under_promised` exceeds `seen`.** Does not fire (59 < 257; 25 < 554).

Two of four kill criteria fire. The declaration said either of those two is enough: the floors are
wrong in the direction that matters, and on the richer recording the map is worse than asking
whether a reading moved one training spread.

## What is still true

The machinery is not the claim. Predict-before-score, both-direction confusion, and control rules
on identical pairs are the right shape for any later attempt. The HAI slice where `blind_ratio > 1`
collapses `over_promised` to 2 of 367 pairs in that band, which suggests a *high* floor is
informative even when a low floor is not. That is a narrower hypothesis, not this one, and it is
not confirmed: on HAIEnd the same band still over-promises (70 against 34 blind).

## What this cannot show

- Not held out. Both corpora are seen tier.
- Not a detection gain. The champion is untouched.
- Not generalisation. One testbed, one process, one edition pair.
- Not every blind spot. Pairwise consistency is blind by construction to coordinated two-signal
  moves; the partner count only partly reaches that case.

## Evidence

- Declaration: `experiments/2026-12-08-blind-spot/DECLARATION.md`
- Predictions filed before labels: `prediction-hai.json`, `prediction-haiend.json`
- Scores: `scored-hai.json`, `scored-haiend.json`
- Code: `src/phos/atlas/blind_spot.py`, `scripts/measure_blind_spot.py`
- Tests: `tests/atlas/test_blind_spot.py` (33 passed)
