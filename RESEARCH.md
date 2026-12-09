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
HAIEnd combined, 48/52 beats 20 / 11 / 10 / 3. Deep detectors (USAD, TranAD, GDN, Anomaly
Transformer) remain open. Evidence: `experiments/2026-12-08-modern-baselines/RESULTS.md`.

**7. Build a corpus where only the dependence moves.** L2: no corpus can show joint modelling beats
per-signal, because the marginals always move too. Mahalanobis scores below chance on a rise.

**8. Give the declared-law page something it can break.** Eight invariants hold; it has never
caught anything. It needs a corpus that breaks a law, not more invariants.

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
