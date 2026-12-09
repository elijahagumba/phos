# E-0025 — result

Status: **development only.** HAI 23.05 is a seen corpus. Nothing here is a held-out score and no
number here may be quoted as a capability. The champion was not modified, no threshold moved, and
no parameter was tuned between arms.

## The one thing to take away

**The champion catches 36 of 52 on HAI 23.05 and 48 of 52 on HAIEnd, at the same alert budget, with
fewer false alerts: 73 alerts either way, quiet-operation alerts down from 33 to 17.** The gain is
not budget. It is 13 attack windows recovered for 1 lost.

The reason is **not** "controller-internal points", which is what the question assumed. HAIEnd is a
second recording of the same experiment that carries **two** families of columns, and the effect
belongs to the pair jointly, not to either alone.

## What the corpus actually contains

This was assumed wrong at declaration and corrected after the first arm had run, which is why every
arm below is listed with the signals it actually used.

| family | columns | what it is |
|---|---:|---|
| `DM-*` | 71 | process **measurements**: FT01, LIT01, PIT01, TIT01 and the rest, the tags HAI 23.05 records as `P1_*`/`P2_*`/`P3_*` |
| numbers with `-OUT` etc. | 154 | controller **logic**: block outputs such as `1001.2-OUT`, `1002.11-OUT1`. The DCS's own computed values. No process-facing recording contains these |

So HAIEnd is not "the controller's internals"; it is a **combined** recording, process and logic
together. The first `internal` arm used all 225 columns and therefore did not isolate logic at all.

## The arms

Frozen champion (`atlas-v1-consistency`), 8 alerts per 8-hour shift, caught = a kept alert falls
inside an attack. Fit on train files, scored on test files, never the reverse.

| arm | fit on | scored on | signals | live | caught | alerts | quiet |
|---|---|---|---:|---:|---:|---:|---:|
| **control** | `hai-train1..4` | `hai-test1,2` | 86 | 66 | **36/52** | 73 | 33 |
| **measurement** | `end-train1..4` | `end-test1,2` | 71 | 32 | **29/52** | 49 | 13 |
| **logic** | `end-train1..4` | `end-test1,2` | 154 | 35 | **32/52** | 53 | 11 |
| **combined** (declared as `internal`) | `end-train1..4` | `end-test1,2` | 225 | 67 | **48/52** | 73 | 17 |
| **union** (HAI + HAIEnd) | both | both | 311 | 133 | **45/52** | 80 | 32 |

The control row reproduces the published 36/52 exactly, so this machine reads the corpus the way
ADR 0104 did and the other rows are comparable to it.

## The finding, stated as precisely as it can be

**Neither family alone beats the champion.** Measurement-only reaches 29 and logic-only reaches 32,
both below the champion's 36. Yet together they reach 48.

That looked like an **interaction**, not a sum. If the two families carried independent evidence the
union of their catches would be at most their sum and we would expect roughly `29 + 32 − overlap`.
The measured union of their caught windows is 43. The jointly fitted detector finds 48, which is
more than either part or their union of windows can explain. **That arithmetic still stands; the
inferred mechanism does not.** A later restricted-ridge test (`PAIRS.md`) shows same-family
predictors alone reach 47/52 and cross-family predictors alone reach 36/52, so the joint fit is not
exploiting edges that exist only *between* the families. Read `PAIRS.md` before quoting the
between-families sentence that this paragraph originally ended with.

**Adding the process recording to the combined one makes it worse.** Union is 45, below 48, and it
spends more alerts (80 against 73). HAI and HAIEnd are two views of one process at the same
instants, so the union arm contains the same physical quantities twice under different names. The
loop model degrades on that redundancy. "More signals" is not "more evidence".

## Why the pair works: the combined recording adds constraints, not just columns

"An interaction" is a description, not an explanation. A direct measurement of the recording's
structure says why.

The champion's power comes from **redundancy**: a signal is checked against everything else, so it
is caught when its relationships break. Counting the effective dimensionality of each recording
(singular values of the standardised live columns, variance needed to reach 95%) gives:

| recording | live columns | effective dims | redundant constraints | ratio |
|---|---:|---:|---:|---:|
| HAI 23.05, process only | 66 | 24 | 42 | 2.75 |
| HAIEnd `DM-` only | 32 | 12 | 20 | 2.67 |
| HAIEnd logic only | 35 | 10 | 25 | 3.50 |
| **HAIEnd combined** | **67** | **15** | **52** | **4.47** |

Two facts follow, and they are the finding:

1. **The families are substantially redundant.** If the 32 measurements and 35 logic columns were
   independent the combined recording would need about 22 dimensions. It needs 15, so roughly seven
   are shared. This is why the union arm is *worse*: adding a second copy of a shared dimension
   gives the loop model more ways to fit noise without giving it a new constraint.
2. **Each family still contributes dimensions the other does not.** 15 is well above either 12 or
   10 alone. Those extra constraints are what a per-family fit cannot see, and they are why 29 and
   32 become 48 only when fitted together.

