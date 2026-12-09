"""Modern multivariate baselines: the opponents a reviewer asks for before believing Atlas.

Limit L1 in ``FINDINGS.md`` records that the only opponents Atlas has ever been scored against are
three threshold rules reproduced from Wolsing et al., ESORICS 2022. This module adds the
multivariate methods a reviewer asks about first, so that comparison can be made on the same
corpora, at the same alert budget, through the same scoring path.

Four methods, at the defaults their papers state
-----------------------------------------------
- ``pca-spe-reconstruction``: principal-component reconstruction error, the Q statistic of Jackson
  and Mudholkar (1979). Components are the fewest that explain 95% of training variance; the score
  is the squared norm of the part of a reading the retained subspace cannot explain.
- ``mahalanobis-window``: Hotelling's T2 of a 10-sample trailing feature vector under a shrunk
  covariance. It is the classical model in the panel that sees time *and* joint structure.
- ``isolation-forest-window``: Liu, Ting and Zhou (2008) on the same vector, 100 trees,
  ``max_samples='auto'``.
- ``knn-window-distance``: mean distance to the five nearest training windows, from the sum-of-k
  form of Ramaswamy, Rastogi and Shim (2000) and Angiulli and Pizzuti (2002).

Every detector is fitted on attack-free training rows only, returns one score per row with a
higher score meaning more anomalous, and never reads a label. All four are deterministic.

The threshold answers to the operator's own budget
--------------------------------------------------
The champion is scored at eight alerts per eight-hour shift, so each baseline is given that
allowance and no more. Its threshold is the score that would have produced eight alerts per shift
on attack-free training: candidates are the strongest sample in each non-overlapping block of
``BLOCK_ROWS`` samples (one minute of HAI's clock) and the threshold is the
``THRESHOLD_QUANTILE`` quantile of those block peaks. One alert per block is what makes the list
comparable with the champion's, whose alerts are one per event rather than one per row; without
it a sustained departure would spend a whole shift's budget on itself.

Calibrating on block peaks is ours. The published Q-statistic threshold is a chi-square tail
probability, which assumes independent Gaussian residuals, and ICS telemetry does not have those.

What this cannot settle, said here so a reader does not have to find it
----------------------------------------------------------------------
- Three of the four see ten samples; PCA sees one. A difference between PCA and the rest is a
  difference in temporal context as much as in the method.
- The window is ten samples, chosen so the panel fits in this machine's memory. It was not tuned.
- USAD, TranAD, GDN and the Anomaly Transformer are still absent, for the reason
  ``phos.evaluation.opponents`` records: each needs a schedule and a threshold search to reproduce
  honestly, and a badly tuned version would let a favourable result be explained away.
- Nothing here is held-out. HAI 23.05 and HAIEnd 23.05 are seen corpora (``FINDINGS.md`` 8), so
  their numbers are development or validation evidence.

Reproducing a table
-------------------
``python -m phos.evaluation.modern_baselines --arms <file.toml>`` reads an arms file the champion
is already declared with, builds the grids with the runner's own adapter so both sides see the same
rows, and scores every alert list through ``phos.eval.baseline_table._score_detector``, which is
the function that produced the published table. The budget and the recall are not re-implemented.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Final, Protocol, cast

import numpy
from numpy.lib.stride_tricks import sliding_window_view
from numpy.typing import NDArray
from sklearn.ensemble import IsolationForest

from phos.eval.baseline_alerts import _attack_intervals, _keep_top
from phos.eval.baseline_table import (
    FileScore,
    SeriesGrid,
    _score_detector,
    aggregate_scores,
)

__all__ = [
    "ALERTS_PER_SHIFT",
    "BLOCK_ROWS",
    "MODERN_BASELINES",
    "THRESHOLD_QUANTILE",
    "WINDOW_ROWS",
    "ArmScore",
    "BaselineName",
    "BaselineSpec",
    "FittedBaseline",
    "Standard",
    "alerts",
    "assert_deterministic",
    "fit",
    "fit_and_score",
    "main",
    "score_arm",
]

_Float64 = NDArray[numpy.float64]
_Float32 = NDArray[numpy.float32]
_Int = NDArray[numpy.int64]

#: The operator's allowance, the same number the champion is scored at.
ALERTS_PER_SHIFT: Final = 8
#: A candidate alert is the strongest sample in one block: one minute of HAI's own clock.
BLOCK_ROWS: Final = 60
#: Blocks in one eight-hour shift at one block per minute.
BLOCKS_PER_SHIFT: Final = 480
#: The quantile of attack-free block peaks that answers to eight alerts per shift.
THRESHOLD_QUANTILE: Final = 1.0 - ALERTS_PER_SHIFT / BLOCKS_PER_SHIFT
#: Samples of context a windowed model sees.
WINDOW_ROWS: Final = 10
#: Training variance the PCA subspace must keep.
VARIANCE_KEPT: Final = 0.95
#: Covariance shrinkage, the same idea and value Atlas's own ungated joint model uses.
SHRINKAGE: Final = 0.05
#: Neighbours a k-NN score averages over.
NEIGHBOURS: Final = 5
#: Windows the forest and the Gaussian are fitted on, spread across every training file.
FIT_WINDOWS: Final = 80_000
#: Windows the k-NN reference sample holds. Brute force in 660 dimensions is not free.
REFERENCE_WINDOWS: Final = 4_000
#: Trailing rows of every training file the threshold is calibrated on, contiguously.
CALIBRATION_ROWS: Final = 45_000
#: Rows scored at once, so a long file is never turned into windows all at once.
SCORE_BLOCK: Final = 10_000
#: The seed every stochastic method is fitted with.
SEED: Final = 20261208


@dataclass(frozen=True)
class BaselineSpec:
    """One published method, its citation, and the defaults it was run at.

    Attributes:
        name: The name a report cites.
        citation: The paper, with enough detail to find it.
        defaults: Every non-obvious parameter and why it has that value. A value a paper or a
            library recommends is marked `paper`; one chosen here is marked `ours`, so it is not
            mistaken for the authors' recommendation.
        models_time: Whether the method looks at more than one sample at a time.
        window: How many samples one feature vector covers.
    """

    name: str
    citation: str
    defaults: tuple[str, ...]
    models_time: bool
    window: int


#: The baselines this suite can run. Names are stable; a report cites them.
MODERN_BASELINES: Final[tuple[BaselineSpec, ...]] = (
    BaselineSpec(
        name="pca-spe-reconstruction",
        citation=(
            "Jackson & Mudholkar, 'Control Procedures for Residuals Associated with Principal "
            "Component Analysis', Technometrics 21(3), 1979, doi:10.1080/00401706.1979.10489779"
        ),
        defaults=(
            "95% of training variance kept (ours; the paper sets no number, and the choice decides "
            "how much of the plant counts as normal)",
            "score = squared norm of the reconstruction residual, the Q statistic (paper)",
            "one sample per feature vector, no temporal context (ours, and recorded as a "
            "difference from the other three)",
        ),
        models_time=False,
        window=1,
    ),
    BaselineSpec(
        name="mahalanobis-window",
        citation=(
            "Hotelling, 'The Generalization of Student's Ratio', Annals of Mathematical Statistics "
            "2(3), 1931; shrunk covariance after Ledoit & Wolf, Journal of Multivariate Analysis "
            "88(2), 2004"
        ),
        defaults=(
            "10-sample trailing window, standardised per signal (ours)",
            "covariance shrinkage 0.05 toward a scaled identity, the same value and idea Atlas's "
            "ungated joint model uses (ours)",
            "score = squared Mahalanobis distance of the window from the training centre (paper)",
        ),
        models_time=True,
        window=WINDOW_ROWS,
    ),
    BaselineSpec(
        name="isolation-forest-window",
        citation="Liu, Ting & Zhou, 'Isolation Forest', ICDM 2008, doi:10.1109/ICDM.2008.17",
        defaults=(
            "n_estimators=100 (paper)",
            "max_samples='auto' = min(256, n) (paper)",
            "10-sample trailing window, standardised per signal (ours)",
            "random_state fixed (ours, for determinism)",
        ),
        models_time=True,
        window=WINDOW_ROWS,
    ),
    BaselineSpec(
        name="knn-window-distance",
        citation=(
            "Ramaswamy, Rastogi & Shim, 'Efficient Algorithms for Mining Outliers from Large Data "
            "Sets', SIGMOD 2000, doi:10.1145/342009.335437; Angiulli & Pizzuti, 'Fast Outlier "
            "Detection in High Dimensional Spaces', PKDD 2002, for the sum-of-k form"
        ),
        defaults=(
            "k=5 (ours; the papers leave k to the user and score by the k-th distance or a sum)",
            "score = mean distance to the five nearest training windows (ours, from the sum-of-k "
            "form the PKDD paper uses)",
            "4,000 training windows as the reference sample, spread across the files and clear of "
            "the stretch the threshold is set on (ours)",
            "10-sample trailing window in standardised per-signal units (ours)",
        ),
        models_time=True,
        window=WINDOW_ROWS,
    ),
)


class BaselineName:
    """The stable names, so a caller cannot mistype one into a silent miss."""

    PCA_SPE: Final = "pca-spe-reconstruction"
    MAHALANOBIS: Final = "mahalanobis-window"
    ISOLATION_FOREST: Final = "isolation-forest-window"
    KNN: Final = "knn-window-distance"


# ---------------------------------------------------------------------------------- standardising


@dataclass(frozen=True)
class Standard:
    """Each live signal's training mean and spread, restricted to the columns that move at all.

    Attributes:
        live: Column indexes of the signals that are not constant in training.
        mean: The training mean of each live signal.
        spread: The training standard deviation of each live signal, never zero.
    """

    live: _Int
    mean: _Float64
    spread: _Float64

    @property
    def width(self) -> int:
        """How many signals survive the fit."""
        return int(self.live.size)


def _matrix(rows: _Float64 | Sequence[Sequence[float]]) -> _Float64:
    """Return a float64 matrix, refusing anything non-finite.

    A detector that silently swallowed a NaN would score a row it never really saw. The corpus
    adapter carries missing readings forward rather than emitting NaN (``phos.atlas.vectorise``),
    so a NaN here means the caller did something the pipeline does not do.

    Args:
        rows: A ``(n_samples, n_signals)`` collection.

    Returns:
        The same values as a float64 array.

    Raises:
        ValueError: When the input is not two-dimensional or holds a non-finite value.
    """
    values = numpy.asarray(rows, dtype=numpy.float64)
    if values.ndim != 2:
        raise ValueError(f"expected a 2-D matrix, got shape {values.shape}")
    if not numpy.all(numpy.isfinite(values)):
        raise ValueError("the matrix contains a non-finite value")
    return values


def _standardise(train: Sequence[_Float64]) -> Standard:
    """Return the pooled training mean and spread, and the columns that move at all.

    Two passes over the training files, because the obvious ``E[x^2] - mean^2`` loses every
    significant digit on a signal that sits at 524320 and moves by 0.4.

    Args:
        train: One matrix per training file, all with the same columns and all attack-free.

    Returns:
        The live columns with their mean and spread.

    Raises:
        ValueError: When no matrix is given, the column counts disagree, there is no row, or every
            column is constant.
    """
    if not train:
        raise ValueError("a baseline fit needs at least one training matrix")
    n_signals = train[0].shape[1]
    for matrix in train:
        if matrix.shape[1] != n_signals:
            raise ValueError(
                f"training matrices disagree: {matrix.shape[1]} columns against {n_signals}"
            )
    rows = sum(int(matrix.shape[0]) for matrix in train)
    if rows == 0:
        raise ValueError("the training matrices hold no row")
    totals = numpy.zeros(n_signals, dtype=numpy.float64)
    for matrix in train:
        totals += matrix.sum(axis=0)
    mean = totals / rows
    squares = numpy.zeros(n_signals, dtype=numpy.float64)
    for matrix in train:
        deviation = matrix - mean
        squares += numpy.einsum("ij,ij->j", deviation, deviation)
    spread = numpy.sqrt(squares / rows)
    live = numpy.flatnonzero(spread > 0.0).astype(numpy.int64)
    if live.size == 0:
        raise ValueError("every signal is constant in training, so nothing can be scored")
    return Standard(live=live, mean=mean[live], spread=spread[live])


def _z(standard: Standard, values: _Float64) -> _Float32:
    """Return the live columns of ``values`` in standardised units, as float32."""
    return ((values[:, standard.live] - standard.mean) / standard.spread).astype(numpy.float32)


def _windows(z: _Float32, window: int) -> _Float32:
    """Return one row per trailing window: the last ``window`` samples of ``z``, oldest first.

    Args:
        z: Rows by signals, already standardised.
        window: How many samples one row of the result holds.

    Returns:
        ``(n - window + 1, window * n_signals)``, each row flattened in time-major order.

    Raises:
        ValueError: When the window is longer than the series or shorter than one sample.
    """
    if window < 1:
        raise ValueError(f"a window must be at least one sample, got {window}")
    if z.shape[0] < window:
        raise ValueError(
            f"a {window}-sample window needs at least that many rows, got {z.shape[0]}"
        )
    view = sliding_window_view(z, window, axis=0)
    flat: _Float32 = numpy.ascontiguousarray(view.transpose(0, 2, 1), dtype=numpy.float32)
    return flat.reshape(view.shape[0], window * z.shape[1])


def _scores(
    standard: Standard, values: _Float64, window: int, scorer: Callable[[_Float32], _Float64]
) -> _Float64:
    """Score every row of ``values``, building windows a block at a time.

    Rows before the first full window score zero: the detector has not seen enough to say, which is
    the honest value and matches ``phos.evaluation.baselines.windowed_covariance_detector``.

    Args:
        standard: The fitted scaling.
        values: Rows by signals, as the corpus adapter produced them.
        window: Samples of context per score; one means no context.
        scorer: Maps a window matrix to one score per row.

    Returns:
        One score per row of ``values``.
    """
    n_rows = values.shape[0]
    out = numpy.zeros(n_rows, dtype=numpy.float64)
    if n_rows < window:
        return out
    start = window - 1
    while start < n_rows:
        stop = min(n_rows, start + SCORE_BLOCK)
        if window == 1:
            out[start:stop] = scorer(_z(standard, values[start:stop]))
        else:
            z = _z(standard, values[start - window + 1 : stop])
            out[start:stop] = scorer(_windows(z, window))
        start = stop
    return out


# ------------------------------------------------------------------------------------ thresholds


def _block_peaks(scores: _Float64, block: int) -> _Float64:
    """Return the largest score in each whole block of ``block`` rows.

    Raises:
        ValueError: When the block length is not positive.
    """
    if block < 1:
        raise ValueError(f"a block must hold at least one row, got {block}")
    whole = (scores.size // block) * block
    if whole == 0:
        return numpy.empty(0, dtype=numpy.float64)
    return numpy.asarray(scores[:whole].reshape(-1, block).max(axis=1), dtype=numpy.float64)


def _threshold(scores: _Float64, block: int) -> float:
    """Return the score that would have produced eight alerts per shift on this series.

    Args:
        scores: Contiguous scores from attack-free training.
        block: Rows per candidate alert.

    Returns:
        The ``THRESHOLD_QUANTILE`` quantile of the block peaks.

    Raises:
        ValueError: When the series holds no whole block, or the quantile is not finite.
    """
    peaks = _block_peaks(scores, block)
    if peaks.size == 0:
        raise ValueError(
            f"{scores.size} scores hold no whole block of {block} rows to calibrate on"
        )
    value = float(numpy.quantile(peaks, THRESHOLD_QUANTILE))
    if not numpy.isfinite(value):
        raise ValueError(f"the calibrated threshold is {value}, which cannot rank anything")
    return value


def _calibration_scores(
    standard: Standard,
    train: Sequence[_Float64],
    window: int,
    scorer: Callable[[_Float32], _Float64],
    rows: int,
) -> _Float64:
    """Score the last ``rows`` samples of every training file, contiguously.

    Contiguous rather than sampled, because the threshold is a quantile of block peaks and a
    scattered sample would make every block span far more than one minute of the plant's time.

    Args:
        standard: The fitted scaling.
        train: The attack-free training matrices.
        window: Samples of context per score.
        scorer: Maps a window matrix to one score per row.
        rows: Trailing rows to take from each file.

    Returns:
        The concatenated scores.

    Raises:
        ValueError: When no training file is long enough for one window.
    """
    parts: list[_Float64] = []
    for matrix in train:
        start = max(0, matrix.shape[0] - rows)
        if matrix.shape[0] - start <= window:
            continue
        parts.append(_scores(standard, matrix[start:], window, scorer))
    if not parts:
        raise ValueError("no training file is long enough to calibrate a threshold on")
    return numpy.concatenate(parts)


def _gram(matrix: _Float32 | _Float64, *, chunk: int = 20_000) -> _Float64:
    """Return ``matrix.T @ matrix`` accumulated in chunks, so a long file is never doubled."""
    width = matrix.shape[1]
    total = numpy.zeros((width, width), dtype=numpy.float64)
    for start in range(0, matrix.shape[0], chunk):
        block = numpy.asarray(matrix[start : start + chunk], dtype=numpy.float64)
        total += block.T @ block
    return total


def _fit_windows(
    standard: Standard,
    train: Sequence[_Float64],
    window: int,
    count: int,
    *,
    exclude_tail: int = 0,
) -> _Float32:
    """Return about ``count`` trailing windows, spread evenly across the training files.

    Args:
        standard: The fitted scaling.
        train: The attack-free training matrices.
        window: Samples per window.
        count: Rough number of windows to return, split evenly between the files.
        exclude_tail: Trailing rows of each file to leave out, so a reference sample cannot
            overlap the stretch the threshold was calibrated on.

    Returns:
        One window per row, flattened oldest first.

    Raises:
        ValueError: When no file is long enough to yield one window.
    """
    per_file = max(1, count // max(1, len(train)))
    parts: list[_Float32] = []
    for matrix in train:
        usable = matrix.shape[0] - exclude_tail
        if usable < window:
            continue
        z = _z(standard, matrix[:usable])
        view = sliding_window_view(z, window, axis=0)
        step = max(1, view.shape[0] // per_file)
        picks = numpy.arange(0, view.shape[0], step)[:per_file]
        picked: _Float32 = numpy.ascontiguousarray(
            view[picks].transpose(0, 2, 1), dtype=numpy.float32
        )
        parts.append(picked.reshape(picks.size, window * z.shape[1]))
    if not parts:
        raise ValueError(f"no training file holds a {window}-sample window")
    return numpy.vstack(parts)


# ----------------------------------------------------------------------------------- fitted model


@dataclass(frozen=True)
class FittedBaseline:
    """One fitted detector and the threshold it alerts at.

    The scoring state a method learns (a subspace, a precision matrix, a forest, a reference
    sample) is captured by ``window_score``; it is frozen with the model, so a fitted baseline
    cannot be retrained by scoring it.

    Attributes:
        name: The stable baseline name.
        threshold: The score that would have produced eight alerts per shift on attack-free
            training.
        standard: The fitted per-signal scaling.
        window: Samples of context per score; one means no context.
        window_score: Maps one window matrix to one non-negative score per row.
    """

    name: str
    threshold: float
    standard: Standard
    window: int
    window_score: Callable[[_Float32], _Float64]

    def score(self, values: _Float64) -> _Float64:
        """Return one score per row of ``values``, higher meaning more anomalous.

        Args:
            values: Rows by signals, as the corpus adapter produced them.

        Returns:
            One non-negative score per row, zero before the first full window.
        """
        return _scores(self.standard, values, self.window, self.window_score)


def _pca_scorer(vectors: _Float64, components: int) -> Callable[[_Float32], _Float64]:
    """Return the Q statistic: the squared norm of the discarded part of each reading."""
    residual = numpy.ascontiguousarray(vectors[:, components:])

    def score(windows: _Float32) -> _Float64:
        projected = windows.astype(numpy.float64) @ residual
        return numpy.asarray(numpy.einsum("ij,ij->i", projected, projected), dtype=numpy.float64)

    return score


def _mahalanobis_scorer(centre: _Float64, precision: _Float64) -> Callable[[_Float32], _Float64]:
    """Return the squared Mahalanobis distance of a window from the training centre."""
    inverse = precision

    def score(windows: _Float32) -> _Float64:
        residual = windows.astype(numpy.float64) - centre
        return numpy.asarray(
            numpy.einsum("ij,ij->i", residual @ inverse, residual), dtype=numpy.float64
        )

    return score


class _ScoreSamples(Protocol):
    """The only sklearn surface this module keeps: a forest that scores windows."""

    def score_samples(self, windows: _Float32) -> object: ...


def _forest_scorer(forest: object) -> Callable[[_Float32], _Float64]:
    """Return the forest's negated normality score, so higher means more anomalous.

    ``forest`` is an ``IsolationForest``. It enters as ``object`` because sklearn ships no
    ``py.typed`` marker; it is immediately narrowed to :class:`_ScoreSamples`, and the return of
    ``score_samples`` is converted to a plain float64 array before it leaves this function.
    """
    model = cast(_ScoreSamples, forest)

    def score(windows: _Float32) -> _Float64:
        samples = numpy.asarray(model.score_samples(windows), dtype=numpy.float64)
        return -samples

    return score


def _knn_scorer(reference: _Float32, neighbours: int) -> Callable[[_Float32], _Float64]:
    """Return the mean distance to the nearest reference windows, computed block by block.

    The distance is expanded as ``|q|^2 - 2 q.r + |r|^2`` and the smallest ``neighbours`` per row
    are taken with a partition, because a brute-force search in 660 dimensions is the published
    method and a tree would not be.
    """
    square = numpy.einsum("ij,ij->i", reference, reference).astype(numpy.float64)
    k = neighbours

    def score(windows: _Float32) -> _Float64:
        query_square = numpy.einsum("ij,ij->i", windows, windows).astype(numpy.float64)
        out = numpy.empty(windows.shape[0], dtype=numpy.float64)
        step = 4_000
        for start in range(0, windows.shape[0], step):
            block = windows[start : start + step]
            distance = (
                query_square[start : start + step, numpy.newaxis]
                - 2.0 * (block @ reference.T)
                + square[numpy.newaxis, :]
            )
            numpy.maximum(distance, 0.0, out=distance)
            if k < distance.shape[1]:
                nearest = numpy.partition(distance, k - 1, axis=1)[:, :k]
            else:
                nearest = distance
            out[start : start + step] = numpy.sqrt(nearest).mean(axis=1)
        return out

    return score


# ---------------------------------------------------------------------------------------- fitting


def fit(
    name: str,
    train: Sequence[_Float64 | Sequence[Sequence[float]]],
    *,
    block: int = BLOCK_ROWS,
    calibration_rows: int = CALIBRATION_ROWS,
    seed: int = SEED,
) -> FittedBaseline:
    """Fit one published baseline on attack-free training matrices.

    Args:
        name: One of :data:`MODERN_BASELINES` names.
        train: One matrix per training file, all with the same columns and none holding an attack
            row. Every row is used; nothing is tuned on a test slice.
        block: Rows per candidate alert, which sets the resolution the threshold is calibrated at.
            One minute of the corpus's own clock.
        calibration_rows: Trailing rows of each training file the threshold is calibrated on.
        seed: The forest's seed. Unused by the deterministic methods.

    Returns:
        The fitted model, carrying the threshold it should alert at.

    Raises:
        ValueError: When the name is unknown, the matrices are malformed, or training is too short
            to fit or to calibrate the method.
    """
    matrices = [_matrix(matrix) for matrix in train]
    standard = _standardise(matrices)
    if name == BaselineName.PCA_SPE:
        model = _fit_pca(standard, matrices)
    elif name == BaselineName.MAHALANOBIS:
        model = _fit_mahalanobis(standard, matrices)
    elif name == BaselineName.ISOLATION_FOREST:
        model = _fit_forest(standard, matrices, seed)
    elif name == BaselineName.KNN:
        model = _fit_knn(standard, matrices)
    else:
        known = ", ".join(spec.name for spec in MODERN_BASELINES)
        raise ValueError(f"unknown baseline {name!r}; known: {known}")
    scores = _calibration_scores(
        standard, matrices, model.window, model.window_score, calibration_rows
    )
    return replace(model, threshold=_threshold(scores, block))


def _fit_pca(standard: Standard, train: Sequence[_Float64]) -> FittedBaseline:
    """Fit the retained principal subspace of the standardised training readings."""
    width = standard.width
    gram = numpy.zeros((width, width), dtype=numpy.float64)
    rows = 0
    for matrix in train:
        z = _z(standard, matrix)
        gram += _gram(z)
        rows += z.shape[0]
    values, vectors = numpy.linalg.eigh(gram / rows)
    order = numpy.argsort(values)[::-1]
    values = values[order]
    vectors = vectors[:, order]
    total = float(values.sum())
    if not total > 0.0:
        raise ValueError("the training covariance has no variance at all")
    explained = numpy.cumsum(values) / total
    # At least one direction is always discarded, or the statistic would be identically zero.
    components = max(1, min(int(numpy.searchsorted(explained, VARIANCE_KEPT)) + 1, width - 1))
    return FittedBaseline(
        name=BaselineName.PCA_SPE,
        threshold=0.0,
        standard=standard,
        window=1,
        window_score=_pca_scorer(vectors, components),
    )


def _fit_mahalanobis(standard: Standard, train: Sequence[_Float64]) -> FittedBaseline:
    """Fit the joint Gaussian model of a trailing window, with a shrunk covariance."""
    sample = _fit_windows(standard, train, WINDOW_ROWS, FIT_WINDOWS)
    n_rows = sample.shape[0]
    width = sample.shape[1]
    centre = sample.sum(axis=0, dtype=numpy.float64) / n_rows
    covariance = (_gram(sample) - n_rows * numpy.outer(centre, centre)) / (n_rows - 1)
    scaled = float(numpy.trace(covariance)) / width
    covariance = (1.0 - SHRINKAGE) * covariance + SHRINKAGE * numpy.eye(width) * scaled
    return FittedBaseline(
        name=BaselineName.MAHALANOBIS,
        threshold=0.0,
        standard=standard,
        window=WINDOW_ROWS,
        window_score=_mahalanobis_scorer(centre, numpy.linalg.inv(covariance)),
    )


def _fit_forest(standard: Standard, train: Sequence[_Float64], seed: int) -> FittedBaseline:
    """Fit an isolation forest on the windowed vector, at the paper's own defaults."""
    sample = _fit_windows(standard, train, WINDOW_ROWS, FIT_WINDOWS)
    forest = IsolationForest(n_estimators=100, random_state=seed)
    forest.fit(sample)
    return FittedBaseline(
        name=BaselineName.ISOLATION_FOREST,
        threshold=0.0,
        standard=standard,
        window=WINDOW_ROWS,
        window_score=_forest_scorer(forest),
    )


