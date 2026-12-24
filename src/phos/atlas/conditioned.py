"""Champion consistency, with near-constant training channels left out of the live set.

The champion treats a channel as live when its training standard deviation is
above 0. On these plants a still channel can have a two-dimensional standard
deviation near 1e-12, so it stays live. A later sensor fault on that channel is
then divided by that tiny spread, and every loop residual that used it explodes.

This arm uses the champion's fit, ranges, calibration and scoring, and changes
only the live rule: a channel is live when its training standard deviation is at
least ``SPREAD_FLOOR``. The floor was chosen on the FIT half of the 100 practice
plants. On FIT the largest still-channel standard deviation was 2.1e-12, and the
smallest moving-channel standard deviation was 0.004. 1e-6 sits in that gap.

``consistency.py`` is not modified. Result name: ``conditioned``.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

import numpy

from phos.atlas.consistency import (
    CALIBRATION_RANK,
    RESID_QUANTILE,
    THRESHOLD,
    ConsistencyModel,
    TrainFile,
    _all_episodes,
    _components,
    _fit_loop,
    _loop_residual,
)
from phos.atlas.consistency_windows import FROZEN_WINDOWS, Windows

__all__ = [
    "RESULT_NAME",
    "SPREAD_FLOOR",
    "fit_conditioned",
]

RESULT_NAME: Final = "conditioned"
#: Training standard deviation below this is treated as a constant channel.
SPREAD_FLOOR: Final = 1e-6


def fit_conditioned(
    train: Sequence[TrainFile],
    windows: Windows = FROZEN_WINDOWS,
    floor: float = SPREAD_FLOOR,
) -> ConsistencyModel:
    """Fit the champion, leaving near-constant training channels out of the live set.

    Args:
        train: Training files sharing one signal order. Attack rows are left out.
        windows: Passed through to the champion windows.
        floor: Training standard deviation below this is treated as constant.

    Returns:
        A champion model whose live set uses ``floor``.

    Raises:
        ValueError: If there is no training file.
    """
    if not train:
        raise ValueError("a conditioned fit needs at least one training file")
    matrix = numpy.vstack([item.values[~item.attack] for item in train])
    mean = matrix.mean(axis=0)
    raw = matrix.std(axis=0)
    live = numpy.flatnonzero(raw >= floor)
    spread = numpy.where(raw >= floor, raw, 1.0)
    low = matrix.min(axis=0)
    high = matrix.max(axis=0)
    weights = _fit_loop(train, mean, spread, live, windows)
    residuals = numpy.vstack(
        [_loop_residual(item.values, mean, spread, live, weights, windows.lags) for item in train]
    )
    scale = numpy.ones(mean.shape[0])
    if live.size:
        scale[live] = numpy.maximum(numpy.quantile(residuals, RESID_QUANTILE, axis=0), 1e-6)
    n_signals = train[0].values.shape[1]
    peaks: list[list[float]] = [[] for _ in range(n_signals)]
    for item in train:
        loop, rng = _components(item.values, mean, spread, live, low, high, weights, scale, windows)
        combined = numpy.maximum(loop, rng)
        combined[item.attack] = 0.0
        for _start, _end, peak, _at, column in _all_episodes(
            combined, THRESHOLD, windows.feature_gap
        ):
            peaks[column].append(peak)
    divisor = numpy.ones(n_signals)
    for column in range(n_signals):
        if len(peaks[column]) >= CALIBRATION_RANK:
            divisor[column] = max(1.0, sorted(peaks[column])[-CALIBRATION_RANK])
    return ConsistencyModel(
        mean=mean,
        spread=spread,
        live=live,
        low=low,
        high=high,
        weights=weights,
        scale=scale,
        divisor=divisor,
        windows=windows,
    )
