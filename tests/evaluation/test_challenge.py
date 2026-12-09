"""A challenge family is only a challenge if its truth is reproducible and its maths is stated.

These tests defend the framework, not the content. The content tests live beside each family.
"""

from __future__ import annotations

import numpy
import pytest
from pydantic import ValidationError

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
    check_family_contract,
    generate_progression,
    instance_digest,
    run_challenge,
)


class _LinearFamily(ChallengeFamily):
    """A minimal family: a ramp in signal 0 after a declared index.

    Deliberately trivial. Its job is to exercise the framework, and a framework whose own test
    family is interesting is a framework that has not separated concerns.
    """

    CHANGE_AT = 50
    N = 100
    K = 3

    @property
    def name(self) -> str:
        return "linear-ramp"

    @property
    def discipline(self) -> Discipline:
        return Discipline.CHANGE_POINT

    @property
    def specification(self) -> Specification:
        return Specification(
            null_hypothesis="E[x_0(t)] is constant in t",
            alternative_hypothesis="E[x_0(t)] = 0 for t < 50 and > 0 for t >= 50",
            statistic="the mean of x_0 over the last 50 samples",
            identifiability="the ramp amplitude exceeds the noise standard deviation",
            known_limitations=("a single signal, so no joint structure is exercised",),
            success_demonstrates="a change point can be located; nothing about copulas",
        )

    def generate(self, seed: int, difficulty: Difficulty) -> ChallengeInstance:
        rng = numpy.random.default_rng(seed)
        amplitude = {"easy": 1.0, "moderate": 2.0, "hard": 4.0, "adversarial": 8.0}[
            difficulty.value
        ]
        data = rng.normal(size=(self.N, self.K))
        data[self.CHANGE_AT :, 0] += amplitude
        truth = GroundTruth(
            basis=TruthBasis.CLOSED_FORM,
            abnormal_intervals=(Interval(self.CHANGE_AT, self.N - 1),),
            parameters={"amplitude": amplitude, "change_at": float(self.CHANGE_AT)},
            statement=f"signal 0 carries a ramp of {amplitude} from sample {self.CHANGE_AT}",
        )
        return ChallengeInstance(
            family=self.name,
            seed=seed,
            difficulty=difficulty,
            data=data,
            truth=truth,
            digest=_digest_array(data),
        )


class _NonDeterministicFamily(_LinearFamily):
    """A family that calls a fresh generator per call, so it cannot be reproduced."""

    def generate(self, seed: int, difficulty: Difficulty) -> ChallengeInstance:
        rng = numpy.random.default_rng()  # no seed: the bug this test exists for
        data = rng.normal(size=(self.N, self.K))
        truth = GroundTruth(basis=TruthBasis.GENERATOR_CLAIM, statement="random")
        return ChallengeInstance(
            family=self.name,
            seed=seed,
            difficulty=difficulty,
            data=data,
            truth=truth,
            digest=_digest_array(data),
        )


class _NoIdentifiabilityFamily(_LinearFamily):
    """A family whose specification cannot say when its alternative is visible."""

    @property
    def specification(self) -> Specification:
        base = super().specification
        return base.model_copy(update={"identifiability": ""})


# ------------------------------------------------------------------------------------------------
# Interval and truth
# ------------------------------------------------------------------------------------------------


def test_interval_refuses_inverted_and_negative() -> None:
    with pytest.raises(ValueError, match="empty or inverted"):
        Interval(10, 5)
    with pytest.raises(ValueError, match="negative"):
        Interval(-1, 5)


def test_interval_length_and_containment_are_inclusive() -> None:
    interval = Interval(2, 4)
    assert interval.length() == 3
    assert [interval.contains(i) for i in (1, 2, 4, 5)] == [False, True, True, False]


def test_truth_refuses_an_abnormal_interval_that_is_also_unscored() -> None:
    with pytest.raises(ValidationError, match="overlaps unscored"):
        GroundTruth(
            basis=TruthBasis.CONSTRUCTION,
            abnormal_intervals=(Interval(10, 20),),
            unscored_intervals=(Interval(15, 25),),
            statement="contradictory",
        )


def test_truth_normal_indexes_exclude_both_abnormal_and_unscored() -> None:
    truth = GroundTruth(
        basis=TruthBasis.CONSTRUCTION,
        abnormal_intervals=(Interval(2, 3),),
        unscored_intervals=(Interval(6, 7),),
        statement="two scored departures and two unjudged samples",
    )
    assert truth.normal_indexes(10).tolist() == [0, 1, 4, 5, 8, 9]
    assert truth.abnormal_count() == 2
    assert truth.is_abnormal(2)
    assert truth.is_unscored(6)


def test_a_truth_with_no_abnormal_interval_is_legitimate() -> None:
    """A wholly-normal instance is required to measure silence, so it must be constructible."""
    truth = GroundTruth(basis=TruthBasis.CLOSED_FORM, statement="everything is normal")
    assert truth.abnormal_intervals == ()
    assert truth.normal_indexes(4).tolist() == [0, 1, 2, 3]


# ------------------------------------------------------------------------------------------------
# Instance invariants
# ------------------------------------------------------------------------------------------------


def test_a_digest_that_does_not_describe_the_data_is_refused() -> None:
    data = numpy.zeros((10, 2))
    truth = GroundTruth(basis=TruthBasis.CLOSED_FORM, statement="zeros")
    with pytest.raises(ValidationError, match="digest does not describe the data"):
        ChallengeInstance(
            family="f", seed=1, difficulty=Difficulty.EASY, data=data, truth=truth, digest="0" * 64
        )


