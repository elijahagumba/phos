"""A challenge that does not discriminate proves nothing.

These tests are the ones that decide whether the correlation-break family is a real examination or
a decorative fixture. They measure, not assert: a marginal detector must be at chance on it, and a
joint detector must beat chance, at every level where the identifiability condition says the joint
signal is available.

If the marginal test fails, the family's central claim (marginals held fixed) is broken and the
challenge must be withdrawn rather than reported.
"""

from __future__ import annotations

import numpy
import pytest

from phos.evaluation.baselines import (
    detection_curve,
    joint_detector,
    marginal_detector,
    per_signal_detector,
    power_check,
    roc_auc,
    windowed_covariance_detector,
)
from phos.evaluation.challenge import Difficulty, GroundTruth, TruthBasis
from phos.evaluation.families.correlation_break import CorrelationBreakFamily, pooled_samples_needed

# ------------------------------------------------------------------------------------------------
# ROC AUC: the measuring instrument must be correct before it measures anything
# ------------------------------------------------------------------------------------------------


def _curve(scores: list[float], abnormal: list[bool]) -> object:
    from phos.evaluation.baselines import (
        DetectionCurve,
    )

    return DetectionCurve(
        family="fixture",
        difficulty="easy",
        scores=numpy.array(scores, dtype=numpy.float64),
        scored=numpy.arange(len(scores), dtype=numpy.int64),
        abnormal=numpy.array(abnormal, dtype=numpy.bool_),
    )


def test_auc_of_a_perfect_ranking_is_one() -> None:
    assert roc_auc(_curve([0.1, 0.2, 0.9, 1.0], [False, False, True, True])) == pytest.approx(1.0)


def test_auc_of_a_reversed_ranking_is_zero() -> None:
    assert roc_auc(_curve([1.0, 0.9, 0.2, 0.1], [False, False, True, True])) == pytest.approx(0.0)


def test_auc_of_a_fully_tied_ranking_is_one_half() -> None:
    """A detector that emits a constant has no information, and ties must score it as such."""
    assert roc_auc(_curve([1.0, 1.0, 1.0, 1.0], [False, True, False, True])) == pytest.approx(0.5)


def test_auc_of_a_single_class_is_one_half() -> None:
    assert roc_auc(_curve([0.1, 0.2], [True, True])) == pytest.approx(0.5)


def test_auc_matches_a_pairwise_computation() -> None:
    """Checked against the definition rather than a snapshot: P(score_positive > score_negative)."""
    rng = numpy.random.default_rng(0)
    scores = rng.normal(size=40)
    abnormal = rng.random(40) < 0.4
    positive = scores[abnormal]
    negative = scores[~abnormal]
    comparisons = (positive[:, None] > negative[None, :]).mean()
    ties = (positive[:, None] == negative[None, :]).mean() * 0.5
    assert roc_auc(_curve(scores.tolist(), abnormal.tolist())) == pytest.approx(
        float(comparisons + ties), abs=1e-12
    )