def _fit_knn(standard: Standard, train: Sequence[_Float64]) -> FittedBaseline:
    """Fit the k-NN reference sample, keeping it clear of the rows the threshold is set on."""
    reference = _fit_windows(
        standard, train, WINDOW_ROWS, REFERENCE_WINDOWS, exclude_tail=CALIBRATION_ROWS
    )
    return FittedBaseline(
        name=BaselineName.KNN,
        threshold=0.0,
        standard=standard,
        window=WINDOW_ROWS,
        window_score=_knn_scorer(reference, min(NEIGHBOURS, max(1, reference.shape[0] - 1))),
    )


# ---------------------------------------------------------------------------------------- alerting


def alerts(
    model: FittedBaseline, values: _Float64, *, block: int = BLOCK_ROWS
) -> list[tuple[int, str, float]]:
    """Return the model's alert list: the strongest sample of every block above the threshold.

    One alert per block is what makes the list comparable with the champion's, whose alerts are one
    per event rather than one per row. Without it a single sustained departure would spend the
    whole shift's budget on itself.

    Args:
        model: A fitted baseline.
        values: Rows by signals, as the corpus adapter produced them.
        block: Rows per candidate alert, the resolution the threshold was calibrated at.

    Returns:
        ``(row, name, score)`` per alert, in row order. The shape is what
        ``phos.eval.baseline_table._score_detector`` takes.
    """
    scores = model.score(_matrix(values))
    found: list[tuple[int, str, float]] = []
    for start in range(0, scores.size - block + 1, block):
        window = scores[start : start + block]
        at = int(numpy.argmax(window))
        peak = float(window[at])
        if peak >= model.threshold:
            found.append((start + at, model.name, peak))
    return found


