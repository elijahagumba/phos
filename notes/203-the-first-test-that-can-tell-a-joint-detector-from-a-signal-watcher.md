# 203 — The first test that can tell a joint detector from a signal watcher

**6 December 2026.**

Every strong number Atlas has was measured on a dataset where, while the trouble was happening, the
readings also went somewhere they normally do not. The tank level rose. The flow dropped. A detector
that watches one instrument at a time can see that, and does. So none of those numbers answers the
question Atlas's whole design rests on: *is modelling how the plant's signals move together worth
doing at all?*

You cannot answer that question with an attack. You answer it with a construction where the answer
is known. This one changes only the way the signals move together and leaves every single signal's
own behaviour exactly as it was.

## The idea in a picture

Eight readings. In the quiet part, they wobble partly together — when one goes up, the others tend
to go up a little, with a correlation of 0.20. In the second half, they move together much more:
0.75.

Here is the thing. In **both** halves, each individual reading is still the same: same average, same
spread, same bell shape. If you only ever look at one reading's history, the two halves are
indistinguishable. There is nothing to notice. The change is entirely in *how they move as a group*.

That is the cleanest possible examination of whether a detector is really looking at the plant or
just at the instruments.

## What happened when we ran it

We built the construction, then scored two honest references on it.

**A detector that watches signals one at a time** scored **0.43 to 0.50** — that is chance. As it
must be: its inputs are, by construction, unchanged.

**A detector that asks what the whole set of readings implies together** scored **0.99, 0.98, 0.95**
on the three easier levels.

On identical data. Same numbers. One is blind, the other is not.

The gap between them is 0.56, 0.51, 0.46 at the three levels. That is the first measurement in this
repository that isolates Atlas's actual thesis from everything else.

## What went wrong, and it is the interesting part

The hardest level **failed its bar**. Four seeds out of five cleared it; one scored 0.77 against a
declared 0.80 floor. So the level is refused as declared, and the record says so.

The cause is not the idea, it is the window. At the hardest level the change is small enough that you
must pool information across all eight signals to see it at all — and with a 64-sample window the
estimate is noisy enough to miss on one seed in five. The fix is a longer window, which is a new
declaration. The bar does not move. That is the rule and it was kept.

And a second thing went wrong, which mattered more.

**Our first "per-signal" detector was secretly a joint detector.** It took the *largest* deviation
across the eight readings. But "which reading deviated most" is a question about the whole set — it
counts how many signals moved at once, which is exactly the joint information we were trying to
isolate. It scored 0.33 to 0.49: not chance, so not a fair baseline. Used as-is, it would have made
the joint advantage look about 0.10 smaller than it is at the easier levels.

It was replaced with an average before the declared run. A benchmark whose "simple" baseline is
quietly sophisticated flatters every clever method it scores, and that is the error this programme
exists to catch. We caught it in ourselves first.

## A third thing, which is a real limitation

A Mahalanobis distance — the per-reading "how far is this from normal" measure — scores **below
chance** on this construction: 0.25. It gets the ranking backwards.

That is not a bug. When readings become *more* correlated, they become more redundant, so the whole
group sits *closer* to the learned centre than normal. A per-sample distance reads "more normal".
This is now recorded as a named blind spot on the family, and it means the frozen Mahalanobis row
cannot be defended with this test and must never be presented as if it could.

## What this does and does not show

**Shows:** the design is a usable examination at three of its four levels. A joint statistic sees it;
a per-signal one does not. That had never been demonstrated here.

**Does not show:** that Atlas passes. Atlas was not run. It does not show anything about a real plant
— the correlation moved because we moved it. And it does not show an attacker did anything: a plant
does not usually change its correlation structure because somebody attacked it. This tests the
statistical mechanism an attack could hide inside, not evidence that one did.

**Refused:** the hardest level, on one seed, against a bar fixed before the run.

- The record: ADR 0489
- The declaration, committed before the run: `E-0021`, for question Q-0012
- The pilot report: [pilot-correlation-break.md](../eval_runs/agc-002/pilot-correlation-break.md)
- The family: [`src/phos/evaluation/families/correlation_break.py`](../src/phos/evaluation/families/correlation_break.py)
- The references: [`src/phos/evaluation/baselines.py`](../src/phos/evaluation/baselines.py)
- The gap report this came out of: stage-i-capability-gap.md
