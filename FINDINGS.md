# What PHOS actually knows

Everything below was measured. Each entry gives the claim, the evidence, a status, and where the
evidence lives. Failures and dead ends are here on the same footing as successes, because they cost
the same to learn and they are the reason the next experiment is worth running.

**Status means:**

- **Held-out confirmed** — scored once on data no detector had seen, after the method was frozen.
- **Development only** — measured on data used to build it. Diagnosis, not proof.
- **Refuted** — tried, measured, did not work. Do not run it again without a new reason.
- **Reported** — stated by a session whose code is not in this repository yet. Not reproduced here.

Read the status before quoting the number. A development number is not a capability.

---

## 1. The champion, and what it is

`atlas-v1-consistency` in `src/phos/atlas/consistency.py` is the baseline every new idea is measured
against. **Do not modify it.**

It is a cross-signal consistency detector. For each signal it learns what the other signals imply
that signal should be, and alerts when a reading disagrees with everything around it. It is not a
per-signal outlier detector and it is not a joint distance.

Scoring rule for every number in this section: **8 alerts per 8-hour shift**, and an attack counts
as caught if a kept alert falls inside it.

| Corpus | Champion | Best simple baseline | Exposure |
|---|---:|---:|---|
| HAI 20.07 | 37/38 | 32/38 | development, tuned against |
| HAI 21.03 | **42/50** | 36/50 | held out once, now seen |
| HAI 22.04 | **53/58** | 10/58 | scored once, now seen |
| HAI 23.05 | **36/52** | 6/52 | scored once, now seen |
| BATADAL | 5/5 | 3/5 | scored once, now seen |

Strictly higher than the best checked opponent on five of five. Above every one of 500 random-alert
draws on four of five; BATADAL fails that check only because an 8-hour shift of hourly data holds 8
rows and the budget cannot bind.

Evidence: `eval_runs/v1/a2-status.json`, `eval_runs/v1/consistency-identity-hai.json`.
Reproduce: `uv run python scripts/reproduce_v1.py`.

**The baselines it beat are weak, and that matters.** See limit L1.

---

## 2. Atlas: what worked

**Cross-signal consistency beats per-signal magnitude by a wide margin.** The numbers above. The
earlier joint Mahalanobis model, which was Atlas's original stance, *lost* to a simple min-max
detector on both later HAI editions: 5/58 against 10/58, and 5/52 against 6/52, grouped. Grouping
did not reverse either loss. Status: **held-out confirmed** for consistency, **refuted** for joint
Mahalanobis as the HAI detector. Evidence: ADR 0102, ADR 0104, ADR 0116.

**Cross-signal consistency also beats four classical multivariate baselines on the seen 23.05
arms.** PCA Q-statistic, windowed Mahalanobis, Isolation Forest and k-NN distance, run at
documented defaults through the same catch rule: on HAI 23.05 the champion's **36/52** beats
**20 / 18 / 4 / 14**; on HAIEnd combined **48/52** beats **20 / 11 / 3 / 10**. Several baselines
spent more test alerts than the champion and still lost. Status: **development only**. Deep
detectors remain uncompared (L1). Evidence: `experiments/2026-12-08-modern-baselines/RESULTS.md`.

**The command path sees attacks telemetry cannot.** On a simulated plant (ICSSim), scored once on
held-out runs, adding command-level attribution took attacks caught from **49 of 120 to 87 of 120**
inside the same alert budget, with benign alerts unchanged at 6 of 40. Reconnaissance went from
**0 of 20 to 20 of 20**, which is the honest heart of the result: reconnaissance never moves the
plant, so no telemetry-only detector can ever see it, however it is tuned. The gain is attribution,
a station behaving in a way training never saw. An attacker working from the operator's own console
defeats it. Status: **held-out confirmed, simulated plant**. Evidence: ADR 0276, ADR 0297.

**Command attribution splits into two shapes that must never be pooled.** A **known station**, a
SCADA poller or operator HMI that sends a new function, is how commissioning and intrusion come to
look identical. The lead rate on that shape is **0 of 16**, confirmed against ADR 0034. That number
stays. An **unknown master**, a device that has never commanded this target now writing, is not how
a plant engineering station works and it contradicts maintenance (ADR 0027). Pooling the two gives a
meaningless average, and retuning templates so that known-link maintenance loses in order to reach
an aggregate target is forbidden. Classify the issuer from the learned command graph, never from the
attack type's name: a `ROGUE_COMMAND` sent by `scada` is a known station.

> The unknown-master rate is **not recorded here**, because the figure that circulated for it cited
> ADR 0037, and no ADR 0037 exists in the history tree. Do not quote a number for that shape until
> one is measured and written down. This is the failure mode `CLAUDE.md` warns about: a figure that
> lives in a skill file or a summary rather than in a measurement.

Status: **held-out confirmed** for the 0 of 16. Evidence: ADR 0014, ADR 0027, ADR 0034.

**Order beats magnitude for slow setpoint walks.** A 720-step walk that stays inside the band every
signal has already shown is invisible to any per-sample value check: on the walk corpus, every one
of the nine walks lay inside the range training had recorded. A statistic that reads *how many
samples in a row a commanded setpoint has been moving* caught **all nine walks**, against the
champion's 8 of 9. The learned threshold was one sample, because one legitimate setpoint write is
the longest run three attack-free runs ever produced. Status: **development only**. Evidence:
ADR 0418, `scripts/lane_sequential_walk.py`.

**The zero false alerts that came with it are structural, not earned, and the record says so.** In
this generator a legitimate setpoint event is a single write, so its run length is 1 and a strict
`> 1` threshold excludes it by construction. On a real plant, where an operator ramps a setpoint
over several samples, that run would exceed 1 and the column would speak. Its false-alert behaviour
is therefore **untested**, and the 0 may not be quoted as a false-alert result. The same record
notes that the companion count of 2331 out-of-range samples was close to guaranteed by construction
too, because the walk spans a band wider than three normal runs ever visited.

> This result was recorded in the project as **"refused"**. The detection half was not a failure:
> two of its declared bars were written so that only one could ever be met, so that part of the
> verdict was fixed before the command ran. The capability is real and the label was an artefact of
> the form. The structural caveat above is a separate and genuine limit. See section 7.

**Atlas has run on a real plant's telemetry, held out, and most of its alerts were explained.** On
Kelmarsh, a real wind farm, trained on 2018 and scored once on the held-back 2023-2024 SCADA across
six turbines: **29 alerts, 23 of them explained by the turbines' own status logs**, leaving 6
unexplained across 13,158 shifts. The development half (2019-2022) had given 74 alerts, 57
explained, a closely similar share (0.79 against 0.77). There were no attacks in this data, so this
measures nuisance load and explanation coverage, not detection. Status: **held-out confirmed**, real
plant, no adversary. Evidence: ADR 0178, ADR 0165, ADR 0166.

**Exoneration closes an alert with a citation.** Atlas fetches the work order and closes its own
alert, and an attack-caused alert is never permitted to close that way. The expensive thing in a
plant is investigation hours spent on a maintenance crew. Status: **development only**, synthetic
harness. Evidence: ADR 0069, ADR 0150, ADR 0153.

**The declared-law page behaves exactly as specified.** Eight invariants declared in advance, all
eight met at zero violations across thirteen runs, thirty-nine inlets and fifty-two pages. No score,
no probability and no severity reaches the page; a finding is a sentence naming the law that broke.
Status: **development only**. Evidence: ADR 0336.

