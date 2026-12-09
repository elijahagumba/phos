# A Reproduction Attempt on Three Simple Industrial Intrusion Detectors

## Abstract

We attempted to reproduce the HAI results published for three simple industrial intrusion
detectors: MinMax, Steadytime and Histogram, from Wolsing et al., ESORICS 2022. We built an
independent reimplementation from the published description, then obtained and ran the authors'
own released code on the same corpus.

The two implementations agree **alert for alert**. On HAI 20.07 the authors' `ipal-iids` 1.5.4 and
our reimplementation produce identical alert timestamps, with zero rows alerting on one side only.
We therefore consider our reimplementation verified, and we publish it as a checked baseline.

Neither implementation reproduces the published table. For MinMax the detection rate is close
(33 of 38 attack windows, 86.8%, against a published 86.0%), while every other figure differs by
one to three orders of magnitude: 811 false alert runs against a published 7, and a precision of
0.068 against a published 0.87. For Steadytime and Histogram even the detection rate differs, at
18.4% against a published 28.0%.

We do not conclude that the published figures are wrong. We cannot, because we were unable to
establish which version of HAI the published table describes, and we have circumstantial evidence
that it is not the version we had. What we can report precisely is that the comparison could not
be made, and the four specific obstacles that stopped us. Three of them are properties of the
artefacts rather than of the method, and all four are avoidable in future work.

---

## 1. Why attempt this

Simple detectors matter to this field out of proportion to their sophistication. They are the
baseline against which complex detectors justify themselves, so a reported figure for MinMax on
HAI constrains every later claim of improvement on that corpus. We needed these three detectors as
opponents for our own work, and our own rule is that a published method is usable as an opponent
only when one of three things is true: it has been run with the authors' public code, its alerts
agree with that code on the same input, or its numbers match the paper's table on the paper's
corpus.

We set out to satisfy the third condition. We satisfied the second instead, and this report is an
account of the difference.

Nothing here is a criticism of the original work. The SIMPLE paper is useful, its detectors are
well specified, its code is released, and the fact that we could run that code at all puts it
ahead of most of the field. The obstacles below are the ordinary friction of reproduction, which
is worth documenting precisely because it is ordinary.

## 2. What was attempted

**Detectors.** MinMax (one learned bound per feature), Steadytime (rate of change) and Histogram
(binned value frequency, window 100). Features above a discrete cutoff of 10 distinct training
values are ignored by Steadytime and Histogram; MinMax applies a doubled range to them.

**Corpus.** HAI 20.07, four files, 59 state features. The scored test set is the concatenation of
`test1` and `test2`: 444,600 rows containing 38 labelled attack windows.

**Implementations.** Two.

1. `phos.eval.simple_iids`, written from the published description without reference to the
   authors' source, with hand worked unit tests pinning the published rules.
2. The authors' released stack, cloned at fixed commits and not modified:

| Package | Version | Commit |
|---|---|---|
| `ipal-iids` (`ipal_ids_framework`) | 1.5.4 | `0d71866b777deb13bd2ee038d5058c2425ec4568` |
| `ipal-evaluate` (`ipal_evaluate`) | 1.3.2 | `fd247acb4ea12892f4a849c00070b2ceacc29415` |
| `ipal-transcriber` | 1.4.4 | `18fe5fba589d33c7c61fcc0b0fe11a33ff32bd52` |
| `ipal_datasets` | — | `2fae8546757f82b4840a492cf6351d28f3727e60` |

**Configuration.** Every one of the 59 state features, threshold 1.0, discrete cutoff 10, empty
preprocessors, `trainon` 1.0, the default Any combiner. `--retrain` on `test1` only; `test2` loaded
the saved model. Steadytime with `adjust` true, Histogram with window 100. No threshold was moved
and no sensor was dropped.

## 3. Results

### 3.1 The two implementations agree

The authors' MinMax and ours produce **identical alert timestamps** on HAI 20.07. Zero rows alert
on one side only. The same holds for Steadytime and Histogram, which both alert on the same 36,656
rows in both implementations.

This is the positive result in this report. An independent reimplementation built from prose, and
the authors' own code, converge exactly on the same corpus. The published rules are specified
well enough to be rebuilt from the paper, which is not true of every method in this literature.

### 3.2 Neither agrees with the published table

The authors' MinMax, both test files concatenated, 38 attack windows, 444,600 rows:

