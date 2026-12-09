"""Turn a HAI version into the cached arrays the scorer reads. Run with the lab's environment.

Uses the G1 table's own loader (scripts/measure_baseline_table.py), so the grid is exactly the
one the published table scored.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy

LAB = Path("/home/user/phos")
SOURCES = {
    "hai-20.07": (
        LAB / "data" / "hai-20.07",
        ("train1.csv.gz", "train2.csv.gz"),
        ("test1.csv.gz", "test2.csv.gz"),
        ";",
        Path("/home/user/phos-sandbox/harness/cache"),
    ),
    "hai-21.03": (
        Path("/home/user/.holdout/hai-21.03"),
        ("train1.csv.gz", "train2.csv.gz", "train3.csv.gz"),
        ("test1.csv.gz", "test2.csv.gz", "test3.csv.gz", "test4.csv.gz", "test5.csv.gz"),
        ",",
        Path("/home/user/.holdout/cache"),
    ),
}


def _loader():
    spec = importlib.util.spec_from_file_location(
        "measure_baseline_table", LAB / "scripts" / "measure_baseline_table.py"
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules["measure_baseline_table"] = module
    spec.loader.exec_module(module)
    return module


def main(corpus: str) -> None:
    directory, trains, tests, sep, out = SOURCES[corpus]
    table = _loader()
    arrays: dict[str, numpy.ndarray] = {}
    features = None
    for kind, names in (("train", trains), ("test", tests)):
        for index, name in enumerate(names):
            path = table._resolve(directory, name, ((Path("/home/user/.holdout/hai"), "hai-21.03-"),))
            grid = table._read_hai(path, sep)
            if features is None:
                features = grid.features
            if grid.features != features:
                raise ValueError(f"{name} does not share the feature list")
            stamps = numpy.array([stamp.timestamp() for stamp in grid.timestamps], dtype=numpy.float64)
            arrays[f"{kind}{index}_values"] = grid.values
            arrays[f"{kind}{index}_time"] = stamps
            arrays[f"{kind}{index}_attack"] = grid.attack
            arrays[f"{kind}{index}_unscored"] = grid.unscored
            print(corpus, kind, name, grid.values.shape, int(grid.attack.sum()), "attack rows")
    arrays["features"] = numpy.array(features)
    arrays["n_train"] = numpy.array(len(trains))
    arrays["n_test"] = numpy.array(len(tests))
    out.mkdir(parents=True, exist_ok=True)
    numpy.savez(out / f"{corpus}.npz", **arrays)


if __name__ == "__main__":
    main(sys.argv[1])