> **And it has never caught anything.** Every one of the thirty-nine pages is empty, because the
> plant never broke a declared law. The page is shown to behave. It is not shown to speak when it
> should. It does not need more invariants, it needs a corpus that breaks a law.

**A law can be derived from the controller program rather than hand-copied.** The derivation read
four constants out of the PLC source with file and line citations, and they agreed with the hand
copy. Status: **development only**, and the lane was **refused** twice on its guard bars (ADR 0371,
ADR 0383), the second time because three of the seven bars could not have come out any other way.
The derived rule stands as a candidate. Evidence: ADR 0370, ADR 0371, ADR 0382, ADR 0383.

**Transport-level packet handling is bounded and refuses rather than throws.** Byte, flow, reorder
and segment caps at declared values; a refusal is a returned value with one of six named reasons;
an overlapping segment refuses the flow instead of picking a winner. Status: **held-out confirmed**
as an engineering property, fuzzed. Not a detection result. Evidence: ADR 0345, ADR 0346.

**An emulated attack and its benign twin disagree in the way predicted in advance.** Two GRFICS
captures, analysed once, agreement tell visible as declared. Status: **development only**,
explicitly not a detection result and no rate may be quoted from it. Evidence: ADR 0407, ADR 0408.

---

## 3. Atlas: what did not work

**VAR(1) dynamics on HAI.** Window recall 1.00 but **14,071 false positives per normal hour**
against the frozen Mahalanobis row's 646.58. Far louder, not better. Status: **refuted**. Do not
retune lag, threshold or shrinkage to chase it. Evidence: ADR 0064.

**Ranking the Atlas operator queue.** Three severities the engine already carries were scored
against the true alerts: largest joint distance, strongest calibrated probability, and how many
signals departed. `magnitude` ranked the six true alerts at positions 187, 204, 255, 320, 348 and
359 out of 424, putting **0 in the top 48**. It ranks towards the noise. `weight` is a 424-way
constant. Status: **refuted**. Nothing the engine carries orders this queue usefully. Evidence:
ADR 0068.

**The plant map.** Six attempts, four synthetic confirmations, then a declared gate on real HAI: no
gain, and three attacks lost. Status: **refuted** on real data. It survives as a research line with
synthetic results reported as synthetic. No claim may say it improves detection on real industrial
data. Evidence: ADR 0143.

**Breadth, running tallies and bending predictions.** Build brief E's three remaining lanes. Breadth
caught 15 of 32 against the champion's 16. A running tally caught more but arrived later. A bending
prediction got quieter and caught less. Status: **refuted**. The brief closed without the stronger
engine it was opened for. Evidence: ADR 0286, ADR 0288, ADR 0296, ADR 0297.

**Two queue and lead ideas, both scored once on held-back seeds, both short of their bar.** A
familiarity-based queue ordering tied the champion at 20/20 on seeds 97601-97620 and the bar
required strictly higher, so it was not kept (ADR 0233). A trusted-station lead rule led in **0 of
20** hostile runs, with `insufficient_evidence` the narrative lead on all twenty, though it raised
no false alarms at all (0.00 per authorised run, ADR 0255). Status: **held-out confirmed
negatives**. Both bars stand as written; neither was reworded.

**A per-sample walk column.** Missed the same single walk the champion missed, because a full valve
error lands exactly on the threshold after a divisor taken from three training peaks. Status:
**refuted** as specified; superseded by the order statistic in section 2. Evidence: ADR 0315.

**Mahalanobis on a pure correlation change.** When the marginals are held fixed and only the
dependence between signals moves, a per-sample Mahalanobis distance scores **AUC 0.251** on a
correlation increase, which is below chance. Raising a correlation shortens the distance. Status:
**development only**, and decisive about the mechanism. Evidence: ADR 0489, limit L2.

**A per-signal blind-spot map as a standard operator output.** Declared before any label was
opened, predicted on the champion's fit alone, then scored both ways against two control rules on
identical (attack, signal) pairs. On HAI 23.05 the map beats noise-only and magnitude-only on
overall accuracy (0.493 against 0.396 and 0.327), but `over_promised` is the largest cell and
`promise_kept` is 0.196: when the map says Atlas would see a departure, Atlas usually does not.
On HAIEnd 23.05 the map loses to magnitude-only (0.346 against 0.445) and again over-promises.
Two kill criteria from the declaration fire. Status: **refuted** as a standard output.
Development only. The predict-before-score machinery and the both-direction confusion stay as
experiment shape; a narrower claim about high floors alone is open and unconfirmed. Evidence:
`experiments/2026-12-08-blind-spot/RESULTS.md`.

---

## 4. Sentiel: where it stands

Sentiel is behind Atlas and its central problem is diagnosed rather than fixed.

**The public ruler.** CERT r3.1 insider threat, 6B identity aggregation, 48 alerts: precision
**0.104** (5 true, 43 false), recall 0.5. A precision-policy variant scored **0.083**, a loss.
Status: **held-out confirmed** as the ruler. Evidence: ADR 0032.

**The failure is an aggregation ceiling, not a missing corpus.** The score sums a bounded term per
speaking feature, so a window in which *k* features spoke scores at most *k*. Anything moving fewer
than **14 of the 34 features at once** cannot reach the cut, whatever its magnitude. Status:
**development only**, and it is the most useful thing known about Sentiel. Evidence: ADR 0076,
limit L6.

**No single feature leads the queue.** Autopsy of the top 48: no stem led every true positive with
zero false positives. `removable_device_connects` led **13 false positives and 0 true positives**.
Status: **development only**. Evidence: ADR 0065.

**The episode unit carries no temporal information.** Reshuffling each entity's own scores across
their own days, holding the calendar and the score distribution and destroying only the order,
reproduces the result. Neither the person-day nor the episode is the right object, and for the same
reason: both rank on a maximum. Status: **development only**, and a strong negative. Evidence:
ADR 0072, ADR 0076, limits L7 and L8.

**Peer-group insider detection.** Retired rather than weakened: no corpus contains a labelled
peer-relative case. Status: **refuted for want of data**. Evidence: ADR 0022, ADR 0023, ADR 0060.

**Declared-new-destination as a ranker.** Scored once on CERT r4.2: surfaced **21** distinct
labelled insiders against 6B's **59**, below its own chance null of **35.3**, and its 21 were a
strict subset of 6B's 59. Worse than not ranking at all, and it finds nobody 6B misses. Status:
**held-out confirmed negative**. Evidence: ADR 0272.

**A declared register can be built without labelled insiders.** Destination features are non-zero on
both releases. Hosts and machines stay unnamed because the directory has no column for them. Not a
detection result. Status: **held-out confirmed** as a register property. Evidence: ADR 0262.

---

## 5. The limits, and what would lift them

These are the boundary of what PHOS can claim. Each one is a measurement or a recorded absence, not
a caveat. The third column is the list of what PHOS needs from the world.

