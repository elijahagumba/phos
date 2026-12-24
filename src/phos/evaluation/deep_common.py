"""Shared numpy pieces for the four deep baselines.

Windows never cross a file boundary. Scaling uses training rows only. Nothing here
reads a label or chooses a width.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from dataclasses import dataclass

import numpy
from numpy.typing import NDArray

__all__ = [
    "SEED",
    "MinMax",
    "apply_scale",
    "fit_scale",
    "live_columns",
    "nonoverlapping_batches",
    "place_ends",
    "select",
    "split_fraction",
    "take_windows",
    "window_batches",
]

SEED: int = 20261211
_Float = NDArray[numpy.float64]
_Int = NDArray[numpy.int64]


@dataclass(frozen=True)
class MinMax:
    """Training minimum and span of each kept column.

    Attributes:
        low: Training minimum, one value per live column.
        span: Training maximum minus the minimum. A constant column is not kept.
    """

    low: _Float
    span: _Float


def live_columns(files: Sequence[_Float]) -> _Int:
    """Return columns whose pooled training spread is above zero.

    Args:
        files: One matrix per training file, all with the same columns.

    Returns:
        Indexes of the columns that move.

    Raises:
        ValueError: When no file is given, the widths disagree, or nothing moves.
    """
    if not files:
        raise ValueError("a fit needs at least one training file")
    width = files[0].shape[1]
    for matrix in files:
        if matrix.ndim != 2 or matrix.shape[1] != width:
            raise ValueError("training files do not share a column count")
    low = numpy.min(numpy.stack([matrix.min(axis=0) for matrix in files]), axis=0)
    high = numpy.max(numpy.stack([matrix.max(axis=0) for matrix in files]), axis=0)
    live = numpy.flatnonzero(high - low > 0.0).astype(numpy.int64)
    if live.size == 0:
        raise ValueError("every column is constant in training")
    return live


def select(matrix: _Float, columns: _Int) -> _Float:
    """Return the live columns of one matrix."""
    return numpy.ascontiguousarray(matrix[:, columns], dtype=numpy.float64)


def fit_scale(files: Sequence[_Float]) -> MinMax:
    """Fit a per-column min-max on training rows.

    Args:
        files: Live-column training matrices.

    Returns:
        The training minimum and span.

    Raises:
        ValueError: When a column does not move. ``live_columns`` should have removed it.
    """
    low = numpy.min(numpy.stack([matrix.min(axis=0) for matrix in files]), axis=0)
    high = numpy.max(numpy.stack([matrix.max(axis=0) for matrix in files]), axis=0)
    span = high - low
    if numpy.any(span <= 0.0):
        raise ValueError("a live column has no training range")
    return MinMax(low=low.astype(numpy.float64), span=span.astype(numpy.float64))


def apply_scale(matrix: _Float, scale: MinMax) -> _Float:
    """Map rows into the training range. Values outside it stay outside it."""
    return ((matrix - scale.low) / scale.span).astype(numpy.float64)


def split_fraction(matrix: _Float, fraction: float = 0.8) -> tuple[_Float, _Float]:
    """Split one file in time. The last rows are the validation slice.

    Args:
        matrix: Rows in time order.
        fraction: Share kept for fitting.

    Returns:
        The fit rows and the validation rows.

    Raises:
        ValueError: When the fraction is not inside (0, 1) or either side is empty.
    """
    if not 0.0 < fraction < 1.0:
        raise ValueError(f"the fit fraction must be inside (0, 1), got {fraction}")
    cut = int(matrix.shape[0] * fraction)
    if cut < 1 or cut >= matrix.shape[0]:
        raise ValueError(f"a file of {matrix.shape[0]} rows cannot be split at {fraction}")
    return matrix[:cut], matrix[cut:]


def window_batches(
    n_rows: int, window: int, batch: int, rng: numpy.random.Generator
) -> Iterator[_Int]:
    """Yield shuffled start indexes of every full window, once.

    Args:
        n_rows: Rows in the file.
        window: Samples in one window.
        batch: How many windows one step holds.
        rng: The seeded generator. Each epoch gets one permutation.

    Yields:
        Start indexes, each of which begins a window that stays inside the file.
    """
    n_windows = n_rows - window + 1
    if n_windows < 1:
        return
    order = rng.permutation(n_windows).astype(numpy.int64)
    for start in range(0, n_windows, batch):
        yield order[start : start + batch]


def nonoverlapping_batches(
    n_rows: int, window: int, batch: int, rng: numpy.random.Generator
) -> Iterator[_Int]:
    """Yield shuffled starts of non-overlapping windows.

    The paper's Anomaly Transformer cuts the series into adjacent blocks of
    ``window`` rows. A tail shorter than one window is left out.

    Args:
        n_rows: Rows in the file.
        window: Samples in one window.
        batch: How many windows one step holds.
        rng: The seeded generator.

    Yields:
        Start indexes.
    """
    count = n_rows // window
    if count < 1:
        return
    order = rng.permutation(count).astype(numpy.int64) * window
    for start in range(0, count, batch):
        yield order[start : start + batch]


def take_windows(matrix: _Float, starts: _Int, window: int) -> _Float:
    """Return the windows that begin at ``starts``, oldest row first.

    Args:
        matrix: Rows by columns.
        starts: First row of each window.
        window: How many rows each window holds.

    Returns:
        ``(batch, window, columns)``.
    """
    offsets = numpy.arange(window, dtype=numpy.int64)
    rows = starts[:, None] + offsets[None, :]
    return numpy.ascontiguousarray(matrix[rows], dtype=numpy.float64)


def place_ends(n_rows: int, window: int, values: _Float, *, step: int = 1) -> _Float:
    """Put each window score on the row that window ends on. Other rows stay zero.

    Args:
        n_rows: Length of the series.
        window: Samples in one window.
        values: One score per window, in time order.
        step: How far the next window start moves. 1 is a sliding window. A step
            equal to ``window`` is the non-overlapping case.

    Returns:
        One score per row.
    """
    out = numpy.zeros(n_rows, dtype=numpy.float64)
    if values.size == 0:
        return out
    ends = window - 1 + numpy.arange(values.size, dtype=numpy.int64) * step
    keep = ends < n_rows
    out[ends[keep]] = values[: int(keep.sum())]
    return out
