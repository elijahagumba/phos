"""A kept edge matches a declared driver, and a strong stranger counts as invented."""

from __future__ import annotations

import numpy

from phos.relationship import compare_edges, kept_edges, picture


def test_a_declared_driver_above_the_cutoff_is_found_and_a_weak_one_is_not() -> None:
    # Columns a, b, c. Two lags. b is predicted by a at lag 0 (weight 1) and by c (0.05).
    weights = numpy.zeros((7, 3))
    weights[0, 1] = 1.0
    weights[2, 1] = 0.05
    edges = kept_edges(("a", "b", "c"), (0, 1, 2), (0, 5), weights)
    count = compare_edges(edges, {"b": ("a",)})
    assert [(edge.source, edge.lag) for edge in edges if edge.target == "b"] == [("a", 0)]
    assert count.found == 1
    assert count.declared == 1
    assert count.invented == 0
    assert count.no_ground_truth is False


def test_a_strong_stranger_is_invented() -> None:
    weights = numpy.zeros((7, 3))
    weights[0, 1] = 1.0
    weights[2, 1] = 0.4
    edges = kept_edges(("a", "b", "c"), (0, 1, 2), (0, 5), weights)
    count = compare_edges(edges, {"b": ("a",)})
    assert count.found == 1
    assert count.invented == 1


def test_an_empty_coupling_list_is_no_ground_truth() -> None:
    weights = numpy.zeros((2, 1))
    edges = kept_edges(("a",), (0,), (0,), weights)
    count = compare_edges(edges, {})
    assert count.no_ground_truth is True
    assert count.found == 0
    assert count.invented == 0
    assert "no ground truth" in picture("plant", ("a",), edges, count)


def test_a_signals_own_lag_is_not_an_edge() -> None:
    weights = numpy.zeros((5, 2))
    weights[0, 0] = 5.0
    edges = kept_edges(("a", "b"), (0, 1), (0, 5), weights)
    assert all(edge.source != edge.target for edge in edges)