def fit_and_score(
    name: str,
    train_rows: Sequence[Sequence[float]],
    test_rows: Sequence[Sequence[float]],
) -> _Float64:
    """Fit the named baseline on ``train_rows`` and return a score per test row.

    Args:
        name: One of :data:`MODERN_BASELINES` names.
        train_rows: The attack-free training matrix, exactly the rows the champion was fitted on.
        test_rows: The test matrix, exactly the rows the champion was scored on.

    Returns:
        One non-negative score per test row, higher meaning more anomalous.

    Raises:
        ValueError: When the name is unknown, a matrix is malformed, or training is too short for
            the method. A method that cannot be run is reported rather than skipped silently,
            because a missing row in a comparison table is a comparison that was not made.
    """
    train = _matrix(train_rows)
    test = _matrix(test_rows)
    if train.shape[1] != test.shape[1]:
        raise ValueError(f"{name}: train has {train.shape[1]} signals, test has {test.shape[1]}")
    return fit(name, [train]).score(test)


def assert_deterministic(
    name: str,
    train_rows: Sequence[Sequence[float]],
    test_rows: Sequence[Sequence[float]],
) -> None:
    """Refuse a baseline whose score changes between two identical calls.

    A comparison that cannot be reproduced is not a comparison. The forest is the only stochastic
    method here, and a forgotten seed would otherwise produce a lucky number.

    Args:
        name: The baseline.
        train_rows: Training matrix.
        test_rows: Test matrix.

    Raises:
        ValueError: When two calls disagree.
    """
    first = fit_and_score(name, train_rows, test_rows)
    second = fit_and_score(name, train_rows, test_rows)
    if not numpy.array_equal(first, second):
        raise ValueError(
            f"{name}: two calls on identical inputs produced different scores. A stochastic "
            "baseline without a fixed seed cannot be compared with anything."
        )


