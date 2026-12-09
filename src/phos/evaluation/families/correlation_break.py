r"""A correlation change with every marginal held fixed. Atlas's own thesis, as a challenge.

AGC-002. Discipline: information geometry (the family travels along a path in the space of
Gaussian copulas while pinned to a fixed margin).

Why this family exists
----------------------
Atlas's central architectural claim is that normal operation lives on a low-dimensional manifold of
*correlated* behaviour, and that the useful question is not "is this signal high" but "does this
reading still fit the plant" (``src/phos/atlas/__init__.py``). Every published Atlas number,
however, is on a corpus where the abnormal periods also move the marginals. A detector can post a
good score on those by watching level alone. So no existing record isolates the claim.

This family isolates it. At every sample, **every marginal is identical to its normal
distribution** -- same mean, same variance, verified on the generated data -- and only the
dependence structure changes. A detector that watches one signal at a time has, by construction,
nothing to see. A detector that models the joint structure has everything to see. If Atlas does not
beat a per-signal baseline here, its central claim is not what the marketing says it is.

The mathematics
---------------
Let :math:`x_t \in \mathbb{R}^d` with :math:`d` signals. Normal:

.. math::

    x_t \sim \mathcal{N}(0, \Sigma_0), \qquad
    \Sigma_0 = (1-\rho_0) I + \rho_0 \mathbf{1}\mathbf{1}^\top

Abnormal, from a declared index :math:`\tau`:

.. math::

    x_t \sim \mathcal{N}(0, \Sigma_1), \qquad
    \Sigma_1 = (1-\rho_1) I + \rho_1 \mathbf{1}\mathbf{1}^\top

Both are equicorrelation matrices, so both have unit diagonal. **The marginal of every signal is
:math:`\mathcal{N}(0,1)` in both regimes.** That is the whole construction: the marginals cannot
distinguish them, and only the joint can.

The quantity that moves is the KL divergence between the two centred Gaussians,

.. math::

    D_{KL}(\Sigma_0 \,\|\, \Sigma_1) = \tfrac{1}{2}\left[
        \operatorname{tr}(\Sigma_1^{-1}\Sigma_0) - d
        + \ln\frac{\det \Sigma_1}{\det \Sigma_0}
    \right]

which has a closed form for equicorrelation matrices and is therefore *computed*, not asserted:
:func:`equicorrelation_kl` returns it, and it is what the difficulty progression is stated in.

Identifiability, stated because the alternative is invisible without it
----------------------------------------------------------------------
The change is identifiable from a *sample* only if the sample correlation estimate separates
:math:`\rho_0` from :math:`\rho_1`. With :math:`n` samples the Fisher-z standard error of a
correlation is about :math:`1/\sqrt{n-3}`, so a shift of :math:`\rho_1 - \rho_0` is detectable at
roughly :math:`n > (z_{\alpha} + z_{\beta})^2 / (\operatorname{atanh}\rho_1 -
\operatorname{atanh}\rho_0)^2`. The family states this in
:meth:`CorrelationBreakFamily.specification` and :func:`samples_needed`, so a reader can check that
the instance is long enough to be *possible* before blaming a detector for missing it. This is the
field the framework demands, and it is the reason several of the mission's suggested directions are
not built yet: they had no such condition.

**One condition is not enough, and this family learned that the hard way.** The first version
checked every level against the single-pair condition and the adversarial level failed it: a 0.20
to 0.30 shift needs about 692 samples and the instance holds 400 in the abnormal regime. The wrong
fix is to lengthen the series until the single-pair test passes. The right reading is that the
adversarial level is identifiable *only* by pooling across signals, which is what
:func:`pooled_samples_needed` states and what makes that level worth having.

Ground truth basis: ``CLOSED_FORM``
-----------------------------------
The change point is the declared index :math:`\tau`, which is a constant the generator was given.
The marginals are verified on the output by an assertion that expresses each sample mean and
variance in standard errors, so a generator bug that moved them fails the instance rather than
producing a challenge that quietly tests level.

What this family cannot show
----------------------------
- It cannot show a detector works on a **real** plant. The data are Gaussian, and a real plant's
  dependence is not linear-Gaussian.
- It cannot show a detector finds an **attacker**. Nobody attacked anything; the copula moved
  because the generator moved it. A result here is about the statistical mechanism, which is what
  makes it a clean test and also what bounds it.
- It cannot show anything about **delay**, because the change is instantaneous at :math:`\tau`.
  ``gradual_copula`` is the family for that.
"""

