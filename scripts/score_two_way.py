#!/usr/bin/env python3
"""Score two-way labels on one half of the scoreboard v2 pool.

FIT chooses slack. CHECK is scored once. Does not modify the champion
or retune conditioned.

Usage::

    uv run python scripts/score_two_way.py fit
    uv run python scripts/score_two_way.py check
"""

from __future__ import annotations

import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Final

import numpy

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
from phos.atlas.three_way import CaughtEvent, learned_links
from phos.atlas.two_way import (
    BASELINE_NAME,
    PLANT_CHANGED,
    READING_WRONG,
    RESULT_NAME,
    baseline_label,
    choose_slack,
    propagation_label,
    true_class,
)
from phos.scoreboard_v2 import ClassKind, PoolEntry, load_pool, rebuild

_ROOT = Path(__file__).resolve().parents[1]
_OUT = _ROOT / "experiments" / "2026-12-24-two-way"
_POOL = _OUT / "pool.json"
_BOOT: Final = 20261224
_KINDS: Final = (PLANT_CHANGED, READING_WRONG)


def main() -> None:
    """Score one split half."""
    if len(sys.argv) != 2 or sys.argv[1] not in {"fit", "check"}:
        raise SystemExit("usage: score_two_way.py fit|check")
    half = sys.argv[1]
    entries = [entry for entry in load_pool(_POOL) if entry.half == half]
    if len(entries) != 50:
        raise SystemExit(f"{half}: expected 50 plants, found {len(entries)}")
    counts = {kind.value: 0 for kind in ClassKind}
    for entry in entries:
        counts[entry.kind.value] += 1
    caught: list[tuple[CaughtEvent, str]] = []
    plants_caught = {kind.value: 0 for kind in ClassKind}
    plants_of = {kind.value: 0 for kind in ClassKind}
    for entry in entries:
        plants_of[entry.kind.value] += 1
        rows = _caught(entry)
        if rows:
            plants_caught[entry.kind.value] += 1
        caught.extend(rows)
    control = {
        "plants": len(entries),
        "counts": counts,
        "plants_caught": plants_caught,
        "plants_of": plants_of,
        "caught_events": len(caught),
    }
    report = _fit(caught, control) if half == "fit" else _check(caught, control)
    path = _OUT / f"score-{half}.json"
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(path)
    print(half, "caught_events", report["caught_events"])
    print(half, "arm", report["arm"])
    print(half, "baseline", report["baseline"])


def _caught(entry: PoolEntry) -> list[tuple[CaughtEvent, str]]:
    truth = true_class(entry.kind.value)
    drawn, train, scored, times = rebuild(entry)
    interval = float(drawn.spec.scan_period_seconds or 1.0)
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
    if truth is None or entry.started_at is None or entry.ended_at is None:
        return []
    names = tuple(signal.key for signal in drawn.spec.signals)
    links = learned_links(names, model)
    residual = scored - predicted
    train_residual = train - train_predicted
    caught: list[tuple[CaughtEvent, str]] = []
    for row in rows:
        instant = times[row]
        if not (entry.started_at <= instant <= entry.ended_at):
            continue
        event = _event_for(found, row)
        caught.append(
            (
                CaughtEvent(
                    family=entry.family,
                    seed=entry.seed,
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
                    schedule=(),
                    times=times,
                ),
                truth,
            )
        )
    return caught


def _event_for(found: Sequence[ConsistencyEvent], row: int) -> ConsistencyEvent:
    for event in found:
        if event.onset == row:
            return event
    for event in found:
        if event.peak_at == row:
            return event
    raise SystemExit(f"no detector event for alert row {row}")


def _fit(
    caught: Sequence[tuple[CaughtEvent, str]], control: Mapping[str, object]
) -> dict[str, object]:
    slack, _accuracy = choose_slack(caught)
    arm = _score(caught, [propagation_label(event, slack) for event, _truth in caught])
    baseline = _score(caught, [baseline_label(event.members) for event, _truth in caught])
    choice = {"slack": slack, "fit_accuracy": arm["accuracy"]}
    (_OUT / "choice.json").write_text(json.dumps(choice, indent=2) + "\n", encoding="utf-8")
    return {
        "half": "fit",
        "control": control,
        "caught_events": len(caught),
        "choice": choice,
        "arm": {"arm": RESULT_NAME, **arm},
        "baseline": {"arm": BASELINE_NAME, **baseline},
    }


def _check(
    caught: Sequence[tuple[CaughtEvent, str]], control: Mapping[str, object]
) -> dict[str, object]:
    choice = json.loads((_OUT / "choice.json").read_text(encoding="utf-8"))
    slack = int(choice["slack"])
    assigned = [propagation_label(event, slack) for event, _truth in caught]
    baseline_assigned = [baseline_label(event.members) for event, _truth in caught]
    arm = _score(caught, assigned)
    baseline = _score(caught, baseline_assigned)
    return {
        "half": "check",
        "control": control,
        "caught_events": len(caught),
        "choice": choice,
        "arm": {"arm": RESULT_NAME, **arm},
        "baseline": {"arm": BASELINE_NAME, **baseline},
        "intervals_separated": _separated(arm, baseline),
        "labels": [
            {
                "family": event.family,
                "seed": event.seed,
                "at": event.alert_at.isoformat(),
                "truth": truth,
                "label": label,
            }
            for (event, truth), label in zip(caught, assigned, strict=True)
        ],
    }


def _score(pairs: Sequence[tuple[CaughtEvent, str]], assigned: Sequence[str]) -> dict[str, object]:
    confusion = {truth: dict.fromkeys(_KINDS, 0) for truth in _KINDS}
    flags: list[int] = []
    wrong_as_plant = 0
    wrong_of = 0
    for (_event, truth), label in zip(pairs, assigned, strict=True):
        confusion[truth][label] += 1
        flags.append(int(label == truth))
        if truth == READING_WRONG:
            wrong_of += 1
            if label == PLANT_CHANGED:
                wrong_as_plant += 1
    accuracy = (sum(flags) / len(flags)) if flags else 0.0
    low, high = _interval(flags)
    rate = (wrong_as_plant / wrong_of) if wrong_of else 0.0
    return {
        "accuracy": accuracy,
        "low": low,
        "high": high,
        "n": len(pairs),
        "correct": sum(flags),
        "wrong_reading_called_plant_change": wrong_as_plant,
        "wrong_reading_of": wrong_of,
        "wrong_reading_called_plant_change_rate": rate,
        "confusion": confusion,
    }


def _interval(flags: Sequence[int]) -> tuple[float, float]:
    if not flags:
        return 0.0, 0.0
    values = numpy.asarray(list(flags), dtype=numpy.float64)
    rng = numpy.random.default_rng(_BOOT)
    sample = numpy.empty(1000, dtype=numpy.float64)
    for index in range(1000):
        sample[index] = float(rng.choice(values, size=values.size, replace=True).mean())
    low, high = numpy.quantile(sample, [0.025, 0.975])
    return float(low), float(high)


def _number(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise SystemExit(f"expected a number, got {value!r}")
    return float(value)


def _separated(left: Mapping[str, object], right: Mapping[str, object]) -> int:
    left_low, left_high = _number(left["low"]), _number(left["high"])
    right_low, right_high = _number(right["low"]), _number(right["high"])
    overlap = not (left_high < right_low or right_high < left_low)
    return 0 if overlap else 1


if __name__ == "__main__":
    main()
