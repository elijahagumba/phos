"""Challenge families: a mathematical specification, a generator, and verifiable ground truth.

AGC-002 Stages V to VII. This module is the contract every challenge must satisfy before it may be
run. It exists because the mission's hardest requirement is not "build more tests" but
**"independently verifiable ground truth"** -- and a challenge whose ground truth is a generator's
own assertion is not independent of the thing it tests.

The three-part contract
-----------------------
A challenge is a :class:`ChallengeFamily` with exactly three parts, and the framework refuses a
family missing any of them:

1. **:class:`Specification`** -- the mathematics, in symbols, with the null and alternative stated
   separately. A specification that cannot be written this way is not a challenge; it is a
   scenario, and scenarios belong in `phos.synth`, not here.
2. **:class:`Generator`** -- a deterministic function of a seed. Two calls with the same seed must
   produce identical bytes *and* identical truth, which the framework checks by generating twice
   and comparing digests.
3. **:class:`GroundTruth`** -- the answer, plus the :class:`TruthBasis` explaining *why* it is the
   answer. A truth whose basis is the generator's own opinion is :attr:`TruthBasis.GENERATOR_CLAIM`
   and is the weakest thing that may be called a truth; a truth derived from a construction whose
   mathematical property is asserted and checked is :attr:`TruthBasis.CONSTRUCTION`.

Why the basis is a field rather than prose
------------------------------------------
The difference between "the generator says the copula changed at sample 500" and "sample 500 is
the first at which the rank correlation matrix departs from the training matrix by more than the
declared tolerance, and this is checked on the generated data" is the difference between a fixture
and an experiment. Making it an enum means a report can count how many challenges rest on each
kind, and a reviewer can see immediately how much of the gauntlet is self-referential.

What is deliberately absent
---------------------------
No detector is mentioned anywhere in this module. A challenge that names its expected detector is
a challenge that has been designed to be passed, which is the failure mode this programme exists to
avoid. The baseline and Atlas are both scored against the same truth by
:mod:`phos.evaluation.harness`.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Final, Protocol, Self, runtime_checkable

import numpy
from numpy.typing import NDArray
from pydantic import BaseModel, ConfigDict, Field, model_validator

__all__ = [
    "CHALLENGE_SCHEMA_VERSION",
    "ChallengeFamily",
    "ChallengeInstance",
    "Difficulty",
    "Discipline",
    "GroundTruth",
    "Interval",
    "Specification",
    "TruthBasis",
    "instance_digest",
]


class Discipline(StrEnum):
    """The mathematical discipline a challenge is drawn from (the mission's twelve).

    Kept as a closed enum because the mission names twelve and a family claiming a thirteenth
    discipline before one is written down is a family nobody can place. Adding one is a deliberate
    edit here with a record.
    """

    INFORMATION_THEORY = "information-theory"
    BAYESIAN_INFERENCE = "bayesian-inference"
    DYNAMICAL_SYSTEMS = "dynamical-systems"
    CONTROL_THEORY = "control-theory"
    CAUSAL_INFERENCE = "causal-inference"
    CHANGE_POINT = "change-point"
    GRAPH_THEORY = "graph-theory"
    HYPOTHESIS_TESTING = "hypothesis-testing"
    NONSTATIONARY_STATISTICS = "nonstationary-statistics"
    ROBUST_OPTIMISATION = "robust-optimisation"
    INFORMATION_GEOMETRY = "information-geometry"
    SEQUENTIAL_INFERENCE = "sequential-inference"


class Difficulty(StrEnum):
    """Where a challenge sits on its family's difficulty progression.

    A progression is required by the mission, and it is required to be *measurable*: each level
    differs from the one below by a single declared parameter whose value is stored in the
    instance, so "harder" means "this parameter is larger", not "we think this is harder".
    """

    EASY = "easy"
    MODERATE = "moderate"
    HARD = "hard"
    ADVERSARIAL = "adversarial"


class TruthBasis(StrEnum):
    """Why a challenge's ground truth is the answer, ordered weakest to strongest.

    This is the field that separates a benchmark from a demo. It is recorded per instance and
    counted in every report.
    """

    GENERATOR_CLAIM = "generator-claim"
    """The generator says so. Weakest. Still legitimate when the generator *constructs* the
    departure by design, but it cannot be independently checked, so a claim resting on it must say
    so."""

    CONSTRUCTION = "construction"
    """The truth follows from how the data was built and is checkable on the generated data by an
    assertion the framework runs. Example: a signal whose marginal is held fixed by rejection
    sampling, where the fixed marginal is then measured."""

    CLOSED_FORM = "closed-form"
    """The truth is a quantity with an analytic value: a KL divergence between two declared
    distributions, a change point at a declared index, a rank of a declared matrix."""

    INDEPENDENT_PROCEDURE = "independent-procedure"
    """The truth comes from a procedure that is not the generator and does not see the generator's
    internals -- a separate estimation step, or a certificate computed from the output alone.
    Strongest, because a generator bug cannot produce it."""


def _digest_array(values: NDArray[numpy.float64]) -> str:
    """Return a stable digest of a float array.

    Float bytes are not portable across endianness or BLAS reordering, so the array is rounded to
    twelve significant decimals and written as text. That is precise enough to catch a real change
    in a generator and coarse enough not to fire on one ULP.

    Args:
        values: The array.

    Returns:
        The hex digest.
    """
    rounded = numpy.round(values, decimals=12)
    canonical = json.dumps(rounded.tolist(), separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Interval:
    """A closed time interval in sample index space.

    Index space rather than timestamps because a challenge is generated, not captured: a challenge
    that invents wall-clock times invites a reader to compare it with a plant's clock.

    Attributes:
        start: First sample index in the interval, inclusive.
        end: Last sample index in the interval, inclusive.
    """

    start: int
    end: int

    def __post_init__(self) -> None:
        """Refuse an empty or inverted interval."""
        if self.start < 0:
            raise ValueError(f"interval start {self.start} is negative")
        if self.end < self.start:
            raise ValueError(f"interval [{self.start}, {self.end}] is empty or inverted")

    def contains(self, index: int) -> bool:
        """Return whether ``index`` is inside the interval."""
        return self.start <= index <= self.end

    def length(self) -> int:
        """Return how many samples the interval covers."""
        return self.end - self.start + 1


class GroundTruth(BaseModel):
    """What the answer is, and why it is the answer.

    Attributes:
        basis: How the truth was established. A reviewer reads this first.
        abnormal_intervals: Where the data is abnormal, in sample-index space. Empty means the
            instance is entirely normal, which is a legitimate and important instance: a challenge
            that never asks a detector to stay quiet tests nothing about silence.
        unscored_intervals: Where the truth does not say. A perturbation's blind and recovery phases
            are the canonical case, and they are removed from both the recall target and the
            false-positive denominator (the same rule as ``phos.eval.Dataset``).
        parameters: The quantities that define this instance, recorded rather than recomputed. A
            change point's index, a correlation's strength, an effect size. Free-form because each
            family needs different ones, and typed per family would multiply classes without
            adding a check.
        statement: The truth in one sentence a human can check against the data.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    basis: TruthBasis
    abnormal_intervals: tuple[Interval, ...] = ()
    unscored_intervals: tuple[Interval, ...] = ()
    parameters: Mapping[str, float] = Field(default_factory=dict)
    statement: str = Field(min_length=1)

    @model_validator(mode="after")
    def _check_intervals_do_not_overlap_unscored(self) -> Self:
        """Refuse truth that scores a sample it also says not to score.

        Overlapping abnormal and unscored intervals would let a detector be counted both wrong and
        unjudged at the same index, which is the arithmetic version of having it both ways.
        """
        for abnormal in self.abnormal_intervals:
            for unscored in self.unscored_intervals:
                if abnormal.start <= unscored.end and unscored.start <= abnormal.end:
                    raise ValueError(
                        f"abnormal interval [{abnormal.start}, {abnormal.end}] overlaps unscored "
                        f"interval [{unscored.start}, {unscored.end}]; a sample is either a recall "
                        "target or unjudged, never both"
                    )
        return self

    def is_abnormal(self, index: int) -> bool:
        """Return whether sample ``index`` is abnormal."""
        return any(interval.contains(index) for interval in self.abnormal_intervals)

    def is_unscored(self, index: int) -> bool:
        """Return whether sample ``index`` is outside the judgement."""
        return any(interval.contains(index) for interval in self.unscored_intervals)

    def abnormal_count(self) -> int:
        """Return how many samples are abnormal."""
        return sum(interval.length() for interval in self.abnormal_intervals)

    def normal_indexes(self, n_samples: int) -> NDArray[numpy.int64]:
        """Return the indexes that are normal and scored.

        Args:
            n_samples: How long the instance is.

        Returns:
            The indexes, ascending. This is the false-positive denominator and is computed here
            once so every consumer agrees on it.
        """
        mask = numpy.ones(n_samples, dtype=bool)
        for interval in (*self.abnormal_intervals, *self.unscored_intervals):
            mask[interval.start : interval.end + 1] = False
        return numpy.flatnonzero(mask).astype(numpy.int64)


class Specification(BaseModel):
    """The mathematics of one challenge family.

    A specification is deliberately *not* prose. Prose specifications drift from implementations
    silently; a structured one can be rendered and a test can assert the renderer covers every
    field.

    Attributes:
        null_hypothesis: The statement that the data is normal, symbolically. "The copula of X is
            unchanged for all t" is a null; "there is no anomaly" is not, because a detector cannot
            be scored against it.
        alternative_hypothesis: The statement that the data is abnormal, symbolically.
        statistic: The quantity a detector would estimate, and the quantity the ground truth is
            stated in terms of where those differ.
        identifiability: The conditions under which the alternative is distinguishable from the
            null *at all*. This field exists because several of the mission's suggested directions
            are not identifiable without an assumption, and a challenge that cannot state its
            identifiability assumption is a challenge that may be impossible rather than hard.
        known_limitations: What this challenge cannot measure, written by its author.
        success_demonstrates: What a detector passing this challenge has shown, and -- the point of
            the field -- what it has *not* shown.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    null_hypothesis: str = Field(min_length=1)
    alternative_hypothesis: str = Field(min_length=1)
    statistic: str = Field(min_length=1)
    identifiability: str = Field(min_length=1)
    known_limitations: tuple[str, ...] = Field(min_length=1)
    success_demonstrates: str = Field(min_length=1)


class ChallengeInstance(BaseModel):
    """One generated instance: the data, the truth, and the seed that reproduces both.

    Attributes:
        family: Which family produced it.
        seed: The seed passed to the generator. Storing it is what makes the instance reproducible
            without storing the data.
        difficulty: Where it sits on the family's progression.
        data: ``(n_samples, n_signals)``. Float64 throughout, because a challenge about a
            correlation change is destroyed by a float32 round-trip and there is no reason to pay
            for that.
        truth: The answers.
        digest: The digest of ``data``. Two instances with the same seed must have the same digest,
            which :meth:`assert_reproducible` checks.
    """

    model_config = ConfigDict(frozen=True, extra="forbid", arbitrary_types_allowed=True)

    family: str = Field(min_length=1)
    seed: int
    difficulty: Difficulty
    data: NDArray[numpy.float64]
    truth: GroundTruth
    digest: str

    @model_validator(mode="after")
    def _check_shape_and_digest(self) -> Self:
        """Refuse data that is not 2-D or whose digest does not match its own content."""
        if self.data.ndim != 2:
            raise ValueError(
                f"{self.family}: data must be 2-D (samples, signals), got {self.data.shape}"
            )
        if self.data.shape[0] == 0 or self.data.shape[1] == 0:
            raise ValueError(f"{self.family}: data must have at least one sample and one signal")
        if not numpy.all(numpy.isfinite(self.data)):
            raise ValueError(f"{self.family}: data contains a non-finite value")
        observed = _digest_array(self.data)
        if observed != self.digest:
            raise ValueError(
                f"{self.family}: digest does not describe the data. Two instances of one seed must "
                "be identical; a mismatch means the generator is not deterministic or the truth "
                "was attached to the wrong array."
            )
        for interval in (*self.truth.abnormal_intervals, *self.truth.unscored_intervals):
            if interval.end >= self.data.shape[0]:
                raise ValueError(
                    f"{self.family}: truth interval [{interval.start}, {interval.end}] runs past "
                    f"the {self.data.shape[0]}-sample instance"
                )
        return self

    @property
    def n_samples(self) -> int:
        """How long the instance is."""
        return int(self.data.shape[0])

    @property
    def n_signals(self) -> int:
        """How many signals it carries."""
        return int(self.data.shape[1])

    def assert_reproducible(self, other: ChallengeInstance) -> None:
        """Refuse two instances of one seed that are not identical.

        Raises:
            ValueError: When the data digests or the truths differ.
        """
        if self.digest != other.digest:
            raise ValueError(
                f"{self.family}/{self.seed}: regenerating the same seed produced different data "
                f"({self.digest[:12]} vs {other.digest[:12]}). A challenge that is not "
                "deterministic cannot be independently reproduced."
            )
        if self.truth != other.truth:
            raise ValueError(
                f"{self.family}/{self.seed}: same data but different truth. The truth must be a "
                "function of the seed alone."
            )


@runtime_checkable
class ChallengeFamily(Protocol):
    """The three-part contract a challenge must satisfy before it may be run.

    A protocol rather than a base class so a family can be a frozen dataclass, a pydantic model or
    a plain object; the framework only calls these members.
    """

    @property
    def name(self) -> str:
        """Stable id, used as the instance's ``family`` and in every report."""
        ...

    @property
    def discipline(self) -> Discipline:
        """Which of the twelve disciplines this family primarily tests."""
        ...

    @property
    def specification(self) -> Specification:
        """The mathematics, the identifiability condition and the limitations."""
        ...

    def generate(self, seed: int, difficulty: Difficulty) -> ChallengeInstance:
        """Return the instance for ``(seed, difficulty)``.

        Must be a pure function of its arguments: same seed and difficulty, same digest. The
        framework calls it twice and compares.
        """
        ...


def instance_digest(instance: ChallengeInstance) -> str:
    """Return a digest over everything that identifies an instance.

    Data, truth and seed, in that order. Two runs that agree on this agree on everything a
    reproduced result depends on.
    """
    payload = {
        "family": instance.family,
        "seed": instance.seed,
        "difficulty": instance.difficulty.value,
        "data": instance.digest,
        "truth": instance.truth.model_dump(mode="json"),
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


#: Schema version for any registry file this module writes. A reader refuses an unknown one.
CHALLENGE_SCHEMA_VERSION: Final = 1


@dataclass(frozen=True)
class ChallengeRun:
    """One challenge instance generated, checked for determinism, and frozen.

    Attributes:
        instance: The generated instance.
        family: The family, kept so a report can reach the specification without the instance.
        generated_at: When, in UTC.
    """

    instance: ChallengeInstance
    family: ChallengeFamily
    generated_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def verify_reproducible(self) -> None:
        """Generate the same instance again and refuse any difference.

        Called by every consumer before scoring, because a challenge whose ground truth is not
        reproducible cannot be the basis of a published number.
        """
        again = self.family.generate(self.instance.seed, self.instance.difficulty)
        self.instance.assert_reproducible(again)


def run_challenge(
    family: ChallengeFamily,
    *,
    seed: int,
    difficulty: Difficulty,
) -> ChallengeRun:
    """Generate one instance and verify it is reproducible before returning it.

    Args:
        family: The challenge.
        seed: The instance seed.
        difficulty: Where on the progression.

    Returns:
        The run, already checked.

    Raises:
        ValueError: When the family is not deterministic, when its instance's digest does not
            describe its own data, or when its truth is not a function of the seed.
    """
    instance = family.generate(seed, difficulty)
    again = family.generate(seed, difficulty)
    instance.assert_reproducible(again)
    if instance.family != family.name:
        raise ValueError(
            f"family {family.name!r} produced an instance labelled {instance.family!r}; the "
            "instance name is what a report cites, so it has to be the family's own"
        )
    return ChallengeRun(instance=instance, family=family)


def generate_progression(
    family: ChallengeFamily,
    *,
    seeds: Sequence[int],
    difficulties: Sequence[Difficulty] = tuple(Difficulty),
) -> tuple[ChallengeRun, ...]:
    """Generate every ``(seed, difficulty)`` pair and verify each is reproducible.

    Convenience for a pilot run, and the place the framework turns "a difficulty progression" from
    an intention into a grid that either generates or does not.

    Args:
        family: The challenge.
        seeds: Which seeds.
        difficulties: Which levels. Defaults to the whole progression.

    Returns:
        The runs, in ``(difficulty, seed)`` order so a report is stable.

    Raises:
        ValueError: When a seed is repeated, or when any instance fails its reproducibility check.
    """
    if len(set(seeds)) != len(seeds):
        raise ValueError("seeds must be distinct; a repeated seed is a repeated instance")
    if not seeds:
        raise ValueError("at least one seed is required")
    runs: list[ChallengeRun] = []
    for difficulty in difficulties:
        for seed in seeds:
            runs.append(run_challenge(family, seed=seed, difficulty=difficulty))
    return tuple(runs)


def check_family_contract(family: ChallengeFamily) -> tuple[str, ...]:
    """Return every way ``family`` fails the three-part contract, empty when it satisfies it.

    A list rather than an exception because a family under construction is the normal case and an
    author wants all the problems at once. The challenge registry refuses to register a family
    whose list is not empty, so this is the gate.

    Args:
        family: The family to check.

    Returns:
        The problems, in a stable order.
    """
    problems: list[str] = []
    if not family.name.strip():
        problems.append("name is blank")
    try:
        specification = family.specification
    except Exception as error:
        problems.append(f"specification raised {type(error).__name__}: {error}")
        return tuple(problems)
    if not specification.null_hypothesis.strip():
        problems.append("null_hypothesis is blank")
    if not specification.identifiability.strip():
        problems.append(
            "identifiability is blank; a challenge that cannot state when its alternative is "
            "distinguishable from its null may be impossible rather than hard"
        )
    if not specification.known_limitations:
        problems.append("no known_limitations; every challenge has at least one")
    if not specification.success_demonstrates.strip():
        problems.append("success_demonstrates is blank")
    try:
        first = family.generate(0, Difficulty.EASY)
        second = family.generate(0, Difficulty.EASY)
        first.assert_reproducible(second)
    except Exception as error:
        problems.append(f"generation at (seed 0, easy) raised {type(error).__name__}: {error}")
    return tuple(problems)


#: Families the framework knows, filled by the package's own registry module. A mutable module
#: global is avoided: callers pass their families in, so two test sessions cannot see each other's.
FamilyFactory = Callable[[], ChallengeFamily]