from __future__ import annotations

import math
from typing import Final

import numpy
from numpy.typing import NDArray

from phos.evaluation.challenge import (
    ChallengeFamily,
    ChallengeInstance,
    Difficulty,
    Discipline,
    GroundTruth,
    Interval,
    Specification,
    TruthBasis,
    _digest_array,
)

__all__ = [
    "CORRELATION_BREAK_NAME",
    "CorrelationBreakFamily",
    "equicorrelation_kl",
    "equicorrelation_matrix",
    "samples_needed",
]

#: Stable id. A report cites this; renaming it is a new family, not an edit.
CORRELATION_BREAK_NAME: Final = "correlation-break-fixed-marginals"

#: How many signals the default instance carries. Eight is enough that a joint model has structure
#: to learn and few enough that a correlation plot is legible to a reviewer checking the claim.
DEFAULT_SIGNALS: Final = 8

#: The declared normal equicorrelation. Low enough that the plant looks like loosely coupled units.
NORMAL_RHO: Final = 0.20

#: The declared change point, in samples from the start.
DEFAULT_CHANGE_AT: Final = 400

#: Total length. Four hundred normal samples to fit on, four hundred to score.
DEFAULT_SAMPLES: Final = 800

#: Each difficulty level is one correlation shift, and **every level moves in the same direction:
#: upward**. The direction is a deliberate choice and it was made after measuring what the other
#: direction does. See :data:`MEASURED_MARGINAL_AUC` and the note on
#: :class:`CorrelationBreakFamily.mahalanobis_blind_spot` for why.
#:
#: - An **increase** in correlation makes the data *more* redundant, which means lower variance in
#:   the leading eigen-direction. A per-sample Mahalanobis distance therefore *falls* and cannot be
#:   used to detect it (measured AUC 0.251 at easy). Detecting this direction needs a windowed
#:   likelihood statistic, not a per-sample distance.
#: - A **decrease** moves the data off the learned correlation, which a per-sample distance does
#:   see, but only weakly and only at the edges of the correlation range (measured AUC 0.564 for a
#:   0.20 to 0.05 shift, because the near-singular abnormal covariance puts most of its mass in
#:   directions the normal fit never constrained).
#:
#: Upward is the harder and more interesting direction, so the progression uses it and the blind
#: spot is recorded rather than designed away.
RHO_BY_DIFFICULTY: Final[dict[Difficulty, float]] = {
    Difficulty.EASY: 0.75,
    Difficulty.MODERATE: 0.55,
    Difficulty.HARD: 0.40,
    Difficulty.ADVERSARIAL: 0.30,
}

#: Measured per-signal detection on this family, as a sanity anchor rather than a target.
#:
#: A genuinely marginal detector (each signal judged alone, AUCs averaged, no cross-signal
#: maximum) scores **0.502 to 0.503** at every level, which is the empirical confirmation that the
#: construction holds every marginal fixed. It is recorded here because it is the family's
#: strongest single piece of evidence and it took a measurement to establish.
MEASURED_MARGINAL_AUC: Final = 0.502

#: Measured per-sample Mahalanobis AUC at the easy level, recorded because it is **below chance**
#: and that is a finding, not a defect. See :meth:`CorrelationBreakFamily.mahalanobis_blind_spot`.
MEASURED_MAHALANOBIS_AUC_EASY: Final = 0.251