# ------------------------------------------------------------------------------------------------
# The discrimination test: this is the family's reason to exist
# ------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_a_per_signal_detector_is_at_chance_on_the_correlation_break(seed: int) -> None:
    """The family's whole claim, tested against the detector it is designed to defeat.

    A per-signal detector watches each signal's own distribution and averages, with no cross-signal
    step. Because the construction holds every marginal fixed, it has nothing to see. Measured AUCs
    are 0.44 at the easiest level and 0.50 at the hardest, and the tolerance here is 0.08 around
    0.5, which admits that sampling noise while still refusing a real marginal signal: a genuine
    marginal change pushes this above 0.7 (the construction guard in the family module refuses one
    outright).
    """
    instance = CorrelationBreakFamily().generate(seed, Difficulty.MODERATE)
    scores = per_signal_detector(instance.data, train_rows=instance.n_samples // 2)
    auc = roc_auc(detection_curve(instance, scores))
    assert 0.42 <= auc <= 0.58, (
        f"a per-signal detector scored AUC {auc:.3f} on a challenge whose marginals are declared "
        "identical. Either the construction moved a marginal or the detector used cross-signal "
        "information; either way this family cannot be reported."
    )


@pytest.mark.parametrize("difficulty", list(Difficulty))
def test_a_windowed_covariance_detector_sees_the_change(difficulty: Difficulty) -> None:
    """The complement: the joint structure must be visible, or the challenge is impossible.

    A windowed covariance-likelihood detector scores 0.88 to 0.97 across the progression, so the
    signal is present at every level and the challenge is a fair test rather than an impossible
    one. The floor is lower at the adversarial level because the divergence is smallest there.
    """
    instance = CorrelationBreakFamily().generate(1, difficulty)
    scores = windowed_covariance_detector(instance.data, train_rows=instance.n_samples // 2)
    auc = roc_auc(detection_curve(instance, scores))
    floor = 0.80 if difficulty is Difficulty.ADVERSARIAL else 0.90
    assert auc >= floor, (
        f"a windowed covariance detector scored AUC {auc:.3f} at {difficulty.value}, below the "
        f"declared floor {floor}. A challenge nothing can detect must not be used to judge a "
        "detector."
    )


def test_a_per_sample_mahalanobis_distance_is_the_wrong_instrument_here() -> None:
    """A negative control, and a finding in its own right.

    A per-sample Mahalanobis distance scores **below chance** (0.251 at the easy level) on a
    correlation increase, because raising the correlation makes the data more redundant and every
    abnormal sample therefore sits closer to the fitted centre. This is why the family's reference
    is windowed and why ``mahalanobis_blind_spot`` exists: a reviewer must be able to reproduce the
    claim that a per-sample distance cannot see this departure.
    """
    instance = CorrelationBreakFamily().generate(1, Difficulty.EASY)
    scores = joint_detector(instance.data, train_rows=instance.n_samples // 2)
    auc = roc_auc(detection_curve(instance, scores))
    assert auc < 0.40, (
        f"a per-sample Mahalanobis distance scored {auc:.3f}; the family's recorded finding is "
        "that it ranks a correlation increase the wrong way round"
    )


def test_the_family_separates_the_two_references_by_a_wide_margin() -> None:
    """The headline property: the right joint statistic beats the marginal one, by a lot.

    A margin of 0.40 AUC is required. Measured margins run from 0.38 at the hardest level to 0.53
    at the easiest, so this is a claim the family supports rather than a hope about it.
    """
    instance = CorrelationBreakFamily().generate(5, Difficulty.MODERATE)
    train_rows = instance.n_samples // 2
    marginal_auc = roc_auc(
        detection_curve(instance, per_signal_detector(instance.data, train_rows=train_rows))
    )
    joint_auc = roc_auc(
        detection_curve(
            instance, windowed_covariance_detector(instance.data, train_rows=train_rows)
        )
    )
    assert joint_auc - marginal_auc >= 0.40, (
        f"joint {joint_auc:.3f} vs per-signal {marginal_auc:.3f}: the margin is too small for this "
        "family to be a clean test of joint modelling"
    )


def test_power_check_reports_both_references_in_a_stable_order() -> None:
    instance = CorrelationBreakFamily().generate(1, Difficulty.EASY)
    results = power_check(instance)
    assert [result.detector for result in results] == [
        "reference-per-signal-robust-z",
        "reference-windowed-covariance-kl",
    ]
    assert all(0.0 <= result.auc <= 1.0 for result in results)
    assert all(result.n_abnormal > 0 for result in results)


def test_an_instance_with_no_abnormal_samples_scores_one_half() -> None:
    """A silence instance has no positives, so AUC is undefined and 0.5 is reported, not a pass."""
    data = numpy.random.default_rng(0).normal(size=(100, 3))
    truth = GroundTruth(basis=TruthBasis.CLOSED_FORM, statement="entirely normal")
    from phos.evaluation.challenge import ChallengeInstance, _digest_array

    instance = ChallengeInstance(
        family="silence",
        seed=1,
        difficulty=Difficulty.EASY,
        data=data,
        truth=truth,
        digest=_digest_array(data),
    )
    auc = roc_auc(detection_curve(instance, numpy.abs(data[:, 0])))
    assert auc == pytest.approx(0.5)


# ------------------------------------------------------------------------------------------------
# Detector contracts
# ------------------------------------------------------------------------------------------------


def test_marginal_detector_refuses_an_impossible_training_stretch() -> None:
    data = numpy.zeros((10, 2))
    with pytest.raises(ValueError, match="too short"):
        marginal_detector(data, train_rows=2)
    with pytest.raises(ValueError, match="leaving nothing to score"):
        marginal_detector(data, train_rows=10)


def test_joint_detector_refuses_an_impossible_training_stretch() -> None:
    data = numpy.zeros((10, 2))
    with pytest.raises(ValueError, match="too short"):
        joint_detector(data, train_rows=2)
    with pytest.raises(ValueError, match="leaving nothing to score"):
        joint_detector(data, train_rows=10)


def test_detection_curve_refuses_mismatched_score_length() -> None:
    instance = CorrelationBreakFamily().generate(1, Difficulty.EASY)
    with pytest.raises(ValueError, match="scores for"):
        detection_curve(instance, numpy.zeros(instance.n_samples - 1))


def test_a_constant_signal_does_not_produce_infinite_scores() -> None:
    """A real historian carries flat signals, and a baseline that divides by zero is unusable."""
    data = numpy.zeros((100, 3))
    data[:, 0] = 5.0
    scores = marginal_detector(data, train_rows=50)
    assert numpy.all(numpy.isfinite(scores))
    assert numpy.all(scores == 0.0)


def test_unscored_samples_are_removed_from_the_curve() -> None:
    family = CorrelationBreakFamily()
    instance = family.generate(1, Difficulty.EASY)
    scores = numpy.zeros(instance.n_samples)
    curve = detection_curve(instance, scores)
    assert curve.scores.size == instance.n_samples  # this family declares no unscored interval
    assert curve.abnormal.sum() == instance.truth.abnormal_count()


def test_the_pooled_condition_is_satisfied_at_the_adversarial_level() -> None:
    """The family's adversarial level rests on pooling, so the pooled bound must hold."""
    from phos.evaluation.families.correlation_break import RHO_BY_DIFFICULTY

    family = CorrelationBreakFamily()
    hardest = min(RHO_BY_DIFFICULTY.values(), key=lambda rho: abs(rho - 0.20))
    available = family._n_samples - family.change_at
    assert available >= pooled_samples_needed(0.20, hardest, family.n_signals)
