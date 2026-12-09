"""Reference baselines: the detectors a challenge must be able to separate.

AGC-002 Stage VIII. Two purposes, kept apart on purpose:

1. **A null detector.** If a challenge cannot be detected by *anything*, it is not a challenge and
   a result on it means nothing. Every family must be demonstrably detectable by at least one
   reference, and :func:`power_check` is the function that proves it.
2. **A marginal reference.** The mission's first question about Atlas is whether its joint
   modelling beats a detector that watches each signal alone. That comparison needs a per-signal
   detector implemented under the *same* information conditions, and it needs to be the honest
   version of one -- not a straw man.

What is here, and what is not
-----------------------------
The repository already has three published opponents (``phos.eval.simple_iids``: MinMax,
SteadyTime, Histogram) and Atlas's own Mahalanobis and PCA. Those are not reimplemented here; a
second implementation would be a second thing to be wrong.

What is here is the **marginal reference**: a per-signal robust z-score detector. It is the
simplest honest detector that uses only the marginal of each signal, and it is exactly the
comparison the correlation-break family needs, because that family's data has *identical*
marginals in both regimes. A detector built on marginals alone must score at chance on it, and if
it does not, either the family is broken or the detector is consulting something it should not.

Why a robust z-score rather than a mean and variance
----------------------------------------------------
Because a mean and variance are themselves corrupted by the abnormal regime, and a baseline that is
hurt by its own estimation is a straw man. The median and the median absolute deviation are what an
operator would use, and they make the marginal detector as strong as a marginal detector can be.
Giving the baseline the best possible version of itself is the only way its failure means anything.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

import numpy
from numpy.typing import NDArray

from phos.evaluation.challenge import ChallengeInstance

__all__ = [
    "BaselineResult",
    "DetectionCurve",
    "detection_curve",
    "joint_detector",
    "marginal_detector",
    "per_signal_detector",
    "power_check",
    "roc_auc",
    "windowed_covariance_detector",
]

#: Modified z-score scaling. 0.6745 is the 75th percentile of the standard normal, so a median
#: absolute deviation multiplied by 1/0.6745 estimates the standard deviation of normal data.
_MAD_TO_SIGMA: Final = 0.6744897501960817


def marginal_detector(data: NDArray[numpy.float64], *, train_rows: int) -> NDArray[numpy.float64]:
    """Return a per-signal anomaly score that never looks across signals.

    For each signal, fit the median and the scaled median absolute deviation on the first
    ``train_rows`` samples, then score every sample by the **largest** absolute z-score across
    signals. Taking the maximum is the strongest way to combine per-signal scores without using
    cross-signal information: any detector that watches signals separately and alerts on the worst
    one is a special case of it.

    Args:
        data: ``(n_samples, n_signals)``.
        train_rows: How many leading rows are the training stretch. Must be at least 3 and fewer
            than the number of samples.

    Returns:
        One score per sample, non-negative. Higher means further from the marginal centre.

    Raises:
        ValueError: When ``train_rows`` leaves no scoring rows or is too short to estimate a spread.
    """
    if train_rows < 3:
        raise ValueError(f"train_rows={train_rows} is too short to estimate a spread")
    if train_rows >= data.shape[0]:
        raise ValueError(
            f"train_rows={train_rows} covers all {data.shape[0]} samples, leaving nothing to score"
        )
    train = data[:train_rows]
    centre = numpy.median(train, axis=0)
    deviation = numpy.median(numpy.abs(train - centre), axis=0) / _MAD_TO_SIGMA
    # A constant signal would give a zero spread and a division by zero. Flooring at a tiny
    # fraction of the signal's own scale keeps a constant signal from producing infinite scores
    # while still making it maximally suspicious if it moves at all.
    scale = numpy.maximum(deviation, 1e-12)
    z_scores = numpy.abs(data - centre) / scale
    return numpy.asarray(z_scores.max(axis=1), dtype=numpy.float64)


def per_signal_detector(data: NDArray[numpy.float64], *, train_rows: int) -> NDArray[numpy.float64]:
    """Return the mean per-signal anomaly magnitude: a detector with **no** cross-signal step.

    For each signal, fit the median and scaled median absolute deviation on the training stretch,
    then score each sample by that signal's absolute z-score. The per-sample score is the **mean**
    across signals, not the maximum.

    The distinction from :func:`marginal_detector` is the whole point. Taking a maximum across
    signals is a cross-signal operation: it looks at how many signals moved at once, which is
    exactly joint information arriving through the back door. A maximum therefore scores above
    chance on a construct where the marginals are fixed, and using it as "the marginal baseline"
    would understate the joint advantage. The mean keeps the aggregate blind to coincidence.

    Args:
        data: ``(n_samples, n_signals)``.
        train_rows: How many leading rows are the training stretch.

    Returns:
        One score per sample, non-negative.

    Raises:
        ValueError: When ``train_rows`` leaves no scoring rows or is too short to estimate a spread.
    """
    if train_rows < 3:
        raise ValueError(f"train_rows={train_rows} is too short to estimate a spread")
    if train_rows >= data.shape[0]:
        raise ValueError(
            f"train_rows={train_rows} covers all {data.shape[0]} samples, leaving nothing to score"
        )
    train = data[:train_rows]
    centre = numpy.median(train, axis=0)
    deviation = numpy.median(numpy.abs(train - centre), axis=0) / _MAD_TO_SIGMA
    scale = numpy.maximum(deviation, 1e-12)
    z_scores = numpy.abs(data - centre) / scale
    return numpy.asarray(z_scores.mean(axis=1), dtype=numpy.float64)


def windowed_covariance_detector(
    data: NDArray[numpy.float64],
    *,
    train_rows: int,
    window: int = 64,
) -> NDArray[numpy.float64]:
    r"""Return a windowed covariance-likelihood score: the joint structure, correctly specified.

    For each trailing window of ``window`` samples, take the sample covariance :math:`S` and score
    the window by the KL divergence from the training covariance :math:`\Sigma_0`,

    .. math::

        D(\\Sigma_0 \\,\\|\\, S) = \\tfrac{1}{2}\\left[
            \\operatorname{tr}(\\Sigma_0^{-1} S) - d + \\ln\\frac{\\det \\Sigma_0}{\\det S}
        \\right]

    which is non-negative and is zero in expectation when the window is drawn from the fit. The
    score is assigned to every sample in its window, so a change point is located to within one
    window.

    This is the reference that *can* see a correlation increase, and the reason it can is the reason
    a per-sample distance cannot: the sample covariance of a redundant block differs from the fit
    even though every individual sample in it sits close to the fit's centre.

    Args:
        data: ``(n_samples, n_signals)``.
        train_rows: How many leading rows are the training stretch.
        window: How many samples per covariance estimate. Must exceed the signal count so the
            estimate is not singular.

    Returns:
        One score per sample, non-negative. Samples before the first full window carry a score of
        zero, which is the honest value: the detector has not seen enough yet to say.

    Raises:
        ValueError: When ``window`` does not exceed the signal count, or the training stretch is
            unusable.
    """
    n_signals = data.shape[1]
    if window <= n_signals:
        raise ValueError(
            f"window={window} must exceed the signal count {n_signals}, or the sample "
            "covariance is singular and the divergence is undefined"
        )
    if train_rows < window:
        raise ValueError(f"train_rows={train_rows} is shorter than the {window}-sample window")
    if train_rows >= data.shape[0]:
        raise ValueError(
            f"train_rows={train_rows} covers all {data.shape[0]} samples, leaving nothing to score"
        )

    train = data[:train_rows]
    centre = train.mean(axis=0)
    covariance = numpy.cov(train - centre, rowvar=False, ddof=1)
    shrink = 0.05
    covariance = (1.0 - shrink) * covariance + shrink * numpy.eye(n_signals) * numpy.trace(
        covariance
    ) / n_signals
    inverse = numpy.linalg.inv(covariance)
    log_det_fit = float(numpy.linalg.slogdet(covariance)[1])

    scores = numpy.zeros(data.shape[0], dtype=numpy.float64)
    for end in range(window, data.shape[0] + 1):
        block = data[end - window : end] - centre
        sample_covariance = numpy.cov(block, rowvar=False, ddof=1)
        # A tiny ridge keeps a degenerate window (a constant stretch) from producing a singular S.
        sample_covariance += (
            numpy.eye(n_signals) * 1e-9 * float(numpy.trace(covariance)) / n_signals
        )
        trace_term = float(numpy.trace(inverse @ sample_covariance))
        log_det_window = float(numpy.linalg.slogdet(sample_covariance)[1])
        scores[end - 1] = max(0.0, 0.5 * (trace_term - n_signals + log_det_fit - log_det_window))
    return scores


def joint_detector(data: NDArray[numpy.float64], *, train_rows: int) -> NDArray[numpy.float64]:
    """Return a per-sample Mahalanobis score: the joint structure, without a window.

    Fits a shrunk covariance on the training stretch and scores each sample by its Mahalanobis
    distance. This is a reference for whether the *joint* structure carries the signal in a way a
    per-sample distance can see; it is **not** an Atlas implementation, and it is not the reference
    that can pass the correlation-break family. Atlas's own model has its own shrinkage, gate and
    band, and its numbers stay frozen wherever they were recorded.

    Kept because a negative control is worth having: the correlation-break tests use it to show that
    a per-sample distance is the *wrong* instrument for a redundancy change, which is a finding a
    reviewer should be able to reproduce.

    Args:
        data: ``(n_samples, n_signals)``.
        train_rows: How many leading rows are the training stretch.

    Returns:
        One score per sample, non-negative.

    Raises:
        ValueError: When ``train_rows`` is unusable or the covariance cannot be inverted.
    """
    if train_rows < 3:
        raise ValueError(f"train_rows={train_rows} is too short to estimate a covariance")
    if train_rows >= data.shape[0]:
        raise ValueError(
            f"train_rows={train_rows} covers all {data.shape[0]} samples, leaving nothing to score"
        )
    train = data[:train_rows]
    centre = train.mean(axis=0)
    centred = train - centre
    covariance = numpy.cov(centred, rowvar=False, ddof=1)
    # A shrinkage floor, the same idea Atlas's AVERAGE_VARIANCE target uses, so a near-singular fit
    # does not produce an inversion that is really the reciprocal of a rounding error.
    n_signals = covariance.shape[0]
    shrink = 0.05
    covariance = (1.0 - shrink) * covariance + shrink * numpy.eye(n_signals) * numpy.trace(
        covariance
    ) / n_signals
    inverse = numpy.linalg.inv(covariance)
    residual = data - centre
    squared = numpy.einsum("ij,jk,ik->i", residual, inverse, residual)
    return numpy.asarray(numpy.sqrt(numpy.maximum(squared, 0.0)), dtype=numpy.float64)


@dataclass(frozen=True)
class DetectionCurve:
    """A detector's scores, and the truth they are judged against.

    Attributes:
        family: Which challenge produced the data.
        difficulty: Which level.
        scores: One score per sample.
        scored: The indexes that are judged at all (normal plus abnormal).
        abnormal: A boolean mask over ``scored`` saying which are abnormal.
    """

    family: str
    difficulty: str
    scores: NDArray[numpy.float64]
    scored: NDArray[numpy.int64]
    abnormal: NDArray[numpy.bool_]


def detection_curve(
    instance: ChallengeInstance,
    scores: NDArray[numpy.float64],
) -> DetectionCurve:
    """Return the curve for one instance and one detector's scores.

    Args:
        instance: The challenge instance.
        scores: One score per sample, same length as the instance.

    Returns:
        The curve, with unscored samples removed.

    Raises:
        ValueError: When the scores do not match the instance length.
    """
    if scores.shape[0] != instance.n_samples:
        raise ValueError(
            f"{instance.family}: {scores.shape[0]} scores for {instance.n_samples} samples"
        )
    truth = instance.truth
    keep = truth.normal_indexes(instance.n_samples)
    # The scored set is everything not unscored; abnormal samples are the recall target.
    unscored_mask = numpy.zeros(instance.n_samples, dtype=bool)
    for interval in truth.unscored_intervals:
        unscored_mask[interval.start : interval.end + 1] = True
    scored = numpy.flatnonzero(~unscored_mask).astype(numpy.int64)
    abnormal = numpy.array([truth.is_abnormal(int(i)) for i in scored], dtype=numpy.bool_)
    del keep  # computed for clarity above; the mask below is the authoritative one
    return DetectionCurve(
        family=instance.family,
        difficulty=instance.difficulty.value,
        scores=scores[scored],
        scored=scored,
        abnormal=abnormal,
    )


def roc_auc(curve: DetectionCurve) -> float:
    """Return the area under the ROC curve, computed by rank rather than by trapezoid.

    The Mann-Whitney form is used because it is exact for tied scores, and a challenge with many
    tied scores (a detector that only ever emits ``0`` or ``inf``) would otherwise be scored by how
    the trapezoid happened to land on the ties.

    Args:
        curve: The curve.

    Returns:
        The AUC in ``[0, 1]``. Returns ``0.5`` when one class is absent, because a curve with no
        positives and no negatives cannot distinguish and 0.5 is the "no information" value.
    """
    positives = int(curve.abnormal.sum())
    negatives = int(curve.abnormal.size - positives)
    if positives == 0 or negatives == 0:
        return 0.5
    order = numpy.argsort(curve.scores, kind="mergesort")
    ranks = numpy.empty(curve.scores.size, dtype=numpy.float64)
    ranks[order] = numpy.arange(1, curve.scores.size + 1, dtype=numpy.float64)
    # Average ranks within tied groups, which is what makes the statistic correct under ties.
    sorted_scores = curve.scores[order]
    start = 0
    while start < sorted_scores.size:
        stop = start
        while stop + 1 < sorted_scores.size and sorted_scores[stop + 1] == sorted_scores[start]:
            stop += 1
        if stop > start:
            average = (start + stop + 2) / 2.0
            ranks[order[start : stop + 1]] = average
        start = stop + 1
    positive_rank_sum = float(ranks[curve.abnormal].sum())
    return (positive_rank_sum - positives * (positives + 1) / 2.0) / (positives * negatives)


@dataclass(frozen=True)
class BaselineResult:
    """One baseline's performance on one challenge instance.

    Attributes:
        family: Challenge family.
        difficulty: Level.
        detector: Detector name.
        auc: ROC AUC against the instance's truth.
        n_samples: How many samples were scored.
        n_abnormal: How many were abnormal.
    """

    family: str
    difficulty: str
    detector: str
    auc: float
    n_samples: int
    n_abnormal: int


def power_check(
    instance: ChallengeInstance,
    *,
    train_fraction: float = 0.5,
) -> tuple[BaselineResult, ...]:
    """Return the marginal and joint references' AUCs on one instance.

    This is the function that decides whether a challenge is a challenge. If neither reference
    gets above 0.5, the instance carries no detectable signal and must not be used to judge
    anything; if only the joint reference does, the instance is a clean test of joint modelling,
    which is what the correlation-break family is for.

    Args:
        instance: The instance.
        train_fraction: How much of the series is the training stretch. Defaults to half, matching
            the correlation-break family's geometry and keeping the evaluation stretch disjoint
            from the fit.

    Returns:
        Two results, marginal first, so a caller's output order is stable.

    Raises:
        ValueError: When ``train_fraction`` leaves too few rows to fit.
    """
    train_rows = int(instance.n_samples * train_fraction)
    marginal = per_signal_detector(instance.data, train_rows=train_rows)
    joint = windowed_covariance_detector(instance.data, train_rows=train_rows)
    marginal_curve = detection_curve(instance, marginal)
    joint_curve = detection_curve(instance, joint)
    return (
        BaselineResult(
            family=instance.family,
            difficulty=instance.difficulty.value,
            detector="reference-per-signal-robust-z",
            auc=roc_auc(marginal_curve),
            n_samples=marginal_curve.scores.size,
            n_abnormal=int(marginal_curve.abnormal.sum()),
        ),
        BaselineResult(
            family=instance.family,
            difficulty=instance.difficulty.value,
            detector="reference-windowed-covariance-kl",
            auc=roc_auc(joint_curve),
            n_samples=joint_curve.scores.size,
            n_abnormal=int(joint_curve.abnormal.sum()),
        ),
    )
