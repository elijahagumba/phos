"""The arm runner's cache must never serve a number its inputs no longer support.

A stale cache in a measurement tool is not a performance problem. It is a way to publish a figure
that the data stopped supporting, which is the one failure this repository treats as worse than a
null result. The label files were missing from the cache key until 8 December 2026: editing
ground truth and rerunning silently returned the previous number.

These tests use a temporary directory and do not touch any corpus.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from scripts.run_arms import (
    Arm,
    ArmResult,
    _all_paths,
    _decode,
    _encode,
    _signature,
    _table,
)


def _write(path: Path, rows: int) -> Path:
    path.write_text(
        "timestamp,label\n" + "\n".join(f"{i},0" for i in range(rows)), encoding="utf-8"
    )
    return path


@pytest.fixture
def arm(tmp_path: Path) -> Arm:
    """One arm over three small files: one fit recording, one series and its labels."""
    fit = _write(tmp_path / "train.csv", 4)
    series = _write(tmp_path / "test.csv", 4)
    labels = _write(tmp_path / "label.csv", 4)
    return Arm(
        name="probe",
        fit=(str(fit),),
        score=((str(series), str(labels)),),
    )


def test_the_label_file_is_part_of_the_key(arm: Arm) -> None:
    """Editing ground truth must change the key. This is the defect of 8 December 2026."""
    labels = Path(str(arm.score[0][1]))
    before = _signature(arm)
    stat = labels.stat()
    os.utime(labels, (stat.st_atime, stat.st_mtime_ns / 1e9 + 5))
    assert _signature(arm) != before


def test_the_series_file_is_part_of_the_key(arm: Arm) -> None:
    """Editing the scored recording must change the key."""
    series = Path(str(arm.score[0][0]))
    before = _signature(arm)
    stat = series.stat()
    os.utime(series, (stat.st_atime, stat.st_mtime_ns / 1e9 + 5))
    assert _signature(arm) != before


def test_the_fit_recording_is_part_of_the_key(arm: Arm) -> None:
    """Editing the training data must change the key."""
    fit = Path(arm.fit[0])
    before = _signature(arm)
    stat = fit.stat()
    os.utime(fit, (stat.st_atime, stat.st_mtime_ns / 1e9 + 5))
    assert _signature(arm) != before


def test_change_nothing_and_the_key_is_stable(arm: Arm) -> None:
    """A rerun that changed nothing must hit the cache, or the cache is worthless."""
    assert _signature(arm) == _signature(arm)


def test_the_column_selection_is_part_of_the_key(arm: Arm) -> None:
    """Two arms differing only by keep/drop are different experiments."""
    kept = Arm(name=arm.name, fit=arm.fit, score=arm.score, keep="^DM-")
    assert _signature(kept) != _signature(arm)


def test_every_file_the_arm_reads_is_hashed(arm: Arm) -> None:
    """The path list covers fit, series and labels, so none can be forgotten again."""
    paths = _all_paths(arm)
    assert len(paths) == 3
    assert {path.name for path in paths} == {"train.csv", "test.csv", "label.csv"}


def test_the_arm_survives_a_round_trip_through_a_child_process(arm: Arm) -> None:
    """The parent hands the arm to a child as JSON, so the encoding must be lossless."""
    assert _decode(_encode(arm)) == arm


def test_the_table_marks_a_failed_arm_rather_than_showing_a_zero() -> None:
    """A silent zero is indistinguishable from a detector that caught nothing."""
    rendered = _table(
        [
            ArmResult(name="ok", caught=36, attacks=52, alerts=73, quiet_alerts=33),
            ArmResult(name="broken", error="exit 1"),
        ]
    )
    assert "36/52" in rendered
    assert "FAILED" in rendered
    broken_row = next(line for line in rendered.splitlines() if line.startswith("| broken"))
    assert "0/0" not in broken_row, "a failed arm must not render as a detector that caught nothing"
