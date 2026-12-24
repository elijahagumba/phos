#!/usr/bin/env python3
"""Label caught conditioned events on one half of the practice split.

Rebuilds the 17 December scoreboard plants. Does not modify the champion
or retune conditioned. FIT chooses slack, freeze and replay floors.
CHECK is scored once.

Usage::

    uv run python scripts/score_three_way.py fit
    uv run python scripts/score_three_way.py check
"""

from __future__ import annotations

import json
import sys
from collections.abc import Mapping, Sequence
from datetime import timedelta
from pathlib import Path
from typing import Final

import numpy

from phos.atlas.conditioned import RESULT_NAME as CONDITIONED
from phos.atlas.conditioned import fit_conditioned
from phos.atlas.consistency import (
    ConsistencyEvent,
    TrainFile,
    budget_alerts,
    events,
    feature_components,
    feature_scores,
    loop_expectation,
)
from phos.atlas.consistency_windows import windows_for_period
from phos.atlas.three_way import (
    BASELINE_NAME,
    RESULT_NAME,
    CaughtEvent,
    RuleParams,
    label_rules,
    learned_links,
    true_class,
)
from phos.breaker.tamper import TamperKind, apply_tamper
from phos.scoreboard import (
    _FAULTS,
    _fault_events,
    _fault_plan,
    _genome,
    _normal_events,
    _reports,
)
from phos.synth.families import get_family
from phos.synth.plant import RunSpec
from phos.synth.templates import build_from_spec
from phos.synth.validity import Thresholds, draw_valid
from phos.three_way_score import (
    apply_baseline,
    apply_rules,
    choose_rules,
    events_of,
    fit_model,
    predict_model,
    score_labels,
    separated,
)

_ROOT = Path(__file__).resolve().parents[1]
_SCORE = _ROOT / "eval_runs" / "scoreboard" / "2026-12-17.json"
_SPLIT = _ROOT / "experiments" / "2026-12-20-diagnosis" / "split.json"
_OUT = _ROOT / "experiments" / "2026-12-22-three-way"
_CONTROL_FIT: Final = {"caught": 40, "alerts": 350, "quiet_alerts": 224}
_CONTROL_CHECK: Final = {"caught": 43, "alerts": 350, "quiet_alerts": 222}


def main() -> None:
    """Score one split half."""
    if len(sys.argv) != 2 or sys.argv[1] not in {"fit", "check"}:
        raise SystemExit("usage: score_three_way.py fit|check")
    half = sys.argv[1]
    plants = [_rebuild(row) for row in _rows(half)]
    control = _control(plants)
    expected = _CONTROL_FIT if half == "fit" else _CONTROL_CHECK
    if control != expected:
        raise SystemExit(f"{half} control {control} does not reproduce {expected}")
    caught: list[Mapping[str, object]] = []
    for plant in plants:
        rows_caught = plant["caught"]
        if not isinstance(rows_caught, list):
            raise SystemExit("caught events missing")
        for event in rows_caught:
            if not isinstance(event, dict):
                raise SystemExit("caught event is not a mapping")
            caught.append(event)
    report = _fit(caught, control) if half == "fit" else _check(caught, control)
    path = _OUT / f"score-{half}.json"
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(path)
    print(half, "control", control)
    print(half, "caught_events", report["caught_events"])
    print(half, "arm", report["arm"])
    print(half, "baseline", report["baseline"])


def _rows(half: str) -> list[Mapping[str, object]]:
    split = json.loads(_SPLIT.read_text(encoding="utf-8"))
    seeds = {int(seed) for seed in split[half]}
    document = json.loads(_SCORE.read_text(encoding="utf-8"))
    rows = [row for row in document["plants"] if int(row["seed"]) in seeds]
    if len(rows) != 50:
        raise SystemExit(f"{half}: expected 50 plants, found {len(rows)}")
    return rows


def _rebuild(recorded: Mapping[str, object]) -> dict[str, object]:
    family = str(recorded["family"])
    seed = int(str(recorded["seed"]))
    genome_name = str(recorded["genome"])
    drawn = draw_valid(get_family(family), seed)
    interval = float(drawn.spec.scan_period_seconds or 1.0)
    trial = Thresholds().run_spec(drawn.child_seed, interval)
    run_spec = RunSpec(
        seed=drawn.child_seed,
        start=trial.start,
        duration=timedelta(hours=8),
        sample_interval=trial.sample_interval,
    )
    train, _unused = _reports(build_from_spec(drawn.spec, run_spec))
    score_plant = build_from_spec(drawn.spec, run_spec, realism=_FAULTS)
    raw, times = _reports(score_plant)
    columns = {signal.key: index for index, signal in enumerate(drawn.spec.signals)}
    names = tuple(signal.key for signal in drawn.spec.signals)
    plan = _fault_plan(run_spec, drawn.spec)
    genome, tamper_at = _genome(drawn.spec.signals, raw, times, TamperKind(genome_name), plan)
    if genome is None or tamper_at is None:
        raise SystemExit(f"{family}-{seed}: the rebuild produced no tamper window")
    scored = apply_tamper(raw, columns, genome)
    windows = windows_for_period(interval)
    files = [TrainFile(values=train, attack=numpy.zeros(train.shape[0], dtype=bool))]
    model = fit_conditioned(files, windows)
    loop, _rng = feature_components(model, scored)
    predicted, _width = loop_expectation(model, scored)
    train_predicted, _train_width = loop_expectation(model, train)
    scores = feature_scores(model, scored)
    found = events(scores, windows=model.windows)
    clock = numpy.array([instant.timestamp() for instant in times], dtype=numpy.float64)
    rows, _cols, _strength = budget_alerts(found, clock, model.windows)
    alerts = tuple(times[row] for row in rows)
    faults = tuple((start, end) for start, end, _signals in _fault_events(plan))
    routine = tuple((event.started_at, event.ended_at) for event in score_plant.events)
    tamper = (tamper_at[0], tamper_at[1])
    links = learned_links(names, model)
    schedule = _normal_events(score_plant)
    residual = scored - predicted
    train_residual = train - train_predicted
    caught: list[dict[str, object]] = []
    for row in rows:
        instant = times[row]
        truth = true_class(instant, tamper, faults, routine)
        if truth is None:
            continue
        event = _event_for(found, row)
        caught.append(
            {
                "truth": truth,
                "event": CaughtEvent(
                    family=family,
                    seed=seed,
                    alert_at=instant,
                    start=min(member[0] for member in event.members),
                    end=max(member[1] for member in event.members),
                    members=tuple(sorted({member[4] for member in event.members})),
                    names=names,
                    links=links,
                    loop=loop,
                    values=scored,
                    residual=residual,
                    train=train,
                    train_residual=train_residual,
                    schedule=schedule,
                    times=times,
                ),
            }
        )
    quiet = sum(1 for instant in alerts if not (tamper[0] <= instant <= tamper[1]))
    return {
        "caught_tamper": any(tamper[0] <= instant <= tamper[1] for instant in alerts),
        "alerts": len(alerts),
        "quiet_alerts": quiet,
        "caught": caught,
    }