| | Limit | Why | What would lift it |
|---|---|---|---|
| **L1** | On HAI 23.05 the four deep baselines catch fewer attacks than the champion | Classical opponents remain 20 / 18 / 4 / 14 against 36/52 (`experiments/2026-12-08-modern-baselines/RESULTS.md`). USAD, TranAD, GDN and the Anomaly Transformer catch 9, 6, 13 and 9 of 52 at the same 8-per-shift keep. Development only. Section 17. The ESORICS 2022 rules remain verified copies (ADR 0089, ADR 0090) | A held-out corpus, or a plant where one of them beats 36/52 at that budget |
| **L2** | No corpus establishes the joint-modelling advantage | Every corpus whose abnormal periods are labelled also moves the readings' own ranges, so a per-signal detector could have done it | A corpus, or a construction, where the marginals hold and only the dependence moves. Partly built: ADR 0489 |
| **L3** | Cannot tell an attacker from legitimate maintenance without work-order evidence | Both leave the same evidence on the wire and in the process. Only priors separate them | A CMMS export aligned to a capture |
| **L4** | Cannot claim operational usefulness from synthetic data | It is our model, our adversary and our maintenance practice. A system cannot be validated against its own assumptions | Real plant data, or an operator running it |
| **L5** | Cannot claim cross-plant generalisation | Different column names are not a protocol. HAI to BATADAL stays refused | A second real plant with declared physical roles |
| **L6** | Sentiel cannot surface anything moving fewer than 14 of 34 features at once | The bounded per-feature sum caps a *k*-feature window at *k* | An aggregation whose per-feature contribution is not capped. Opened, never built: ADR 0084 |
| **L7** | Sentiel cannot say *which* host or recipient, only how many | The features are counts | Entity-valued features, which the corpus supports |
| **L8** | Cannot claim the episode unit groups one story | Order-destroying shuffles reproduce the result | A unit that is not a maximum over days |
| **L9** | Cannot read a plant that does not speak Modbus/TCP | Modbus is the only working dissector. S7comm transport is built; its application layer is not attempted | One capture per protocol. Eight protocol lanes have reserved record numbers and no code |
| **L10** | Cannot check a mass balance anywhere in the ICSSim family | Of thirteen tags, exactly one is a flow, and it is the outlet | A plant that publishes an inlet flow |
| **L11** | Cannot *derive* a physics law the way a code law is derived | Every statement of this plant's physics lives in ground truth Atlas may not read, and the role file states no physical relation | A plant that declares its own physics |
| **L12** | Cannot rank the Atlas operator queue | Section 3 | A severity the engine does not currently carry |
| **L13** | No labelled public command corpus exists | Searched and recorded, not assumed | A published ICS capture with labelled command writes and a declared master/station map |
| **L14** | No attack on a real plant has ever been detected, and nothing runs live | Real plant and testbed telemetry *has* been scored: HAI, BATADAL and the Kelmarsh wind farm. But HAI and BATADAL are testbeds whose attacks are published and now seen, Kelmarsh contains no attack at all, and no capture from a working plant under attack exists. One simulated plant, Modbus only, no partner capture, no deployment | A plant that will share a capture, ideally with an incident in it |

---

## 6. Reported in the first-principles study, and what the reproduction found

From a first-principles study of the champion's misses dated **8 December 2026**. The code and
declaration are in an `atlas-first-principles-lab` bundle that is **not in this repository**. The
items below were **development stage and reported**, not reproduced in-repo. `RESEARCH.md` item 1
was to change that, and on 8 December 2026 it partly did: see "Reproduced" below.

- **15 of the champion's 16 misses on HAI 23.05 produced no alert at all.** The failure is
  blindness, not crowding out by the alert budget. The misses cluster in the cooling loop (**7 of
  7 missed**), controller-internal-setting attacks (**6 of 8**) and stealthy flow-valve attacks.
- **A one-step-ahead model on each signal's own recent history, fused with the champion by taking
  the maximum calibrated score: 43/52 on HAI 23.05** (development) and **54/58 on HAI 22.04** (held
  out, no losses). Same budget. The extra alerts all landed inside attacks. Not reproduced here.
- **Adding HAIEnd controller-internal points to the unchanged champion: 43/52 on 23.05.**
  Development only. **Not reproduced**: the union arm reaches 45/52, and a different construction
  reaches 48/52 under a mechanism this bullet names wrongly. See below.
- **Points constant throughout training that then change: 29 of 30 break episodes fall inside
  attacks**, mostly the controller's own diagnostic flags. Development only.
- **Everything combined: 49/52 with 28 false alerts, against the champion's 36/52 with 33.**
  Development only. Not reproduced here.
- **The two remaining misses, A213 and A234, look physically legitimate in the logged data.**
  Working hypothesis: undetectable from process data alone without authorisation evidence.

### Reproduced, 8 December 2026: HAIEnd carries a large gain, but not for the reason recorded

HAIEnd 23.05 and HAI 23.05 were fetched this day and every file verified against the publisher's
SHA-256. The fetch had never run, and `scripts/fetch_datasets.py` could not run it. It can now.
Evidence: `experiments/2026-12-08-haiend-internal/`, `scripts/measure_haiend_internal.py`.
Status: **development only**, HAI 23.05 is a seen corpus.

| arm | data | caught | alerts | quiet alerts |
|---|---|---:|---:|---:|
| control | HAI 23.05 | **36/52** | 73 | 33 |
| process measurements only | HAIEnd `DM-` (71 cols) | 29/52 | 49 | 13 |
| controller logic only | HAIEnd non-`DM-` (154 cols) | 32/52 | 53 | 11 |
| both HAIEnd families | all 225 cols | **48/52** | 73 | 17 |
| HAI + HAIEnd union | 311 cols | 45/52 | 80 | 32 |

The control arm reproduces the published 36/52 exactly, so this machine reads the corpus the way
ADR 0104 did.

**HAIEnd is a combined recording, not "controller-internal points".** It carries two families of
column. Neither family beats the champion alone: 29 and 32 against 36. Together they reach 48 at
the *identical* alert volume of 73, with quiet-operation alerts halved from 33 to 17.

**Of the champion's 16 misses, the combined arm recovers 13 and gives back 1.** Three remain.

**Corrected, same day: the catch mechanism is within-family, not cross-family.** A follow-up
refit kept the combined live set and calibration but restricted the ridge predictors. Same-family
only (measurements predict measurements, logic predicts logic) catches **47/52**. Cross-family
only catches **36/52**, the process-champion count. Of 22 firing signals, 18 have no cross-family
partner in their top coefficients, and there are 0 affine copies across families in training.
Evidence: `experiments/2026-12-08-haiend-internal/PAIRS.md`. Development only.

So the earlier sentence that the joint fit "sees relationships that exist only between a process
measurement and a controller block output" is **withdrawn**. The 29 / 32 / 48 pattern means
adding the logic family adds many within-logic consistency checks (and some within-measurement
ones) under a shared live set and calibration. Fitting either family alone is a smaller plant.
Throwing away cross-family edges barely hurts; keeping only those edges throws the gain away.

**The recording's geometry is still a constraint count.** Effective dimensionality of the
standardised live columns at 95% variance:

| recording | live columns | effective dims | redundant constraints |
|---|---:|---:|---:|
| HAI 23.05, process only | 66 | 24 | 42 |
| HAIEnd `DM-` measurements | 32 | 12 | 20 |
| HAIEnd controller logic | 35 | 10 | 25 |
| **HAIEnd combined** | **67** | **15** | **52** |

The families share dimensions (15 against a naive 22), which still explains why the union arm is
worse. That table describes the recording. It does not name the edges the detector uses; the
restricted-ridge arms do.

