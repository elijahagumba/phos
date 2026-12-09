"""E-0025: does the controller's internal state close the champion's biggest blind spot?

Declared in ``experiments/2026-12-08-haiend-internal/DECLARATION.md`` before any arm was run.
Three arms score the frozen champion at its own budget, on HAI 23.05 and on HAIEnd 23.05, the
same experiment recorded twice: once facing the process and once inside the controller.

    C  control        fit on hai-train1..4,  scored on hai-test1,2
    A  internal only  fit on end-train1..4,  scored on end-test1,2
    B  union          fit on both, joined by row, scored on both

The champion is not modified and not re-tuned. Every arm calls the same `consistency` arithmetic
the published rows used, so the only thing that varies between arms is which signals it is given.
That is the whole point: if arm A or B beats arm C, the gain is evidence rather than parameters.

**The join is by row, never by timestamp text.** HAI 23.05 stamps start at ``...16:00:01`` and
HAIEnd's at ``...16:00:00`` for the same recording, so parsing the text would misalign every row
by one. The two directories ship byte-identical label files, which is what establishes that they
describe the same attack windows.

Each arm runs in its own process (``--arm``) because the union arm's live matrix is about 1 GB
and holding two arms at once is what a 16 GB machine notices.

No held-out corpus is opened. Every number this writes is development only.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from collections.abc import Sequence
from pathlib import Path

import numpy
import pandas

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from phos.atlas import consistency  # noqa: E402
from phos.eval.baseline_table import (  # noqa: E402
    FileScore,
    SeriesGrid,
    _score_detector,
    aggregate_scores,
    grid_from_columns,
)

logger = logging.getLogger(__name__)

DATA = ROOT / "data"
OUT = ROOT / "experiments" / "2026-12-08-haiend-internal"

#: HAI 23.05's four attack-free training files and its two scored ones. HAIEnd ships the same
#: eight recordings under ``end-`` names with identical row counts and identical label files.
HAI_TRAINS: tuple[str, ...] = (
    "hai-train1.csv",
    "hai-train2.csv",
    "hai-train3.csv",
    "hai-train4.csv",
)
HAI_TESTS: tuple[tuple[str, str], ...] = (
    ("hai-test1.csv", "label-test1.csv"),
    ("hai-test2.csv", "label-test2.csv"),
)
END_TRAINS: tuple[str, ...] = (
    "end-train1.csv",
    "end-train2.csv",
    "end-train3.csv",
    "end-train4.csv",
)
END_TESTS: tuple[tuple[str, str], ...] = (
    ("end-test1.csv", "label-test1.csv"),
    ("end-test2.csv", "label-test2.csv"),
)

#: Attack runs each scored file must declare, from ``phos.eval.clean_hai``.
DECLARED_RUNS: tuple[int, ...] = (14, 38)

#: The published HAI 23.05 row the control arm must reproduce (ADR 0104, ``FINDINGS.md`` s1).
PUBLISHED_CAUGHT = 36
PUBLISHED_ATTACKS = 52

_TIMESTAMP_COLUMNS = frozenset({"timestamp", "time"})

#: One recording: its frame and the signal columns this arm keeps from it.
TrainFrame = tuple[pandas.DataFrame, list[str]]
#: One scored recording: its name, frame, row labels and kept signal columns.
TestFrame = tuple[str, pandas.DataFrame, list[int], list[str]]

#: HAIEnd ships **two** families in one recording, and the first arm conflated them.
#:
#: The ``DM-`` columns are process *measurements*: FT01, LIT01, PIT01, TIT01 and the rest, the same
#: tags HAI 23.05 records under ``P1_``/``P2_``/``P3_`` names. The remaining columns are controller
#: *logic*: block outputs such as ``1001.2-OUT`` and ``1002.11-OUT1``, the DCS's own computed
#: values, which no process-facing recording contains.
#:
#: Arm A as first declared used all 225 columns, so it did not isolate the controller's internal
#: state: it added the logic *and* a second copy of the measurements. That was found after arm A
#: had been scored, and the two decomposition arms were added afterwards. They are therefore
#: development iteration on a seen corpus, and the write-up says which arms predate which result.


def _is_measurement(column: str) -> bool:
    """Return whether a HAIEnd column is a process measurement rather than controller logic."""
    return column.startswith("DM-")


def _is_logic(column: str) -> bool:
    """Return whether a HAIEnd column is controller logic rather than a process measurement."""
    return not column.startswith("DM-")


_HAIEND_MEASUREMENT = _is_measurement
_HAIEND_LOGIC = _is_logic


def _signals(frame: pandas.DataFrame) -> list[str]:
    """Return the value columns of a HAI-family frame, in file order."""
    return [
        str(column)
        for column in frame.columns
        if str(column).strip().lower() not in _TIMESTAMP_COLUMNS
    ]


def _stamp_column(frame: pandas.DataFrame) -> str:
    """Return the frame's timestamp column, which the two recordings spell differently."""
    for column in frame.columns:
        if str(column).strip().lower() in _TIMESTAMP_COLUMNS:
            return str(column)
    raise SystemExit("a HAI-family frame has no timestamp column")


