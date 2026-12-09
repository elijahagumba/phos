# 204 — The second test passed its own exam and still measured the wrong thing

**6 December 2026.**

Yesterday's note was about a test that tells a joint detector from a signal watcher. This is about
the one we built next, and it is a less flattering story.

## What we tried

The first test changes the plant's behaviour instantly. That makes it a good question — *can
anything see this?* — and a useless one for *how long does it take to notice?* Because the change
lands in one sample, delay is not a variable.

We wanted delay to be a variable, because the project already has a recorded tension nobody had
designed an experiment for: an engine that catches more of the slow classes could not hold its
detection delay down. So we built a second construction. Instead of jumping, the correlation
**ramps** from 0.20 to 0.75 over a declared number of samples, and the ramp gets longer as the
difficulty rises: twenty samples at the easy level, two hundred at the hardest. The idea was that a
slow change should be harder to place in time than a fast one.

Every reading stays exactly as it would be normally, at every single sample, including mid-ramp.
That part worked.

## What happened

**Every bar we declared before the run was met.** All four. The machinery recorded the verdict as
**kept**.

And the measurement says the family does the opposite of what it was built for:

| Level | Ramp length | Joint detector score |
|---|---:|---:|
| easy | 20 samples | 0.989 |
| moderate | 60 | 0.991 |
| hard | 120 | 0.997 |
| adversarial | 200 | **1.000** |

**A slower change was easier to catch, monotonically.** That is backwards.

## Why, and it is our mistake rather than a bug

We held the *finished* size of the change constant across levels so that only the speed would vary.
But we scored the detector over everything from the halfway point to the end of the series. A longer
ramp reaches the finished value later — and then holds it for the rest of the run. So the longer
ramp puts *more* fully-changed samples into the window we were scoring.

We had built two variables and thought we had built one. "How fast the change arrives" was tangled
with "how much of the series is fully changed", and the second one won.

## The bigger problem: three of our four bars could not fail

This is the part worth writing down.

- One bar compared a declared index against arithmetic on the same two declared numbers. It could
  only ever be zero.
- One bar checked that a quantity was positive — a quantity our own construction fixes at exactly
  the same value at every level. It could only fail if the generator were broken in a way the
  family's own guard already catches.
- One bar only asked whether each level was *detectable*. It was, at every level — and it was
  easiest to satisfy at the hardest level, for the wrong reason.

Only one bar was a real question: does a detector that watches single signals stay blind? It did,
at 0.448. That is the one thing this run establishes.

**And no bar measured delay at all.** The family's specification said in words that its statistic
was detection delay. Nothing computed it. A field in a specification that no bar tests is a
comment, and a bar that cannot fail is not evidence when it is met.

## What we did about it

We did **not** edit the verdict. The record says the bars were met, because they were, and the
system recorded what we asked it to. We wrote a separate record refusing the family as a delay
examination and stating the confound, and the family's own documentation now carries the refusal at
the top rather than burying it in a note.

The test suite now pins the *defect*: it asserts that a longer ramp scores higher. If someone later
removes the confound, that test fails and forces the record to be revisited rather than quietly
forgotten.

## The rule this bought

For every bar we declare, we now have to write down **what observation would miss it**. If the
author cannot describe the failure, it was never a bar.

That is a cheap rule and we did not have it this morning.

## What would make a real delay test

Three changes, and none of them optional:

1. **Measure delay and put a bar on it** — the first alert after the halfway point, minus the onset.
2. **Break the tangle** — either shorten the scored window to a fixed length, or hold the *slope*
   of the ramp constant instead of its endpoint.
3. **Bars that can fail** — at most one consistency check, and it does not get called a bar.

None of that is built. The refused family stays in the tree with its record beside it, because a
deleted mistake teaches nobody.

- The record: ADR 0490
- The declaration, committed before the run: `E-0022`
- The pilot report: [pilot-gradual-correlation.md](../eval_runs/agc-002/pilot-gradual-correlation.md)
- The family and its refusal: [`src/phos/evaluation/families/gradual_correlation.py`](../src/phos/evaluation/families/gradual_correlation.py)
- Yesterday's note: [easy to reads/203](203-the-first-test-that-can-tell-a-joint-detector-from-a-signal-watcher.md)
