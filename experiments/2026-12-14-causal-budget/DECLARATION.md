# Causal alert budget — what does the champion lose when it cannot see the rest of the shift?

Declared 11 December 2026, before any causal arm is scored. HAI 23.05 is a seen corpus.
Every number is development only. This declaration does not score an arm.

## The claim

A running threshold from the trailing eight hours, applied at the sample an event begins,
keeps at least 33 of the 52 attacks at no more than 73 alerts.

## What is measured

HAI 23.05 only, the file the plan gates. Fit the frozen champion on `hai-train1` through
`hai-train4`. Score `hai-test1` and `hai-test2`. An attack counts as caught when a kept
alert falls inside it. The loader and the champion score are
`scripts/measure_adaptive_spoof.py`. `src/phos/atlas/consistency.py` is not modified.
`events` and `budget_alerts` are called as they are. The causal rule is new code beside
them, not an edit of them.

The control is `budget_alerts` on the same events. It must reproduce **36 of 52**, 73
alerts, 33 quiet, before the causal arm is scored. If it does not, the causal arm is not
scored.

HAI 21.03 and HAI 22.04 are not scored here.

## The rule, fixed before the score

The champion's per-sample scores stay the batch scores. Only the keep-or-drop changes.
An alert is emitted or suppressed using events that have already begun. Nothing in the
rule reads an event that starts later.

On the attack-free training files, take every 8-hour shift that contains at least 8
events, and from each take its 8th-highest event score. The training prior is the median
of those values. If no training shift has 8 events, there is no prior, the arm is
`blocked`, and it is not scored.

On a test file, events are handled in onset order. At an event with onset time t and
score s:

- The trailing window is every event whose onset is in `[t - 28800 seconds, t)`.
- If that window holds at least 8 events, the threshold is its 8th-highest score.
- If it holds fewer, the threshold is the training prior.
- Emit the onset alert if `s` is at least that threshold and this shift has emitted fewer
  than 8 alerts so far. The shift is `(t - time of the first row) // 28800`, the same
  origin `budget_alerts` uses.
- A second alert, at the event's peak row and peak column, is considered when time reaches
  that peak. It is emitted only if the onset was emitted, the peak is in the same shift,
  the peak is at least `second_alert_min_separation` samples after the onset, and the
  shift still has fewer than 8 alerts. Its recorded score is the event score times 1e-3,
  the same factor `budget_alerts` uses. Peaks due at the same time as a new onset are
  decided first.

A shift never emits more than 8 alerts. Emitted alerts are not taken back.

## One core

Before NumPy is imported, `OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, `MKL_NUM_THREADS`,
`NUMEXPR_NUM_THREADS` and `VECLIB_MAXIMUM_THREADS` are set to 1.

`samples_per_second` is the number of test rows divided by the wall time of
`feature_scores` on those rows. `sample_to_alert_seconds` is the reciprocal: compute time
per sample on that batch score. The keep-or-drop adds no future event. This is not a
row-by-row streaming implementation, and the latency number does not pretend it is.
`resident_bytes` is the process peak resident set after the run. On macOS `ru_maxrss` is
already bytes.

## The prediction, written before looking

The causal arm catches **34 of 52**, at **68 alerts**.

One or two attacks that the retrospective budget kept, by preferring a later stronger
event over an earlier weaker one, fall out. The cap of 8 holds the alert count under 73.

## What would kill it

The control does not reproduce 36 of 52 at 73 alerts and 33 quiet. The causal arm is then
not scored.

The catch is below 33, or the alert count is above 73. Then the loss is the alert policy.
The numbers are left as they are.

## What this cannot show

HAI 23.05 is seen. Nothing here is held out. The per-sample score is still computed on the
whole file at once. The number that changes is which of those events are kept.