| | Authors' code | Published table |
|---|---|---|
| Attack windows detected | 33 of 38 (86.8%) | 86.0% |
| True alert runs (TPA) | 255 | 73 |
| False alert runs (FPA) | **811** | **7** |
| Penalty | **159,460** | **496** |
| Precision | **0.068** | **0.87** |
| Recall | 0.666 | 0.38 |
| F1 | 0.124 | 0.53 |
| Accuracy | 0.628 | 0.98 |

Our reimplementation returns the same figures, as section 3.1 implies. For the other two
detectors the divergence reaches the headline number:

| | Both implementations | Published table |
|---|---|---|
| Steadytime, windows detected | 7 of 38 (18.4%) | 28.0% |
| Histogram, windows detected | 7 of 38 (18.4%) | 28.0% |
| Steadytime and Histogram, precision | 0.018 | 0.86 |

171,141 of 444,600 rows raise an alert under MinMax. Of those, 147,135 come from a single feature,
`P1_PCV02Z`, whose benign range in the fitted model is 11.9797 to 12.2391, a span of 0.1297. It was
not dropped by the discrete cutoff. Ten features have a learned range of exactly zero.

Per file, MinMax gives `test1` 242 true and 811 false alert runs with 23 of 28 windows detected,
and `test2` 13 true and 0 false with 10 of 10 detected. The concatenated figures equal the sum of
the per file figures, so no alert run was merged across the file boundary.

## 4. What we ruled out

Two plausible explanations are eliminated by direct test.

**Alarm extension is not the gap.** The IPAL stack can post process alerts with
`ipal-extend-alarms`. None of the four output files contains an `adjust` field, so that tool would
rewrite nothing. The divergence is present before any extension step.

**Training contamination is not the gap.** The training input is the concatenation of both
training files, and `train2` contains 776 rows labelled as attack. The IDS emitted a warning that
it expects benign data only and trained on them anyway. We then fitted on `attack == 0` rows only
and compared: MinMax produces **identical alerts** either way. Those 776 rows do not move a single
alert.

## 5. What we could not rule out

Four obstacles remain, in descending order of how likely we think each is to explain the gap.

**5.1 The corpus version, which we consider the leading explanation.** The authors' own HAI
converter, `ipal_datasets` `HAI/transcribe.py`, splits on commas and enumerates `test1` to `test5`
and `train1` to `train3`. That is the file layout of HAI 21.03. It also carries a 50 entry attack
point catalogue as metadata. HAI 20.07 as published is semicolon separated and has four files. We
changed only what the files forced: the separator, and the four files that exist, in the order
`test1`, `test2`, `train1`, `train2`. We kept their gap fill and their state column selection
(`columns[1:-4]`) untouched.

The reasonable reading is that the released converter was written for a different HAI release than
the one we scored, and therefore that the published HAI table may describe that other release. The
published table we compared against does not state a version. We were unable to establish from the
public record which release it describes, so we are explicitly **not** claiming that the published
figures fail to reproduce on their own corpus. We are reporting that we could not identify their
corpus well enough to try.

**5.2 Metric identity.** `ipal-evaluate` exited with status 1 and the message `Please install
eTaPR` before writing any report, because `metrics/tapr.py` calls `sys.exit` and the evaluator does
not catch it. The figures in section 3.2 come from that same package's point and alarm metric
classes applied to the `ipal-iids` output with `timed_dataset` set: confusion matrix, precision,
recall, F1, TPA, FPA, penalty and detected scenarios. Those are the quantities the published table
names. They are **not** eTaPR scores. If the published row is eTaPR based, our columns and theirs
are different quantities that share a label.

**5.3 Attack window accounting.** Our test score used the 38 windows marked in the `attack` column
of the two test files. `train2` contains two further attack windows, of 386 and 388 seconds, which
we did not score, since training files are not test files. We did not quote the 21.03 attack point
names as 20.07 labels. A published denominator other than 38 would move every rate.

**5.4 Timestamp handling.** Timestamps were parsed as naive local time in the machine zone, which
was BST, UTC+1. No inter sample gap exceeds one second in this corpus, so the converter's gap fill
never fired, and we do not think this affects the result. We record it because it is the kind of
detail that silently invalidates a comparison.

## 6. What this does and does not establish

**Established.** MinMax, Steadytime and Histogram can be rebuilt from the published description to
alert for alert agreement with the authors' released code on HAI 20.07. A reimplementation with
that property is a legitimate baseline, and we treat ours as checked on that basis rather than on
the basis of matching the table.

