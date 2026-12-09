"""The construction must actually hold the marginals fixed. That is the whole challenge.

The tests here are ordered by what they defend. The first group defends the mathematics (the KL
form and the sample-size condition); the second defends the construction (marginals really are
unchanged, and the copula really does move); the third defends the contract (specification present,
progression real, deterministic). A challenge that fails the second group would be passable by a
level detector and would prove nothing.
"""

from __future__ import annotations

import math

import numpy
import pytest

from phos.evaluation.challenge import (
    Difficulty,
    Discipline,
    TruthBasis,
    check_family_contract,
    generate_progression,
    run_challenge,
)
from phos.evaluation.families.correlation_break import (
    CORRELATION_BREAK_NAME,
    RHO_BY_DIFFICULTY,
    CorrelationBreakFamily,
    equicorrelation_kl,
    equicorrelation_matrix,
    pooled_samples_needed,
    samples_needed,
)

# ------------------------------------------------------------------------------------------------
# The matrix and the divergence
# ------------------------------------------------------------------------------------------------


def test_equicorrelation_matrix_has_unit_diagonal_and_the_declared_off_diagonal() -> None:
    matrix = equicorrelation_matrix(5, 0.4)
    assert matrix.shape == (5, 5)
    assert numpy.allclose(numpy.diag(matrix), 1.0)
    off_diagonal = matrix[~numpy.eye(5, dtype=bool)]
    assert numpy.allclose(off_diagonal, 0.4)
    assert numpy.allclose(matrix, matrix.T)


def test_equicorrelation_matrix_is_positive_definite_across_the_range() -> None:
    for dim in (2, 3, 8, 20):
        lower = -1.0 / (dim - 1)
        for rho in (lower + 0.01, 0.0, 0.2, 0.9, 0.99):
            eigenvalues = numpy.linalg.eigvalsh(equicorrelation_matrix(dim, rho))
            assert eigenvalues.min() > 0.0, (dim, rho, eigenvalues.min())


def test_equicorrelation_matrix_refuses_a_single_signal() -> None:
    with pytest.raises(ValueError, match="at least 2 signals"):
        equicorrelation_matrix(1, 0.5)


@pytest.mark.parametrize("rho", [-0.5, 1.0, 1.5])
def test_equicorrelation_matrix_refuses_a_rho_outside_its_range(rho: float) -> None:
    with pytest.raises(ValueError, match="not positive definite"):
        equicorrelation_matrix(3, rho)


def test_the_lower_bound_is_where_the_matrix_stops_being_valid() -> None:
    """Just inside the bound is a covariance; just outside it is not."""
    lower = -1.0 / 3.0  # dim = 4
    inside = equicorrelation_matrix(4, lower + 1e-6)
    assert numpy.linalg.eigvalsh(inside).min() > 0.0
    with pytest.raises(ValueError):
        equicorrelation_matrix(4, lower - 1e-6)


def test_kl_is_zero_when_the_two_regimes_are_the_same() -> None:
    assert equicorrelation_kl(8, 0.3, 0.3) == pytest.approx(0.0, abs=1e-12)


def test_kl_is_positive_and_increases_with_the_shift() -> None:
    small = equicorrelation_kl(8, 0.20, 0.30)
    large = equicorrelation_kl(8, 0.20, 0.80)
    assert 0.0 < small < large


def test_kl_matches_a_direct_numerical_computation() -> None:
    """The closed form is checked against the definition rather than against a snapshot.

    ``KL(N0 || N1) = 1/2 [ tr(S1^-1 S0) - d + ln det S1 - ln det S0 ]`` is computed here from the
    matrices themselves, so a mistake in the eigenvalue reasoning is caught by arithmetic.
    """
    dim, rho_from, rho_to = 6, 0.15, 0.6
    sigma0 = equicorrelation_matrix(dim, rho_from)
    sigma1 = equicorrelation_matrix(dim, rho_to)
    direct = 0.5 * (
        numpy.trace(numpy.linalg.inv(sigma1) @ sigma0)
        - dim
        + numpy.linalg.slogdet(sigma1)[1]
        - numpy.linalg.slogdet(sigma0)[1]
    )
    assert equicorrelation_kl(dim, rho_from, rho_to) == pytest.approx(float(direct), rel=1e-12)


def test_kl_is_asymmetric_as_the_divergence_is() -> None:
    forward = equicorrelation_kl(8, 0.2, 0.6)
    reverse = equicorrelation_kl(8, 0.6, 0.2)
    assert forward != pytest.approx(reverse)


# ------------------------------------------------------------------------------------------------
# The identifiability condition
# ------------------------------------------------------------------------------------------------


def test_samples_needed_refuses_an_unidentifiable_shift() -> None:
    """No sample size makes two identical correlations distinguishable."""
    with pytest.raises(ValueError, match="not identifiable at any sample size"):
        samples_needed(0.5, 0.5)


