"""Three-way labels follow the declared tests and the one-signal baseline."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy

from phos.atlas.three_way import CaughtEvent, RuleParams, baseline_label, label_rules, true_class
from phos.scoreboard_three_way import FROZEN_THRESHOLD, accuracy_of, confusion_of, safety_of


def _event(
    *,
    members: tuple[int, ...] = (0,),
    links: tuple[tuple[int, int, int], ...] = ((0, 1, 5),),
    freeze: bool = False,
    neighbour_follows: bool = False,
) -> CaughtEvent:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    times = tuple(start + timedelta(seconds=index) for index in range(20))
    loop = numpy.zeros((20, 2), dtype=numpy.float32)
    loop[5:12, 0] = 2.0
    if neighbour_follows:
        loop[8:14, 1] = 2.0
    values = numpy.linspace(0.0, 19.0, 20).reshape(20, 1)
    values = numpy.hstack([values, values + 1.0])
    if freeze:
        values[5:12, 0] = 5.0
    residual = values - values.mean(axis=0)
    train = numpy.linspace(0.0, 39.0, 40).reshape(40, 1)
    train = numpy.hstack([train, train + 1.0])
    return CaughtEvent(
        family="toy",
        seed=1,
        alert_at=times[6],
        start=5,
        end=12,
        members=members,
        names=("a", "b"),
        links=links,
        loop=loop,
        values=values,
        residual=residual,
        train=train,
        train_residual=train - train.mean(axis=0),
        schedule=(),
        times=times,
    )


def test_baseline_one_signal_is_tampering() -> None:
    assert baseline_label((0,)).kind == "tampering"


def test_baseline_two_signals_is_fault() -> None:
    assert baseline_label((0, 1)).kind == "fault"


def test_tampering_wins_an_overlap() -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    instant = start + timedelta(seconds=3)
    assert (
        true_class(
            instant,
            (start, start + timedelta(seconds=5)),
            ((start, start + timedelta(seconds=5)),),
            ((start, start + timedelta(seconds=5)),),
        )
        == "tampering"
    )


def test_a_departing_signal_with_no_neighbour_is_tampering() -> None:
    params = RuleParams(slack=5, freeze_ratio=0.05, train_floor=0.0, replay_gap=0.2)
    label = label_rules(_event(links=()), params)
    assert label.kind == "tampering"


def test_a_freeze_on_a_moving_training_signal_is_tampering() -> None:
    params = RuleParams(slack=5, freeze_ratio=0.05, train_floor=0.0, replay_gap=0.2)
    label = label_rules(_event(freeze=True, neighbour_follows=True), params)
    assert label.kind == "tampering"


def test_propagation_without_a_tamper_test_is_fault() -> None:
    params = RuleParams(slack=5, freeze_ratio=0.0, train_floor=1e9, replay_gap=2.0)
    label = label_rules(_event(neighbour_follows=True, links=((0, 1, 5), (1, 0, 5))), params)
    assert label.kind == "fault"


def test_frozen_threshold_matches_the_fit_choice() -> None:
    stored = json.loads(
        Path("experiments/2026-12-22-three-way/model.json").read_text(encoding="utf-8")
    )
    assert stored["threshold"] == FROZEN_THRESHOLD
    assert stored["model"] == "logistic"


def test_safety_counts_a_tamper_named_fault() -> None:
    rows = [("tampering", "fault"), ("tampering", "tampering"), ("fault", "tampering")]
    assert safety_of(rows) == 1
    assert accuracy_of(rows) == 1 / 3
    assert confusion_of(rows)["tampering"]["fault"] == 1
