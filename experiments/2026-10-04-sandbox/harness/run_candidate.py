"""Run one candidate on label-free test data. Executed inside the candidate's own environment.

Usage: python run_candidate.py <candidate_dir> <input.npz> <output.npz>

The candidate is ``<candidate_dir>/candidate.py`` and must define::

    def run(train, test) -> list[tuple[ndarray, ndarray, ndarray]]

``train`` is a list of dicts, one per training file, with ``time`` (unix seconds, float64),
``values`` (rows x features, float64), ``attack`` (bool; training labels, allowed for excluding
attack rows from a fit, as the G1 table does) and ``features`` (tuple of str).
``test`` is a list of dicts, one per test file, with ``time``, ``values`` and ``features`` only.
Test labels are never passed.

Return one ``(rows, columns, scores)`` triple per test file: integer row indexes, integer feature
column indexes and float scores, one entry per alert, in the order the alerts were produced.
Higher score means more alarming. The scorer keeps the top 8 per 8-hour shift.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy

MAX_CELLS_PER_FILE = 5_000_000


def main(candidate_dir: str, source: str, target: str) -> None:
    root = Path(candidate_dir).resolve()
    sys.path.insert(0, str(root))
    src = root / "src"
    if src.is_dir():
        sys.path.insert(0, str(src))
    spec = importlib.util.spec_from_file_location("candidate", root / "candidate.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    data = numpy.load(source, allow_pickle=False)
    features = tuple(str(name) for name in data["features"].tolist())
    train = [
        {
            "time": data[f"train{i}_time"],
            "values": data[f"train{i}_values"],
            "attack": data[f"train{i}_attack"],
            "features": features,
        }
        for i in range(int(data["n_train"]))
    ]
    test = [
        {"time": data[f"test{i}_time"], "values": data[f"test{i}_values"], "features": features}
        for i in range(int(data["n_test"]))
    ]
    results = module.run(train, test)
    if len(results) != len(test):
        raise ValueError(f"candidate returned {len(results)} results for {len(test)} test files")
    out: dict[str, numpy.ndarray] = {}
    for index, (rows, columns, scores) in enumerate(results):
        rows = numpy.asarray(rows, dtype=numpy.int64)
        columns = numpy.asarray(columns, dtype=numpy.int64)
        scores = numpy.asarray(scores, dtype=numpy.float64)
        if not (rows.shape == columns.shape == scores.shape) or rows.ndim != 1:
            raise ValueError("rows, columns and scores must be 1-D and the same length")
        if rows.size > MAX_CELLS_PER_FILE:
            raise ValueError(f"{rows.size} alerts in one file; the limit is {MAX_CELLS_PER_FILE}")
        n_rows = test[index]["values"].shape[0]
        if rows.size and (rows.min() < 0 or rows.max() >= n_rows):
            raise ValueError("a row index is outside the test file")
        if columns.size and (columns.min() < 0 or columns.max() >= len(features)):
            raise ValueError("a column index is outside the feature list")
        if not numpy.all(numpy.isfinite(scores)):
            raise ValueError("scores must be finite")
        out[f"rows{index}"] = rows
        out[f"columns{index}"] = columns
        out[f"scores{index}"] = scores
    numpy.savez(target, **out)


if __name__ == "__main__":
    main(*sys.argv[1:4])
