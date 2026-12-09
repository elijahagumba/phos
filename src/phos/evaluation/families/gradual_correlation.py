r"""A correlation change that arrives gradually, so delay is measurable and the peak is not.

AGC-002. Discipline: change-point detection under non-stationarity, with sequential inference as its
measuring instrument.

Why this family exists
----------------------
The correlation-break family's change is instantaneous at :math:`\tau`, which makes it a clean test
of *whether* a dependence change is visible and useless as a test of *when*. ADR 0399 recorded a
real tension in this repository that nobody had designed an experiment for: an engine that catches
more of the slow attack classes could not hold its own median detection delay down, so the two
objectives were in conflict in the records rather than in a design. This family makes the conflict a
measurement.

The mathematics
---------------
The construction is the correlation-break family's, with the correlation now a function of time. For
samples at or after :math:`\tau`,

.. math::

    \rho(t) = \rho_0 + (\rho_1 - \rho_0) \cdot \operatorname{ramp}\!\left(\frac{t - \tau}{L}\right),
    \qquad
    \operatorname{ramp}(u) = \min(\max(u, 0), 1)

so the change is complete after :math:`L` samples and is linear in between. Every marginal is
standard normal at **every** sample, because each sample is still drawn from a unit-diagonal
equicorrelation matrix. The marginal claim is therefore stronger here than in the instantaneous
family, not weaker.

Three quantities are declared rather than measured, and they are what make a delay result comparable
across runs:

* :math:`\tau`, the onset, which is the earliest index at which anything changed.
* :math:`L`, the ramp length, which sets how long the change takes to complete.
* :math:`\mathrm{mid} = \tau + \lceil L/2 \rceil`, where :math:`\rho` is exactly halfway between the
  two regimes, which is the first point a detector could plausibly be expected to speak.

Ground truth
------------
The change genuinely begins at :math:`\tau`, but a detector cannot fairly be required to fire before
the departure is large enough to separate from noise. The family therefore declares a **grace
interval** :math:`[\tau, \mathrm{mid})` as unscored, which is the same mechanism
``phos.eval.Dataset.unscored_intervals`` provides for a perturbation's blind and recovery phases,
used here for what it was designed for: time the truth does not call normal *and* does not ask a
detector to catch. A sample inside the ramp is genuinely between the regimes, so calling it abnormal
would be a false statement; the abnormal interval therefore starts at :math:`\mathrm{mid}`.

The basis is ``CLOSED_FORM``: :math:`\rho(t)` is a function the generator was given, and the
halfway index is arithmetic on two declared constants.

What the delay measurement means, and what it does not
-----------------------------------------------------
**This family is refused, and it does not measure delay.** ADR 0490 records the measurement that
refused it. On five seeds at four levels the windowed covariance reference scored 0.989, 0.991,
0.997 and 1.000 AUC as the ramp lengthened from 20 to 200 samples: a *slower* change was *easier*
to detect, monotonically, which is the opposite of the family's thesis.

The cause is a confound in this construction rather than in the idea. Holding the **completed**
divergence constant while lengthening the ramp raises the **average** divergence over the scored
interval ``[mid, end)``, because a longer ramp reaches the completed value later but holds it for
the remainder of the series, putting more near-complete samples into the window the AUC is computed
over. "How fast the change arrives" was therefore confounded with "how much of the series is fully
changed".

No delay statistic is computed by the harness, and no bar in E-0022 measured one, so the run could
not have established anything about delay however it had turned out. The module is kept, rather than
deleted, because a refused design is evidence that the confound is easy to make. A replacement must
hold the ramp's *slope* constant or shorten the scored window to a fixed length, and must declare a
bar on the delay itself. Neither is authorised by ADR 0490.

The delay of a detection, for a future family that does measure it, is its index minus
:math:`\tau`. A detector that never fires has reported delay :math:`\infty`, which is a refusal and
not a zero.

This family does **not** show that a delay measured on a generator transfers to a plant. A plant's
slow change may be an operator moving a setpoint, a fouling heat exchanger, or an attacker walking a
tank's target level a little at a time, and the family can distinguish none of them.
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
from phos.evaluation.families.correlation_break import (
    _MARGINAL_SIGMA_TOLERANCE,
    equicorrelation_kl,
    equicorrelation_matrix,
)

__all__ = [
    "GRADUAL_CORRELATION_NAME",
    "RAMP_BY_DIFFICULTY",
    "GradualCorrelationFamily",
]

#: Stable id.
GRADUAL_CORRELATION_NAME: Final = "gradual-copula-ramp"

#: How many signals.
DEFAULT_SIGNALS: Final = 8
#: Total length.
DEFAULT_SAMPLES: Final = 900
#: Onset. Later than the instantaneous family's because the ramp needs room and the fit needs a
#: normal stretch before it.
DEFAULT_ONSET: Final = 400
#: The declared normal correlation.
NORMAL_RHO: Final = 0.20

#: Ramp length in samples, per difficulty. **Harder is longer**, which is the opposite of the
#: instantaneous family's ordering and is the point: a slower change is harder to place in time,
#: so the progression's single parameter is the ramp length and its declared value grows with
#: difficulty. The endpoint correlation is then fixed, so the total divergence is held constant
#: and the only thing that varies is how long it takes to arrive.
RAMP_BY_DIFFICULTY: Final[dict[Difficulty, int]] = {
    Difficulty.EASY: 20,
    Difficulty.MODERATE: 60,
    Difficulty.HARD: 120,
    Difficulty.ADVERSARIAL: 200,
}

#: The completed correlation, fixed across levels so the divergence does not vary with difficulty.
ABNORMAL_RHO: Final = 0.75


class GradualCorrelationFamily(ChallengeFamily):
    """Eight signals whose equicorrelation ramps from 0.20 to 0.75 over a declared sample count.

    Every marginal is standard normal at every sample, including during the ramp, because every
    sample is drawn from a unit-diagonal equicorrelation matrix. That is what keeps the family a
    test of dependence rather than of level.

    Attributes:
        n_signals: How many signals.
        n_samples: Total length.
        onset: The first changed sample index.
    """

    def __init__(
        self,
        *,
        n_signals: int = DEFAULT_SIGNALS,
        n_samples: int = DEFAULT_SAMPLES,
        onset: int = DEFAULT_ONSET,
        normal_rho: float = NORMAL_RHO,
    ) -> None:
        """Build the family.

        Args:
            n_signals: How many signals.
            n_samples: Total length.
            onset: The first changed index. Must leave at least two normal samples before it.
            normal_rho: The declared normal correlation.

        Raises:
            ValueError: When the onset leaves the normal regime too short to estimate.
        """
        if onset <= 1:
            raise ValueError(f"onset={onset} leaves fewer than two normal samples")
        longest_ramp = max(RAMP_BY_DIFFICULTY.values())
        if onset + longest_ramp >= n_samples:
            raise ValueError(
                f"onset={onset} plus the longest ramp {longest_ramp} reaches or passes the end of "
                f"a {n_samples}-sample instance, so the adversarial level would never complete its "
                "change"
            )
        self._n_signals = n_signals
        self._n_samples = n_samples
        self._onset = onset
        self._normal_rho = normal_rho
        equicorrelation_matrix(n_signals, normal_rho)

    @property
    def name(self) -> str:
        """Stable id."""
        return GRADUAL_CORRELATION_NAME

    @property
    def discipline(self) -> Discipline:
        """The discipline this family primarily tests."""
        return Discipline.CHANGE_POINT

    @property
    def n_signals(self) -> int:
        """How many signals."""
        return self._n_signals

    @property
    def onset(self) -> int:
        """The first changed sample index."""
        return self._onset

    @property
    def specification(self) -> Specification:
        """The mathematics, the identifiability condition and the limits.

        The limitations carry the confound that refused this family in ADR 0490, because a reader
        of the specification alone must not come away thinking the ramp isolates speed.
        """
        shortest = min(RAMP_BY_DIFFICULTY.values())
        longest = max(RAMP_BY_DIFFICULTY.values())
        return Specification(
            null_hypothesis=(
                f"for t < tau, x_t ~ N(0, Sigma(rho={self._normal_rho})) with equicorrelation "
                f"structure over {self._n_signals} signals"
            ),
            alternative_hypothesis=(
                "for t >= tau, x_t ~ N(0, Sigma(rho(t))) where rho(t) ramps linearly from "
                f"rho0={self._normal_rho} to rho1={ABNORMAL_RHO} over L samples and is constant "
                "after, with every marginal N(0, 1) at every sample including during the ramp. A "
                "sample inside the ramp is between the regimes, so the abnormal interval starts "
                "at mid = tau + ceil(L/2) and [tau, mid) is unscored"
            ),
            statistic=(
                "declared as the detection delay from tau to the first alert at or after mid, and "
                "NOT computed by the harness and NOT the subject of any bar in E-0022. This family "
                "therefore measures detection AUC over the scored interval, not delay (ADR 0490)"
            ),
            identifiability=(
                "within the ramp only part of the divergence has accumulated, so a detector cannot "
                "be required to fire before mid, where the correlation is exactly halfway. The "
                "interval [tau, mid) is therefore declared unscored: it is neither normal nor a "
                "recall target. Detection is judged on [mid, n_samples) only. The completed "
                f"divergence is held constant across levels at "
                f"{equicorrelation_kl(self._n_signals, self._normal_rho, ABNORMAL_RHO):.6f} nats, "
                f"so the ramp runs from {shortest} samples at the easiest level to {longest} at "
                "the hardest. That is also the confound: see the limitations"
            ),
            known_limitations=(
                "REFUSED AS A DELAY EXAMINATION (ADR 0490). Holding the completed divergence "
                "constant while lengthening the ramp raises the average divergence over the scored "
                "interval, so a slower change is easier to detect: measured AUC rose monotonically "
                "from 0.989 to 1.000 as the ramp lengthened. Speed was confounded with the "
                "fraction of the series that is fully changed",
                "no delay statistic is computed, so the declared statistic is untested",
                "the ramp is linear in the correlation, and a real plant's slow change need not be",
                "every marginal is standard normal throughout, so nothing here tests a level shift",
                "no attacker: the ramp exists because the generator was told to produce one",
                "the grace interval is a declared convention, not a physical fact; a different "
                "convention would report a different delay",
                "a delay measured here would not transfer to a plant, where the same index means "
                "different things to different operators",
            ),
            success_demonstrates=(
                "only that a gradual dependence change of this shape is detectable at every level "
                "tested, and that a per-signal detector stays at chance on it. It does not "
                "demonstrate anything about detection delay, which is what it was built for"
            ),
        )

    def correlation_at(self, index: int, ramp: int) -> float:
        r"""Return the declared :math:`\rho` at sample ``index`` for a ramp of ``ramp`` samples.

        Exposed so a test, or a reader, can compute the truth without re-deriving it from the
        generator.

        Args:
            index: The sample index.
            ramp: The ramp length :math:`L`.

        Returns:
            The correlation. Equal to the normal value before the onset, the abnormal value after
            the ramp completes, and linear in between.
        """
        if index < self._onset:
            return self._normal_rho
        progress = min((index - self._onset) / max(ramp, 1), 1.0)
        return self._normal_rho + (ABNORMAL_RHO - self._normal_rho) * progress

    def generate(self, seed: int, difficulty: Difficulty) -> ChallengeInstance:
        """Return the instance for ``(seed, difficulty)``.

        Each sample is coloured by its own regime's Cholesky factor, which is recomputed per sample
        during the ramp. Recomputing is the honest construction: interpolating between two factors
        would not give the declared correlation.

        Args:
            seed: Instance seed.
            difficulty: Selects the ramp length.

        Returns:
            The instance.

        Raises:
            ValueError: When a generated block's marginals drift from standard normal.
        """
        ramp = RAMP_BY_DIFFICULTY[difficulty]
        rng = numpy.random.default_rng(seed)
        raw = rng.standard_normal((self._n_samples, self._n_signals))

        data = numpy.empty_like(raw)
        factor_cache: dict[float, NDArray[numpy.float64]] = {}
        for index in range(self._n_samples):
            rho = self.correlation_at(index, ramp)
            factor = factor_cache.get(rho)
            if factor is None:
                factor = numpy.linalg.cholesky(equicorrelation_matrix(self._n_signals, rho))
                factor_cache[rho] = factor
            data[index] = factor @ raw[index]

        self._assert_marginals_unchanged(data)

        mid = self._onset + math.ceil(ramp / 2)
        truth = GroundTruth(
            basis=TruthBasis.CLOSED_FORM,
            abnormal_intervals=(Interval(mid, self._n_samples - 1),),
            unscored_intervals=(Interval(self._onset, mid - 1),),
            parameters={
                "onset": float(self._onset),
                "ramp": float(ramp),
                "mid": float(mid),
                "normal_rho": self._normal_rho,
                "abnormal_rho": ABNORMAL_RHO,
                "kl_nats": equicorrelation_kl(self._n_signals, self._normal_rho, ABNORMAL_RHO),
            },
            statement=(
                f"the copula ramps from rho={self._normal_rho} to {ABNORMAL_RHO} over {ramp} "
                f"samples starting at {self._onset}, halfway at {mid}; every marginal stays "
                f"N(0, 1) throughout, [{self._onset}, {mid}) is unscored because it is neither "
                f"regime, and the abnormal interval runs from {mid} to the end"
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

        Two blocks are checked separately -- before the onset and after it -- because a scaling bug
        in the per-sample colouring would show in one block and not another. Each statistic is in
        standard errors, so the test is equally strict at any block length.

        Args:
            data: The generated array.

        Raises:
            ValueError: When any signal's mean or variance is more than
                :data:`~phos.evaluation.families.correlation_break._MARGINAL_SIGMA_TOLERANCE`
                standard errors from the declared value.
        """
        blocks = (("pre-onset", data[: self._onset]), ("post-onset", data[self._onset :]))
        violations: list[str] = []
        for label, block in blocks:
            n = block.shape[0]
            if n < 2:
                continue
            mean_se = 1.0 / math.sqrt(n)
            variance_se = math.sqrt(2.0 / (n - 1))
            worst_mean = float(numpy.abs(block.mean(axis=0)).max()) / mean_se
            worst_variance = float(numpy.abs(block.var(axis=0, ddof=1) - 1.0).max()) / variance_se
            if worst_mean > _MARGINAL_SIGMA_TOLERANCE:
                violations.append(
                    f"{label} block has a signal whose sample mean is {worst_mean:.2f} standard "
                    "errors from 0"
                )
            if worst_variance > _MARGINAL_SIGMA_TOLERANCE:
                violations.append(
                    f"{label} block has a signal whose sample variance is {worst_variance:.2f} "
                    "standard errors from 1.0"
                )
        if violations:
            raise ValueError(
                f"{self.name}: " + "; ".join(violations) + f", beyond "
                f"{_MARGINAL_SIGMA_TOLERANCE} standard errors. Every sample is drawn from a "
                "unit-diagonal equicorrelation matrix, so this drift means the construction broke."
            )