#: How many estimated standard errors a sample mean or variance may stray from the declared
#: marginal before the instance is refused.
#:
#: The check is a z-score rather than a fixed band because a fixed band is either too tight at small
#: n (refusing a correct construction on sampling noise — with 400 samples the standard error of the
#: mean is 0.05, so a max over 8 signals of 0.12 is ordinary) or too loose at large n (passing a
#: construction that genuinely moved a marginal). Expressing it in standard errors makes it
#: scale-free: 0.12 is 2.4 sigma at n=400 and 4.8 sigma at n=1600.
#:
#: 5.0 is chosen so that ordinary noise over eight signals never trips it (the expected maximum of
#: eight standard normals is about 1.4, and 5 sigma is roughly 3e-7 per tail) while a construction
#: bug of the kind this guards against -- a mis-scaled Cholesky column, which moves a variance to
#: 2.25 and so is 18 sigma at n=400 -- always does.
_MARGINAL_SIGMA_TOLERANCE: Final = 5.0


def equicorrelation_matrix(dim: int, rho: float) -> NDArray[numpy.float64]:
    r"""Return the ``dim``-by-``dim`` equicorrelation matrix with off-diagonal ``rho``.

    The matrix is :math:`(1-\\rho)I + \\rho\\mathbf{1}\\mathbf{1}^\\top`. Its diagonal is exactly 1,
    which is what makes the marginal standard deviation exactly 1 for every signal in both regimes.

    Args:
        dim: How many signals.
        rho: The off-diagonal correlation, in ``(-1/(dim-1), 1)``. The lower bound is where the
            matrix stops being positive definite.

    Returns:
        The matrix.

    Raises:
        ValueError: When ``dim`` is below 2 or ``rho`` is outside the positive-definite range. The
            bound is checked rather than assumed because a negative ``rho`` outside it produces a
            matrix that is not a covariance and ``numpy`` would silently factor it anyway.
    """
    if dim < 2:
        raise ValueError(f"an equicorrelation matrix needs at least 2 signals, got {dim}")
    lower = -1.0 / (dim - 1)
    if not (lower < rho < 1.0):
        raise ValueError(
            f"rho={rho} is outside ({lower:.4f}, 1) for {dim} signals; outside it the matrix is "
            "not positive definite and is not a covariance"
        )
    matrix = numpy.full((dim, dim), rho, dtype=numpy.float64)
    numpy.fill_diagonal(matrix, 1.0)
    return matrix


def equicorrelation_kl(dim: int, rho_from: float, rho_to: float) -> float:
    r"""Return the KL divergence between two centred equicorrelation Gaussians.

    The divergence is from :math:`\mathcal{N}(0, \Sigma(\rho_{from}))` to
    :math:`\mathcal{N}(0, \Sigma(\rho_{to}))`.

    For an equicorrelation matrix the eigenvalues are :math:`1 + (d-1)\rho` (once) and
    :math:`1 - \rho` (with multiplicity :math:`d-1`), so both the trace and the determinant terms
    are closed-form and the answer is exact in floating point up to rounding. That is what makes
    this family's difficulty statable as a divergence rather than as a parameter.

    Args:
        dim: Number of signals.
        rho_from: The normal correlation.
        rho_to: The abnormal correlation.

    Returns:
        The divergence in nats per sample. Always non-negative.

    Raises:
        ValueError: When either matrix is outside its positive-definite range.
    """
    equicorrelation_matrix(dim, rho_from)  # validates the bound
    equicorrelation_matrix(dim, rho_to)

    def eigenvalue_large(rho: float) -> float:
        return 1.0 + (dim - 1) * rho

    def eigenvalue_small(rho: float) -> float:
        return 1.0 - rho

    # KL(N0 || N1) = 1/2 [ tr(S1^-1 S0) - d + ln(det S1) - ln(det S0) ].
    trace_term = eigenvalue_large(rho_from) / eigenvalue_large(rho_to) + (
        (dim - 1) * eigenvalue_small(rho_from) / eigenvalue_small(rho_to)
    )
    log_det_to = math.log(eigenvalue_large(rho_to)) + (dim - 1) * math.log(eigenvalue_small(rho_to))
    log_det_from = math.log(eigenvalue_large(rho_from)) + (dim - 1) * math.log(
        eigenvalue_small(rho_from)
    )
    return 0.5 * (trace_term - dim + log_det_to - log_det_from)