def _event_for(found: Sequence[ConsistencyEvent], row: int) -> ConsistencyEvent:
    for event in found:
        if event.onset == row:
            return event
    for event in found:
        if event.peak_at == row:
            return event
    raise SystemExit(f"no detector event for alert row {row}")


def _count(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise SystemExit(f"expected an integer, got {value!r}")
    return value


def _number(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise SystemExit(f"expected a number, got {value!r}")
    return float(value)


def _control(plants: Sequence[Mapping[str, object]]) -> dict[str, int]:
    return {
        "caught": sum(1 for plant in plants if bool(plant["caught_tamper"])),
        "alerts": sum(_count(plant["alerts"]) for plant in plants),
        "quiet_alerts": sum(_count(plant["quiet_alerts"]) for plant in plants),
    }


def _fit(caught: Sequence[Mapping[str, object]], control: Mapping[str, int]) -> dict[str, object]:
    pairs = events_of(caught)
    baseline = score_labels(pairs, apply_baseline(pairs))
    params, rules, tried = choose_rules(pairs)
    fall_short = (_number(rules["accuracy"]) < _number(baseline["accuracy"]) + 0.05) or (
        _count(rules["safety"]) != 0
    )
    choice: dict[str, object] = {
        "path": "rules",
        "slack": params.slack,
        "freeze_ratio": params.freeze_ratio,
        "train_floor": params.train_floor,
        "replay_gap": params.replay_gap,
        "fall_short": fall_short,
        "tried": tried,
        "rule_accuracy": rules["accuracy"],
        "rule_safety": rules["safety"],
        "rule_confusion": rules["confusion"],
    }
    arm = {"arm": RESULT_NAME, **rules}
    if fall_short:
        model_report = fit_model(pairs, params, _OUT / "model.json")
        model_score = model_report["score"]
        if not isinstance(model_score, dict):
            raise SystemExit("model score missing")
        choice["model"] = model_report["model"]
        choice["threshold"] = model_report["threshold"]
        choice["model_accuracy"] = model_score["accuracy"]
        choice["model_safety"] = model_score["safety"]
        better = _count(model_score["safety"]) < _count(rules["safety"]) or (
            _count(model_score["safety"]) == _count(rules["safety"])
            and _number(model_score["accuracy"]) > _number(rules["accuracy"])
        )
        if better:
            choice["path"] = "model"
            arm = {"arm": RESULT_NAME, **model_score}
    (_OUT / "choice.json").write_text(json.dumps(choice, indent=2) + "\n", encoding="utf-8")
    return {
        "half": "fit",
        "control": {"arm": CONDITIONED, **control},
        "caught_events": len(pairs),
        "choice": choice,
        "arm": arm,
        "baseline": {"arm": BASELINE_NAME, **baseline},
    }


def _check(caught: Sequence[Mapping[str, object]], control: Mapping[str, int]) -> dict[str, object]:
    choice = json.loads((_OUT / "choice.json").read_text(encoding="utf-8"))
    params = RuleParams(
        int(choice["slack"]),
        float(choice["freeze_ratio"]),
        float(choice["train_floor"]),
        float(choice["replay_gap"]),
    )
    pairs = events_of(caught)
    baseline = score_labels(pairs, apply_baseline(pairs))
    if choice["path"] == "rules":
        assigned = apply_rules(pairs, params)
        sentences = [label_rules(event, params).sentence for event, _truth in pairs]
    else:
        stored = json.loads((_OUT / "model.json").read_text(encoding="utf-8"))
        assigned, sentences = predict_model(pairs, params, stored, float(choice["threshold"]))
    arm = score_labels(pairs, assigned)
    return {
        "half": "check",
        "control": {"arm": CONDITIONED, **control},
        "caught_events": len(pairs),
        "path": choice["path"],
        "choice": choice,
        "arm": {"arm": RESULT_NAME, **arm},
        "baseline": {"arm": BASELINE_NAME, **baseline},
        "intervals_separated": separated(arm, baseline),
        "labels": [
            {
                "family": event.family,
                "seed": event.seed,
                "at": event.alert_at.isoformat(),
                "truth": truth,
                "label": label,
                "sentence": sentence,
            }
            for (event, truth), label, sentence in zip(pairs, assigned, sentences, strict=True)
        ],
    }


if __name__ == "__main__":
    main()
