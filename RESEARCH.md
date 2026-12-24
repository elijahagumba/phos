# Open questions, ranked

Ranked by how much capability each could unlock. Read `FINDINGS.md` section 8 first: **PHOS has no
unseen corpus, and the HAI editions are not on disk.** Item 1 needs a 1.0 GB fetch that has never
run. A question is not a task, and some end in "cannot be done", which is a result.

## Atlas

**0. ~~Does a documented control law catch attacks the correlation champion misses?~~**
**Answered 9 December 2026, refuted on this plant, development only.** The HAI manual names the
loops. On attack-free HAI 23.05 the cooling command is not a function of its setpoint
(correlation −0.04, identity within 1 unit on 0.50% of training rows), and the detector built
from that path catches **0/52**, including **0 of 7** cooling attacks, against a champion that
reproduced **36/52**. The two other loops whose points are in the file also fail their fit bars
and catch 0/52. A spoof set to the champion's own prediction of the pump command stays inside
the training tail of the law's error (0.55 times the training 0.9999 quantile). Act II does not
start. The 23.05 file does not contain the four
boiler setpoints the manual names, and the three setpoints it does contain do not determine
their commands. Full result: `FINDINGS.md` section 10.

**0c. ~~On the practice plants, does the champion catch a freeze or a replay that a range-and-rate checker cannot see?~~**
**Answered 15 December 2026, development only. The prediction was wrong.**
The pool has 14 plants, not 15. The champion caught **11/14** tamper windows
and the checker **6/14**, at 7.29 and 5.21 alerts per shift. Three-way
accuracy is not available on either arm. Five of the champion's 11 catches
are an alert on a different signal. On the tampered signal the counts are
6/14 and 3/14. The champion missed a thermal replay, a hybrid replay, and a
batch-phase freeze. Full result: `FINDINGS.md` section 18.

**0d. ~~Is 100 practice windows enough to judge a change in tamper catch rate?~~**
**Answered 17 December 2026, development only.** The champion caught **80/100**
and the checker **49/100**. The champion's bootstrap 95% interval is 0.72 to
0.88, width 0.16, so a later change of about 20 points sits outside this
noise and a change of a handful of windows does not. Three side predictions
were wrong: checker slow drift 17/25, checker replay 13/25, champion false
alerts 1.40 per normal shift. Full result: `FINDINGS.md` section 19.

**0f. ~~Does a worse relationship map mean the champion misses more tamper windows?~~**
**Answered 19 December 2026, development only. There is no relationship.**
Spearman between map recall and the champion's catch is **0.020**, interval
**-0.161 to 0.196**. Eighteen of the 20 misses still have a correct edge
for a tampered signal. Full result: `FINDINGS.md` section 21.

**0e. ~~Do the champion's regression weights name the drivers in the plant spec?~~**
**Answered 17 December 2026, development only.** They name **1,939 of 2,961**
declared driver links, 65%, and they also keep **19,104** edges the spec
does not name. The invention bound was far too low. Twenty plants are under
half on their own. Full result: `FINDINGS.md` section 20.

**0h. ~~Why did the champion miss the ten thermal tamper windows on the 17 December scoreboard?~~**
**Answered 19 December 2026, development only. Nothing was fixed.** Seven
windows stayed under loop score 1 on the tampered signal and its
neighbours. Two had a detrended score of 0 on a residual already huge
before the tamper. One raised events inside the window and lost them to
the alert budget. Full result: `FINDINGS.md` section 23.

**0i. ~~What causes the exploded residuals, do hop links clean the map, and are under-threshold misses small in noise?~~**
**Answered 19 December 2026, development only.** Still channels with a
training spread near 1e-12 stay live. A sensor fault on one of them
explodes 464 residuals on 18 plants. Hop scoring finds 2,345 of 2,961
declared links and still invents 19,104 edges. Fifteen of 16
under-threshold misses are `small in noise`. `conditioned` catches 83 of
100 at 700 alerts, against 80 at 679. Full result: `FINDINGS.md`
section 24. The open question is whether a still-channel rule can keep
the extra catches without the extra alerts.

**0k. ~~Can Atlas label a caught practice-plant event as fault, tampering or routine, and beat the one-signal baseline without labelling a tamper as fault or routine?~~**
**Answered 19 December 2026, development only. Accuracy did not beat the baseline.**
CHECK three-way accuracy is **0.401** against **0.455**. The intervals
overlap. Tampers labelled fault or routine: **0**. The arm named every
caught CHECK event tampering. Full result: `FINDINGS.md` section 26.
The open question is whether a label can name an instrument fault that
does not move the process, without calling a tamper a fault. The
safety count of 0 on that run is not evidence: every caught CHECK
event was labelled tampering, and every labelled fault was an
instrument fault. See `FINDINGS.md` section 27.

