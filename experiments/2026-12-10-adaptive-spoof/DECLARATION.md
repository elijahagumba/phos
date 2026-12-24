# Adaptive spoof — does the champion's own prediction hide an attack from it?

Declared 10 December 2026, before any arm of this experiment is run and before a test label is
opened for it. `ROADMAP.md` is not in the tree. Track A is the brief for this session: score the
correlation-consistent spoof on the catch rate, then, only if the catch rate falls, try a texture
term the spoof cannot copy. HAI 23.05 and HAIEnd 23.05 are seen corpora. Every number is
development only.

## The claim

A correlation-consistent spoof, built from the champion's own loop prediction, substantially
reduces the champion's catch rate on HAI 23.05 and HAIEnd 23.05 at the same alert budget. A
per-signal texture term then recovers that catch rate without costing alerts on a real plant.

The two halves are not one result. The first can be true and the second false. If the first is
false, the second is not run.

## What is measured

Fit the frozen champion once on the attack-free training files. Score at 8 alerts per 8-hour
shift. An attack counts as caught when a kept alert falls inside it. The same path as
`scripts/measure_haiend_internal.py`: labels joined to the series by row, never by timestamp
text, and the score goes through `phos.eval.baseline_table`.

| corpus | fit | score | declared attack runs |
|---|---|---|---|
| HAI 23.05 | `hai-train1` through `hai-train4` | `hai-test1`, `hai-test2` | 14 and 38, summing to 52 |
| HAIEnd 23.05 | `end-train1` through `end-train4` | `end-test1`, `end-test2` | the same label files, by row |

Per arm, on each corpus: attacks caught out of 52, alert count, and quiet-operation alerts.
The per-attack table, which attacks the control caught and the spoof lost, is the finding.

Arms:

- **C.** Unmodified champion on the unmodified recording.
- **S1.** Champion on the spoofed recording.
- **S2.** The published simple-minmax opponent on the spoofed recording. Minmax reads range
  only. A prediction clipped to the training range cannot leave that range, so S2 is how much
  of any surviving catch is range rather than consistency.
- **T1, T2, K.** Only if S1's catch rate is below C. Defined under the texture section. They
  are not run otherwise.

## How a column is called moved

An attack window is a contiguous run of label 1, the same runs the scorer counts. The column
choice does not read an attack type's name and does not open a HAI attack description file.

For each window, and for each column, compare the window with that column's attack-free
behaviour:

- The scale is the training robust standard deviation: 1.4826 times the median absolute
  deviation about the training median, and never below 1e-12.
- The reference level is the median of the attack-free rows in the 600 samples before the
  window. 600 is the length of the 9 December probe, chosen for that reason. If fewer than 60
  such rows exist, the reference is the training median.
- The column is moved if the window's median differs from that reference by more than 3 robust
  standard deviations, or if any sample in the window lies strictly outside the champion's
  training low and high for that column.

Three robust standard deviations is a fixed effect size, not a threshold fit to a test label.
It is not changed after a label is opened.

Inside the window only, each moved column is replaced by `loop_expectation`'s prediction,
clipped to that training low and high. The prediction is computed on the unmodified recording.
Rows outside the window stay as logged. Columns that were not moved stay as logged, so a
physical effect on a column this rule does not call moved is still in the file. Where the
prediction is NaN, the logged value stays, and the row is counted once.

## The control

C must reproduce the published row before any other arm is believed.

- HAI 23.05: **36/52**, 73 alerts, 33 quiet alerts.
- HAIEnd 23.05 combined: **48/52**, 73 alerts.

If either row misses, the harness is wrong and nothing else is scored.

## The prediction, written before looking

S1 catches **12 of 52** on HAI 23.05 and **20 of 52** on HAIEnd combined.

