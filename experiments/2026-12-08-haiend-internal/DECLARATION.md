# E-0025 — does the controller's internal state close the champion's biggest blind spot?

Declared 2026-12-08, before any of the three arms was run.

## Why this, now

`RESEARCH.md` item 1 is the top-ranked question and has been blocked for a year on a fetch that
never ran: HAIEnd 23.05, the boiler DCS's own internal logic tag values recorded during the same
experiment as HAI 23.05. Both corpora are now on disk and every file matched its registered
SHA-256. `FINDINGS.md` section 6 carries a **reported, not reproduced** claim from a study whose
code is not in this repository: adding HAIEnd points to the unchanged champion took 36/52 to
43/52. This experiment is the reproduction attempt, plus the arm that study did not report.

## The claim under test

**H1.** The champion's misses on HAI 23.05 are substantially recoverable from the controller's own
internal settings, which its process telemetry does not contain.

This is a *structural* claim, not a tuning claim. If it holds, the champion's blindness is a
missing-instrument problem and the fix is which points you subscribe to. If it fails, the earlier
report was an artefact of a corpus that only exists for one edition and the blind spot is
somewhere else.

## What is measured

One fit per arm, then one scored row per arm, at the frozen budget of 8 alerts per 8-hour shift.
An attack counts as caught if a kept alert falls inside it. Same grouping, same windows, same
`budget_alerts`, same scorer for all three.

| arm | fit on | scored on | what it answers |
|---|---|---|---|
| **C** control | `hai-train1..4` | `hai-test1,2` | does this machine still reproduce 36/52? |
| **A** internal only | `end-train1..4` | `end-test1,2` | can internal points alone see what process points miss? |
| **B** union | both, joined by row | `hai-test*` + `end-test*` | the reported claim: does adding internal points move 36/52? |

Arm C is not optional. Without it, an arm-B gain could be a difference in how this machine reads
the corpus rather than in the evidence added, and the whole comparison would be unfalsifiable.

HAIEnd and HAI 23.05 have **identical row counts** in all four train files and both test files, and
the two directories ship the **same label files** (identical SHA-256), so the two recordings are the
same experiment. They share **no column names**. The join is therefore by row index within a file,
checked by requiring equal row counts, never by parsing timestamp text.

## Prediction

Arm A catches **more than 36 and fewer than 52**. The 6-of-8 controller-internal attacks the record
names should fall inside arm A's alerts, and the process-side attacks should largely not. Arm B lands
at or near **43**, and its extra alerts land inside attacks rather than on quiet operation.

I expect arm A to have a **worse** quiet-operation rate than arm C. A controller's internal
registers toggle on their own schedule, so a detector fitted across them has more legitimate
structure to mistake for a departure. If arm A reaches the same catch count only by alerting far more
often, that is not the capability the claim describes.

## What would kill it

- **Arm C not reproducing 36/52.** Then this machine reads the corpus differently from ADR 0104 and
  no comparison between A, B and C is admissible. Stop; report the mismatch; change nothing.
- **Arm A at or below 36, with arm B also at or below 36.** Then internal points do not carry the
  signal the report claims on this corpus and `FINDINGS.md` section 6 is wrong as written.
- **Arm B above 36 only by spending far more alerts**, e.g. catching 43 while its quiet-operation
  alert count exceeds arm C's by more than the number of extra attacks caught. Then the gain is
  budget, not insight, and the claim is refuted under the project's own rule that a detector
  catching more by alerting more has not earned the comparison.

## What this cannot show, whatever it finds

- **It is not held-out.** HAI 23.05 has been scored once before by this champion and is labelled
  seen in `FINDINGS.md` section 1. This is a reproduction on a seen corpus, and every number below
  is **development only**. It cannot be quoted as a capability result.
- **It is not generalisation.** HAIEnd exists for 23.05 alone. A gain here cannot be tested on a
  second dataset, which is exactly why `RESEARCH.md` item 1 says the outcome is the difference
  between a tuning result and a structural one rather than a detector.
- **It says nothing about a real plant.** HAI is a testbed with published attacks.

## Corpus tiers (as recorded in `FINDINGS.md` section 8)

- `data/hai-23.05` — validation tier, seen. Development use only.
- `data/haiend-23.05` — seen by proxy, recorded. Development use only.
- No held-out corpus is opened, generated or referenced by this experiment.
