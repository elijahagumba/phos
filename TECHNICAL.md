# Phos, in detail

*For researchers and engineers. The plain version is the [front page](README.md).*

[![research-core quality](https://github.com/elijahagumba/phos/actions/workflows/research-core.yml/badge.svg)](https://github.com/elijahagumba/phos/actions/workflows/research-core.yml)

Atlas is a cross-signal consistency detector for industrial control systems. For each signal it learns what the other signals imply that signal should be, and alerts when a reading disagrees with everything around it. It uses no signatures and no labelled attacks.

The research question is whether that disagreement can separate three things: a plant that has really changed, an instrument that has failed, and a reading someone has falsified. **It cannot yet.** The newest measurement is [below](#telling-causes-apart).

## Status

| Question | Answer |
| --- | --- |
| Deployed anywhere | No. Never run on a live plant |
| Data | Public test rigs, one wind farm's logs, and simulated plants |
| Attacks detected at a working plant | None. No such recording was available |
| Reproduced by an outsider | No |
| Held-back data left | None of the HAI editions. All have now been seen. See [FINDINGS.md](FINDINGS.md), section 8 |

Every result below carries one of three labels.

- **Held out.** Scored once, on data no detector had seen, after the method was frozen.
- **Development.** Measured on data already seen. A diagnosis, not proof.
- **Refuted.** Tried, measured, did not work.

## The rule for counting

Atlas shows at most eight alerts a shift, where a shift is eight hours. An attack counts as caught only if one of those alerts falls inside it. A detector that catches more by alerting more has not earned the comparison.

An empty page means nothing disagreed enough to take a slot. It never means the plant is safe.

## Real test rigs

HAI is a public dataset recorded from an industrial test rig with real controllers. These three editions were each scored once and have been seen since. The opponent is the best simple baseline checked, grouped min-max. It is a weak opponent, which is why the next table exists.

| Edition | Atlas | Best simple baseline |
| --- | ---: | ---: |
| HAI 21.03 | 42 of 50 | 36 of 50 |
| HAI 22.04 | 53 of 58 | 10 of 58 |
| HAI 23.05 | 36 of 52 | 6 of 52 |

Against stronger opponents on HAI 23.05. **Development.**

| Method | Caught, of 52 | Notes |
| --- | ---: | --- |
| **Atlas** | **36** | 73 alerts |
| PCA reconstruction | 20 | 244 alerts, more than Atlas used |
| Windowed Mahalanobis | 18 | 201 alerts |
| k-nearest neighbours | 14 | 143 alerts |
| GDN | 13 | Same eight-alert limit |
| USAD | 9 | Same eight-alert limit |
| Anomaly Transformer | 9 | Same eight-alert limit |
| TranAD | 6 | Same eight-alert limit |
| Isolation Forest | 4 | 192 alerts |

I ran all eight myself, at documented or published settings, and none was tuned by its authors. Records: [classical](experiments/2026-12-08-modern-baselines/RESULTS.md), [deep](experiments/2026-12-11-deep-baselines/RESULTS.md).

## Trying to fool it

**Development, HAI 23.05.** Inside every labelled attack, each signal whose level moved was replaced with Atlas's own prediction of it. Catches fell from 36 to 33. I had predicted 12.

That is less comfortable than it sounds. About half of the 33 are caught because an untouched signal still gives the attack away. The other half depend on which alerts win a slot after the change. The edit was made to a recording. A live attacker has to send values a controller will act on. Records: [the spoof](experiments/2026-12-10-adaptive-spoof/RESULTS.md), [where the catches come from](experiments/2026-12-11-spoof-attribution/RESULTS.md).

## Telling causes apart

**Development, 100 simulated plants, half held for checking.** Given an event Atlas has caught, did the plant change, or is a reading wrong?

| Method | Accuracy on 137 events |
| --- | ---: |
| Atlas, following the change through the plant | 0.584 |
| A rule that looks at one signal | 0.555 |
| Always answering "a reading is wrong" | 0.701 |

Atlas named a real plant change on 4 of 41. One suspect is its map of the plant, which finds 65% of the real links and invents about ten for each one it finds. [Record](experiments/2026-12-24-two-way/RESULTS.md).

Before this, a three-way version scored zero tampers mislabelled as faults. That zero meant nothing: it had called every event tampering. [Record](experiments/2026-12-22-three-way/RESULTS.md).

## Other results that stand

- **A real wind farm.** Two years held back and scored once. 29 alerts in 13,158 shifts, 23 explained by the turbines' own logs. There were no attacks in it, so this measures nuisance, not detection. **Held out.**
- **Watching commands as well as readings.** On a simulated plant, catches went from 49 to 87 of 120, and reconnaissance from 0 to 20 of 20. An attacker sitting at the operator's own console defeats it. **Held out, simulated.**
- **Naming the wrong reading.** 146 of 150 on simulated plants, none named wrongly. On a later and harder set of simulated plants, 5 of 11 tamper catches pointed at a different signal. **Simulated.**
- **Closing an alert as maintenance.** 0 of 80 simulated attacks were closed this way, including 40 disguised as maintenance. **Simulated.**

## What was built and refused

They are still in the code, with the records that ended them.

**A running tally.** On a simulated plant it caught more than the engine, and it was always later. The rule written beforehand did not allow a later alarm.

| Setting | Caught, of 70 | Typical delay |
| --- | ---: | ---: |
| The engine | 32 | 1 s |
| 1.05 | 39 | 2 s |
| 1.25 | 42 | 3 s |
| 1.50 | 42 | 4 s |
| 2.00 | 53 | 5 s |
| 5.00 | 53 | 5 s |
| 20.00 | 53 | 5 s |

**A model that bends to fit the plant.** Quieter, and blinder, at every setting. Some of what the engine catches is a side effect of its own poor fit.

| Knots | Caught, of 70 | False alarms a day |
| --- | ---: | ---: |
| 0, the engine | 32 | 28.00 |
| 1 | 24 | 20.00 |
| 3 | 25 | 24.00 |
| 5 | 23 | 22.00 |

**A control rule taken from the plant's own manual.** 0 of 52, including 0 of 7 in the very loop it was built for. [Record](experiments/2026-12-09-cooling-loop/RESULTS.md).

**Ranking the alerts.** Sorted by strength, the six true alerts landed between 187th and 359th of 424. Atlas does not rank.

## What I will not claim

- That it reduces alarms tenfold. I measured 8.6 times on one dataset and 6.6 on another.
- That it can tell an attacker from maintenance without the work order. Both leave the same evidence.
- That simulated results describe a real plant.
- A confidence percentage, until it is shown to mean what it says.

With no alert limit at all, an earlier model raised 646.58 false alerts for every normal hour on HAI. The limit exists because of that number.

## Run it

Python 3.12 and [uv](https://docs.astral.sh/uv/). Nothing leaves your machine.

```bash
uv run phos demo                                   # try to fool Atlas, live, in your browser
uv run python scripts/measure_live_demo.py         # how often it wins: 364 of 512
uv run phos demo --scenario attacker               # one incident in the terminal; or: operator
uv run python -m phos.referee.side_by_side         # Atlas beside an ordinary detector
uv run phos onboard --historian your-export.csv    # propose a role for each tag in your own data
uv run pytest -q                                   # the full test suite, no downloads needed
```

The public datasets are fetched separately. [data/README.md](data/README.md) says how, and [docs/reproduce.md](docs/reproduce.md) rebuilds the main results and checks them.

## Where things are

| Place | What is there |
| --- | --- |
| [`src/phos/atlas/consistency.py`](src/phos/atlas/consistency.py) | The engine every new idea is measured against. It is frozen |
| [`src/phos/synth/`](src/phos/synth) | The simulated plants and attacks. [What they get wrong](docs/simulation-engine.md) |
| [`src/phos/referee/`](src/phos/referee) | The exam. [Run your own detector on it](docs/referee/third-party-guide.md) |
| [`experiments/`](experiments) | One folder each: the prediction, then the result |
| [`eval_runs/`](eval_runs) | The raw records behind the numbers |
| [`docs/`](docs/README.md) | Papers and longer notes |
| [`CLAUDE.md`](CLAUDE.md) | How the research is run, day to day |

The code also holds Sentiel, an unfinished second engine for people's accounts. It finds one of the two insiders in the public data it is checked against, and it is not the current work.

Older records cite numbered decision records, written "ADR 0116" and so on. Those files were removed on 8 December 2026 and remain in this repository's history. [FINDINGS.md](FINDINGS.md) carries what they established.

One simulated plant family was meant to stay secret for a final exam, and its code was published here by mistake. It has been withdrawn, but anyone may have a copy, so nothing will be scored on it.

## Disagree with me

If you can make another method beat 36 of 52 at eight alerts a shift, or find a mistake in how I counted, please open an [issue](https://github.com/elijahagumba/phos/issues) or write to [elijahagumba.research@proton.me](mailto:elijahagumba.research@proton.me).

[PolyForm Noncommercial 1.0.0](LICENSE). Commercial use needs a separate licence.
