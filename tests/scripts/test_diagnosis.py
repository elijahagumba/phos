"""Hop paths and miss classes follow the declared rules."""

from __future__ import annotations

import numpy
from scripts.diagnosis import hop_found, miss_class, signal_noise


def test_a_direct_kept_edge_is_found() -> None:
    found = hop_found({("tank", "flow")}, {"tank": ["flow"]})
    assert found == 1


def test_a_link_through_two_intermediates_is_found() -> None:
    pairs = {("b", "a"), ("c", "b"), ("d", "c")}
    assert hop_found(pairs, {"d": ["a"]}) == 1


def test_a_link_through_three_intermediates_is_not_found() -> None:
    pairs = {("b", "a"), ("c", "b"), ("d", "c"), ("e", "d")}
    assert hop_found(pairs, {"e": ["a"]}) == 0


def test_direction_is_required() -> None:
    assert hop_found({("flow", "tank")}, {"tank": ["flow"]}) == 0


def test_a_change_inside_noise_is_small() -> None:
    assert miss_class(1.0, 1.0) == "small in noise"
    assert miss_class(1.1, 1.0) == "large but under-scored"


def test_zero_deviation_uses_the_declared_noise_floor() -> None:
    assert signal_noise(numpy.ones(8)) == 1e-9