# --------------------------------------------------------------------------------------- the table


@dataclass(frozen=True)
class ArmScore:
    """One detector on one arm.

    Attributes:
        arm: The arm's name, as the arms file declares it.
        detector: The detector's name.
        caught: Attack windows with a kept alert inside them, at eight alerts per shift.
        attacks: Attack windows scored.
        alerts: Alerts the detector emitted, before the budget cut.
        quiet: Kept alerts landing where no attack is labelled.
        signals: Columns the fit used.
    """

    arm: str
    detector: str
    caught: int
    attacks: int
    alerts: int
    quiet: int
    signals: int

    @property
    def recall(self) -> float:
        """Attacks caught as a share of attacks scored."""
        return self.caught / self.attacks if self.attacks else 0.0


def _quiet(cells: Sequence[tuple[int, str, float]], grid: SeriesGrid) -> int:
    """Return how many of the budgeted alerts land where no attack is labelled."""
    intervals = _attack_intervals(grid)
    return sum(
        1
        for detection in _keep_top(cells, grid.timestamps)
        if not any(interval.start <= detection.timestamp <= interval.end for interval in intervals)
    )


def score_arm(
    arm: str,
    train: Sequence[SeriesGrid],
    tests: Sequence[tuple[str, SeriesGrid]],
    *,
    specs: Sequence[BaselineSpec] = MODERN_BASELINES,
) -> tuple[ArmScore, ...]:
    """Fit every baseline on one arm's training files and score it on that arm's recordings.

    The champion is not scored here: it has its own frozen path, and this function exists to put
    new detectors beside it, not to re-derive it.

    Args:
        arm: The arm's name.
        train: The arm's attack-free training grids, all sharing one feature list.
        tests: ``(path, grid)`` per scored recording. The path names the row in the report.
        specs: Which baselines to run. Defaults to all of them.

    Returns:
        One row per baseline, in ``specs`` order. Every alert list goes through
        ``aggregate_scores``, which is the arithmetic behind the published table.

    Raises:
        ValueError: When no training grid is given or they do not share a feature list.
    """
    if not train:
        raise ValueError(f"{arm}: a fit needs at least one training recording")
    features = train[0].features
    for grid in train:
        if grid.features != features:
            raise ValueError(f"{arm}: the training recordings do not share a feature list")
    matrices = [grid.values for grid in train]
    rows: list[ArmScore] = []
    for spec in specs:
        model = fit(spec.name, matrices)
        files: list[FileScore] = []
        quiet = 0
        for path, grid in tests:
            cells = alerts(model, grid.values)
            quiet += _quiet(cells, grid)
            files.append(FileScore(path, (_score_detector(spec.name, cells, grid),)))
        total = aggregate_scores(files)[0]
        rows.append(
            ArmScore(
                arm=arm,
                detector=spec.name,
                caught=total.caught,
                attacks=total.attacks,
                alerts=total.alerts,
                quiet=quiet,
                signals=len(features),
            )
        )
    return tuple(rows)


