"""Score a candidate at the G1 table's headline: attacks caught within 8 alerts per 8-hour shift.

Usage (from anywhere): /home/user/phos-sandbox/harness/score <candidate_dir>

Runs in the lab's environment and uses the lab's own keep and catch functions, so a number here
is computed exactly as `eval_runs/v1/g1-baseline-table.md` computes it. The candidate runs in a
separate process and never sees test labels.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy

from phos.eval.baseline_alerts import _attack_intervals, _caught, _keep_top
from phos.eval.baseline_table import SeriesGrid

HARNESS = Path(__file__).resolve().parent
CACHES = {
    "hai-20.07": HARNESS / "cache" / "hai-20.07.npz",
    "hai-21.03": Path("/home/user/.holdout/cache/hai-21.03.npz"),
}
LAB = Path("/home/user/phos")
TIMEOUT_SECONDS = 45 * 60


def _grid(data: numpy.lib.npyio.NpzFile, index: int, features: tuple[str, ...]) -> SeriesGrid:
    stamps = tuple(
        datetime.fromtimestamp(float(value), tz=UTC) for value in data[f"test{index}_time"]
    )
    return SeriesGrid(
        timestamps=stamps,
        features=features,
        values=data[f"test{index}_values"],
        attack=data[f"test{index}_attack"],
        unscored=data[f"test{index}_unscored"],
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("candidate_dir")
    parser.add_argument("--corpus", default="hai-20.07", choices=["hai-20.07"])
    parser.add_argument("--holdout", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    corpus = "hai-21.03" if args.holdout else args.corpus
    candidate = Path(args.candidate_dir).resolve()
    data = numpy.load(CACHES[corpus], allow_pickle=False)
    features = tuple(str(name) for name in data["features"].tolist())
    n_train, n_test = int(data["n_train"]), int(data["n_test"])

    with tempfile.TemporaryDirectory() as work:
        source = Path(work) / "input.npz"
        target = Path(work) / "output.npz"
        payload = {"features": data["features"], "n_train": data["n_train"], "n_test": data["n_test"]}
        for i in range(n_train):
            for key in ("time", "values", "attack"):
                payload[f"train{i}_{key}"] = data[f"train{i}_{key}"]
        for i in range(n_test):
            for key in ("time", "values"):
                payload[f"test{i}_{key}"] = data[f"test{i}_{key}"]
        numpy.savez(source, **payload)
        project = candidate if (candidate / "pyproject.toml").is_file() else LAB
        command = [
            "uv", "run", "--quiet", "--project", str(project), "python",
            str(HARNESS / "run_candidate.py"), str(candidate), str(source), str(target),
        ]
        started = time.monotonic()
        completed = subprocess.run(command, timeout=TIMEOUT_SECONDS, check=False)
        elapsed = time.monotonic() - started
        if completed.returncode != 0:
            sys.exit(f"candidate failed with exit code {completed.returncode}")
        output = numpy.load(target, allow_pickle=False)

        caught_total = attacks_total = alerts_total = 0
        per_file = []
        for i in range(n_test):
            grid = _grid(data, i, features)
            rows = output[f"rows{i}"].tolist()
            columns = output[f"columns{i}"].tolist()
            scores = output[f"scores{i}"].tolist()
            cells = [(r, features[c], s) for r, c, s in zip(rows, columns, scores, strict=True)]
            kept = _keep_top(cells, grid.timestamps)
            intervals = _attack_intervals(grid)
            caught = _caught(kept, intervals)
            caught_which = [
                n for n, iv in enumerate(intervals)
                if any(iv.start <= d.timestamp <= iv.end for d in kept)
            ]
            caught_total += caught
            attacks_total += len(intervals)
            alerts_total += len(cells)
            per_file.append({"file": i, "caught": caught, "attacks": len(intervals),
                             "alerts": len(cells), "caught_attack_numbers": caught_which})

    result = {
        "when": datetime.now(tz=UTC).isoformat(timespec="seconds"),
        "candidate": str(candidate),
        "corpus": corpus,
        "caught": caught_total,
        "attacks": attacks_total,
        "recall_within_budget": round(caught_total / attacks_total, 6) if attacks_total else 0.0,
        "alerts_before_cut": alerts_total,
        "seconds": round(elapsed, 1),
    }
    if not args.holdout:
        result["per_file"] = per_file
    log = (Path("/home/user/.holdout") if args.holdout else HARNESS) / "runs.jsonl"
    with log.open("a") as handle:
        handle.write(json.dumps(result) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
