"""Spearman uses average ranks, and a flat side has no correlation."""

from __future__ import annotations

from scripts.map_vs_misses import spearman


def test_spearman_is_one_when_the_order_matches() -> None:
    assert spearman([1.0, 2.0, 3.0, 4.0], [10.0, 20.0, 30.0, 40.0]) == 1.0


def test_spearman_is_minus_one_when_the_order_reverses() -> None:
    got = spearman([1.0, 2.0, 3.0, 4.0], [40.0, 30.0, 20.0, 10.0])
    assert got == -1.0


def test_a_flat_catch_column_has_no_correlation() -> None:
    assert spearman([0.2, 0.5, 0.8], [1.0, 1.0, 1.0]) is None