def champion_rows(
    arm: str, train: Sequence[SeriesGrid], tests: Sequence[tuple[str, SeriesGrid]]
) -> ArmScore:
    """Score the frozen champion on one arm, through the budgeted path it publishes.

    This mirrors ``scripts.run_arms.run_arm`` so the control reproduces its number on the same
    machine, which is the check that says the table beside it is comparable at all.

    Args:
        arm: The arm's name.
        train: The arm's attack-free training grids.
        tests: ``(path, grid)`` per scored recording.

    Returns:
        The champion's row: attacks caught, alerts spent, and quiet alerts.
    """
    from phos.atlas import consistency

    model = consistency.fit(
        [consistency.TrainFile(values=grid.values, attack=grid.attack) for grid in train]
    )
    files: list[FileScore] = []
    quiet = 0
    for path, grid in tests:
        seconds = numpy.asarray([stamp.timestamp() for stamp in grid.timestamps])
        rows, columns, values = consistency.budget_alerts(
            consistency.events(consistency.feature_scores(model, grid.values)), seconds
        )
        cells = [
            (int(row), grid.features[int(column)], float(score))
            for row, column, score in zip(rows, columns, values, strict=True)
        ]
        quiet += _quiet(cells, grid)
        files.append(FileScore(path, (_score_detector(consistency.RESULT_NAME, cells, grid),)))
    total = aggregate_scores(files)[0]
    return ArmScore(
        arm=arm,
        detector=consistency.RESULT_NAME,
        caught=total.caught,
        attacks=total.attacks,
        alerts=total.alerts,
        quiet=quiet,
        signals=len(train[0].features),
    )