def test_samples_needed_grows_as_the_shift_shrinks() -> None:
    big_shift = samples_needed(0.2, 0.8)
    small_shift = samples_needed(0.2, 0.25)
    assert small_shift > big_shift


def test_the_default_instance_is_long_enough_for_the_hardest_level() -> None:
    """A challenge that cannot be identified cannot fairly fail a detector.

    The framework demands an identifiability condition; this test is the one that makes the demand
    bite. It checks **both** conditions, and records the fact that changed this family's own
    specification: the adversarial level is identifiable only by pooling.

    The test asserts what the specification claims, which is the only honest form:

    * the easiest level is identifiable by a single pair within the abnormal regime, and
    * the hardest level is identifiable by pooling within the abnormal regime, and
    * the hardest level is *not* identifiable by a single pair, which is what makes it the hardest.
    """
    family = CorrelationBreakFamily()
    available = 800 - family.change_at

    easiest_rho = max(RHO_BY_DIFFICULTY.values(), key=lambda rho: abs(rho - 0.20))
    assert available >= samples_needed(0.20, easiest_rho), (
        "the easiest level must be identifiable even by a single-pair detector"
    )

    hardest_rho = min(RHO_BY_DIFFICULTY.values(), key=lambda rho: abs(rho - 0.20))
    assert available >= pooled_samples_needed(0.20, hardest_rho, family.n_signals), (
        "the hardest level must be identifiable by a pooling detector"
    )
    assert available < samples_needed(0.20, hardest_rho), (
        "the hardest level is supposed to be beyond a single-pair detector, and the specification "
        "says so; if this changes the specification must change with it"
    )


# ------------------------------------------------------------------------------------------------
# The construction: marginals fixed, copula moving
# ------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("difficulty", list(Difficulty))
def test_every_marginal_is_unchanged_between_the_two_regimes(difficulty: Difficulty) -> None:
    """The claim the family rests on, measured rather than asserted.

    Uses a two-sample Kolmogorov-Smirnov test written here rather than importing scipy, because
    scipy is not a dependency of this repository and a test that needs an undeclared package is a
    test that fails on a clean checkout. The asymptotic Kolmogorov distribution is computed with
    its standard series, which is accurate to well below the threshold used.
    """
    instance = CorrelationBreakFamily().generate(11, difficulty)
    change_at = int(instance.truth.parameters["change_at"])
    normal = instance.data[:change_at]
    abnormal = instance.data[change_at:]
    for signal in range(instance.n_signals):
        statistic, p_value = _ks_2samp(normal[:, signal], abnormal[:, signal])
        assert p_value > 0.01, (
            f"signal {signal} marginals differ between regimes (KS D={statistic:.4f}, "
            f"p={p_value:.4g}); the family's whole claim is that they do not"
        )


def _ks_2samp(a: numpy.ndarray, b: numpy.ndarray) -> tuple[float, float]:
    r"""Return the two-sample Kolmogorov-Smirnov statistic and its asymptotic p-value.

    Written here so the test has no undeclared dependency. The p-value uses the Kolmogorov series
    for the asymptotic distribution with the finite-sample correction
    :math:`(\\sqrt{n_e} + 0.12 + 0.11/\\sqrt{n_e}) D`, which is the standard approximation.

    Args:
        a: First sample.
        b: Second sample.

    Returns:
        The statistic and the two-sided p-value.
    """
    a_sorted = numpy.sort(a)
    b_sorted = numpy.sort(b)
    grid = numpy.concatenate([a_sorted, b_sorted])
    cdf_a = numpy.searchsorted(a_sorted, grid, side="right") / a_sorted.size
    cdf_b = numpy.searchsorted(b_sorted, grid, side="right") / b_sorted.size
    statistic = float(numpy.abs(cdf_a - cdf_b).max())
    effective_n = math.sqrt(a_sorted.size * b_sorted.size / (a_sorted.size + b_sorted.size))
    scaled = (effective_n + 0.12 + 0.11 / effective_n) * statistic
    if scaled < 1e-12:
        return statistic, 1.0
    total = 0.0
    for k in range(1, 101):
        term = 2.0 * (-1) ** (k - 1) * math.exp(-2.0 * k * k * scaled * scaled)
        total += term
    return statistic, min(1.0, max(0.0, total))


@pytest.mark.parametrize("difficulty", list(Difficulty))
def test_the_copula_actually_moves(difficulty: Difficulty) -> None:
    """The complement of the test above: the *joint* structure must change measurably.

    A challenge where neither the marginals nor the copula moved would be a normal series with a
    wrong label. Measured as the mean absolute change in the pairwise sample correlation.
    """
    instance = CorrelationBreakFamily().generate(11, difficulty)
    change_at = int(instance.truth.parameters["change_at"])
    normal_corr = numpy.corrcoef(instance.data[:change_at], rowvar=False)
    abnormal_corr = numpy.corrcoef(instance.data[change_at:], rowvar=False)
    off_diagonal = ~numpy.eye(instance.n_signals, dtype=bool)
    mean_change = float(numpy.abs(abnormal_corr - normal_corr)[off_diagonal].mean())
    declared_change = abs(
        float(instance.truth.parameters["abnormal_rho"])
        - float(instance.truth.parameters["normal_rho"])
    )
    # The sample estimate is noisy; it must at least move a third of the declared distance.
    assert mean_change > declared_change / 3.0, (
        f"the sample correlations moved only {mean_change:.3f} against a declared "
        f"{declared_change:.3f}"
    )


