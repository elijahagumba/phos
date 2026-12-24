"""The practice quota fills without drawing a plant, and the intervals stay inside 0 and 1."""

from __future__ import annotations

import numpy

from phos.breaker.tamper import TamperKind
from phos.scoreboard_pool import PER_GENOME, candidate_seeds, empty_need, scheduled, still_short
from phos.scoreboard_stats import catch_interval, ratio_interval
from phos.synth.families import family_ids


def test_the_published_development_seeds_are_in_the_practice_list() -> None:
    seeds = []
    stream = candidate_seeds()
    for _ in range(20):
        seeds.append(next(stream))
    published = {
        ("level_flow", 771001),
        ("level_flow", 771002),
        ("level_flow", 771003),
        ("level_flow", 771004),
        ("thermal", 772001),
        ("thermal", 772002),
        ("thermal", 772003),
        ("hybrid", 773001),
        ("hybrid", 773002),
        ("hybrid", 773003),
        ("power", 774001),
        ("power", 774002),
        ("batch_mix", 775001),
        ("batch_mix", 775002),
    }
    assert published <= set(seeds)
    assert {family for family, _seed in seeds} == set(family_ids())


def test_a_full_quota_is_25_of_each_genome_and_swap_needs_a_pair() -> None:
    able = [index % 3 == 0 for index in range(120)]
    chosen = [kind for kind in scheduled(able) if kind is not None]
    assert chosen.count(TamperKind.SWAP) == PER_GENOME
    assert chosen.count(TamperKind.FREEZE) == PER_GENOME
    assert chosen.count(TamperKind.REPLAY) == PER_GENOME
    assert chosen.count(TamperKind.SLOW_DRIFT) == PER_GENOME
    for index, kind in enumerate(scheduled(able)):
        if kind is TamperKind.SWAP:
            assert able[index]


def test_a_plant_that_cannot_fill_the_remaining_quota_is_skipped() -> None:
    need = empty_need(1)
    need[TamperKind.FREEZE] = 0
    need[TamperKind.REPLAY] = 0
    need[TamperKind.SLOW_DRIFT] = 0
    assert still_short(need)
    from phos.scoreboard_pool import choose_genome

    assert choose_genome(need, can_swap=False) is None
    assert choose_genome(need, can_swap=True) is TamperKind.SWAP


def test_the_interval_contains_the_point_rate_and_stays_inside_zero_and_one() -> None:
    rng = numpy.random.default_rng(20261216)
    flags = [True] * 80 + [False] * 20
    interval = catch_interval(flags, rng, draws=200)
    rate = interval["rate"]
    low = interval["low"]
    high = interval["high"]
    assert isinstance(rate, float)
    assert isinstance(low, float)
    assert isinstance(high, float)
    assert interval["caught"] == 80
    assert interval["of"] == 100
    assert low <= rate <= high
    assert 0.0 <= low <= high <= 1.0


def test_a_zero_denominator_has_no_false_alert_rate() -> None:
    rng = numpy.random.default_rng(20261216)
    got = ratio_interval([3.0, 1.0], [0.0, 0.0], rng, draws=20)
    assert got["rate"] is None
    assert got["low"] is None