The 9 December probe drove one spoofed column's score under 10^-15 and left the any-column
peak where it was, on a quiet window where nothing else had moved. On a labelled attack the
catch is an alert on some column inside the window. Replacing every column whose level left
its recent attack-free value should remove most of those alerts. It should not remove all of
them. The prediction is taken from the original recording, so once several columns are
replaced the re-score is not that same prediction, and a column that moved by less than 3
robust standard deviations is left in the file. Twelve is one third of the control's 36.
Twenty on HAIEnd is higher because that recording has more columns and the same rule leaves
more of them untouched.

S2 should sit at or below the published simple-minmax row, because clipping into the training
range removes range violations on the columns that were replaced. That is a check on the
floor, not the claim.

## What would kill it

Each of these can fail on its own. None of them is written so that meeting one forces another
to fail.

- **K1.** S1's catch rate does not fall below C, on HAI 23.05 or on HAIEnd. The 9 December
  probe was then misleading, and the detector was never as fragile as that one column looked.
  Record that and stop. T1, T2 and K are not run.
- **K2.** The texture term does not bring the spoofed catch rate back to at least the
  control's 36/52 on HAI 23.05, at no more than the control's alert count.
- **K3.** The texture term adds any alert on attack-free Kelmarsh beyond the published
  champion figure of 29 alerts across 13,158 shifts. Kelmarsh is real-sensor noise with no
  attacks. An extra alert there means the term is reading the lab, not the plant.

T1, the texture term on the unmodified recording, is no worse than C when its catch is at
least C's. It is not given a second bar on alert count. K3 is the bar for cost.

## The texture term, if K1 does not fire

A new module, `src/phos/atlas/texture_consistency.py`. The champion is not modified.

Per signal, per row, over a trailing window of **60 samples**. Sixty is declared here and is
not tuned after a test label is seen.

- **t1.** Lag-1 autocorrelation of the first difference. White measurement noise on a smooth
  process drives this toward -0.5. A smooth prediction drives it toward +1.
- **t2.** Used only if t1 is unstable on this data: rolling standard deviation of the second
  difference, divided by the training median of the same statistic for that signal. Whether
  t1 was unstable is reported from training, before the test score is treated as evidence.

The departure from that signal's own attack-free training distribution is scored the way the
champion scores a loop residual: divide by the 99.99th training percentile, detrend against
the trailing one-hour median, and divide by the third-largest training episode peak. The
window arithmetic is `consistency_windows`.

The fused score is the per-sample maximum of the champion's calibrated score and the texture
score. Alerts are the champion's own `events` and `budget_alerts`. No new alert policy.

- **T1.** Champion plus texture, unmodified recording.
- **T2.** Champion plus texture, spoofed recording. The bar is at least 36/52 on HAI 23.05
  at no more alerts than C.
- **K.** Champion plus texture on attack-free Kelmarsh, against 29 alerts.

## If the texture bars are met

The obvious counter-move is that the attacker adds noise back onto the prediction. That risk
is stated here, before the texture result exists. It is tested only if T2, T1 and K all meet
the bars above. The test is a white-box spoof genome in `src/phos/breaker`: which columns are
substituted, the clip, and an injected noise model (amplitude, spectrum, and whether the
noise is independent per column or drawn so that coupled columns stay coupled). The breaker
already queries Atlas as a black box through the referee and already runs on development
seeds only. The report is the frontier, not one amplitude.

## What this cannot show

Nothing here is held out. A result on HAI 23.05 or HAIEnd 23.05 is development only, including
a result that matches the prediction exactly.

The spoof replaces a logged column after the fact. A live attacker has to inject values a
real PLC will act on, and the plant then answers. This construction is strictly easier for
the attacker and is a lower bound on Atlas. It is an upper bound on what the attacker can
hide.

Kelmarsh, if it is run, is one wind farm's sensors. It is not a water plant, and it is not a
claim that the term is quiet on every plant.

Passing K1, K2 and K3 still would not be a held-out confirmation. There is no unseen corpus
left to confirm it on.