The detector is a constraint engine, so what matters to it is the number of *independent* constraints
available, not the number of signals subscribed. That predicts the pattern measured here exactly:
one recording with more independent constraints, even from fewer effective dimensions than the
process recording has, catches more. It also predicts that a plant whose measurements are each
already implied by its controller's computed values has nothing to gain from publishing both, which
is a testable claim about a real installation rather than about this corpus.

Note this was measured **after** the arms were scored, while investigating why the union arm failed.
It explains the result; it does not independently confirm it.

## Which attacks move

Of the champion's 16 misses, the combined arm recovers **13** and gives back **1** it used to catch.
Four remain. Measured per attack window, not by count alone:

| | caught of 52 |
|---|---:|
| control | 36 |
| combined, not caught by control | 13 |
| control, not caught by combined | 1 |
| still missed by both | 3 |

### The gain is concentrated in one scored file, and the concentration is forced

Almost all of it lands in `hai-test2.csv`:

| file | windows | control | combined | delta |
|---|---:|---:|---:|---:|
| `test1` | 14 | 13 | 12 | **-1** |
| `test2` | 38 | 23 | 36 | **+13** |

On `test1` the combined arm is one window *worse*. That looks alarming and is mostly a ceiling:
control already catches 13 of only 14 windows there, so at most one window could have been gained.
The file where the champion genuinely struggles is `test2`, 23 of 38, and that is where the gain
appears. A gain must come from somewhere, and the only file with headroom is the one it came from.

That is an explanation, not a robustness check. The two files differ in length (54,000 rows against
230,400) and in quiet-operation share, and a single 38-window file is a small sample for a 13-window
effect. `scripts/stress_haiend.py` tests this by resampling the fit and by varying the alert budget;
until that is run and reported, treat the size of the gain as provisional even though the direction
is consistent with the interaction measured above.


## The confound, and why the gain is not simply an easier recording

A second recording could be quieter, in which case any detector would score higher and the gain
would say nothing about evidence. The published `simple-minmax` opponent (Wolsing et al., ESORICS
2022) was run on all three recordings. It models no relations between signals at all.

| arm | simple-minmax | champion | champion's lead |
|---|---:|---:|---:|
| control (HAI 23.05) | 4/52 | 36/52 | 32 |
| combined (HAIEnd) | 6/52 | 48/52 | 42 |

HAIEnd *is* somewhat easier: the per-signal baseline gains 2 attacks on it. The champion gains 12,
and its lead over the baseline widens from 32 to 42. The improvement is therefore concentrated in
the part of the detector that models cross-signal relations, which is the part the claim is about.
This does not eliminate the confound; it bounds it. Two of the twelve attacks are attributable to
the recording being easier.

## What this contradicts in the record

`FINDINGS.md` section 6 reports, from a study whose code is not in this repository, that adding
HAIEnd points to the unchanged champion took **36/52 to 43/52**. That figure is **not reproduced**.
The union arm, which is the closest thing to "the unchanged champion plus HAIEnd", reaches **45**.
The combined arm reaches **48** but is a different construction: it drops the process-facing
recording and fits on HAIEnd's own two families.

So the earlier report was directionally right that HAIEnd carries most of the missing signal, and
wrong about the mechanism. It is not "the controller's internal settings close the blind spot". It is
that a recording which contains **a measurement and the controller's computed value for it, in one
joint fit**, lets the consistency model see a relation that neither part supports alone.

## What this does not show

- **Not held out.** HAI 23.05 is seen. This is a reproduction on a seen corpus.
- **Not generalisation.** HAIEnd exists for 23.05 alone. There is no second dataset where a
  combined-logic recording can be tested, so whether this transfers is untested.
- **Not deployment.** HAI is a testbed with published attacks. Nothing here is a real plant.
- **Four attacks remain invisible** to every arm at this budget. This experiment says nothing about
  whether they are recoverable from other evidence.
- **An arm was added after a result was seen.** The `measurement` and `logic` decomposition arms
  were defined after the first `internal` run showed 48/52, because that number was only
  interpretable once the two column families were separated. On a held-out corpus that ordering
  would invalidate the result. Here it is disclosed rather than hidden, and it is one more reason
  every number above is development only.

## What it changes about what to do next

The productive question was: which pairs of (measurement, controller-computed value) does the loop
model actually exploit? That follow-up has been run. **Cross-family bridges are not what carries
the gain** (same-family ridge 47/52, cross-family-only 36/52). See `PAIRS.md`. The sentence above
in "The finding, stated as precisely as it can be" that attributed the 48 to relationships *between*
the two families is superseded by that measurement; the arm table in this file is unchanged.

## Reproduce

```bash
uv run python scripts/measure_haiend_internal.py --arm control
uv run python scripts/measure_haiend_internal.py --arm measurement
uv run python scripts/measure_haiend_internal.py --arm logic
uv run python scripts/measure_haiend_internal.py --arm internal
uv run python scripts/measure_haiend_internal.py --arm union
uv run python scripts/measure_haiend_confound.py
uv run python scripts/measure_haiend_windows.py
```

Requires `data/hai-23.05` and `data/haiend-23.05`, obtainable with
`uv run python scripts/fetch_datasets.py hai-23.05 haiend-23.05 --yes`. Every file is verified
against the publisher's SHA-256 by that command.
