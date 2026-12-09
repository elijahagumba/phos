"""E-0025 follow-up, stage 1: fit the combined arm and save what its alerts fired on.

The question this stage answers is narrow: **which signal column does each kept alert land on,
and is that column a ``DM-`` process measurement or a controller-logic output?**

`scripts/run_arms.py` already returns caught/alert counts per file but throws away the alert's
column index, so the column can only be recovered by calling `consistency.feature_scores` and
`consistency.budget_alerts` directly. That is what this does, on the same fit the ``combined``
arm in ``arms.toml`` makes: all 225 HAIEnd signals, all four attack-free training files.

Stage 1 exists as its own process purely for memory. The training matrix is ~1.6 GB in float64
and the fit's standardisation stacks a second copy of it; the alert analysis then wants the
1.5 GB weights matrix and the test matrix at the same time. So this stage writes arrays to disk
and exits, and ``pairs_analyse.py`` reads them back. Neither process holds two arms.

Writes ``pairs-model.npz`` and ``pairs-alerts.npz`` beside this file. Development only: HAI 23.05
is a seen corpus.

Usage::

    uv run python experiments/2026-12-08-haiend-internal/pairs_fit.py
"""

from __future__ import annotations

import logging
import sys
from collections.abc import Sequence
from pathlib import Path

import numpy
import pandas

ROOT = Path(__file__).resolve().parents[2]
for _entry in (ROOT, ROOT / "src"):
    if str(_entry) not in sys.path:
        sys.path.insert(0, str(_entry))

from phos.atlas import consistency  # noqa: E402
from phos.eval.baseline_table import SeriesGrid, grid_from_columns  # noqa: E402

logger = logging.getLogger(__name__)

HERE = Path(__file__).resolve().parent
DATA = ROOT / "data" / "haiend-23.05"

TRAINS: tuple[str, ...] = (
    "end-train1.csv",
    "end-train2.csv",
    "end-train3.csv",
    "end-train4.csv",
)
TESTS: tuple[tuple[str, str], ...] = (
    ("end-test1.csv", "label-test1.csv"),
    ("end-test2.csv", "label-test2.csv"),
)

_TIMESTAMP_NAMES = frozenset({"timestamp", "time"})


def _stamp_column(frame: pandas.DataFrame) -> str:
    for column in frame.columns:
        if str(column).strip().lower() in _TIMESTAMP_NAMES:
            return str(column)
    raise ValueError("a recording has no timestamp column")


def _grid(frame: pandas.DataFrame, columns: Sequence[str], labels: Sequence[int] | None) -> SeriesGrid:
    """Same construction `scripts/run_arms.py` uses, so the fit is the declared one."""
    stamps = pandas.to_datetime(frame[_stamp_column(frame)], utc=True)
    values = (
        frame[list(columns)].apply(pandas.to_numeric, errors="coerce").to_numpy(dtype=numpy.float64)
    )
    attack = [False] * len(frame) if labels is None else [bool(v) for v in labels]
    return grid_from_columns(
        [stamp.to_pydatetime() for stamp in stamps],
        list(columns),
        values,
        attack,
        [False] * len(frame),
    )


def _windows(labels: Sequence[int]) -> list[tuple[int, int]]:
    """Maximal runs of 1 as ``(start, stop)``, half-open. One entry per labelled attack."""
    spans: list[tuple[int, int]] = []
    start: int | None = None
    for row, value in enumerate(labels):
        if int(value) == 1 and start is None:
            start = row
        elif int(value) != 1 and start is not None:
            spans.append((start, row))
            start = None
    if start is not None:
        spans.append((start, len(labels)))
    return spans


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    first = pandas.read_csv(DATA / TRAINS[0], nrows=1)
    columns = [
        str(c) for c in first.columns if str(c).strip().lower() not in _TIMESTAMP_NAMES
    ]
    logger.info("fitting %d signals on %d training files", len(columns), len(TRAINS))

    train = []
    for name in TRAINS:
        frame = pandas.read_csv(DATA / name)
        grid = _grid(frame, columns, None)
        train.append(consistency.TrainFile(values=grid.values, attack=grid.attack))
        del frame, grid
    model = consistency.fit(train)
    del train
    logger.info("live signals: %d of %d", int(model.live.size), len(columns))

    numpy.savez(
        HERE / "pairs-model.npz",
        signals=numpy.asarray(columns),
        live=model.live,
        weights=model.weights,
        mean=model.mean,
        spread=model.spread,
        low=model.low,
        high=model.high,
        scale=model.scale,
        divisor=model.divisor,
        lags=numpy.asarray(model.windows.lags),
    )

    payload: dict[str, numpy.ndarray] = {}
    for series, answers in TESTS:
        frame = pandas.read_csv(DATA / series)
        labels = [int(v) for v in pandas.read_csv(DATA / answers)["label"]]
        grid = _grid(frame, columns, labels)
        del frame
        seconds = numpy.asarray([s.timestamp() for s in grid.timestamps], dtype=numpy.float64)
        scores = consistency.feature_scores(model, grid.values)
        found = consistency.events(scores, windows=model.windows)
        del scores
        rows, cols, vals = consistency.budget_alerts(found, seconds, model.windows)
        logger.info("%s: %d kept alerts", series, len(rows))
        stem = Path(series).stem
        payload[f"{stem}__rows"] = numpy.asarray(rows, dtype=numpy.int64)
        payload[f"{stem}__cols"] = numpy.asarray(cols, dtype=numpy.int64)
        payload[f"{stem}__vals"] = numpy.asarray(vals, dtype=numpy.float64)
        payload[f"{stem}__attack"] = grid.attack.astype(numpy.int8)
        payload[f"{stem}__windows"] = numpy.asarray(_windows(labels), dtype=numpy.int64)
        del grid, found, rows, cols, vals

    numpy.savez(HERE / "pairs-alerts.npz", **payload)
    print("wrote pairs-model.npz and pairs-alerts.npz")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