**The gain is concentrated in one scored file, and the concentration is mostly a ceiling.** On
`test1` the combined arm is one window worse (12 against 13); on `test2` it gains 13 (36 against
23). Control already catches 13 of test1's 14 windows, so at most one could have been gained there
and the file with headroom is the only place an effect could appear. That is an explanation, not a
robustness check, and a single 38-window file is a small sample for a 13-window effect. Treat the
size of the gain as provisional.

**"More signals" is not "more evidence".** The union arm adds the process recording to the combined
one and gets *worse*: 45 against 48, spending more alerts. The dimensionality measurement above says
why: HAI and HAIEnd are two views of one process at the same instants, so the union adds shared
dimensions rather than independent constraints.



**The recording is somewhat easier, and that is measured rather than assumed.** The published
`simple-minmax` opponent gains 2 attacks on HAIEnd (4 to 6) while the champion gains 12 (36 to 48),
so the champion's lead over a per-signal baseline widens from 32 to 42. Two of the twelve are
attributable to the recording; the rest is cross-signal evidence.

**What the earlier study got right and wrong.** Right that HAIEnd carries most of the missing
signal. Wrong that it is the controller's internal settings closing the blind spot, and wrong about
the number: 43 is not reproduced, 45 is, and the 48 comes from dropping the process recording
rather than adding to it.

**Not shown:** held-out confirmation (HAI 23.05 is seen); generalisation (HAIEnd exists for one
edition only); anything about a real plant. A named (measurement, logic) law was the hoped-for
transferable object; the restricted-ridge result is why this gain does not produce one.


---

## 7. What the method did to the science

This is a finding about PHOS itself, and it is the reason the operating instructions were rewritten
on 8 December 2026.

**A genuine capability was recorded as a refusal.** The order statistic of section 2 caught all nine
walks with zero false alerts. Its declaration carried two bars that could not both be met, so the
verdict was determined before the command ran. Recorded: refused. Evidence: ADR 0418.

**A family that measures the wrong thing was recorded as kept.** Four declared bars, all four met,
verdict `kept`, and a `failures` field in the same record refusing the family. A bar whose author
cannot describe what would miss it was not a bar. Evidence: ADR 0490, limit L34 of the old register.

**The declaration machinery was almost never used.** 2,499 lines of record code and 2,089 lines of
tests produced **8 experiments and 6 questions**, and exactly **2 of 356 records** ever carried the
verdict field it existed to compute.

**Numbers were allocated for work that was never done.** **19 of 356 records are empty reserved
placeholders**, including eight protocol lanes with a declared record, a judged record, and no code.

**Two experiments are declared and have never been scored.** ADR 0316, the joint command vector, is
the oldest. ADR 0452, the sequential walk fix, is the other. A declared-and-unrun experiment is the
one state a record system exists to make visible, and it stayed visible for a year without being
settled.

**The literature engine read 114 papers.** 9,882 lines of code and 4,601 lines of tests catalogued
15,263 sources, acquired **114 full texts**, and recorded **1 finding**.

None of this was dishonest. Every piece was reasonable when it was added. The aggregate effect was
that passing the process became the measurable output, and the process could be passed without Atlas
or Sentiel learning to see anything new.

---

## 8. Which data is still usable, and what the 17 November sweep cost

**This section decides whether your next held-out score is worth anything. Read it before
declaring one.**

On 17 November 2026 something read **14,985 files** across every checkout under `~/dev` in a
four-minute window, skipping every dot-directory and writing nothing. The cause was never
identified: a backup, a sync client, an index or an agent with filesystem access would all look
identical. The counts come from access times and are a floor, not a total.

What it cost, and what remains:

| Corpus | State |
|---|---|
| `phos-icssim-heldout` | **Spent** twice over: scored by lane 1, then 180 of its 220 files read in the sweep. Not unseen, not reopened |
| `daypsci-v1-heldout` | **Not unseen.** 6 of 9 text files read; the three captures were not |
| `fdia-synthetic-microgrid-heldout` | **Not unseen.** 3 of 3 read |
| HAI 21.03 / 22.04 / 23.05, BATADAL | Validation corpora, already seen by the champion. 40 of their files were read in the sweep as well |
| `phos-icssim-heldout2` … `heldout5` | Declared in records, **never generated**. They are names, not data, so they are not tainted and not available either |
| The synthetic plants, `phos-icssim-dev` … `dev5`, HAI 20.07, batch distillation, Data4Cyber | Development tier. Iterate freely |
| ICS-Flow, AIT-LDS, SWaT, WADI, Labshock | **Never use.** Licences forbid it |
| GRFICSv3 | Allowed, GPL-3.0, research use permitted by email and credit requested. Run as a separate testbed; never copy its code in |

So **PHOS currently has no unseen corpus to confirm anything on.** A genuine held-out score needs a
new corpus generated now, with its development and held-back split committed before a single file is
opened. Nothing in git shows the swept bytes reached a later commit, and nothing shows they did not:
a read into a chat leaves no trace in the repository, and that limit is permanent.

The reserved corpora now live in an encrypted disk image outside the repository, which is why
`CLAUDE.md` says never to mount it. Six entry points built around reserved corpora raise before
they open a path, and `tests/referee/test_red_corpus_quarantine.py` keeps it that way. Evidence:
ADR 0460, ADR 0461, ADR 0464.

### What is actually on disk, measured 8 December 2026

The table above is about tiers. This is about bytes, and the two disagree in a way that will waste
your time if you do not know it. In `data/` on this machine:

| Corpus | On disk? | Fetcher says | Why |
|---|---|---|---|
| `hai-20.07` | **yes**, 107 MB | `skip`, `registered-not-fetched` | Development tier. Present and usable |
| `hai-23.05` | **yes**, 704 MB | named fetch, verified | Fetched 8 December 2026 through the media route; every file matched its registered SHA-256 |
| `haiend-23.05` | **yes**, 1.0 GB | named fetch, verified | Same day and same verification. This is the corpus `RESEARCH.md` item 1 needed |
| `hai-21.03`, `hai-22.04` | **no** | `skip`, `on-disk` | The status records 5 October 2025, when they *were* on disk. They were moved to the encrypted image afterwards and the status was never updated. **Fetchable by name now**, verified the same way |
| `batadal` | **no** | **`fetch`**, 4.0 MB | Fetchable right now |
| `hai` (prepared 21.03 subset) | **no** | **`fetch`**, 35.1 MB | Fetchable right now |
| `kelmarsh`, `daypsci-v1`, `data4cyber`, `fdia-synthetic-microgrid`, `phos-icssim-dev` … `dev5`, `dev4-walk`, `grfics-dev`, `batch-distillation`, `cert-insider-threat`, `dtu-lab`, `tu-wien-pilot-factory` | **yes**, 9.6 GB in total | — | Development tier, present |

**`scripts/fetch_datasets.py` cannot get the three missing HAI editions or HAIEnd, and that is
deliberate rather than broken.** Only the statuses `integrated`, `fetched` and `labels-only` are
ever downloaded. The HAI editions sit at `on-disk`, outside that set, precisely so that `--all`
does not fetch the registered raw URL, **which is still Git LFS pointer text** rather than data. A
fetcher that downloaded 130-byte pointers and wrote a manifest calling them a corpus would be worse
than one that refuses.

