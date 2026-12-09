# E-0026 — a per-signal blind-spot map, scored in both directions

Declared 2026-12-08, before any test label was opened. `RESEARCH.md` item 3.

## The limitation

`atlas-v1-consistency` reports *that* a reading departed from what the rest of the plant implies.
It cannot say, ahead of time and without an attack corpus, **which departures it would be
incapable of reporting at all**. So an operator cannot ask "what is this plant blind to", and a
miss cannot be distinguished from a departure the detector was never able to see.

## The claim under test

**H1.** Each signal's blind spot is derivable from the champion's own fit, before any labelled
attack exists: the smallest departure that signal can show is a computable number, and signals
whose residual scale is wide or whose prediction rests on few partners have a wide blind spot.

**H2.** That number predicts what happens on labelled data, in both directions. A departure
predicted invisible that stays invisible is a **confirmed blind spot**, a correct prediction. A
departure predicted visible that Atlas misses is a **wrong prediction**. Neither direction may be
dropped: a map that only counted hits would be a map that promised nothing.

## What is measured

One fit per corpus on its four attack-free training files, then the map, then the map scored
against the two labelled test files. Two corpora, each in its own process because the HAIEnd
matrix is 1.5 GB and this machine has 16 GB shared with other work:

| corpus | fit on | scored on | signals | labels |
|---|---|---|---:|---|
| HAI 23.05 | `hai-train1..4` | `hai-test1,2` | 86 | `label-test1,2.csv` |
| HAIEnd 23.05 | `end-train1..4` | `end-test1,2` | 225 | same label files, byte-identical |

Unit of prediction is one **(attack window, signal)** pair. For every pair the map states one bit
before the score is computed: would this signal's own calibrated score reach `THRESHOLD` for the
departure actually present in that window. The four outcomes are then counted:

|  | Atlas saw it | Atlas did not |
|---|---|---|
| **predicted visible** | `seen` (correct) | `over_promised` (**wrong**) |
| **predicted invisible** | `under_promised` (**wrong**) | `blind` (**confirmed blind spot**, correct) |

A pair enters the count only if the signal actually departed, defined before looking as a move of
at least **0.5 training spreads** away from the median of the preceding hour. A signal that did
not move cannot confirm or refute a claim about seeing departures.

The champion's own budgeted result (8 alerts per 8-hour shift, an attack caught if a kept alert
falls inside it) is measured in the same run and reported beside the map, so the reader can see
what part of the map's accuracy is the detector's eyes and what part is the alert budget.

## The control that decides whether this was worth building

The map's floor is derived from the residual scale, and the residual scale is a noise level. It
may therefore be nothing but "noisy signals are blind" restated in a new unit. Three rules are
scored on the identical pairs, so the claim has to earn its place against the trivial one:

- **noise only**: floor is the residual scale, ignoring the calibration divisor and the range
  channel.
- **magnitude only**: floor is one training spread for every signal. "Anything that moves a
  standard deviation is visible."
- **full map**: the floor this module computes.

The map is only useful if it beats the noise-only rule on the same pairs, and if the partner
count separates the cells the floor gets wrong.

## Prediction, written before the labels are read

1. `over_promised` will be the smallest of the four cells on both corpora. The floor is derived
   from the same arithmetic that scores, so where it says visible, visible is nearly structural.
2. `blind` will be the largest cell. Most signals in an attack window do not move, and among the
   ones that move, most move less than their floor.
3. **The map will beat the noise-only rule by a small margin, not a large one.** This is the
   prediction I expect to be least comfortable: the divisor and the range channel are refinements
   of the residual scale, and I expect them to move the confusion matrix by a few percent, not to
   reorganise it. If the full map and the noise-only rule land within a couple of pairs of each
   other, the honest reading is that the map restates which signals are noisy.
4. `effective_partners` will be **weakly** related to the outcome once the floor is known. Where
   it earns its place is a different case: pairs predicted visible, in which Atlas nevertheless
   did not speak, should carry a lower partner count than pairs it did speak on. A prediction
   resting on one partner is the case where a departure can be absorbed by moving both.
5. Attacks whose departing signals are mostly predicted invisible should be the attacks the
   champion misses. I expect that association to be visible but not clean, because the budget
   drops events that the signal-level map counted as seen.

## What would kill it

- **The map is not better than the magnitude-only rule.** Then the derived floor carries no
  information a person could not get by asking whether a reading moved a standard deviation, and
  the module is engineering at best.
- **The full map and the noise-only rule agree on every cell.** Then the divisor, the range
  channel and the partner count add nothing, and the map is the residual scale with extra words.
- **`over_promised` is the largest cell**, or close to it. Then the floors are wrong in the
  direction that matters: the map promises sight and Atlas is blind, and no operator should use it.
- **`under_promised` exceeds `seen`.** Then the own-baseline departure the map measures is the
  wrong observable, and the map is describing a blind spot that does not exist while missing the
  one that does.

## What this cannot show, whatever it finds

- **Not held out.** Both corpora are seen tier. Every number is **development only**.
- **Not a capability.** A correct map means Atlas knows its own limits better. It does not mean
  Atlas detects more. Nothing here changes the champion.
- **Not generalisation.** HAI and HAIEnd are one testbed, one process, one edition pair. A map
  built on a plant with different instrumentation is untested.
- **Not every blind spot.** The map covers departures that move one signal at a time. A departure
  that moves two signals consistently is invisible to a pairwise-consistency model by construction
  and is only partly reachable through the partner count.
- The `.05`/`.95` shape of any near-boundary result is not resolvable at 52 attacks and ~86
  signals; a difference of one or two pairs is not a difference.

## Corpus tiers, from `FINDINGS.md` section 8

- `data/hai-23.05` — validation tier, seen. Development use only.
- `data/haiend-23.05` — seen by proxy, recorded. Development use only.
- No held-out corpus is opened, generated or referenced.