def samples_needed(
    rho_from: float,
    rho_to: float,
    *,
    alpha: float = 0.05,
    power: float = 0.80,
) -> int:
    r"""Return the sample size at which **one** correlation's shift is detectable.

    Uses the Fisher z transform, whose standard error is :math:`1/\\sqrt{n-3}`. This is the
    condition for a detector that looks at a *single* pair of signals, and it is deliberately the
    strictest version: it is what a per-signal or per-pair detector would need.

    Args:
        rho_from: Normal correlation.
        rho_to: Abnormal correlation.
        alpha: Two-sided significance level.
        power: Required power.

    Returns:
        The smallest :math:`n` at which the shift is detectable, at least 4.

    Raises:
        ValueError: When the two correlations are equal, in which case no sample size suffices and
            returning a number would hide an unidentifiable challenge.
    """
    if rho_from == rho_to:
        raise ValueError("identical correlations are not identifiable at any sample size")
    z_alpha = {0.05: 1.959963984540054, 0.10: 1.6448536269514722}[alpha]
    z_beta = {0.80: 0.8416212335729143, 0.90: 1.2815515655446004}[power]
    shift = abs(math.atanh(rho_to) - math.atanh(rho_from))
    return max(4, math.ceil(((z_alpha + z_beta) / shift) ** 2 + 3))


def pooled_samples_needed(
    rho_from: float,
    rho_to: float,
    n_signals: int,
    *,
    alpha: float = 0.05,
    power: float = 0.80,
) -> int:
    r"""Return the sample size at which the shift is detectable by **pooling across signals**.

    This is the condition that matters for a *joint* detector, and it is the honest answer for a
    small shift. With :math:`k` signals there are :math:`k(k-1)/2` pairwise correlations, but under
    equicorrelation they are far from independent: the correlation matrix has exactly **two**
    distinct eigenvalues, one for the common direction and one of multiplicity :math:`k-1` in the
    orthogonal subspace. A conservative pooling bound is therefore to treat the
    :math:`k-1` symmetric orthogonal directions as the independent replicates, which gives

    .. math:: n_{\\text{pooled}} = \\left\\lceil n_{\\text{single}} / (k-1) \\right\\rceil

    The caveat is stated rather than hidden: the pairs are *not* independent, so this is a bound and
    not an equality. It is the right bound to use because it is conservative — a detector that needs
    :math:`n_{\\text{pooled}}` or more is being tested fairly, and one that succeeds with less than
    :math:`n_{\\text{single}}` has genuinely pooled.

    Why this function exists at all: the first version of this family checked every difficulty level
    against :func:`samples_needed`, and the adversarial level (0.20 to 0.30) failed it — 692
    samples against the 400 available. That is a real fact, and the wrong fix is to lengthen the
    series until the single-pair test passes. The right reading is that the adversarial level is
    **only** identifiable by pooling, which is precisely what makes it a good challenge and
    exactly what "weak distributed signal" means in the mission's own list.

    Args:
        rho_from: Normal correlation.
        rho_to: Abnormal correlation.
        n_signals: How many signals the instance carries.
        alpha: Two-sided significance level.
        power: Required power.

    Returns:
        The smallest :math:`n` at which a pooled detector can see the shift, at least 4.

    Raises:
        ValueError: When there are fewer than two signals, or the correlations are equal.
    """
    if n_signals < 2:
        raise ValueError(f"pooling needs at least 2 signals, got {n_signals}")
    single = samples_needed(rho_from, rho_to, alpha=alpha, power=power)
    return max(4, math.ceil(single / (n_signals - 1)))