**0l. ~~Can Atlas tell a process fault from a wrong reading, once the generator has process faults?~~**
**Answered 19 December 2026, development only. The predictions were wrong.**
CHECK two-way accuracy of the propagation rule is **0.584** against
**0.555** for the one-signal baseline. The intervals overlap. Of 41
caught process-fault events, propagation named plant change on 4.
A constant reading-wrong label would score 0.701 on the same events.
Full result: `FINDINGS.md` section 28.

**0m. Can a caught process fault be named as a plant change, on a pool where a constant reading-wrong label is not already the high score?**
On scoreboard v2 CHECK, 96 of 137 caught events are wrong readings.
Propagation named plant change on 4 of 41 process-fault events.
A later score needs either a balanced catch set or a measure that
does not reward always saying reading-wrong.

**0j. ~~Can persistence, merge, or scheduled context cut practice-plant false alerts without losing more than two tamper windows?~~**
**Answered 19 December 2026, development only. A measured trade-off.**
On CHECK, false alerts per normal shift fell from 1.70 on `conditioned`
to 0.65, at a cost of 4 tamper windows, all power plants, because
persistence delays alarms on fast scans. The scheduled-hit ratio was
0.41. Two bars missed. Full result: `FINDINGS.md` section 25. The open
question is whether a quieter rule can drop false alerts that sit
outside scheduled operations without dropping short power tampers.

**0g. ~~Can the relationship map be pruned to one invented edge per declared link found, while still finding 60% of declared links?~~**
**Answered 19 December 2026, development only. No declared arm cleared.**
Stability found 1,264 of 2,961 and ratio 6.80. Strongest lag left 1,939 and
19,104. Significance found 1,223 of 2,961 and ratio 8.23. The prediction
that stability would keep 60% found was wrong. Full result: `FINDINGS.md`
section 22.

**0b. ~~Does a spoof set to the champion's own prediction cut its catch rate, and can a roughness term bring that cut back without extra alerts on Kelmarsh?~~**
**Answered 10 December 2026, development only, refuted on both declared bars.** The prediction
written first was 12/52 and 20/52. The measured cut is **36/52 to 33/52** on HAI 23.05 and
**48/52 to 47/52** on HAIEnd, at the same alert budget. A range-only detector on the spoofed
recordings catches 1/52 and 4/52. The roughness term reaches 40/52 on the spoofed HAI recording
at 78 alerts, against a control of 36/52 at 73, and three of the four attacks the spoof removed
stay hidden. On Kelmarsh 2019-2022 the same term goes from the champion's 74 alerts to 92. The
held-back years were not opened. The attacker-adds-noise follow-up was not run. Full result:
`FINDINGS.md` section 11.

**10. ~~Where does an alert sit after that spoof?~~**
**Answered 11 December 2026, development only.** The lists were re-emitted, because the 10
December files do not carry the kept alerts' rows and columns. Of the 72 alerts, **50** were
also kept by the control and sit on a column the rule left alone, **0** of those
control-matched alerts sit on a replaced column, and **22** were not kept by the control. Of
the 22, 10 sit on a replaced column. The prediction was 40, 24 and 8. Of the 33 catches, 16
are only the untouched kind, 16 are only the budget kind, and one attack is both. The four
attacks the spoof removes have no kept alert inside them. Full result: `FINDINGS.md` section 13.

**10b. ~~Does making the replaced columns consistent with each other move the 16 catches that sit
on columns the spoof never edited?~~**
**Answered 11 December 2026, development only. The iteration does not converge, and the
catch does not fall.** Eight sweeps, clipped to the training range, never met a tolerance
of 0.001 robust standard deviations. The catch stayed **33/52** (73 alerts, 36 quiet)
against a control of 36/52. The prediction was 19/52. Both declared kills fired. Full
result: `FINDINGS.md` section 14.

**10c. ~~How many of the moved columns have to be replaced before the catch falls?~~**
**Answered 11 December 2026, development only.** At 72 alerts throughout: k = 1 catches
**35/52**, k = 2 catches **34/52**, and k = 4, 8, 16 and all catch **33/52**. The
prediction was 36, 35, 34, 33, 33, 33. Four columns do everything the full one-pass
spoof does, and that is a drop of three attacks from the champion's 36/52. The
fixed-point iteration did not converge, so this is not a mutually consistent
replacement. Full result: `FINDINGS.md` section 15.

**11. What can a causal alert budget threshold be, when training never fills the budget?**
The declared prior was the median of each training shift's 8th-highest event score. On HAI
23.05 no training shift has 8 events. The busiest has 6, on `hai-train1`. The test files
were not scored, and the prediction of 34/52 at 68 alerts does not exist. Full result:
`FINDINGS.md` section 16. The open measurement is a threshold that can actually be computed
from those training shifts, declared before the test files are scored.