The route that did work, recorded in the registry's own note for `hai-22.04` and **not retested
since 5 October 2025**: `git-lfs` is not installed on this machine, and the publisher's LFS batch
API returned **403 because the repository had exceeded its LFS budget**, so the payloads were read
from `media.githubusercontent.com` at commit `2a814ceb`. A `HEAD` returned the registered size and
an etag equal to the LFS oid, and each payload's sha256 equalled that oid, which is how they were
verified. Anyone re-obtaining them should expect to do the same and should check the oid, not just
the size.

**What this costs the top research question.** `RESEARCH.md` item 1 asks whether controller-internal
settings close the champion's largest blind spot. It needs `haiend-23.05`, which the README
describes as the boiler DCS internal logic tag values recorded during the same experiment as
HAI 23.05. That is **1.0 GB that has never been downloaded once**, plus HAI 23.05 itself at 657 MB
to compare against. So the highest-value question in this repository is blocked on about 1.7 GB of
public CC-BY-SA data behind a Git LFS budget error, not on anything scientific.

Free disk when this was measured: **11 GB of 228 GB, 94% full**, with roughly 3 GB sitting in stale
agent worktrees under `.claude/worktrees/` and 5 GB more in abandoned side checkouts. Clear some
before fetching anything.

**Worktrees have no corpus payloads.** `data/` in a fresh worktree carries `roles.toml` and nothing
else, because the payloads are gitignored and live only in the main checkout. Symlink the one
development corpus you need and no others. There is deliberately no tool that links them all: the
script that used to do that linked held-back halves and reserved corpora too, which is part of how
the 17 November problem became possible.

## 9. Prior art the law programme is positioned against

This section is a literature position, not a measurement. It was written on 9 December 2026, before
any loop-law arm was scored, so a later write-up cannot claim as new a result this literature
already published. Titles and the numbers below were checked against the papers or their publisher
pages that day. None of these methods has been run in this repository.

The family mines relations among process measurements, or invariants taken from a design document.
PHOS had not engaged with it. The only differentiation worth stating, and only as a hypothesis
until an experiment scores it, is the one `cb2523b` left open: the controller's own command
against the setpoint it was given, tested as a closed-loop law rather than as another affine
column. The invariant papers do not do that, and the restricted-ridge result says the affine
version of it contributes nothing.

- Giraldo, Urbina, Cárdenas, Valente, Faisal, Ruths, Tippenhauer, Sandberg, and Candell. *A Survey
  of Physics-Based Attack Detection in Cyber-Physical Systems.* ACM Computing Surveys 51(4), 2018.
  The map of the space: a monitor predicts the physical state and alerts on the residual. The
  survey's own conclusion is that evaluations in the field are not comparable.
- Feng, Palleti, Mathur, and Chana. *A Systematic Framework to Generate Invariants for Anomaly
  Detection in Industrial Control Systems.* NDSS 2019. Generates invariant rules from operational
  logs by predicate mining. On SWaT the mined rules beat the 38 design invariants the engineers
  had written, and beat a residual-error model. This is derivation from telemetry, already
  published.
- Adepu and Mathur. *Using Process Invariants to Detect Cyber Attacks on a Water Treatment
  System.* IFIP SEC 2016. A tank mass balance on SWaT. In five modes, all 30 attacks with bias
  above 4 mm were detected. At 3 mm the same invariant caught 40% of the 8-second pulses and 10%
  of the 13-second pulses, and below 3 mm it caught none. Strong on a gross bias, weak on a small
  one. That split is the paper's, not a gloss.
- Zhu, Ding, Jiang, and Yang. *Anomaly detection using invariant rules in Industrial Control
  Systems.* Control Engineering Practice 154, 106164, 2025 (doi 10.1016/j.conengprac.2024.106164).
  Unsupervised association-rule mining of sensor predicates. Closest published work to deriving a
  relation from telemetry without a design document. Evaluated on SWaT and WADI, which this
  repository does not use.
- Cho and colleagues. *Attack-Level Failure Analysis of Invariant-Rule-Based Anomaly Detection in
  Industrial Control Systems.* Mathematics 2026, doi 10.3390/math14112016. On SWaT, a reproduced
  rule-only detector catches 16 of 36 attacks at a window-recall threshold of 0.05 and 13 of 36
  at 0.4. A substantial subset of the attacks is uncovered. That uncovered subset is the
  interesting one, and the paper already measured it on SWaT.
- Abshari, Shi, Fu, Sridhar, and Du. *InvarLLM.* arXiv:2411.10918. An LLM reads the plant
  documentation and proposes invariants, which are then checked against logs. Extraction from
  documents, not from the controller's internal state.
- Erba and Tippenhauer. *No Need to Know Physics.* arXiv:2012.03586. The counter-argument: several
  published process detectors do not survive a sensor spoof built to keep the statistic they
  actually use inside its normal range. A law claim that has not been shown to break under that
  construction has not answered this paper. The catch rate of this champion under that
  construction is section 11. Development only. It does not answer the paper for a law.
- Kim, Choi, Choi, Lee, and Yoon. *Towards a Rigorous Evaluation of Time-Series Anomaly
  Detection.* AAAI 2022. Point-adjusted F1 lets an untrained score look like a result. PHOS
  reached the same conclusion on its own numbers. The diagnosis is not a PHOS finding. What this
  repository can defend is the replacement it already uses: 8 alerts per 8-hour shift, and a
  catch only when a kept alert falls inside the attack.

## 10. A documented loop law does not catch what the champion misses

**Refuted on this plant. Development only: HAI 23.05 is seen, and there is no held-out corpus.**
Scored 9 December 2026. The HAI manual does name the loops, so the programme was allowed to run.
The command path it names for the cooling loop is not in the attack-free recording, and a detector
built from that path catches nothing.

The cooling triple is `P1_PP04SP`, `P1_PP04`, `P1_TIT03` (manual v4.0, May 2023, Figure 8 and the
points table). Figure 8 is an activation switch on tank temperature, then a saturation to 0–100,
then the pump command. There is no gain block on the figure. On the four training files, 896,400
finite rows, the setpoint sits between 27.05 and 27.98 °C (standard deviation 0.30) while the
command runs from 0 to 45. Their correlation is −0.04. The identity the figure draws, command
equal to the setpoint inside the saturation, holds within 1 unit on 0.50% of those rows. The
command is exactly 0 on 16.3% of rows and below 1 on 18.7%. The tank temperature is at or above
the setpoint on 51.7% of rows, so a threshold at the setpoint is not stuck on. The fitted gate
is a fixed band from 25 to 29 °C, active on 76.4% of rows, and inside that band the command is
still not a function of the setpoint (correlation −0.09). A free-gain version of the same gate,
allowed because the table's units differ, has mean absolute error 13.72 against 14.31 for
predicting the median command. Active-region correlation is −0.09. The pre-registered fit bar
required correlation at least 0.8 and error at most half the median error. It failed. The same
fitter recovers a planted copy of the figure with error under 0.5, so the miss is the recording,
not the fitter.

Scored once, at 8 alerts per 8-hour shift, through the champion's own alert path. The champion
reproduced **36/52**, 73 alerts, 33 quiet. The loop law caught **0/52**, with 0 alerts. All 7
cooling attacks (A209, A210, A211, A212, A213, A223, A234) are among the champion's 16 misses,
and the law misses them too. The highest calibrated score inside those windows is 0.61, on A234.
The threshold is 1. The law's catches are empty, which is a subset of the champion's. It is not
a second view of the same attacks. It is silence. The two kill criteria that fire are the ones
declared for this case: the catches are not disjoint, and the cooling attacks stay invisible.

