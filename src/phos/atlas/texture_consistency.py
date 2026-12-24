"""A per-signal texture term a smooth spoof cannot copy.

The champion predicts each reading from the other signals. That prediction is
smoother than the instrument. The lag-1 autocorrelation of the first difference
separates the two: white measurement noise on a smooth process drives it toward
-0.5, and a smooth series drives it toward +1. A window whose first difference
has no spread is the smooth limit, and the statistic is +1 there.

The trailing window is 60 samples. It was declared before this experiment
opened a test label and it is not a tuned parameter.

A signal uses the second-difference scale instead when fewer than half of its
training windows have a finite autocorrelation. That choice is made on the
training files only.

The departure is scored the way the champion scores a loop residual. Divide by
the 99.99th percentile of the training deviation, detrend with the champion's
hour-long median, and divide by the third-largest training episode peak. The
fused score is the per-sample maximum with the champion. Alerts stay the
champion's ``events`` and ``budget_alerts``.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy
from numpy.typing import NDArray

from phos.atlas.consistency import (
    CALIBRATION_RANK,
    RESID_QUANTILE,
    THRESHOLD,
    TrainFile,
    _all_episodes,
    _detrend,
    budget_alerts,
    events,
    feature_scores,
    fit,
)
from phos.atlas.consistency_windows import FROZEN_WINDOWS, Windows

__all__ = [
    "STABLE_FRACTION",
    "TEXTURE_WINDOW",
    "TextureModel",
    "fit_texture",
    "kelmarsh_on_disk",
    "lag1_autocorr",
    "paired_alert_counts",
    "second_diff_std",
    "texture_scores",
]

#: Trailing samples in the texture statistic. Declared, not tuned.
TEXTURE_WINDOW: int = 60
#: Below this share of finite training windows, a signal does not trust t1.
STABLE_FRACTION: float = 0.5
_VARIANCE_FLOOR: float = 1e-18
_SCALE_FLOOR: float = 1e-6

_Float64 = NDArray[numpy.float64]
_Float32 = NDArray[numpy.float32]
_Bool = NDArray[numpy.bool_]


@dataclass(frozen=True)
class TextureModel:
    """Per-signal texture calibration. Arrays are indexed by signal column.

    Attributes:
        center: Training median of the statistic the signal uses.
        scale: 99.99th percentile of the absolute deviation from ``center``.
        divisor: Third-largest training episode peak, at least 1.
        use_t2: True where t1 was unstable on training and t2 is used instead.
        level: Training median of the second-difference scale, for t2 signals.
        windows: The champion's windows. Detrend and episodes read these.
        window: Trailing samples in the texture statistic.
    """

    center: _Float64
    scale: _Float64
    divisor: _Float64
    use_t2: _Bool
    level: _Float64
    windows: Windows = FROZEN_WINDOWS
    window: int = TEXTURE_WINDOW


def lag1_autocorr(values: _Float64, window: int = TEXTURE_WINDOW) -> _Float64:
    """Lag-1 autocorrelation of the first difference over a trailing window.

    Args:
        values: Rows by signals. Non-finite inputs are not expected.
        window: How many first differences the window holds.

    Returns:
        One coefficient per row and signal, NaN until the window is full.
        A window whose two sides have no spread is +1, the smooth limit.
    """
    n_rows, n_signals = values.shape
    out = numpy.full((n_rows, n_signals), numpy.nan)
    if window < 3 or n_rows <= window:
        return out
    difference = numpy.zeros_like(values)
    difference[1:] = numpy.diff(values, axis=0)
    first = numpy.cumsum(difference, axis=0)
    second = numpy.cumsum(difference * difference, axis=0)
    product = numpy.zeros_like(difference)
    product[1:] = difference[1:] * difference[:-1]
    paired = numpy.cumsum(product, axis=0)
    rows = numpy.arange(window, n_rows)
    pairs = window - 1
    sum_left = first[rows - 1] - first[rows - window]
    sum_right = first[rows] - first[rows - pairs]
    sum_left_sq = second[rows - 1] - second[rows - window]
    sum_right_sq = second[rows] - second[rows - pairs]
    sum_product = paired[rows] - paired[rows - pairs]
    var_left = pairs * sum_left_sq - sum_left * sum_left
    var_right = pairs * sum_right_sq - sum_right * sum_right
    covariance = pairs * sum_product - sum_left * sum_right
    smooth = (var_left <= _VARIANCE_FLOOR) & (var_right <= _VARIANCE_FLOOR)
    denominator = numpy.sqrt(numpy.maximum(var_left, 0.0) * numpy.maximum(var_right, 0.0))
    finite = denominator > _VARIANCE_FLOOR
    coefficient = numpy.full(covariance.shape, numpy.nan)
    coefficient[finite] = covariance[finite] / denominator[finite]
    coefficient[smooth] = 1.0
    out[rows] = numpy.clip(coefficient, -1.0, 1.0)
    return out


def second_diff_std(values: _Float64, window: int = TEXTURE_WINDOW) -> _Float64:
    """Rolling standard deviation of the second difference.

    Args:
        values: Rows by signals.
        window: Trailing second differences in the window.

    Returns:
        Population standard deviation. NaN until the window is full.
    """
    n_rows, n_signals = values.shape
    out = numpy.full((n_rows, n_signals), numpy.nan)
    if window < 2 or n_rows < window + 2:
        return out
    second = numpy.zeros_like(values)
    second[2:] = values[2:] - 2.0 * values[1:-1] + values[:-2]
    first = numpy.cumsum(second, axis=0)
    squares = numpy.cumsum(second * second, axis=0)
    rows = numpy.arange(window + 1, n_rows)
    total = first[rows] - first[rows - window]
    total_sq = squares[rows] - squares[rows - window]
    variance = total_sq / window - (total / window) ** 2
    out[rows] = numpy.sqrt(numpy.maximum(variance, 0.0))
    return out


def _statistic(values: _Float64, use_t2: _Bool, level: _Float64, window: int) -> _Float64:
    """The per-signal statistic: autocorrelation, or the second-difference ratio."""
    stat = lag1_autocorr(values, window)
    if bool(use_t2.any()):
        scale = second_diff_std(values, window)
        ratio = numpy.full_like(scale, numpy.nan)
        usable = use_t2 & (level > _SCALE_FLOOR)
        ratio[:, usable] = scale[:, usable] / level[usable]
        stat[:, use_t2] = ratio[:, use_t2]
    return stat


def _finite_fraction(stats: Sequence[_Float64], window: int) -> _Float64:
    """Share of in-window training rows whose statistic is finite, per signal."""
    finite = numpy.zeros(stats[0].shape[1])
    total = numpy.zeros(stats[0].shape[1])
    for stat in stats:
        rows = stat[window:]
        finite += numpy.isfinite(rows).sum(axis=0)
        total += rows.shape[0]
    return numpy.divide(finite, total, out=numpy.zeros_like(finite), where=total > 0)


def fit_texture(train: Sequence[TrainFile], windows: Windows = FROZEN_WINDOWS) -> TextureModel:
    """Learn the texture calibration from attack-free training.

    Args:
        train: Training files in one signal order. Attack rows are left out.
        windows: The champion's windows, used for the detrend and the episodes.

    Returns:
        The fitted texture model.

    Raises:
        ValueError: If there is no training file.
    """
    if not train:
        raise ValueError("a texture fit needs at least one training file")
    window = TEXTURE_WINDOW
    raw = [lag1_autocorr(item.values, window) for item in train]
    for stat, item in zip(raw, train, strict=True):
        stat[item.attack] = numpy.nan
    fraction = _finite_fraction(raw, window)
    use_t2 = fraction < STABLE_FRACTION
    level = numpy.ones(use_t2.shape[0])
    if bool(use_t2.any()):
        scales = [second_diff_std(item.values, window) for item in train]
        for scale, item in zip(scales, train, strict=True):
            scale[item.attack] = numpy.nan
        level = numpy.nanmedian(numpy.vstack(scales), axis=0)
        level = numpy.where(numpy.isfinite(level), level, 0.0)
    stats = [_statistic(item.values, use_t2, level, window) for item in train]
    for stat, item in zip(stats, train, strict=True):
        stat[item.attack] = numpy.nan
    stacked = numpy.vstack(stats)
    center = numpy.nanmedian(stacked, axis=0)
    center = numpy.where(numpy.isfinite(center), center, 0.0)
    deviation = numpy.abs(stacked - center)
    scale = numpy.nanquantile(deviation, RESID_QUANTILE, axis=0)
    scale = numpy.where(numpy.isfinite(scale), numpy.maximum(scale, _SCALE_FLOOR), 1.0)
    n_signals = train[0].values.shape[1]
    peaks: list[list[float]] = [[] for _ in range(n_signals)]
    for stat, item in zip(stats, train, strict=True):
        column = _departure(stat, center, scale, windows)
        column[item.attack] = 0.0
        for _start, _end, peak, _at, signal in _all_episodes(
            column, THRESHOLD, windows.feature_gap
        ):
            peaks[signal].append(peak)
    divisor = numpy.ones(n_signals)
    for signal, found in enumerate(peaks):
        if len(found) >= CALIBRATION_RANK:
            divisor[signal] = max(1.0, sorted(found)[-CALIBRATION_RANK])
    return TextureModel(
        center=center,
        scale=scale,
        divisor=divisor,
        use_t2=use_t2,
        level=level,
        windows=windows,
        window=window,
    )


def _departure(stat: _Float64, center: _Float64, scale: _Float64, windows: Windows) -> _Float32:
    """Calibrated texture departure before the episode divisor."""
    raw = numpy.abs(stat - center) / scale
    clean = numpy.zeros(raw.shape, dtype=numpy.float32)
    finite = numpy.isfinite(raw)
    clean[finite] = raw[finite]
    return _detrend(clean, windows)


def texture_scores(model: TextureModel, values: _Float64) -> _Float32:
    """Return each signal's calibrated texture departure at every row.

    Args:
        model: A model from ``fit_texture``.
        values: The recording to score, in the training signal order.

    Returns:
        Rows by signals, on the champion's score scale.
    """
    stat = _statistic(values, model.use_t2, model.level, model.window)
    departure = _departure(stat, model.center, model.scale, model.windows)
    scored: _Float32 = (departure / model.divisor).astype(numpy.float32)
    return scored


def paired_alert_counts(
    train: TrainFile, values: _Float64, time: _Float64, windows: Windows = FROZEN_WINDOWS
) -> tuple[int, int]:
    """Champion alerts, then champion-plus-texture alerts, on one unlabelled recording.

    Args:
        train: Attack-free training. One file.
        values: Rows to score, same signal order as ``train``.
        time: Unix seconds for each scored row.
        windows: Sample-period windows. HAI's frozen windows by default.

    Returns:
        ``(champion_alerts, fused_alerts)``, both after the champion's budget.
    """
    model = fit([train], windows)
    texture = fit_texture([train], windows)
    champion = feature_scores(model, values)
    fused = numpy.maximum(champion, texture_scores(texture, values))

    def _count(scores: _Float32) -> int:
        rows, _columns, _peaks = budget_alerts(events(scores, windows=windows), time, windows)
        return len(rows)

    return _count(champion), _count(fused)


def kelmarsh_on_disk(directory: Path) -> dict[str, object]:
    """Champion and fused alerts on the Kelmarsh years present in ``directory``.

    2016, 2017 and the held-back 2023-2024 years are not opened. The published
    29 is that held-back score, so this does not reproduce it and does not reopen it.

    Args:
        directory: The directory that holds the development year zips.

    Returns:
        Alert counts for the champion alone and for the champion plus texture.
    """
    from phos.atlas.consistency_windows import windows_for_period
    from phos.eval.kelmarsh_log import TURBINES, combine_zips, load_scada_zip

    names = (
        "Kelmarsh_SCADA_2018_3084.zip",
        "Kelmarsh_SCADA_2019_3085.zip",
        "Kelmarsh_SCADA_2020_3086.zip",
        "Kelmarsh_SCADA_2021_4456.zip",
        "Kelmarsh_SCADA_2022_4457.zip",
    )
    # ADR 0165: the 2022 members are labelled through 1 January 2023. Rows on or
    # after that instant are dropped by which_half. 2023 and 2024 zips stay closed.
    loaded = [load_scada_zip(directory / name, allow_year_end_label=True) for name in names]
    trains, tests, _status = combine_zips(loaded)
    windows = windows_for_period(600.0)
    champion = 0
    fused = 0
    for name in TURBINES:
        train = trains[name]
        test = tests[name]
        attack = numpy.zeros(train.values.shape[0], dtype=numpy.bool_)
        champ_n, fused_n = paired_alert_counts(
            TrainFile(values=train.values, attack=attack),
            test.values,
            test.time.astype(numpy.float64),
            windows,
        )
        champion += champ_n
        fused += fused_n
    return {
        "arm": "K",
        "corpus": "kelmarsh-2018-2022",
        "development_only": True,
        "years_opened": list(names),
        "not_opened": ["2016", "2017", "2023", "2024"],
        "champion_alerts": champion,
        "fused_alerts": fused,
        "extra_alerts": fused - champion,
        "caught": None,
        "attacks": None,
        "alerts": fused,
        "quiet_alerts": fused,
        "nan_rows": 0,
    }