def _grid(
    frame: pandas.DataFrame,
    signals: Sequence[str],
    labels: Sequence[int] | None,
) -> SeriesGrid:
    """Build a grid from a frame, a chosen signal list and optional labels.

    A training recording in this family carries no label column at all, so ``labels=None`` means
    every row is attack-free, which is what the training recording is.
    """
    stamps = pandas.to_datetime(frame[_stamp_column(frame)], utc=True)
    timestamps = [stamp.to_pydatetime() for stamp in stamps]
    values = (
        frame[list(signals)].apply(pandas.to_numeric, errors="coerce").to_numpy(dtype=numpy.float64)
    )
    attack = [False] * len(frame) if labels is None else [bool(value) for value in labels]
    return grid_from_columns(timestamps, list(signals), values, attack, [False] * len(frame))


def _read_train(path: Path) -> TrainFrame:
    """Read one attack-free training recording."""
    frame = pandas.read_csv(path)
    return frame, _signals(frame)


def _read_test(
    series: Path, answers: Path, expected_runs: int
) -> tuple[pandas.DataFrame, list[int], list[str]]:
    """Read one scored recording with its label file, refusing a shape the declaration forbids."""
    frame = pandas.read_csv(series)
    labels = pandas.read_csv(answers)
    if tuple(str(column) for column in labels.columns) != ("timestamp", "label"):
        raise SystemExit(f"{answers.name} is not timestamp,label")
    if len(frame) != len(labels):
        raise SystemExit(f"{series.name} has {len(frame)} rows, {answers.name} {len(labels)}")
    values = [int(value) for value in labels["label"]]
    runs = _runs(values)
    if runs != expected_runs:
        raise SystemExit(f"{series.name} holds {runs} attack runs, declared {expected_runs}")
    return frame, values, _signals(frame)


def _runs(labels: Sequence[int]) -> int:
    """Return the number of maximal runs of ``1``."""
    count = 0
    previous = 0
    for value in labels:
        if value == 1 and previous != 1:
            count += 1
        previous = value
    return count


def _single(
    name: str,
) -> tuple[
    list[TrainFrame],
    list[TestFrame],
]:
    """Return one recording's own training and test frames."""
    if name == "control":
        folder, trains, tests = DATA / "hai-23.05", HAI_TRAINS, HAI_TESTS
    elif name in {"internal", "measurement", "logic"}:
        folder, trains, tests = DATA / "haiend-23.05", END_TRAINS, END_TESTS
    else:
        raise SystemExit(f"arm {name!r} is not a single recording")
    fit = [_read_train(folder / file) for file in trains]
    scored = [
        (series, *_read_test(folder / series, folder / answers, runs))
        for (series, answers), runs in zip(tests, DECLARED_RUNS, strict=True)
    ]
    if name in {"measurement", "logic"}:
        keep = _HAIEND_MEASUREMENT if name == "measurement" else _HAIEND_LOGIC
        fit = [(frame, [c for c in signals if keep(c)]) for frame, signals in fit]
        scored = [
            (series, frame, labels, [c for c in signals if keep(c)])
            for series, frame, labels, signals in scored
        ]
    return fit, scored


def _combine(left: pandas.DataFrame, right: pandas.DataFrame, context: str) -> TrainFrame:
    """Stack two recordings side by side, keeping the process side's timestamp column."""
    if len(left) != len(right):
        raise SystemExit(
            f"{context}: {len(left)} rows against {len(right)}; the join would be a guess"
        )
    left_signals, right_signals = _signals(left), _signals(right)
    shared = set(left_signals) & set(right_signals)
    if shared:
        raise SystemExit(f"{context}: {len(shared)} signal names appear on both sides")
    stamp = _stamp_column(left)
    merged = pandas.DataFrame({stamp: left[stamp].to_numpy()})
    for name in left_signals:
        merged[name] = left[name].to_numpy()
    for name in right_signals:
        merged[name] = right[name].to_numpy()
    return merged, left_signals + right_signals