The other documented loops do not rescue it. Four boiler loops (P1-PC, P1-LC, P1-FC, P1-TC) name
setpoints `B2016`, `B3004`, `B3005`, and `B4022`, and none of those columns is in the 23.05 file.
They were not scored, and no `x1001*` / `x1002*` / `x1003*` column was substituted for them. The
two loops whose points are in the file also fail on attack-free data, before any test label.
P2-SC says turbine speed is held at `P2_AutoSD`. On training the speed is 746 to 967 and the
setpoint is 101 to 129, correlation 0.10, mean absolute error 787 against 18.5 for predicting the
median speed. P3-LC's level band is 30 to 70 percent. `P3_LIT01` on this file runs from 7,969 to
19,757, so the band contains 0 of 896,400 training rows. On HAI 20.07 the same band contains
95.0% of normal rows and the level is in percent, so the 23.05 column has left the manual's unit.
Both were scored once anyway: **0/52** each, 0 alerts. A failed bar's score is not evidence of a
law. It is evidence the law is not in the recording.

A correlation-consistent spoof does not open the other half of the gate. On the first 10 minutes
of `hai-test1`, which contain no labelled attack, `P1_PP04` was replaced by the champion's own
prediction of that column, clipped to the training range. The champion's peak score on that
column fell from 0.70 to under 10^-15. The cooling law's absolute error, divided by the
training 0.9999 quantile of that error, peaked at 0.60 before the spoof and 0.55 after. Both
sit inside the training tail. The full alert path, which also detrends, was not re-run on the
spoof. On the real attacks that path peaked at 0.61 and raised no alert. The alert-budget catch
rate of the same kind of spoof, on the labelled attacks, is section 11.

On a synthetic plant built so the command really does equal the setpoint inside a
temperature band, the same spoof keeps the logged triple inside the law (error 0) and keeps the
logged temperature correlated with a neighbour at 0.9996, against 0.99998 in normal rows. The law
sees the spoof only when it is given the true temperature, which the attacker did not log: mean
absolute error 33.3 against 0 on normal rows. That is a property of a plant constructed to obey
the figure, and it requires a measurement the attack did not replace. It is not a result about
HAI, and it does not start a later act.

The programme stops here. Acts II through V were gated on a disjoint catch or on this spoof being
visible to the law on the plant. Neither happened. Deriving a law from telemetry was not run.

Full write-ups: `experiments/2026-12-09-cooling-loop/RESULTS.md`,
`experiments/2026-12-09-documented-loops/RESULTS.md`,
`experiments/2026-12-09-consistent-spoof/RESULTS.md`.

## 11. A consistent spoof barely moves the catch rate, and a roughness term does not earn its alerts

**Refuted as a substantial cut, and refuted as a recovery at the same alert count. Development
only.** HAI 23.05 and HAIEnd 23.05 are seen. Kelmarsh here is the development half, 2018 training
and 2019-2022 scoring. Nothing in this section is held out.

Scored 10 December 2026, at 8 alerts per 8-hour shift. The control reproduced the published rows
before any other arm was trusted: HAI **36/52**, 73 alerts, 33 quiet; HAIEnd **48/52**, 73 alerts,
17 quiet.

The spoof replaces, inside each labelled attack only, the columns whose level actually moved.
The replacement is the champion's own prediction of that column, clipped to the training range.
Columns were chosen from the data, not from the attack's name. On HAI the catch falls from
**36/52 to 33/52** (72 alerts, 35 quiet). On HAIEnd it falls from **48/52 to 47/52** (73 alerts,
19 quiet). The prediction written before the labels were opened was 12/52 and 20/52. A range-only
detector on the same spoofed recordings catches **1/52** and **4/52**, so the catches that remain
are not range violations.

On HAI the spoof removes four attacks the champion had caught (`hai-test1` 05 and 08, `hai-test2`
17 and 32) and the budget then catches one the champion had missed (`hai-test2` 29). Three of
those four stay hidden after a per-signal roughness term is added. The term, the lag-1
autocorrelation of each signal's first difference over a declared 60-sample window, fused by
taking the larger score at each sample, reaches **40/52** on the spoofed HAI recording at **78
alerts**. The bar was 36/52 at no more than 73 alerts. On the unmodified recording the same term
catches **37/52** at 78 alerts and 37 quiet, against 73 and 33. On Kelmarsh 2019-2022 it raises
the champion's **74** alerts to **92**. The held-back 2023-2024 score of 29 was not reopened.
2016 and 2017 are not on disk; the published development row trains on 2018, which is what this
arm did, and the champion's 74 matches section 2.

The noise follow-up was not run. Both kill bars on the term fired: the spoofed catch was not
recovered at the control's alert count, and the term adds alerts on a real plant.

The spoof edits the log after the fact. A live attacker has to inject values a PLC will act on.
This construction is easier for the attacker than that.

Full write-up: `experiments/2026-12-10-adaptive-spoof/RESULTS.md`. Where those 72 alerts sit
is section 13.

## 12. Where the evidence lives

- `eval_runs/` — every measurement, by corpus and lane.
- `experiments/` — one folder per experiment: its declaration, its code, its result.
- `src/phos/atlas/consistency.py` — the frozen champion. Do not modify.
- `scripts/reproduce_v1.py` — one command, rebuilds and checks the published records.
- The 356 original decision records, in full. They were removed from the working tree on
  8 December 2026 and remain in git history: in the lab at tag `pre-reset-2026-12-main`, and
  in the public repository at the last export before that date. Nothing was erased, including
  every one summarised above.

## 13. After the spoof, half the surviving catches are the budget reordering

**Development only.** HAI 23.05 is seen. Scored 11 December 2026 by re-emitting the 10 December
arms through the same loader and the same moved-column rule. The control reproduced **36/52**,
73 alerts, 33 quiet. The spoof reproduced **33/52**, 72 alerts, 35 quiet.

Of those 72 alerts, **50** were also kept by the control and sit on a column the moved-column
rule left alone, **0** were also kept by the control and sit on a replaced column, and **22**
were not kept by the control. The prediction written first was 40, 24 and 8. Every alert
assigned. 33 of the 50 untouched alerts are quiet, and 2 of the 22 budget alerts are quiet.
Of the 22, 10 sit on a replaced column and 10 sit on an untouched column inside an attack.
That split was counted from the same lists after the three totals, and it is not a fourth
category.

Of the 33 catches, 16 contain only an untouched-column alert, 16 contain only a budget-moved
alert, and `hai-test1#14` contains one of each. The four attacks the spoof removes
(`hai-test1` 05 and 08, `hai-test2` 17 and 32) have no kept alert inside them. The one it gains,
`hai-test2` 29, is a single budget-moved alert.

Redundancy is real for 16 of the 33 catches. It is not the explanation of the other 16. Of
those 16, 7 are budget alerts that do sit on a replaced column, 8 are budget alerts on an
untouched column, and `hai-test2#33` is both. The gained attack, `hai-test2` 29, is one of
the 8.

Evidence: `experiments/2026-12-11-spoof-attribution/RESULTS.md`.

## 14. Iterating the spoof does not reach a fixed point, and the catch stays 33 of 52

