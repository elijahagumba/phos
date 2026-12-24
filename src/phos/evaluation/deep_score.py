"""Turn one score per row into the same alert list the classical baselines use.

The threshold is the quantile of attack-free block peaks that targets eight alerts
per shift. ``alerts`` keeps the strongest sample of each 60-row block above that
line. ``phos.eval.baseline_table`` counts a catch. This module does not define a
second budget.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy
from numpy.typing import NDArray

from phos.eval.baseline_table import (
    FileScore,
    SeriesGrid,
    _score_detector,
    aggregate_scores,
)
from phos.evaluation.modern_baselines import (
    BLOCK_ROWS,
    THRESHOLD_QUANTILE,
    FittedBaseline,
    Standard,
    _block_peaks,
    _quiet,
    _standardise,
    alerts,
)

__all__ = [
    "CannotTrainError",
    "FitNote",
    "ModelRow",
    "score_rows",
    "training_threshold",
]

_Float = NDArray[numpy.float64]


class CannotTrainError(RuntimeError):
    """The published model cannot be trained at the published size."""


@dataclass(frozen=True)
class FitNote:
    """What one model actually ran, so a later write-up cannot invent it.

    Attributes:
        name: Stable name used in the result file.
        epochs: Epochs whose weights were kept.
        detail: The published choices and any numerical guard.
    """

    name: str
    epochs: int
    detail: str


@dataclass(frozen=True)
class ModelRow:
    """One deep model on HAI 23.05, at the shared alert budget.

    Attributes:
        name: The model name.
        caught: Attacks with a kept alert inside them.
        attacks: Attacks scored.
        alerts: Alerts emitted before the shift budget cut.
        quiet_alerts: Kept alerts that land outside every attack.
        epochs: Epochs kept.
        detail: How the published default was applied.
    """

    name: str
    caught: int
    attacks: int
    alerts: int
    quiet_alerts: int
    epochs: int
    detail: str


class _Replay:
    """Return a precomputed score per row, in the order ``alerts`` asks for it."""

    def __init__(self, scores: _Float) -> None:
        self._scores = scores
        self._at = 0

    def __call__(self, windows: NDArray[numpy.float32]) -> _Float:
        count = int(windows.shape[0])
        stop = self._at + count
        if stop > self._scores.shape[0]:
            raise RuntimeError(
                f"the scorer was asked for {count} rows at {self._at}, past {self._scores.shape[0]}"
            )
        piece = self._scores[self._at : stop]
        self._at = stop
        return piece


def training_threshold(files: Sequence[_Float]) -> float:
    """Return the block-peak quantile that targets eight alerts per shift.

    Peaks are taken inside each file, so a block does not cross a recording.

    Args:
        files: One score per training row, attack-free.

    Returns:
        The threshold ``alerts`` compares with.

    Raises:
        ValueError: When a score is not finite, or no file holds a whole block.
    """
    peaks: list[_Float] = []
    for scores in files:
        if scores.ndim != 1:
            raise ValueError("a training score must be one value per row")
        if not numpy.all(numpy.isfinite(scores)):
            raise ValueError("a training score is not finite")
        found = _block_peaks(scores, BLOCK_ROWS)
        if found.size:
            peaks.append(found)
    if not peaks:
        raise ValueError("training scores hold no whole block to calibrate on")
    stacked = numpy.concatenate(peaks)
    value = float(numpy.quantile(stacked, THRESHOLD_QUANTILE))
    if not numpy.isfinite(value):
        raise ValueError(f"the calibrated threshold is {value}")
    return value


def _fitted(name: str, scores: _Float, threshold: float, values: _Float) -> FittedBaseline:
    """Wrap a finished score array so ``alerts`` can read it back in order."""
    standard: Standard = _standardise([values])
    return FittedBaseline(
        name=name,
        threshold=threshold,
        standard=standard,
        window=1,
        window_score=_Replay(numpy.asarray(scores, dtype=numpy.float64)),
    )


def score_rows(
    name: str,
    scores: Sequence[_Float],
    threshold: float,
    tests: Sequence[tuple[str, SeriesGrid]],
    note: FitNote,
) -> ModelRow:
    """Score one model through ``alerts`` and ``baseline_table``.

    Args:
        name: Detector name stored on each alert.
        scores: One score per test row, aligned with ``tests``.
        threshold: The training block-peak threshold.
        tests: The recordings ``champion_rows`` was given.
        note: Epochs and the published-default note.

    Returns:
        The catch row.

    Raises:
        ValueError: When the score length disagrees with a recording, or a score
            is not finite.
    """
    if len(scores) != len(tests):
        raise ValueError(f"{name}: {len(scores)} score files against {len(tests)} recordings")
    files: list[FileScore] = []
    quiet = 0
    for row_scores, (path, grid) in zip(scores, tests, strict=True):
        if row_scores.shape[0] != grid.values.shape[0]:
            raise ValueError(
                f"{name}: {row_scores.shape[0]} scores against "
                f"{grid.values.shape[0]} rows in {path}"
            )
        if not numpy.all(numpy.isfinite(row_scores)):
            raise ValueError(f"{name}: a test score is not finite")
        model = _fitted(name, row_scores, threshold, grid.values)
        cells = alerts(model, grid.values)
        quiet += _quiet(cells, grid)
        files.append(FileScore(path, (_score_detector(name, cells, grid),)))
    total = aggregate_scores(files)[0]
    return ModelRow(
        name=name,
        caught=total.caught,
        attacks=total.attacks,
        alerts=total.alerts,
        quiet_alerts=quiet,
        epochs=note.epochs,
        detail=note.detail,
    )
