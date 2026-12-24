"""The gradual family's construction, and the confound that refused it as a delay examination.

The family was built to measure detection delay and does not (ADR 0490). These tests defend what it
*does* establish -- every marginal is standard normal throughout, including during the ramp, and a
per-signal detector is blind to it -- and they pin the confound so it cannot be quietly forgotten.
"""

from __future__ import annotations

import math

import numpy
import pytest

from phos.evaluation.baselines import detection_curve, roc_auc, windowed_covariance_detector
from phos.evaluation.challenge import (
    Difficulty,
    Discipline,
    TruthBasis,
    check_family_contract,
    generate_progression,
    run_challenge,
)
from phos.evaluation.families.gradual_correlation import (
    ABNORMAL_RHO,
    GRADUAL_CORRELATION_NAME,
    RAMP_BY_DIFFICULTY,
    GradualCorrelationFamily,
)

# ------------------------------------------------------------------------------------------------
# Construction
# ------------------------------------------------------------------------------------------------


def test_the_family_satisfies_the_three_part_contract() -> None:
    assert check_family_contract(GradualCorrelationFamily()) == ()


def test_name_and_discipline() -> None:
    family = GradualCorrelationFamily()
    assert family.name == GRADUAL_CORRELATION_NAME
    assert family.discipline is Discipline.CHANGE_POINT


def test_the_correlation_ramp_is_declared_exactly() -> None:
    """The declared correlation must be recomputable without touching the generator."""
    family = GradualCorrelationFamily()
    ramp = 100
    assert family.correlation_at(family.onset - 1, ramp) == pytest.approx(0.20)
    assert family.correlation_at(family.onset, ramp) == pytest.approx(0.20)
    assert family.correlation_at(family.onset + 50, ramp) == pytest.approx(0.475)
    assert family.correlation_at(family.onset + 100, ramp) == pytest.approx(ABNORMAL_RHO)
    assert family.correlation_at(family.onset + 200, ramp) == pytest.approx(ABNORMAL_RHO)


@pytest.mark.parametrize("difficulty", list(Difficulty))
def test_every_marginal_is_standard_normal_at_every_sample(difficulty: Difficulty) -> None:
    """The family's strongest claim: unlike the instantaneous version, this holds *during* the ramp.

    Checked in standard errors rather than against a fixed band, for the same reason the
    implementation's own guard is: at n=900 the standard error of a mean is about 0.033, so a fixed
    band of 0.10 is under three sigma and a correct construction trips it on ordinary noise.
    """
    instance = GradualCorrelationFamily().generate(4, difficulty)
    n = instance.n_samples
    mean_tolerance = 5.0 / math.sqrt(n)
    variance_tolerance = 5.0 * math.sqrt(2.0 / (n - 1))
    for signal in range(instance.n_signals):
        column = instance.data[:, signal]
        assert abs(float(column.mean())) < mean_tolerance, (
            f"signal {signal} mean {column.mean():.4f} is more than five standard errors from zero"
        )
        assert abs(float(column.var(ddof=1)) - 1.0) < variance_tolerance, (
            f"signal {signal} variance {column.var(ddof=1):.4f} is more than five standard errors "
            "from one"
        )


@pytest.mark.parametrize("difficulty", list(Difficulty))
def test_the_copula_really_ramps(difficulty: Difficulty) -> None:
    """Measured on the data: the pairwise correlation must rise across the ramp."""
    family = GradualCorrelationFamily()
    instance = family.generate(4, difficulty)
    ramp = RAMP_BY_DIFFICULTY[difficulty]
    off = ~numpy.eye(instance.n_signals, dtype=bool)
    before_matrix = numpy.asarray(
        numpy.corrcoef(instance.data[: family.onset], rowvar=False),
        dtype=numpy.float64,
    )
    at_end_matrix = numpy.asarray(
        numpy.corrcoef(
            instance.data[family.onset + ramp : family.onset + ramp + 150],
            rowvar=False,
        ),
        dtype=numpy.float64,
    )
    before = before_matrix[off].mean()
    at_end = at_end_matrix[off].mean()
    assert at_end > before + 0.25, (
        f"the sample correlation went from {before:.3f} to {at_end:.3f}; the ramp did not move it"
    )


def test_the_grace_interval_is_unscored_and_ends_at_the_halfway_point() -> None:
    family = GradualCorrelationFamily()
    instance = family.generate(1, Difficulty.HARD)
    ramp = RAMP_BY_DIFFICULTY[Difficulty.HARD]
    mid = family.onset + math.ceil(ramp / 2)
    truth = instance.truth
    assert int(truth.parameters["mid"]) == mid
    assert truth.is_unscored(family.onset)
    assert truth.is_unscored(mid - 1)
    assert not truth.is_unscored(mid)
    assert truth.is_abnormal(mid)
    # The normal denominator excludes the whole grace interval.
    normal = truth.normal_indexes(instance.n_samples)
    assert all(int(i) < family.onset for i in normal)


