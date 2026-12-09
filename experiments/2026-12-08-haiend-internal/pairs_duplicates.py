"""E-0025 follow-up, stage 3: how many HAIEnd columns are copies of each other?

The partner rankings in ``pairs.json`` show suspicious ties (``1004.11-OUT2`` and ``1003.27-OUT``
with identical coefficients), which is what exact-duplicate columns look like inside a ridge
regression: the penalty splits the coefficient evenly between identical predictors. A partner that
is the same number under two names is not a second piece of evidence, so the duplicates have to be
counted before any "this signal depends on that signal" statement is written down.

**The check must run on the stacked training matrix, not on one file.** ``live`` in
`consistency.fit` is computed after ``numpy.vstack`` of all four training files, so a column that
is constant in ``end-train1`` can still enter the fit. A first version of this script read only
``end-train1`` and reported three duplicate groups; that was wrong for exactly this reason and the
correction is the point of keeping the script.

Also records whether any ``DM-`` column is an affine copy of a logic column, which would mean part
of the cross-family structure is naming rather than physics.

Writes ``pairs-duplicates.json``. Development only.
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Final

import numpy
import pandas

ROOT: Final = Path(__file__).resolve().parents[2]
HERE: Final = ROOT / "experiments" / "2026-12-08-haiend-internal"
DATA: Final = ROOT / "data" / "haiend-23.05"
TRAINS: Final = ("end-train1.csv", "end-train2.csv", "end-train3.csv", "end-train4.csv")
_TIMESTAMP_NAMES: Final = frozenset({"timestamp", "time"})

#: Rows sampled per training file for the affine check. The stacked file is 900k rows and the
#: pairwise loop is O(n^2) over columns, so this keeps it to a few seconds.
SAMPLE_EVERY: Final = 25


def _family(column: str) -> str:
    return "measurement" if column.startswith("DM-") else "logic"


def main() -> int:
    columns: list[str] = []
    blocks: list[numpy.ndarray] = []
    for name in TRAINS:
        frame = pandas.read_csv(DATA / name)
        if not columns:
            columns = [
                str(c) for c in frame.columns if str(c).strip().lower() not in _TIMESTAMP_NAMES
            ]
        blocks.append(
            frame[columns].apply(pandas.to_numeric, errors="coerce").to_numpy(dtype=numpy.float64)
        )
        del frame
    stacked = numpy.vstack(blocks)
    del blocks
    print(f"stacked training matrix {stacked.shape}")

    spread = stacked.std(axis=0)
    live = numpy.flatnonzero(spread > 0)
    print(f"{len(columns)} columns, {live.size} non-constant across all four training files")

    # Exact duplicates on the stacked rows.
    groups: dict[bytes, list[str]] = defaultdict(list)
    for j in live.tolist():
        groups[stacked[:, j].tobytes()].append(columns[j])
    duplicates = [sorted(g) for g in groups.values() if len(g) > 1]
    duplicates.sort()
    print(f"\nexact-duplicate groups among live columns: {len(duplicates)}")
    for group in duplicates:
        families = {"measurement": 0, "logic": 0}
        for name in group:
            families[_family(name)] += 1
        print(f"  {group}  {families}")

    # Affine copies, on a row sample. Constant columns are already excluded by `live`.
    sample = stacked[::SAMPLE_EVERY][:, live]
    sample_spread = sample.std(axis=0)
    usable = sample_spread > 0
    sample = sample[:, usable]
    live = live[usable]
    n = live.size
    print(f"{n} live columns usable on the {sample.shape[0]}-row sample")
    means = sample.mean(axis=0)
    deviations = sample - means
    scales = deviations.std(axis=0)
    normalised = deviations / scales
    correlations = (normalised.T @ normalised) / sample.shape[0]
    affine: list[dict[str, object]] = []
    for i in range(n):
        for k in range(i + 1, n):
            r = float(correlations[i, k])
            if abs(r) > 0.99999:
                left, right = columns[live[i]], columns[live[k]]
                slope = float(numpy.polyfit(sample[:, i], sample[:, k], 1)[0])
                affine.append(
                    {
                        "left": left,
                        "right": right,
                        "left_family": _family(left),
                        "right_family": _family(right),
                        "correlation": r,
                        "slope": slope,
                        "cross_family": _family(left) != _family(right),
                    }
                )
    print(f"\naffine copies among live columns (|r| > 0.99999): {len(affine)}")
    for item in affine:
        mark = "CROSS" if item["cross_family"] else "same "
        print(
            f"  {mark} {item['left']} ~ {item['right']} "
            f"r={item['correlation']:+.7f} slope={item['slope']:+.6g}"
        )
    cross_affine = [item for item in affine if item["cross_family"]]
    print(f"of which cross-family: {len(cross_affine)}")

    payload = {
        "development_only": True,
        "columns": len(columns),
        "non_constant_stacked": int(live.size),
        "exact_duplicate_groups": duplicates,
        "affine_copies": affine,
        "affine_cross_family": len(cross_affine),
    }
    (HERE / "pairs-duplicates.json").write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8"
    )
    print("\nwrote pairs-duplicates.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