**Development only.** HAI 23.05 is seen. The control reproduced **36/52**, 73 alerts, 33
quiet. Eight sweeps of substituting the champion's own prediction into the moved columns,
clipped to the training range on every sweep, did not meet the declared tolerance of 0.001
robust standard deviations. There is no fixed point. The recording after those eight sweeps
is still caught **33/52**, at 73 alerts and 36 quiet. The prediction was 19 of 52.

Both kills declared for this experiment fired: the iteration did not converge, and the
catch did not fall below the one-pass 33. The plan gate on the alert count passed, because
73 is not more than 73.

The mean residual on the replaced block stayed on the order of 1e11 robust standard
deviations. 28 of 86 columns have a training scale on the floor of 1e-12, and a real
column with a normal scale, `P3_PIT01`, still moved by hundreds of standard deviations on
the second sweep. The values are clipped, so they are not unbounded. They are not stable.

A range-only detector on the same recording catches 1/52. The 33 are not range violations.
Relative to the one-pass spoof, `hai-test1` 02 and 03 are lost and `hai-test1` 08 and
`hai-test2` 15 are gained.

Evidence: `experiments/2026-12-12-fixed-point-spoof/RESULTS.md`.

## 15. Four columns do everything the one-pass spoof does

**Development only.** HAI 23.05 is seen. The full one-pass spoof reproduced **33/52**
at 72 alerts and 35 quiet. Restricting that same replacement to the k moved columns
with the largest robust level shift, at the same 72 alerts:

| k | caught |
|---|---:|
| 1 | 35/52 |
| 2 | 34/52 |
| 4 | 33/52 |
| 8 | 33/52 |
| 16 | 33/52 |
| all | 33/52 |

The prediction was 36, 35, 34, 33, 33, 33. One column costs one attack. Four columns
reach the full spoof, and the full spoof only ever cost three attacks against the
champion's 36/52 at 73 alerts. The fixed-point iteration did not converge, so this
curve is the one-pass replacement, not a mutually consistent one.

Evidence: `experiments/2026-12-13-spoof-cost/RESULTS.md`.

## 16. A causal budget has no training threshold, because no shift has 8 events

**Development only.** HAI 23.05 is seen. The declared prior is the median, over training
shifts, of the 8th-highest event score. No training shift has 8 events. The busiest is
`hai-train1` with 6 events in one shift (36 events in that file). The other files peak at
4, 4 and 4, with 19, 7 and 15 events. The causal arm was not scored. The prediction of 34
of 52 at 68 alerts was not measured. Samples per second, resident memory and
sample-to-alert latency were not measured, because they belong to the test pass this kill
skips.

Evidence: `experiments/2026-12-14-causal-budget/RESULTS.md`.

## 17. Four deep models catch fewer HAI attacks than the champion

**Development only.** HAI 23.05 is seen. The control reproduced **36/52**, 73 alerts, 33
quiet. At the same 8-alerts-per-shift keep:

| model | caught | quiet kept |
|---|---:|---:|
| USAD | 9/52 | 31 |
| TranAD | 6/52 | 12 |
| GDN | 13/52 | 39 |
| Anomaly Transformer | 9/52 | 50 |

The prediction was 22, 17, 28 and 12. USAD ran all 70 epochs. TranAD's validation loss
rose on epoch 3, so the kept fit is epoch 2. GDN and the Anomaly Transformer are the
first run. USAD and TranAD are a second run: the first died in backward because an
optimizer step rewrote a weight the other loss still needed, and they were scored only
after that graph was split. The sizes were not reduced. `arms_scored` is 4.

Evidence: `experiments/2026-12-11-deep-baselines/RESULTS.md`.

## 18. On practice plants the champion catches 11 of 14 tamper windows, and 5 of those are the wrong signal

**Development only.** The prediction was wrong. It said at least 12 of 15.
The published development pool has 14 plants. At 8 alerts per 8-hour shift
the frozen champion caught **11/14** tamper windows, **13/14** sensor faults,
and **6/28** scheduled normal events, at 102 alerts, 7.29 per shift. The
range-and-rate checker caught **6/14**, **13/14** and **3/28**, at 73 alerts,
5.21 per shift. Three-way accuracy is **not available** on both arms.
Neither arm names a fault or a tamper.

Read afterwards, 5 of the champion's 11 tamper catches are an alert on a
different signal, so on the tampered signal the count is 6/14. The checker
is 3/14 on the tampered signal. The three windows with no champion alert are
a replay of a thermal flow, a replay of a hybrid level, and a freeze of a
batch phase. The command took 17.58 seconds.

Evidence: `experiments/2026-12-19-scoreboard-baseline/RESULTS.md`.

## 19. On 100 practice windows the champion's tamper rate is 80 of 100, interval 0.72 to 0.88

**Development only.** Three predictions were wrong. The checker caught 17 of
25 slow drifts, not at least 18, and 13 of 25 replays, not at most 12. The
champion's false alerts per normal shift were 1.40, not between 2 and 10.

The claim held. At 8 alerts per 8-hour shift the champion caught **80/100**
tamper windows and the checker **49/100**. The gap is 31. The champion's
bootstrap 95% interval is **0.72 to 0.88**, width 0.16. Faults were 93/100
and 85/100. Three-way accuracy is **not available** on both arms. No shift
was free of both a fault and a tamper, so the false-alert rate uses time
outside those windows: 62 alerts in 1,276,891 seconds for the champion
(1.40 per 8 hours of that time) and 15 alerts for the checker (0.34). The
normal column is scheduled operating events, 60/294 and 35/294, not that
rate. The champion missed 20 windows, 10 of them thermal, and no slow drift.
The run took 104 seconds.

Evidence: `experiments/2026-12-16-scoreboard-v1/RESULTS.md`.

## 20. The champion's regression keeps 1,939 of 2,961 declared drivers, and invents 19,104 edges

**Development only.** The invention bound was the wrong size. It said at
least one invented edge for every two links found. The count is 19,104
invented against 1,939 found, 9.9 to 1.

On the 100 practice plants the frozen champion's kept edges include **1,939
of 2,961** declared driver links, 65%. Every plant had couplings. Twenty
plants are under half on their own. The lowest is thermal seed 772008, 2 of
22. Power is the weakest family, 204 of 395. The cutoff was fixed before the
weights were read. `consistency.py` was not modified. The run took 84.87
seconds.

Evidence: `experiments/2026-12-18-relationship-map/RESULTS.md`.

## 21. A worse map does not go with a missed tamper window

**Development only.** There is no relationship. On the 100 practice plants
the Spearman correlation between map recall and the champion's tamper catch
is **0.020**, interval **-0.161 to 0.196**. The invented-edge ratio against
the catch is **0.030**, interval **-0.161 to 0.212**. Mean recall is 0.665
on caught plants and 0.662 on missed plants. Power has the lowest mean
recall, 0.566, and no misses. Thermal has mean recall 0.619 and 10 misses.
Of the 20 misses, 18 still have a correct edge for a tampered signal. The
two that do not are a thermal flow replay on seed 772006 and a thermal flow
freeze on seed 772013.

Evidence: `experiments/2026-12-21-map-vs-misses/RESULTS.md`.

## 22. No declared prune brings the map to one invented edge per link found

