"""The two structural claims E-0025 rests on, checked without the corpora.

The experiment's numbers live on disk and are development only. What can be tested anywhere is
the reasoning that produced them:

1. HAIEnd's columns split into *process measurements* and *controller logic*, and the split is
   decided by the name, so it cannot silently drift when the corpus is re-read.
2. A join between the two recordings refuses to proceed when row counts disagree, because the
   recordings' timestamps are offset by one second and a text join would shift every row.

The second one is the defect this experiment would have had if it had joined on timestamps, so it
is worth a test rather than a comment.
"""

from __future__ import annotations

import pandas
import pytest
from scripts.measure_haiend_internal import _combine, _is_logic, _is_measurement, _runs


@pytest.mark.parametrize(
    ("column", "measurement"),
    [
        ("DM-FT01", True),
        ("DM-LIT01", True),
        ("DM-PIT01-HH", True),
        ("DM-PP01-R", True),
        ("1001.2-OUT", False),
        ("1002.11-OUT1", False),
        ("1004.11-OUT2", False),
    ],
)
def test_the_family_split_is_decided_by_the_column_name(column: str, measurement: bool) -> None:
    """A measurement and a controller-logic column are told apart, and never both."""
    assert _is_measurement(column) is measurement
    assert _is_logic(column) is not measurement


def test_every_column_falls_in_exactly_one_family() -> None:
    """The two predicates partition the space, so no column can be dropped by accident."""
    for column in ("DM-FT01", "1001.2-OUT", "anything-else"):
        assert _is_measurement(column) != _is_logic(column)


def _frame(rows: int, names: list[str]) -> pandas.DataFrame:
    return pandas.DataFrame({"timestamp": range(rows), **{name: range(rows) for name in names}})


def test_a_join_refuses_recordings_of_different_lengths() -> None:
    """Row count is the join key. A mismatch is a refusal, never a truncation."""
    left = _frame(4, ["P1_FT01"])
    right = _frame(5, ["DM-FT01"])
    with pytest.raises(SystemExit, match="the join would be a guess"):
        _combine(left, right, "test")


def test_a_join_refuses_shared_signal_names() -> None:
    """The two recordings share no names; if they ever did, the union would double-count."""
    left = _frame(3, ["SHARED"])
    right = _frame(3, ["SHARED"])
    with pytest.raises(SystemExit, match="appear on both sides"):
        _combine(left, right, "test")


def test_a_join_keeps_both_families_and_one_timestamp_column() -> None:
    """Side by side, process first, logic second, with a single timestamp column."""
    left = _frame(3, ["P1_FT01"])
    right = _frame(3, ["DM-FT01", "1001.2-OUT"])
    merged, signals = _combine(left, right, "test")
    assert signals == ["P1_FT01", "DM-FT01", "1001.2-OUT"]
    assert list(merged.columns).count("timestamp") == 1


@pytest.mark.parametrize(
    ("labels", "runs"),
    [
        ([], 0),
        ([0, 0, 0], 0),
        ([1, 1, 1], 1),
        ([0, 1, 1, 0, 1, 0], 2),
        ([1, 0, 1, 0, 1], 3),
    ],
)
def test_attack_runs_are_counted_the_way_the_declaration_counts_them(
    labels: list[int], runs: int
) -> None:
    """One run per maximal stretch of ``1``, which is the denominator the bars are written on."""
    assert _runs(labels) == runs