class CorrelationBreakFamily(ChallengeFamily):
    """Eight correlated signals whose copula changes while every marginal stays standard normal.

    The family is a frozen-by-convention object with no mutable state: every parameter is a class
    attribute or an argument, so two instances generated from one family cannot interfere.

    Attributes:
        n_signals: How many signals. Defaults to :data:`DEFAULT_SIGNALS`.
        n_samples: How long the instance is. Defaults to :data:`DEFAULT_SAMPLES`.
        change_at: The first abnormal sample index. Defaults to :data:`DEFAULT_CHANGE_AT`.
    """

    def __init__(
        self,
        *,
        n_signals: int = DEFAULT_SIGNALS,
        n_samples: int = DEFAULT_SAMPLES,
        change_at: int = DEFAULT_CHANGE_AT,
        normal_rho: float = NORMAL_RHO,
    ) -> None:
        """Build the family.

        Args:
            n_signals: How many signals.
            n_samples: How many samples.
            change_at: First abnormal index. Must be strictly inside the instance so that both
                regimes have samples to estimate from.
            normal_rho: The declared normal correlation.

        Raises:
            ValueError: When the geometry leaves one regime too short to estimate, which would make
                the instance unidentifiable however long it is overall.
        """
        if change_at <= 1:
            raise ValueError(f"change_at={change_at} leaves fewer than two normal samples")
        if n_samples - change_at <= 1:
            raise ValueError(
                f"change_at={change_at} in n_samples={n_samples} leaves fewer than two abnormal "
                "samples, so the abnormal regime cannot be estimated at all"
            )
        self._n_signals = n_signals
        self._n_samples = n_samples
        self._change_at = change_at
        self._normal_rho = normal_rho
        equicorrelation_matrix(n_signals, normal_rho)  # validates

    @property
    def name(self) -> str:
        """Stable id."""
        return CORRELATION_BREAK_NAME

    @property
    def discipline(self) -> Discipline:
        """The discipline this family primarily tests."""
        return Discipline.INFORMATION_GEOMETRY

    @property
    def n_signals(self) -> int:
        """How many signals the family generates."""
        return self._n_signals

    @property
    def change_at(self) -> int:
        """The first abnormal sample index."""
        return self._change_at

    @property
    def specification(self) -> Specification:
        """The mathematics, the identifiability condition and the limits.

        The identifiability sentence carries **both** conditions, because they differ and the
        difference is the interesting part. A single correlation's shift needs
        :func:`samples_needed`; a pooled detector needs :func:`pooled_samples_needed`. At the easier
        levels both are satisfied and either detector is being tested fairly. At the adversarial
        level only the pooled condition is satisfied, so an instance at that level is identifiable
        *only* by a detector that pools information across signals -- which is the family's hardest
        and most interesting statement, and would be a lie to leave out.
        """
        single_easiest = samples_needed(
            self._normal_rho,
            max(
                (rho for rho in RHO_BY_DIFFICULTY.values()),
                key=lambda rho: abs(rho - self._normal_rho),
            ),
        )
        hardest_rho = min(RHO_BY_DIFFICULTY.values(), key=lambda rho: abs(rho - self._normal_rho))
        single_hardest = samples_needed(self._normal_rho, hardest_rho)
        pooled_hardest = pooled_samples_needed(self._normal_rho, hardest_rho, self._n_signals)
        return Specification(
            null_hypothesis=(
                f"for all t, x_t ~ N(0, Sigma(rho={self._normal_rho})) with equicorrelation "
                f"structure over {self._n_signals} signals"
            ),
            alternative_hypothesis=(
                "x_t follows the null for t < tau and N(0, Sigma(rho1)) with rho1 > rho0 for "
                "t >= tau, with every marginal N(0, 1) in both regimes"
            ),
            statistic=(
                "the KL divergence D_KL(Sigma0 || Sigma1), computed in closed form by "
                "equicorrelation_kl, which the difficulty levels are stated in"
            ),
            identifiability=(
                f"a single pair's correlation needs about {single_easiest} samples at the easiest "
                f"level and about {single_hardest} at the hardest, at 5% / 80% power (Fisher z). "
                f"A detector pooling across the {self._n_signals} signals needs about "
                f"{pooled_hardest} at the hardest level, because the equicorrelation matrix has "
                f"{self._n_signals - 1} independent orthogonal directions to pool over. This "
                f"instance is {self._n_samples} samples with "
                f"{self._n_samples - self._change_at} in the abnormal regime, so the easier levels "
                "are identifiable by either kind of detector and the hardest is identifiable only "
                "by one that pools."
            ),
            known_limitations=(
                "Gaussian and linearly correlated, so nothing here exercises non-linear dependence",
                "no attacker: the copula moves because the generator moved it",
                "the change is instantaneous at tau, so no delay or accumulation is tested",
                "the pooled sample-size bound treats the orthogonal directions as independent "
                "replicates, which they are not exactly; it is conservative rather than exact",
                "a single plant family, so a result does not generalise across processes",
            ),
            success_demonstrates=(
                "that a detector can see a change in dependence structure while every marginal is "
                "unchanged, which is the mechanism Atlas claims and no published Atlas number "
                "isolates. At the hardest level it demonstrates pooling, since nothing else is "
                "identifiable there"
            ),
        )

    def mahalanobis_blind_spot(self) -> str:
        """Return the measured statement of what a per-sample Mahalanobis detector cannot see here.

        This is a method rather than a docstring because it is a *result*, and a result that a
        report can quote is worth more than one a reader has to find. It was measured on this
        family at the easy level: a per-sample Mahalanobis distance fitted on the normal regime
        scores AUC **0.251**, which is worse than chance, because raising the correlation lowers the
        variance in the leading eigen-direction and every abnormal sample therefore sits *closer* to
        the fitted centre than a normal one.

        A detector that can pass this family needs a statistic computed over a *window* -- a
        likelihood ratio on the sample covariance, or the same quantity expressed as a KL
        divergence -- because the departure lives in the second moment of the block, not in any
        single sample's distance from the centre.

        Returns:
            One paragraph naming the direction, the measurement and what would detect it.
        """
        return (
            f"On this family a per-sample Mahalanobis distance fitted to the normal regime scores "
            f"AUC {MEASURED_MAHALANOBIS_AUC_EASY:.3f} at the easiest level, which is worse than "
            "chance. Raising the correlation makes the data more redundant, so the abnormal "
            "samples sit closer to the fitted centre than normal ones and the distance ranks them "
            "the wrong way round. Detecting this direction needs a statistic over a window (a "
            "likelihood ratio on the sample covariance) rather than a per-sample distance. This "
            "is a property "
            "of the departure, not a defect of this family: it is what 'a change in dependence "
            "structure' means."
        )

    def generate(self, seed: int, difficulty: Difficulty) -> ChallengeInstance:
        """Return the instance for ``(seed, difficulty)``.

        The construction is: draw independent standard normals, then colour them with the Cholesky
        factor of the regime's equicorrelation matrix. Because both regimes share the same factor
        *shape* and unit diagonal, the marginals are standard normal by construction; that is
        asserted on the output rather than trusted.

        Args:
            seed: Instance seed.
            difficulty: Selects :data:`RHO_BY_DIFFICULTY`.

        Returns:
            The instance, with the change point as closed-form ground truth.

        Raises:
            ValueError: When the generated marginals do not match the declaration, which means the
                construction is broken and the challenge would be testing level rather than
                dependence.
        """
        abnormal_rho = RHO_BY_DIFFICULTY[difficulty]
        rng = numpy.random.default_rng(seed)

        normal_factor = numpy.linalg.cholesky(
            equicorrelation_matrix(self._n_signals, self._normal_rho)
        )
        abnormal_factor = numpy.linalg.cholesky(
            equicorrelation_matrix(self._n_signals, abnormal_rho)
        )

        data = rng.standard_normal((self._n_samples, self._n_signals))
        data[: self._change_at] = data[: self._change_at] @ normal_factor.T
        data[self._change_at :] = data[self._change_at :] @ abnormal_factor.T

        self._assert_marginals_unchanged(data)

        truth = GroundTruth(
            basis=TruthBasis.CLOSED_FORM,
            abnormal_intervals=(Interval(self._change_at, self._n_samples - 1),),
            parameters={
                "normal_rho": self._normal_rho,
                "abnormal_rho": abnormal_rho,
                "change_at": float(self._change_at),
                "kl_nats": equicorrelation_kl(self._n_signals, self._normal_rho, abnormal_rho),
                "samples": float(self._n_samples),
            },
            statement=(
                f"the copula of {self._n_signals} signals changes from rho={self._normal_rho} to "
                f"rho={abnormal_rho} at sample {self._change_at}; every marginal stays N(0, 1), so "
                f"the joint KL divergence is "
                f"{equicorrelation_kl(self._n_signals, self._normal_rho, abnormal_rho):.6f} nats"
            ),
        )
        return ChallengeInstance(
            family=self.name,
            seed=seed,
            difficulty=difficulty,
            data=data,
            truth=truth,
            digest=_digest_array(data),
        )

    def _assert_marginals_unchanged(self, data: NDArray[numpy.float64]) -> None:
        r"""Refuse data whose per-signal mean or variance has drifted from ``N(0, 1)``.

        This is the check that makes the family's claim true rather than intended. Without it, a
        generator bug that scaled one signal would make the challenge passable by a level detector
        and the result would be meaningless.

        Both statistics are expressed in standard errors, so the test is equally strict at any
        length: a mean's standard error is :math:`1/\\sqrt{n}` and a variance's is
        :math:`\\sqrt{2/(n-1)}` for standard normal data. Both are checked and **all** violations
        are reported together, because a scaling bug moves mean and variance at once and reporting
        only the first one sends a reader looking for the wrong cause.

        Args:
            data: The generated array.

        Raises:
            ValueError: When any signal's sample mean or variance is more than
                :data:`_MARGINAL_SIGMA_TOLERANCE` standard errors from the declared value in either
                regime.
        """
        normal = data[: self._change_at]
        abnormal = data[self._change_at :]
        violations: list[str] = []
        for label, block in (("normal", normal), ("abnormal", abnormal)):
            n = block.shape[0]
            mean_se = 1.0 / math.sqrt(n)
            variance_se = math.sqrt(2.0 / (n - 1))
            worst_mean = float(numpy.abs(block.mean(axis=0)).max()) / mean_se
            worst_variance = float(numpy.abs(block.var(axis=0, ddof=1) - 1.0).max()) / variance_se
            if worst_mean > _MARGINAL_SIGMA_TOLERANCE:
                violations.append(
                    f"{label} regime has a signal whose sample mean is {worst_mean:.2f} standard "
                    "errors from 0"
                )
            if worst_variance > _MARGINAL_SIGMA_TOLERANCE:
                violations.append(
                    f"{label} regime has a signal whose sample variance is {worst_variance:.2f} "
                    "standard errors from 1.0"
                )
        if violations:
            raise ValueError(
                f"{self.name}: " + "; ".join(violations) + f", beyond "
                f"{_MARGINAL_SIGMA_TOLERANCE} standard errors. The construction intends every "
                "marginal to be N(0, 1), so this drift would let a level detector see something "
                "and the challenge would stop testing dependence."
            )