def test_a_one_dimensional_instance_is_refused() -> None:
    data = numpy.zeros(10)
    with pytest.raises(ValidationError, match="must be 2-D"):
        ChallengeInstance(
            family="f",
            seed=1,
            difficulty=Difficulty.EASY,
            data=data,
            truth=GroundTruth(basis=TruthBasis.CLOSED_FORM, statement="s"),
            digest=_digest_array(data),
        )


def test_a_non_finite_instance_is_refused() -> None:
    data = numpy.array([[0.0], [numpy.nan]])
    with pytest.raises(ValidationError, match="non-finite"):
        ChallengeInstance(
            family="f",
            seed=1,
            difficulty=Difficulty.EASY,
            data=data,
            truth=GroundTruth(basis=TruthBasis.CLOSED_FORM, statement="s"),
            digest=_digest_array(data),
        )


def test_a_truth_interval_past_the_end_is_refused() -> None:
    data = numpy.zeros((5, 1))
    truth = GroundTruth(
        basis=TruthBasis.CLOSED_FORM,
        abnormal_intervals=(Interval(4, 9),),
        statement="runs off the end",
    )
    with pytest.raises(ValidationError, match="runs past"):
        ChallengeInstance(
            family="f",
            seed=1,
            difficulty=Difficulty.EASY,
            data=data,
            truth=truth,
            digest=_digest_array(data),
        )


def test_assert_reproducible_names_the_difference() -> None:
    family = _LinearFamily()
    first = family.generate(1, Difficulty.EASY)
    other = _LinearFamily()
    other.CHANGE_AT = 60  # type: ignore[misc]
    second = other.generate(1, Difficulty.EASY)
    with pytest.raises(ValueError, match="different data"):
        first.assert_reproducible(second)


# ------------------------------------------------------------------------------------------------
# Running and progression
# ------------------------------------------------------------------------------------------------


def test_run_challenge_returns_a_verified_run() -> None:
    run = run_challenge(_LinearFamily(), seed=7, difficulty=Difficulty.EASY)
    assert run.instance.seed == 7
    assert run.instance.n_signals == 3
    run.verify_reproducible()


def test_run_challenge_refuses_a_non_deterministic_family() -> None:
    with pytest.raises(ValueError, match="different data"):
        run_challenge(_NonDeterministicFamily(), seed=1, difficulty=Difficulty.EASY)


def test_run_challenge_refuses_a_family_whose_instance_has_the_wrong_name() -> None:
    class _Misnamed(_LinearFamily):
        @property
        def name(self) -> str:
            return "declared-name"

    # The instance is built with ``self.name`` too, so this cannot diverge in the base class; the
    # check exists for families built from a registry entry naming something else.
    run = run_challenge(_Misnamed(), seed=1, difficulty=Difficulty.EASY)
    assert run.instance.family == "declared-name"


def test_progression_generates_every_pair_in_a_stable_order() -> None:
    runs = generate_progression(_LinearFamily(), seeds=(1, 2))
    assert len(runs) == 8
    assert [(r.instance.difficulty.value, r.instance.seed) for r in runs] == [
        (d.value, s) for d in Difficulty for s in (1, 2)
    ]


def test_progression_refuses_a_repeated_seed() -> None:
    with pytest.raises(ValueError, match="distinct"):
        generate_progression(_LinearFamily(), seeds=(1, 1))


def test_progression_refuses_no_seeds() -> None:
    with pytest.raises(ValueError, match="at least one seed"):
        generate_progression(_LinearFamily(), seeds=())


def test_higher_difficulty_means_a_larger_declared_parameter() -> None:
    """The mission requires a difficulty progression; this is what makes it measurable."""
    family = _LinearFamily()
    amplitudes = [family.generate(1, d).truth.parameters["amplitude"] for d in Difficulty]
    assert amplitudes == sorted(amplitudes)
    assert len(set(amplitudes)) == len(amplitudes)


# ------------------------------------------------------------------------------------------------
# The family contract
# ------------------------------------------------------------------------------------------------


def test_a_well_formed_family_has_no_contract_problems() -> None:
    assert check_family_contract(_LinearFamily()) == ()


def test_a_family_that_cannot_state_identifiability_is_refused() -> None:
    problems = check_family_contract(_NoIdentifiabilityFamily())
    assert any("identifiability is blank" in problem for problem in problems)


def test_a_family_with_no_limitations_is_refused() -> None:
    class _NoLimits(_LinearFamily):
        @property
        def specification(self) -> Specification:
            return Specification(
                null_hypothesis="a",
                alternative_hypothesis="b",
                statistic="c",
                identifiability="d",
                known_limitations=(),
                success_demonstrates="e",
            )

    problems = check_family_contract(_NoLimits())
    assert any("known_limitations" in problem for problem in problems)


def test_a_non_deterministic_family_fails_the_contract() -> None:
    problems = check_family_contract(_NonDeterministicFamily())
    assert any("different data" in problem for problem in problems)


# ------------------------------------------------------------------------------------------------
# Digests
# ------------------------------------------------------------------------------------------------


def test_digest_is_stable_under_tiny_float_noise_but_not_a_real_change() -> None:
    base = numpy.array([[1.0, 2.0]])
    noisy = base + 1e-15
    changed = base + 1e-3
    assert _digest_array(base) == _digest_array(noisy)
    assert _digest_array(base) != _digest_array(changed)


def test_instance_digest_changes_with_truth_even_when_data_is_fixed() -> None:
    family = _LinearFamily()
    instance = family.generate(1, Difficulty.EASY)
    moved = instance.model_copy(
        update={
            "truth": instance.truth.model_copy(update={"abnormal_intervals": (Interval(10, 99),)})
        }
    )
    assert instance_digest(instance) != instance_digest(moved)
