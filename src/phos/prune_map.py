"""Prune a relationship map. The champion fit is read and not changed.

Found and invented stay pair counts. A prune may drop a lag. It may not add
an edge the full fit did not keep.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Final

import numpy
from numpy.typing import NDArray

from phos.atlas.consistency import RIDGE
from phos.relationship import Edge

__all__ = [
    "WINDOWS",
    "WINDOWS_NEEDED",
    "significant_edges",
    "stable_edges",
    "strongest_lag",
]

WINDOWS: Final = 4
WINDOWS_NEEDED: Final = 3

_Float = NDArray[numpy.float64]


def strongest_lag(edges: Sequence[Edge]) -> tuple[Edge, ...]:
    """Keep the lag with the largest absolute weight for each target and source."""
    best: dict[tuple[str, str], Edge] = {}
    for edge in edges:
        key = (edge.target, edge.source)
        held = best.get(key)
        if held is None or abs(edge.weight) > abs(held.weight):
            best[key] = edge
        elif abs(edge.weight) == abs(held.weight) and edge.lag < held.lag:
            best[key] = edge
    return tuple(best[key] for key in sorted(best))


def stable_edges(full: Sequence[Edge], window_edges: Sequence[Sequence[Edge]]) -> tuple[Edge, ...]:
    """Keep a full-fit edge that the same lag and sign keep on enough windows."""
    if len(window_edges) != WINDOWS:
        raise ValueError(f"expected {WINDOWS} windows, got {len(window_edges)}")
    kept: list[Edge] = []
    for edge in full:
        votes = 0
        for edges in window_edges:
            match = _same_lag(edges, edge)
            if match is not None and _same_sign(match.weight, edge.weight):
                votes += 1
        if votes >= WINDOWS_NEEDED:
            kept.append(edge)
    return tuple(kept)


def significant_edges(
    edges: Sequence[Edge],
    names: Sequence[str],
    values: _Float,
    mean: _Float,
    spread: _Float,
    live: Sequence[int],
    lags: Sequence[int],
    weights: _Float,
    fit_step: int,
) -> tuple[Edge, ...]:
    """Keep a mapped edge whose ridge coefficient clears a Bonferroni normal test."""
    live_index = [int(index) for index in live]
    n_live = len(live_index)
    if 0 not in lags:
        raise ValueError("the champion design needs lag 0")
    if weights.shape != (n_live * len(lags) + 1, n_live):
        raise ValueError("weights are not shaped for these live columns and lags")
    z = (values - mean) / spread
    rows = numpy.arange(max(lags), z.shape[0], fit_step)
    design = numpy.hstack(
        [z[rows - lag][:, live_index] for lag in lags] + [numpy.ones((rows.size, 1))]
    )
    gram = design.T @ design
    by_name = {name: at for at, name in enumerate(names)}
    cache: dict[int, tuple[NDArray[numpy.float64], NDArray[numpy.intp], float]] = {}
    kept: list[Edge] = []
    for edge in edges:
        target_col = by_name[edge.target]
        source_col = by_name[edge.source]
        if target_col not in live_index or source_col not in live_index:
            continue
        target_at = live_index.index(target_col)
        if target_at not in cache:
            cache[target_at] = _target_test(design, gram, weights, live_index, lags, target_at)
        p_value, columns, threshold = cache[target_at]
        column = list(lags).index(edge.lag) * n_live + live_index.index(source_col)
        where = numpy.flatnonzero(columns == column)
        if where.size == 1 and float(p_value[int(where[0])]) < threshold:
            kept.append(edge)
    return tuple(kept)


def _target_test(
    design: _Float,
    gram: _Float,
    weights: _Float,
    live: Sequence[int],
    lags: Sequence[int],
    target_at: int,
) -> tuple[NDArray[numpy.float64], NDArray[numpy.intp], float]:
    n_live = len(live)
    width = n_live * len(lags)
    own = [lag_index * n_live + target_at for lag_index in range(len(lags))]
    keep = numpy.setdiff1d(numpy.arange(width + 1), own)
    held = gram[numpy.ix_(keep, keep)]
    ridge = held + RIDGE * numpy.eye(keep.size)
    beta = weights[keep, target_at]
    fitted = design[:, keep] @ beta
    response = design[:, list(lags).index(0) * n_live + target_at]
    error = response - fitted
    s2 = float(numpy.mean(error * error))
    inverse = numpy.linalg.inv(ridge)
    covariance = s2 * inverse @ held @ inverse
    se = numpy.sqrt(numpy.maximum(numpy.diag(covariance), 0.0))
    z = numpy.divide(beta, se, out=numpy.zeros_like(beta), where=se > 0)
    p_value = numpy.array([math.erfc(abs(float(value)) / math.sqrt(2.0)) for value in z])
    return p_value, keep, 0.05 / keep.size


def _same_lag(edges: Sequence[Edge], edge: Edge) -> Edge | None:
    for held in edges:
        if held.target == edge.target and held.source == edge.source and held.lag == edge.lag:
            return held
    return None


def _same_sign(left: float, right: float) -> bool:
    return (left > 0.0 and right > 0.0) or (left < 0.0 and right < 0.0)
