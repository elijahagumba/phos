"""Persistence, merge, and scheduled context keep only the declared alerts."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import numpy

from phos.atlas.quieter import context_keep, merge_keep, persist_samples, persist_scores


def test_persist_samples_matches_the_window_rounding() -> None:
    assert persist_samples(0, 79.0) == 1
    assert persist_samples(60, 79.0) == 1
    assert persist_samples(120, 79.0) == 2
    assert persist_samples(30, 3.0) == 10


def test_a_one_sample_spike_is_not_an_alert_when_persistence_is_two() -> None:
    scores = numpy.zeros((6, 1), dtype=numpy.float32)
    scores[2, 0] = 3.0
    scores[4, 0] = 3.0
    scores[5, 0] = 3.0
    kept = persist_scores(scores, 2)
    assert float(kept[2, 0]) == 0.0
    assert float(kept[4, 0]) == 0.0
    assert float(kept[5, 0]) == 3.0


def test_persistence_of_one_leaves_the_scores() -> None:
    scores = numpy.array([[0.0, 2.0], [1.5, 0.0]], dtype=numpy.float32)
    assert persist_scores(scores, 1) is scores


def test_merge_keeps_the_strongest_alert_in_the_window() -> None:
    rows = [10, 12, 40]
    scores = [2.0, 5.0, 3.0]
    assert merge_keep(rows, scores, 5) == [1, 2]


def test_merge_window_zero_keeps_every_alert() -> None:
    assert merge_keep([1, 2], [1.0, 2.0], 0) == [0, 1]


def test_scheduled_context_drops_an_alert_inside_the_declared_window() -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    times = tuple(start + timedelta(seconds=index) for index in range(5))
    windows = ((times[1], times[3]),)
    assert context_keep(times, [0, 2, 4], windows) == [0, 2]
