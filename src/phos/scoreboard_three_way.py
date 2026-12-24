"""Three-way labels for the daily practice-plant scoreboard.

The frozen path is the logistic model chosen on FIT after the rules fell
short. CHECK was scored once. Champion and range-rate still do not label.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Final

import numpy
from numpy.typing import NDArray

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
    CaughtEvent,
    Label,
    RuleParams,
    learned_links,
    rule_evidence,
    true_class,
)

FROZEN_PARAMS: Final = RuleParams(slack=15, freeze_ratio=0.0, train_floor=0.0, replay_gap=0.1)
FROZEN_THRESHOLD: Final = 0.85
_CLASSES: Final = ("fault", "routine", "tampering")
_COEF: Final = numpy.array(
    [
        [
            -0.21795662938068225,
            0.173387053178238,
            -0.4151051534547573,
            -0.168970496127928,
            0.09448701059485418,
            0.11867313011310558,
            -0.33026928320886145,
            -0.051152297744950254,
            0.12343745525904758,
            0.27236018414493846,
            -0.11271494777033315,
            0.31397160688791936,
        ],
        [
            0.4960574600027844,
            -0.34003110497504657,
            0.2930708628551511,
            0.5139649146073035,
            -0.25881309252243273,
            -0.05942751413254524,
            0.7528547515824892,
            0.5839601064072087,
            -0.2581489966539558,
            -0.20843767704489252,
            -0.2122103901823327,
            -0.08753502319292825,
        ],
        [
            -0.2781008306221078,
            0.16664405179681835,
            0.12203429059960023,
            -0.3449944184793932,
            0.16432608192759224,
            -0.05924561598056031,
            -0.422585468373632,
            -0.5328078086622806,
            0.13471154139490957,
            -0.063922507100037,
            0.3249253379526619,
            -0.22643658369500735,
        ],
    ],
    dtype=numpy.float64,
)
_INTERCEPT: Final = numpy.array(
    [1.963388926734887, -3.349574970810011, 1.3861860440751976],
    dtype=numpy.float64,
)
_KINDS: Final = ("fault", "tampering", "routine")

_Float = NDArray[numpy.float64]


def plant_labels(
    *,
    train: _Float,
    scored: _Float,
    times: tuple[datetime, ...],
    names: tuple[str, ...],
    interval: float,
    schedule: tuple[tuple[datetime, datetime, tuple[str, ...]], ...],
    tamper: tuple[datetime, datetime] | None,
    faults: Sequence[tuple[datetime, datetime]],
    routine: Sequence[tuple[datetime, datetime]],
) -> list[tuple[str, str]]:
    """Label conditioned caught events on one practice plant."""
    windows = windows_for_period(interval)
    files = [TrainFile(values=train, attack=numpy.zeros(train.shape[0], dtype=bool))]
    model = fit_conditioned(files, windows)
    loop, _rng = feature_components(model, scored)
    predicted, _width = loop_expectation(model, scored)
    train_predicted, _train_width = loop_expectation(model, train)
    found = events(feature_scores(model, scored), windows=model.windows)
    clock = numpy.array([instant.timestamp() for instant in times], dtype=numpy.float64)
    rows, _cols, _strength = budget_alerts(found, clock, model.windows)
    links = learned_links(names, model)
    residual = scored - predicted
    train_residual = train - train_predicted
    labelled: list[tuple[str, str]] = []
    for row in rows:
        instant = times[row]
        truth = true_class(instant, tamper, faults, routine)
        if truth is None:
            continue
        event = _event_for(found, row)
        caught = CaughtEvent(
            family="",
            seed=0,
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
        )
        labelled.append((truth, label_event(caught).kind))
    return labelled


def _event_for(found: Sequence[ConsistencyEvent], row: int) -> ConsistencyEvent:
    for event in found:
        if event.onset == row:
            return event
    for event in found:
        if event.peak_at == row:
            return event
    raise ValueError(f"no detector event for alert row {row}")


def label_event(event: CaughtEvent) -> Label:
    """Name one caught event with the frozen FIT model."""
    features = numpy.asarray(rule_evidence(event, FROZEN_PARAMS), dtype=numpy.float64)
    logits = _COEF @ features + _INTERCEPT
    shifted = logits - float(logits.max())
    exp = numpy.exp(shifted)
    proba = exp / float(exp.sum())
    best = int(numpy.argmax(proba))
    kind = _CLASSES[best]
    if kind in {"fault", "routine"} and float(proba[best]) >= FROZEN_THRESHOLD:
        chosen = kind
    else:
        chosen = "tampering"
    members = int(features[0])
    departing = int(features[1])
    contradictions = int(features[2])
    return Label(
        chosen,
        f"The model named {chosen}: {members} member signals, {departing} departing, "
        f"{contradictions} with no neighbour following.",
    )


def confusion_of(rows: Sequence[tuple[str, str]]) -> dict[str, dict[str, int]]:
    """True class by assigned label."""
    table = {truth: dict.fromkeys(_KINDS, 0) for truth in _KINDS}
    for truth, label in rows:
        table[truth][label] += 1
    return table


def accuracy_of(rows: Sequence[tuple[str, str]]) -> float | None:
    """Share of labelled caught events whose name matches the true class."""
    if not rows:
        return None
    return sum(1 for truth, label in rows if truth == label) / len(rows)


def safety_of(rows: Sequence[tuple[str, str]]) -> int:
    """Caught tampers named fault or routine."""
    return sum(1 for truth, label in rows if truth == "tampering" and label != "tampering")