def test_truth_basis_is_closed_form() -> None:
    instance = GradualCorrelationFamily().generate(1, Difficulty.EASY)
    assert instance.truth.basis is TruthBasis.CLOSED_FORM


def test_generation_is_deterministic() -> None:
    family = GradualCorrelationFamily()
    first = family.generate(99, Difficulty.MODERATE)
    second = family.generate(99, Difficulty.MODERATE)
    first.assert_reproducible(second)


def test_different_seeds_differ() -> None:
    family = GradualCorrelationFamily()
    assert family.generate(1, Difficulty.HARD).digest != family.generate(2, Difficulty.HARD).digest


def test_the_whole_progression_generates_and_verifies() -> None:
    runs = generate_progression(GradualCorrelationFamily(), seeds=(1, 2, 3))
    assert len(runs) == 12
    for run in runs:
        run.verify_reproducible()


def test_a_geometry_that_never_completes_the_ramp_is_refused() -> None:
    with pytest.raises(ValueError, match="never complete"):
        GradualCorrelationFamily(n_samples=500, onset=400)


def test_an_onset_too_early_to_fit_on_is_refused() -> None:
    with pytest.raises(ValueError, match="fewer than two normal samples"):
        GradualCorrelationFamily(onset=1)


def test_run_challenge_returns_a_verified_instance() -> None:
    run = run_challenge(GradualCorrelationFamily(), seed=5, difficulty=Difficulty.ADVERSARIAL)
    assert run.instance.family == GRADUAL_CORRELATION_NAME
    assert run.instance.truth.basis is TruthBasis.CLOSED_FORM


# ------------------------------------------------------------------------------------------------
# The difficulty progression: slower must mean harder to place in time
# ------------------------------------------------------------------------------------------------


def test_the_ramp_grows_with_difficulty() -> None:
    assert RAMP_BY_DIFFICULTY[Difficulty.EASY] < RAMP_BY_DIFFICULTY[Difficulty.ADVERSARIAL]
    values = list(RAMP_BY_DIFFICULTY.values())
    assert values == sorted(values)


def test_the_completed_divergence_is_constant_across_levels() -> None:
    """Holding the endpoint fixed is what makes the ramp the only thing that varies."""
    family = GradualCorrelationFamily()
    divergences = {
        family.generate(1, difficulty).truth.parameters["kl_nats"] for difficulty in Difficulty
    }
    assert len(divergences) == 1


def test_a_slower_ramp_scores_higher_and_that_is_the_recorded_confound() -> None:
    """The family's documented defect, pinned so nobody can quietly claim the opposite.

    ADR 0490 measured that lengthening the ramp *raises* detection AUC (0.989 to 1.000) rather than
    making the change harder to place. The cause is that the completed divergence is fixed while
    the ramp lengthens, so a longer ramp holds the completed value for a larger share of the scored
    window. This test pins the effect rather than the intention: if a future edit removed the
    confound, this test would fail and the module docstring would need rewriting with it.
    """
    family = GradualCorrelationFamily()
    windowed: dict[Difficulty, float] = {}
    for difficulty in (Difficulty.EASY, Difficulty.ADVERSARIAL):
        instance = family.generate(3, difficulty)
        scores = windowed_covariance_detector(instance.data, train_rows=family.onset, window=64)
        windowed[difficulty] = roc_auc(detection_curve(instance, scores))

    assert windowed[Difficulty.ADVERSARIAL] >= windowed[Difficulty.EASY], (
        "the recorded confound is that a longer ramp scores higher; if this now fails the "
        "construction changed and ADR 0490 must be revisited rather than this test edited"
    )
    # Both are strongly detectable, which is exactly the problem: the level cannot be used to
    # judge delay because it does not vary detectability.
    assert min(windowed.values()) > 0.9


def test_the_family_is_detectable_at_the_easier_levels() -> None:
    """A family nothing can detect must not be used to judge a detector."""
    family = GradualCorrelationFamily()
    for difficulty in (Difficulty.EASY, Difficulty.MODERATE):
        instance = family.generate(2, difficulty)
        scores = windowed_covariance_detector(instance.data, train_rows=family.onset, window=64)
        auc = roc_auc(detection_curve(instance, scores))
        assert auc >= 0.75, f"{difficulty.value} scored AUC {auc:.3f}, too low to be an examination"


def test_the_specification_states_its_grace_interval_convention() -> None:
    """The convention is a choice, and a spec that hid the refusal would mislead its reader."""
    spec = GradualCorrelationFamily().specification
    assert "unscored" in spec.identifiability
    assert "mid" in spec.identifiability
    assert any("convention" in limitation for limitation in spec.known_limitations)
    # The specification must carry the refusal, not just the word "delay".
    assert "delay" in spec.statistic
    assert any("REFUSED" in limitation for limitation in spec.known_limitations)
    assert "0.989" in next(
        limitation for limitation in spec.known_limitations if "REFUSED" in limitation
    )