def _table(rows: Sequence[ArmScore]) -> str:
    """Render the comparison. The champion's own row has to be present to mean anything."""
    lines = [
        "| arm | detector | signals | caught | recall | alerts | quiet |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for row in rows:
        lines.append(
            f"| {row.arm} | {row.detector} | {row.signals} | **{row.caught}/{row.attacks}** | "
            f"{row.recall:.3f} | {row.alerts} | {row.quiet} |"
        )
    return "\n".join(lines)


def _load_arm(path: str, arm: object) -> tuple[list[SeriesGrid], list[tuple[str, SeriesGrid]]]:
    """Build an arm's grids with the runner's own adapter, so both sides see identical rows."""
    import pandas
    from scripts.run_arms import _grid, _paths

    fit = arm.fit  # type: ignore[attr-defined]
    score = arm.score  # type: ignore[attr-defined]
    columns = arm.columns  # type: ignore[attr-defined]
    frames = [pandas.read_csv(item) for item in _paths(fit)]
    names = [
        str(column)
        for column in frames[0].columns
        if str(column).strip().lower() not in {"timestamp", "time"}
    ]
    kept = columns(names)
    if not kept:
        raise ValueError(f"{path}: no column survives keep/drop")
    train = [_grid(frame, kept, None) for frame in frames]
    tests: list[tuple[str, SeriesGrid]] = []
    for item in score:
        series, answers = item if isinstance(item, tuple) else (item, None)
        labels = None if answers is None else [int(v) for v in pandas.read_csv(answers)["label"]]
        frame = pandas.read_csv(series)
        if labels is not None and len(labels) != len(frame):
            raise ValueError(f"{series}: {len(frame)} rows against {len(labels)} labels")
        tests.append((series, _grid(frame, kept, labels)))
    return train, tests


def main(argv: Sequence[str] | None = None) -> int:
    """Print the champion and every modern baseline on the arms of a declared arms file.

    The grids come from the runner's own adapter, so both sides see exactly the rows the champion's
    published numbers were produced from, and every alert list goes through
    ``phos.eval.baseline_table._score_detector``, the arithmetic behind those numbers. The import
    of ``scripts.run_arms`` is deferred to here so the library does not depend on the script
    directory.

    Args:
        argv: Command-line arguments; ``None`` reads ``sys.argv``.

    Returns:
        A process exit code: zero when every arm ran, one when any arm failed.
    """
    from scripts.run_arms import load_arms

    parser = argparse.ArgumentParser(description="Champion against the modern baselines.")
    parser.add_argument("--arms", required=True, help="an arms file declaring what to score")
    parser.add_argument(
        "--arm", action="append", default=None, help="score only this arm (repeatable)"
    )
    arguments = parser.parse_args(argv)
    wanted = set(arguments.arm) if arguments.arm else None
    rows: list[ArmScore] = []
    failed = False
    for arm in load_arms(Path(arguments.arms)):
        if wanted is not None and arm.name not in wanted:
            continue
        try:
            train, tests = _load_arm(arm.name, arm)
            rows.append(champion_rows(arm.name, train, tests))
            rows.extend(score_arm(arm.name, train, tests))
        except (OSError, ValueError, KeyError) as error:
            failed = True
            print(f"{arm.name}: {type(error).__name__}: {error}", file=sys.stderr)
    print()
    print(_table(rows))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
