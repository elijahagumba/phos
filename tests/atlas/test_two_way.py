"""Two-way labels follow propagation and the one-signal baseline."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import numpy

from phos.atlas.three_way import CaughtEvent
from phos.atlas.two_way import (
    PLANT_CHANGED,
    READING_WRONG,
    baseline_label,
    choose_slack,
    propagation_label,
    true_class,
)


def _event(*, neighbour_follows: bool, members: tuple[int, ...] = (0,)) -> CaughtEvent:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    times = tuple(start + timedelta(seconds=index) for index in range(20))
    loop = numpy.zeros((20, 2), dtype=numpy.float32)
    loop[5:12, 0] = 2.0
    if neighbour_follows:
        loop[8:14, 1] = 2.0
    values = numpy.linspace(0.0, 19.0, 20).reshape(20, 1)
    values = numpy.hstack([values, values + 1.0])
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
        links=((0, 1, 5),),
        loop=loop,
        values=values,
        residual=residual,
        train=train,
        train_residual=train - train.mean(axis=0),
        schedule=(),
        times=times,
    )


def test_true_class_maps_the_four_pool_classes() -> None:
    assert true_class("process_fault") == PLANT_CHANGED
    assert true_class("instrument_fault") == READING_WRONG
    assert true_class("tampering") == READING_WRONG
    assert true_class("normal") is None


def test_baseline_one_signal_is_a_wrong_reading() -> None:
    assert baseline_label((0,)) == READING_WRONG


def test_baseline_two_signals_is_a_plant_change() -> None:
    assert baseline_label((0, 1)) == PLANT_CHANGED


def test_a_departure_that_travels_is_a_plant_change() -> None:
    assert propagation_label(_event(neighbour_follows=True), slack=5) == PLANT_CHANGED


def test_a_departure_that_does_not_travel_is_a_wrong_reading() -> None:
    assert propagation_label(_event(neighbour_follows=False), slack=5) == READING_WRONG


def test_choose_slack_prefers_the_smaller_slack_on_a_tie() -> None:
    pairs = [
        (_event(neighbour_follows=True), PLANT_CHANGED),
        (_event(neighbour_follows=False), READING_WRONG),
    ]
    slack, accuracy = choose_slack(pairs)
    assert slack == 0
    assert accuracy == 1.0