**Not established.** Whether the published HAI table reproduces. We did not test that, because we
could not identify the corpus release it describes. Readers should not cite this report as evidence
against the SIMPLE paper's figures.

**Also not established.** Anything about any other detector. Our own engine was not run in this
comparison, and the detection rates above are not offered as a performance claim about anything.

## 7. What would have made this straightforward

Each of these costs an author very little and would have saved us a week.

1. **Pin the dataset release in the results table**, by name and version, beside each row. "HAI" is
   not a corpus; HAI 20.07, 21.03, 22.04 and 23.05 differ in file layout, separator, feature count
   and attack catalogue.
2. **State the metric definition beside the number**, and whether point adjustment or a
   range based metric such as eTaPR was applied. A precision of 0.87 and a precision of 0.068 can
   both be honest descriptions of the same alert list under different conventions.
3. **Make an optional metric dependency optional.** A package that calls `sys.exit` on a missing
   import, inside a library function, converts a reproduction attempt into a debugging session.
4. **Ship the converter for the release the paper used**, or enumerate files by glob rather than by
   a hard coded list that encodes one release's layout.

## 8. A note on evaluation convention

This report is not a metric paper, and we make no claim to novelty on the point below. It bears on
how the figures above should be read.

The divergence that matters most in section 3.2 is not the detection rate, which nearly agrees for
MinMax. It is precision, 0.068 against 0.87, and false alert runs, 811 against 7. Those are the
quantities an operator would feel, and they are the quantities most sensitive to evaluation
convention.

Kim et al. (AAAI 2022) show that the point adjustment protocol, widely used in time series anomaly
detection, inflates scores so far that random anomaly scores can appear state of the art and an
untrained model scores comparably to published methods. Subsequent work has formalised the result.
A field whose headline numbers are computed under that protocol cannot easily tell a real
improvement from an artefact of the protocol, and a reproduction attempt like ours cannot tell a
disagreement about a detector from a disagreement about a metric.

Our own practice, adopted before this work and stated here only so our figures can be read
consistently, is to score within a fixed operator alert budget: eight alerts per eight hour shift,
with an attack counted as caught when a kept alert falls inside its window. The budget is chosen to
sit inside the operator load figures in the process industry's alarm management standards rather
than being set by us, and we are in the course of verifying those figures against the standards
themselves rather than against a secondary summary. We offer it as a convention that makes a number
mean something to a control room, not as a contribution of this report.

## 9. Limitations

This is a single corpus, single release, single configuration reproduction attempt, carried out by
one person. We ran the authors' code with their defaults and one forced change to the converter. We
did not contact the authors before publishing this; we should have, and we will. If the version
question has an answer we missed, this report is the wrong shape and we will say so and correct it.

The figures here describe HAI 20.07 only. HAI 20.07 is a development tier corpus in our own work,
which means we have looked at it repeatedly and no result on it is held out.

## 10. Reproducibility

Every figure in this report is produced by code in a public repository, and the configuration above
is complete enough to re run. The two implementations, the exact commits, the parameters and the
converter change are all stated in section 2. The HAI corpus is published by its authors under
CC BY SA 4.0 and we redistribute none of it.

We would rather be corrected than cited. If you can reproduce the published table, we would like to
know what we did wrong.

## References

Wolsing, K., Thiemt, L., Sloun, C. van, Wagner, E., Wehrle, K., Henze, M. *Can Industrial Intrusion
Detection Be SIMPLE?* ESORICS 2022, LNCS 13556, pp. 574 to 594.
https://doi.org/10.1007/978-3-031-17143-7_28

Wolsing, K., Wagner, E., Saillard, A., Henze, M. *IPAL: Breaking up Silos of Protocol dependent and
Domain specific Industrial Intrusion Detection Systems.* arXiv:2111.03438.

Kim, S., Choi, K., Choi, H.-S., Lee, B., Yoon, S. *Towards a Rigorous Evaluation of Time series
Anomaly Detection.* AAAI 2022. https://ojs.aaai.org/index.php/AAAI/article/view/20680

Shin, H.-K., Lee, W., Yun, J.-H., Kim, H. *HAI 1.0: HIL based Augmented ICS Security Dataset.*
The HAI dataset, https://github.com/icsdataset/hai

EEMUA Publication 191, *Alarm Systems: A Guide to Design, Management and Procurement.*
IEC 62682, *Management of alarm systems for the process industries.*