**1. ~~Does watching the controller's own internal settings close the biggest blind spot?~~**
**Answered 8 December 2026, development only.** HAIEnd 23.05 and HAI 23.05 were fetched and
verified; the fetch had never run. The champion goes from **36/52 to 48/52** on HAIEnd at the
identical 73-alert volume, with quiet alerts halved from 33 to 17. But the recorded mechanism was
wrong: HAIEnd carries **two** families, 71 process measurements and 154 controller-logic columns,
and the gain is an interaction between them. Neither alone beats the champion (29 and 32). Adding
the process recording to the combined one makes it *worse* (45). Full result and the confound
check: `experiments/2026-12-08-haiend-internal/RESULTS.md`, `FINDINGS.md` section 6.

**1b. ~~Which (measurement, controller-computed value) pairs does the loop model exploit?~~**
**Answered 8 December 2026, development only.** Restricted-ridge arms on the combined recording:
same-family predictors catch **47/52**, cross-family-only catch **36/52**. The gain is within-family
consistency (mostly logic-on-logic), not measurement↔logic bridges. No named transferable pair
falls out of this gain. Full write-up: `experiments/2026-12-08-haiend-internal/PAIRS.md`.
Successor question is whether denser within-family logic instrumentation, of the kind HAIEnd
adds, transfers to another plant or edition — untested, and not the same as a cross-family law.


**2. Can a model of the control behaviour replace per-sample comparison?** Controllers switch,
integrate and saturate. Reading *order* instead of magnitude caught all nine slow walks the value
comparison missed, though its zero false alerts were structural (see `FINDINGS.md` section 2) and
its nuisance load is untested. Generalise: model the controller as a switched, integrating,
saturating system, and ask whether the plant behaves like its own controller. Test it where a
legitimate setpoint move takes more than one sample, which is the case this corpus cannot pose.

**3. ~~Make a per-signal blind-spot map a standard output.~~**
**Answered 8 December 2026, refuted as a standard output, development only.** The map derived
from the champion's fit over-promises on both HAI and HAIEnd (`promise_kept` 0.196 and 0.275),
and on HAIEnd it loses to a one-spread magnitude rule (0.346 against 0.445). Full result:
`experiments/2026-12-08-blind-spot/RESULTS.md`, `FINDINGS.md` section 3. A narrower follow-on —
whether a *high* departure floor alone is a trustworthy "confirmed blind" bit — is not this
question and is not confirmed.

**4. What is the observability limit for a physically consistent attack?** The two remaining HAI
23.05 misses look physically legitimate in the logged data. Hypothesis: undetectable from process
data alone without authorisation evidence. If provable, the output is *this departure is invisible
to this plant as instrumented, and one flow meter here would make it visible*: a capital decision,
not a detection product.

**5. Settle the two declared-and-unrun experiments:** the joint command vector (ADR 0316) and the
sequential walk fix (ADR 0452). Score them, or record why not.

**6. ~~Compare Atlas against a modern baseline.~~**
**Answered 8 December 2026, development only, classical multivariate field only.** On HAI 23.05
control the champion's 36/52 beats PCA 20, Mahalanobis-window 18, k-NN 14, Isolation Forest 4. On
HAIEnd combined, 48/52 beats 20 / 11 / 10 / 3. Evidence:
`experiments/2026-12-08-modern-baselines/RESULTS.md`.

**6b. ~~Do USAD, TranAD, GDN and the Anomaly Transformer beat that 36/52 at the same budget?~~**
**Answered 13 December 2026, development only. None of them does.** The control reproduced
36/52, 73 alerts, 33 quiet. Under the same 8-per-shift keep the four catch **9, 6, 13 and
9 of 52**. The prediction was 22, 17, 28 and 12. USAD and TranAD are a second run, after
the first died in backward; the sizes were not changed. Full result: `FINDINGS.md`
section 17.

**7. Build a corpus where only the dependence moves.** L2: no corpus can show joint modelling beats
per-signal, because the marginals always move too. Mahalanobis scores below chance on a rise.

**8. ~~Give the declared-law page something it can break.~~**
**Closed 15 December 2026. The page was removed.** On HAI 23.05 it caught
0/52 where the champion caught 36/52. There is no page left to feed.

**9. Read a second protocol.** L9: Modbus/TCP is the only working dissector, so Atlas cannot read
most plants. Reach is not performance; no protocol result is a detection claim.

## Sentiel

Honestly: precision 0.104 at 48 alerts on CERT r3.1, its best challenger lost to both the incumbent
and chance, and the peer-group claim is retired for want of a corpus.

**10. Break the aggregation ceiling.** L6: a bounded term per speaking feature means nothing moving
fewer than 14 of 34 at once reaches the cut. An uncapped form was specified and never built.

**11. Find a unit that is not a maximum over days.** L8: shuffling each entity's scores across
their days, destroying only order, reproduces the result. Episode reconstruction waits on it.

**12. Make the features entity-valued, not counts.** L7: Sentiel counts hosts but cannot name one,
so it cannot express what an analyst would act on. The corpus supports it.