def test_a_normal_only_prefix_carries_no_labelled_departure() -> None:
    """The declared change point must be where the data actually changes."""
    instance = CorrelationBreakFamily().generate(3, Difficulty.HARD)
    change_at = int(instance.truth.parameters["change_at"])
    truth = instance.truth
    assert not truth.is_abnormal(change_at - 1)
    assert truth.is_abnormal(change_at)
    assert truth.abnormal_intervals[0].start == change_at
    assert truth.abnormal_intervals[0].end == instance.n_samples - 1


def test_a_broken_construction_is_refused_rather_than_shipped() -> None:
    """A generator that moved a marginal must fail, not produce a passable challenge.

    Simulated by subclassing and scaling one signal after the colouring step, which is exactly the
    bug the guard exists to catch.
    """
    family = CorrelationBreakFamily()

    original = numpy.linalg.cholesky

    def scaled(matrix: numpy.ndarray) -> numpy.ndarray:
        factor = original(matrix)
        factor[:, 0] *= 1.5  # moves signal 0's variance to 2.25
        return factor

    numpy.linalg.cholesky = scaled  # type: ignore[assignment]
    try:
        with pytest.raises(ValueError, match="variance"):
            family.generate(5, Difficulty.EASY)
    finally:
        numpy.linalg.cholesky = original  # type: ignore[assignment]


# ------------------------------------------------------------------------------------------------
# The contract
# ------------------------------------------------------------------------------------------------


def test_the_family_satisfies_the_three_part_contract() -> None:
    assert check_family_contract(CorrelationBreakFamily()) == ()


def test_the_family_declares_its_discipline_and_name() -> None:
    family = CorrelationBreakFamily()
    assert family.name == CORRELATION_BREAK_NAME
    assert family.discipline is Discipline.INFORMATION_GEOMETRY


def test_the_specification_states_identifiability_and_limitations() -> None:
    spec = CorrelationBreakFamily().specification
    assert "Fisher z" in spec.identifiability or "n >" in spec.identifiability
    assert len(spec.known_limitations) >= 3
    assert "marginal" in spec.success_demonstrates


def test_truth_basis_is_closed_form() -> None:
    """The change point is a constant the generator was given, so it is closed-form truth."""
    instance = CorrelationBreakFamily().generate(1, Difficulty.MODERATE)
    assert instance.truth.basis is TruthBasis.CLOSED_FORM


def test_generation_is_deterministic_per_seed() -> None:
    family = CorrelationBreakFamily()
    first = family.generate(42, Difficulty.HARD)
    second = family.generate(42, Difficulty.HARD)
    first.assert_reproducible(second)


def test_different_seeds_give_different_data() -> None:
    family = CorrelationBreakFamily()
    assert family.generate(1, Difficulty.HARD).digest != family.generate(2, Difficulty.HARD).digest


def test_the_difficulty_progression_is_a_real_ordering() -> None:
    """Higher difficulty is a smaller correlation shift, so a *lower* KL divergence."""
    divergences = [
        equicorrelation_kl(8, 0.20, RHO_BY_DIFFICULTY[difficulty]) for difficulty in Difficulty
    ]
    assert divergences == sorted(divergences, reverse=True), (
        "easy must be the largest shift and adversarial the smallest"
    )
    assert len(set(divergences)) == len(divergences)


def test_the_whole_progression_generates_and_verifies() -> None:
    runs = generate_progression(CorrelationBreakFamily(), seeds=(1, 2))
    assert len(runs) == 8
    for run in runs:
        run.verify_reproducible()


def test_a_geometry_with_too_short_an_abnormal_regime_is_refused() -> None:
    with pytest.raises(ValueError, match="fewer than two abnormal samples"):
        CorrelationBreakFamily(n_samples=10, change_at=9)


def test_a_geometry_with_too_short_a_normal_regime_is_refused() -> None:
    with pytest.raises(ValueError, match="fewer than two normal samples"):
        CorrelationBreakFamily(change_at=1)


def test_run_challenge_returns_a_verified_instance() -> None:
    run = run_challenge(CorrelationBreakFamily(), seed=7, difficulty=Difficulty.ADVERSARIAL)
    assert run.instance.family == CORRELATION_BREAK_NAME
    assert run.instance.n_signals == 8
    assert math.isclose(float(run.instance.truth.parameters["samples"]), 800.0)
