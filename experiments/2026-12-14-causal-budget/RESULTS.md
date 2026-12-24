# The causal budget was not scored

The declared threshold does not exist. On attack-free HAI 23.05 training, no 8-hour shift
contains 8 events, so there is no 8th-highest score and no median to use as a prior.
Development only. The test files were not scored. The prediction of 34 of 52 at 68 alerts
was not measured.

| file | events | busiest shift |
|---|---:|---:|
| hai-train1 | 36 | 6 |
| hai-train2 | 19 | 4 |
| hai-train3 | 7 | 4 |
| hai-train4 | 15 | 4 |

The kill that fired is the one in the declaration: no training shift has 8 events, so the
arm is blocked. The retrospective control was not scored on the test files either, because
the rule stops before that. Samples per second, resident memory and sample-to-alert latency
were not measured, because that measurement is on the test scoring pass this kill skips.

`arm-causal-hai.json` has `"status": "blocked"` and no catch count. The plan gate reads
`caught` and `alerts` on that file, so this step does not pass it. The rule was not
changed after this result.
