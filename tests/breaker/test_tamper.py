"""Each tamper genome does the one thing its name says."""

from __future__ import annotations

import numpy
import pytest

from phos.breaker.tamper import TamperGenome, TamperKind, apply_tamper, same_unit_pair

COLUMNS = {"a": 0, "b": 1, "c": 2}


def _values() -> numpy.ndarray:
    return numpy.array(
        [
            [0.0, 10.0, 1.0],
            [1.0, 11.0, 2.0],
            [2.0, 12.0, 3.0],
            [3.0, 13.0, 4.0],
            [4.0, 14.0, 5.0],
            [5.0, 15.0, 6.0],
        ],
        dtype=numpy.float64,
    )


def test_freeze_holds_the_last_value() -> None:
    genome = TamperGenome(TamperKind.FREEZE, ("a",), start=3, end=6)
    out = apply_tamper(_values(), COLUMNS, genome)
    assert out[3:, 0].tolist() == [2.0, 2.0, 2.0]
    assert out[:3, 0].tolist() == [0.0, 1.0, 2.0]
    assert out[:, 1].tolist() == _values()[:, 1].tolist()


def test_replay_repeats_the_earlier_window() -> None:
    genome = TamperGenome(TamperKind.REPLAY, ("b",), start=3, end=6)
    out = apply_tamper(_values(), COLUMNS, genome)
    assert out[3:, 1].tolist() == [10.0, 11.0, 12.0]
    assert out[:3, 1].tolist() == [10.0, 11.0, 12.0]


def test_slow_drift_ramps_an_offset() -> None:
    original = _values()
    genome = TamperGenome(TamperKind.SLOW_DRIFT, ("c",), start=2, end=6, offset=4.0)
    out = apply_tamper(original, COLUMNS, genome)
    added = out[2:, 2] - original[2:, 2]
    assert added.tolist() == pytest.approx([0.0, 4.0 / 3.0, 8.0 / 3.0, 4.0])
    assert out[:2, 2].tolist() == original[:2, 2].tolist()


def test_swap_exchanges_two_columns() -> None:
    original = _values()
    genome = TamperGenome(TamperKind.SWAP, ("a", "b"), start=1, end=4)
    out = apply_tamper(original, COLUMNS, genome)
    assert out[1:4, 0].tolist() == original[1:4, 1].tolist()
    assert out[1:4, 1].tolist() == original[1:4, 0].tolist()
    assert out[0, 0] == original[0, 0]
    assert out[4:, 0].tolist() == original[4:, 0].tolist()
    assert out[:, 2].tolist() == original[:, 2].tolist()


def test_same_unit_pair_is_independent_of_input_order() -> None:
    first = same_unit_pair([("b", "m"), ("a", "m"), ("c", "C")])
    second = same_unit_pair([("c", "C"), ("a", "m"), ("b", "m")])
    assert first == second == ("a", "b")
    assert same_unit_pair([("a", "m"), ("b", "C")]) is None


def test_replay_without_an_earlier_window_is_refused() -> None:
    with pytest.raises(ValueError, match="earlier window"):
        TamperGenome(TamperKind.REPLAY, ("a",), start=1, end=4)
