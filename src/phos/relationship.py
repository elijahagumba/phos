"""The champion's learned predictors, compared with a plant spec's couplings.

Reads `fit` and does not change it. A kept edge is a lag whose absolute
weight is at least 0.02 and at least a tenth of the strongest weight into
that signal. The intercept and a signal's own lags are not edges.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final

import numpy
from numpy.typing import NDArray

__all__ = [
    "ABSOLUTE_FLOOR",
    "RELATIVE_FLOOR",
    "Edge",
    "MapCount",
    "compare_edges",
    "kept_edges",
    "picture",
]

ABSOLUTE_FLOOR: Final = 0.02
RELATIVE_FLOOR: Final = 0.1

_Float = NDArray[numpy.float64]


@dataclass(frozen=True)
class Edge:
    """One kept predictor of one signal."""

    target: str
    source: str
    lag: int
    weight: float


@dataclass(frozen=True)
class MapCount:
    """How the kept edges sit against the declared drivers.

    ``no_ground_truth`` is set when the spec names no couplings. Found and
    invented stay at zero in that case, and the caller must not treat them
    as a score.
    """

    declared: int
    found: int
    invented: int
    no_ground_truth: bool


def kept_edges(
    names: Sequence[str],
    live: Sequence[int],
    lags: Sequence[int],
    weights: _Float,
) -> tuple[Edge, ...]:
    """Return the kept edges in the champion's weight matrix.

    Args:
        names: Signal key for every column, in fit order.
        live: Column indices the fit treated as varying.
        lags: Lags, in the order the weight rows use.
        weights: ``(n_live * n_lags + 1, n_live)`` as `fit` returns.

    Raises:
        ValueError: If the matrix is not shaped for these live columns and lags.
    """
    n_live = len(live)
    if weights.shape != (n_live * len(lags) + 1, n_live):
        raise ValueError(
            f"weights are {weights.shape}, expected {(n_live * len(lags) + 1, n_live)}"
        )
    found: list[Edge] = []
    for target_at, target_col in enumerate(live):
        strongest = 0.0
        cells: list[tuple[int, int, float]] = []
        for lag_at, lag in enumerate(lags):
            for source_at, source_col in enumerate(live):
                if source_col == target_col:
                    continue
                weight = float(weights[lag_at * n_live + source_at, target_at])
                cells.append((source_col, lag, weight))
                strongest = max(strongest, abs(weight))
        if strongest < ABSOLUTE_FLOOR:
            continue
        floor = max(ABSOLUTE_FLOOR, RELATIVE_FLOOR * strongest)
        for source_col, lag, weight in cells:
            if abs(weight) >= floor:
                found.append(
                    Edge(
                        target=names[target_col],
                        source=names[source_col],
                        lag=lag,
                        weight=weight,
                    )
                )
    return tuple(found)


def compare_edges(edges: Sequence[Edge], drivers: Mapping[str, Sequence[str]]) -> MapCount:
    """Count declared links found and source-target pairs the spec does not name.

    Args:
        edges: Kept edges.
        drivers: Declared drivers of each driven signal. An empty mapping is
            no ground truth, not a plant whose every edge is an invention.
    """
    if not drivers:
        return MapCount(declared=0, found=0, invented=0, no_ground_truth=True)
    declared = sum(len(sources) for sources in drivers.values())
    kept_pairs = {(edge.target, edge.source) for edge in edges}
    found = 0
    for target, sources in drivers.items():
        for source in sources:
            if (target, source) in kept_pairs:
                found += 1
    invented = sum(1 for target, source in kept_pairs if source not in drivers.get(target, ()))
    return MapCount(declared=declared, found=found, invented=invented, no_ground_truth=False)


def picture(plant_id: str, names: Sequence[str], edges: Sequence[Edge], count: MapCount) -> str:
    """An SVG that lists each signal and the predictors kept for it."""
    lines = [plant_id, ""]
    by_target: dict[str, list[Edge]] = {name: [] for name in names}
    for edge in edges:
        by_target.setdefault(edge.target, []).append(edge)
    for name in names:
        rows = by_target.get(name, [])
        lines.append(name)
        if not rows:
            lines.append("    no predictor above the cutoff")
            continue
        for edge in sorted(rows, key=lambda item: -abs(item.weight)):
            lines.append(f"    from {edge.source} at lag {edge.lag}, weight {edge.weight:.3f}")
    lines.append("")
    if count.no_ground_truth:
        lines.append("no ground truth")
    else:
        lines.append(
            f"found {count.found} of {count.declared} declared links, invented {count.invented}"
        )
    body = "\n".join(_escape(line) for line in lines)
    height = 16 * (len(lines) + 1)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" width="760" height="{height}">\n'
        '<rect width="100%" height="100%" fill="#ffffff"/>\n'
        '<text x="12" y="16" font-family="ui-monospace, monospace" font-size="12" '
        'xml:space="preserve">\n'
        f"{_tspans(body)}"
        "</text>\n</svg>\n"
    )


def _escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _tspans(body: str) -> str:
    rows = []
    for index, line in enumerate(body.split("\n")):
        dy = "16" if index else "0"
        rows.append(f'<tspan x="12" dy="{dy}">{line if line else " "}</tspan>')
    return "\n".join(rows) + "\n"