**Development only.** The prediction that stability would keep at least 60%
of declared links was wrong. Stability found **1,264 of 2,961**, 42.7%, and
invented 8,596, ratio **6.80**. Strongest lag left the map at 1,939 found
and 19,104 invented, ratio 9.85. Significance found **1,223 of 2,961**,
41.3%, and invented 10,067, ratio 8.23. The bar was ratio at most 1 and
recall at least 0.60. No arm cleared. The graphs beside the originals are
the significance arm, the last arm tried.

Evidence: `experiments/2026-12-21-prune-map/RESULTS.md`.

## 23. Seven thermal misses stayed under the loop threshold, two scored 0, and one lost the budget

**Development only.** Nothing was fixed. On the ten thermal tamper windows
the champion missed, nine have a peak loop score below 1 on every tampered
signal. Seven of those also have every spec neighbour below 1. On 772004
and 772018 the detrended loop score stayed at 0, and the undetrended
residual was already about 1e11 on the faulted run before the tamper. On
772020 the swap drove the loop score above 7 and five events started
inside the window, but eight stronger alerts from the same shift were kept
outside it. The predictions held: at least 6 quiet windows, and at least 2
swaps with both signals below 1. The cause of the two huge residuals is
section 24.

Evidence: `experiments/2026-12-21-thermal-misses/RESULTS.md`.

## 24. Still channels with a tiny training spread explode 464 residuals, and hop links still leave a noisy map

**Development only.** Two predictions were wrong. One of 16 under-threshold
misses is `large but under-scored`, not at least half. `conditioned` caught
43 of 50 CHECK windows against 40, and spent 350 alerts against 337.

On thermal 772004 the swapped valves peak at 2.46e11 and 2.31e11. On
thermal 772018 the replayed flow peaks at 5.18e11. Both quiet fits keep
still channels live because a two-dimensional standard deviation near
1e-12 is above 0. A sensor fault on that channel is then divided by the
tiny spread, and every loop residual that used the channel explodes. The
hour detrend then leaves a score of 0. Across the 100 plants, 464 signals
on 18 plants have an exploded residual under the declared threshold.

Leaving still channels out of the live set, with the floor 1e-6 chosen on
FIT, catches 83 of 100 at 700 alerts, against the champion's 80 of 100 at
679. CHECK was scored once. The extra catches are not a gain at equal
alert count.

A hop re-score of the 18 December maps found 2,345 of 2,961 declared
links. Invented edges stayed 19,104, 8.15 per link found. The noise
conclusion in section 20 still holds. Of 16 under-threshold misses, 15
are `small in noise`. The control reproduced 80 of 100 and 679 alerts.

Evidence: `experiments/2026-12-20-diagnosis/RESULTS.md`.

## 25. Quieter alerts cut CHECK false alarms from 1.70 to 0.65 and lost 4 power tampers

**Development only.** The quieter arm is a measured trade-off. On CHECK,
false alerts per normal shift fell from **1.70** on `conditioned` to
**0.65**, at a cost of **4** tamper windows, all power plants: 774002,
774010, 774014 and 774018. Persistence delays alarms on fast scans.
Power scans are 1 to 10 seconds. A 30 second persistence is 10 samples
on a 3 second scan, and one sample on a 79 second scan. Two CHECK bars
missed: false alerts per normal shift at most 0.5, and tamper windows
lost at most 2. The scheduled-hit ratio was 0.41, inside 0.5.

No quieter idea met the three FIT bars. The base is `conditioned`. On
FIT it caught 40 of 50 at 350 alerts, with 0.98 false alerts per normal
shift and 24 scheduled-event hits. Persistence of 60 seconds reached
0.47 false alerts per normal shift and lost 4 FIT tampers. Merging
alone left 0.89 and lost none. Treating a declared operation as context
cut scheduled hits from 24 to 0, lost 5 tampers, and left 0.94 false
alerts per normal shift. Of 21 FIT false alerts, 1 sat inside a
scheduled window.

The best FIT arm, 30 seconds of persistence plus a 30 second merge,
caught 38 of 50 on FIT at 0.56 false alerts per normal shift, scheduled
ratio 0.88, and 2 tamper windows lost. CHECK was scored once. The
control reproduced 43 of 50, 350 alerts, 222 quiet. The chosen arm
caught **39 of 50** at 300 alerts. The prediction that scheduled
context would be the first idea to meet the FIT bars was wrong.

Evidence: `experiments/2026-12-21-quieter/RESULTS.md`.

## 26. Three-way labels on CHECK named every caught event tampering, accuracy 0.401

**Development only.** Two predictions were wrong. CHECK three-way
accuracy of `conditioned-three-way` is **0.401**, not at least 0.60.
The accuracy intervals overlap: 0.348 to 0.455 against the baseline's
0.401 to 0.508. `intervals_separated` is 0. Tampers labelled fault or
routine: **0**. That 0 is not evidence: the arm named every caught
event tampering. Section 27 records why.

The baseline's CHECK accuracy is 0.455, inside 0.25 to 0.55, and it
labelled 106 of 128 caught tampers as fault. The new arm named all 319
CHECK caught events tampering, so accuracy equals the tamper share,
128 of 319. The rules fell short on FIT: accuracy 0.394 against a
baseline of 0.473. The path used was a logistic regression trained on
FIT, threshold 0.85. A threshold that lifted FIT accuracy labelled
tampers as fault. The control reproduced 43 of 50 CHECK tamper
windows, 350 alerts, 222 quiet. Labelling did not change the alerts.

On these plants a labelled fault is an instrument lie the process does
not follow, so the contradiction test that catches tampering also
catches the fault.

Evidence: `experiments/2026-12-22-three-way/RESULTS.md`.

## 27. On these plants a caught event was labelled tampering every time, so the safety count of 0 is not evidence

**Development only.** On the CHECK half of the 100 practice plants,
`conditioned-three-way` labelled every one of 319 caught events as
tampering. The safety count of tampers labelled fault or routine is
**0**. That 0 is not evidence that Atlas can tell tampering from a
fault. The new arm never named a fault, so it could not name a tamper
as a fault.

The cause is the generator. Every labelled fault on these plants is an
instrument fault: the reported value is wrong and the process does not
follow. A process fault, where the physical plant really changes and
the sensors report it truthfully, is not in the pool. Instrument faults
and tampering are both wrong readings. Calling every caught event
tampering keeps the safety count at 0 and says nothing about a plant
that has actually broken.

Evidence: `experiments/2026-12-22-three-way/RESULTS.md`.

## 28. Propagation on scoreboard v2 scored 0.584, and most process faults were called a wrong reading

**Development only.** Two predictions were wrong. CHECK two-way
accuracy of `propagation-two-way` is **0.584**, not at least 0.60.
The one-signal baseline is **0.555**. The gap is 0.029, not 0.05.
The intervals overlap: 0.504 to 0.664 against 0.467 to 0.642.
`intervals_separated` is 0.

A wrong reading was called a plant change on **20 of 96** CHECK
events. Of 41 caught process-fault events, the propagation rule
named plant change on 4. FIT chose slack 0. CHECK was scored once.

The declared kill bars did not fire. Accuracy is above the baseline,
and the wrong-reading rate is below one half. A constant
reading-wrong label would score **0.701** on the same 137 CHECK
events. Both arms sit below that constant. Accuracy on this pool is
a weak score while process faults are the smaller class.

The generator now has process faults, and scoreboard v2 has four
classes on the same FIT/CHECK split. Atlas still does not reliably
name a plant change from propagation along learned links.

Evidence: `experiments/2026-12-24-two-way/RESULTS.md`.