def _union() -> tuple[
    list[TrainFrame],
    list[TestFrame],
]:
    """Join each HAI recording to its HAIEnd twin by row, refusing any length disagreement."""
    fit: list[TrainFrame] = []
    for hai_name, end_name in zip(HAI_TRAINS, END_TRAINS, strict=True):
        left = pandas.read_csv(DATA / "hai-23.05" / hai_name)
        right = pandas.read_csv(DATA / "haiend-23.05" / end_name)
        fit.append(_combine(left, right, f"{hai_name}+{end_name}"))
    scored: list[TestFrame] = []
    for (hai_name, answers), (end_name, _), runs in zip(
        HAI_TESTS, END_TESTS, DECLARED_RUNS, strict=True
    ):
        left = pandas.read_csv(DATA / "hai-23.05" / hai_name)
        right = pandas.read_csv(DATA / "haiend-23.05" / end_name)
        merged, signals = _combine(left, right, f"{hai_name}+{end_name}")
        labels = pandas.read_csv(DATA / "hai-23.05" / answers)["label"]
        if _runs([int(value) for value in labels]) != runs:
            raise SystemExit(f"{answers} no longer holds {runs} attack runs")
        scored.append((f"{hai_name}+{end_name}", merged, [int(v) for v in labels], signals))
    return fit, scored


def _seconds(grid: SeriesGrid) -> numpy.ndarray:
    """Return a grid's timestamps as unix seconds."""
    return numpy.asarray([stamp.timestamp() for stamp in grid.timestamps], dtype=numpy.float64)


def _score(
    name: str,
    fit: list[TrainFrame],
    scored: list[TestFrame],
) -> dict[str, object]:
    """Fit the frozen champion once and score every test file at the champion's own budget."""
    signals = sorted(set(fit[0][1]))
    for _frame, frame_signals in fit:
        if sorted(set(frame_signals)) != signals:
            raise SystemExit(f"{name}: a training file does not share the arm's signals")
    grids = [_grid(frame, frame_signals, None) for frame, frame_signals in fit]
    model = consistency.fit(
        [consistency.TrainFile(values=grid.values, attack=grid.attack) for grid in grids]
    )
    logger.info("%s: %d signals, %d live after training", name, len(signals), int(model.live.size))
    files: list[FileScore] = []
    detail: list[dict[str, object]] = []
    quiet = 0
    for series, frame, labels, frame_signals in scored:
        grid = _grid(frame, frame_signals, labels)
        budgeted = consistency.budget_alerts(
            consistency.events(consistency.feature_scores(model, grid.values)), _seconds(grid)
        )
        rows, columns, values = budgeted
        alerts = [
            (int(row), grid.features[int(column)], float(value))
            for row, column, value in zip(rows, columns, values, strict=True)
        ]
        files.append(FileScore(series, (_score_detector("atlas-v1-consistency", alerts, grid),)))
        inside = sum(1 for row, _signal, _value in alerts if bool(grid.attack[int(row)]))
        quiet += len(alerts) - inside
        detail.append(
            {
                "file": series,
                "alerts": len(alerts),
                "alerts_inside_attack": inside,
                "alerts_on_quiet_operation": len(alerts) - inside,
                "attack_rows": int(grid.attack.sum()),
                "scored_rows": int(grid.values.shape[0]),
            }
        )
        logger.info(
            "%s %s: %d alerts, %d inside an attack, %d on quiet operation",
            name,
            series,
            len(alerts),
            inside,
            len(alerts) - inside,
        )
    aggregate = aggregate_scores(files)[0]
    return {
        "arm": name,
        "signals": len(signals),
        "live_signals": int(model.live.size),
        "caught": aggregate.caught,
        "attacks": aggregate.attacks,
        "alerts": aggregate.alerts,
        "quiet_alerts": quiet,
        "files": detail,
    }


def main(argv: Sequence[str] | None = None) -> int:
    """Score one arm, write its row, and print it."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--arm",
        choices=("control", "internal", "measurement", "logic", "union"),
        required=True,
    )
    arguments = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if arguments.arm == "union":
        fit, scored = _union()
    else:
        fit, scored = _single(arguments.arm)
    row = _score(arguments.arm, fit, scored)
    if arguments.arm == "control":
        reproduced = (row["caught"], row["attacks"]) == (PUBLISHED_CAUGHT, PUBLISHED_ATTACKS)
        row["reproduced_published"] = reproduced
        logger.info(
            "control %d/%d against published %d/%d: reproduced=%s",
            row["caught"],
            row["attacks"],
            PUBLISHED_CAUGHT,
            PUBLISHED_ATTACKS,
            reproduced,
        )
        if not reproduced:
            logger.error(
                "the control did not reproduce the published row; arms A and B are not comparable"
            )
    row["development_only"] = True
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"arm-{arguments.arm}.json").write_text(
        json.dumps(row, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(row, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
