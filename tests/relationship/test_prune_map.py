"""A prune drops a lag or an unstable edge, and it does not invent a pair."""

from __future__ import annotations

import numpy

from phos.atlas.consistency import TrainFile, fit
from phos.prune_map import significant_edges, stable_edges, strongest_lag
from phos.relationship import Edge, compare_edges, kept_edges


def test_strongest_lag_keeps_the_pair_and_drops_the_weaker_lag() -> None:
    edges = (
        Edge("b", "a", 0, 0.4),
        Edge("b", "a", 5, 0.9),
        Edge("b", "c", 0, -0.3),
    )
    kept = strongest_lag(edges)
    assert [(edge.source, edge.lag) for edge in kept] == [("a", 5), ("c", 0)]
    count = compare_edges(kept, {"b": ("a",)})
    assert count.found == 1
    assert count.invented == 1


def test_an_edge_kept_on_two_windows_is_not_stable() -> None:
    full = (Edge("b", "a", 0, 0.5), Edge("b", "c", 0, 0.4))
    windows = (
        (Edge("b", "a", 0, 0.4), Edge("b", "c", 0, 0.3)),
        (Edge("b", "a", 0, 0.5),),
        (Edge("b", "a", 0, 0.2), Edge("b", "c", 0, -0.3)),
        (Edge("b", "c", 0, 0.3),),
    )
    kept = stable_edges(full, windows)
    assert [(edge.source, edge.lag) for edge in kept] == [("a", 0)]


def test_a_coefficient_inside_its_noise_is_dropped() -> None:
    rng = numpy.random.default_rng(20261221)
    n = 800
    driver = rng.normal(size=n)
    noise = rng.normal(size=n)
    target = driver + 0.05 * rng.normal(size=n)
    values = numpy.column_stack([driver, target, noise])
    model = fit([TrainFile(values=values, attack=numpy.zeros(n, dtype=bool))])
    names = ("a", "b", "c")
    live = [int(index) for index in model.live]
    edges = kept_edges(names, live, model.windows.lags, model.weights)
    kept = significant_edges(
        edges,
        names,
        values,
        model.mean,
        model.spread,
        [int(index) for index in model.live],
        model.windows.lags,
        model.weights,
        model.windows.fit_step,
    )
    sources = {edge.source for edge in kept if edge.target == "b"}
    assert "a" in sources
    assert "c" not in sources
