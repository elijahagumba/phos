#!/usr/bin/env python3
"""Write the champion's learned graph for each practice plant.

Reads the frozen champion and does not modify it. Development plants from
the 17 December scoreboard only. One JSON and one SVG per plant.

Usage::

    uv run python scripts/relationship_map.py
"""

from __future__ import annotations

import json
from datetime import timedelta
from pathlib import Path

import numpy

from phos.atlas.consistency import TrainFile, fit
from phos.atlas.consistency_windows import windows_for_period
from phos.relationship import compare_edges, kept_edges, picture
from phos.synth.families import get_family
from phos.synth.plant import Plant, RunSpec
from phos.synth.templates import build_from_spec
from phos.synth.validity import Thresholds, draw_valid

_ROOT = Path(__file__).resolve().parents[1]
_SCOREBOARD = _ROOT / "eval_runs" / "scoreboard" / "2026-12-17.json"
_OUT = _ROOT / "experiments" / "2026-12-18-relationship-map" / "plants"


def main() -> None:
    """Fit each practice plant and write its graph."""
    document = json.loads(_SCOREBOARD.read_text(encoding="utf-8"))
    chosen = [(str(item["family"]), int(item["seed"])) for item in document["plants"]]
    _OUT.mkdir(parents=True, exist_ok=True)
    summary: list[dict[str, object]] = []
    for family, seed in chosen:
        record = _one(family, seed)
        stem = f"{family}-{seed}"
        drawing = record.pop("_picture")
        (_OUT / f"{stem}.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
        (_OUT / f"{stem}.svg").write_text(str(drawing), encoding="utf-8")
        summary.append(
            {
                "family": family,
                "seed": seed,
                "plant_id": record["plant_id"],
                "declared": record["declared"],
                "found": record["found"],
                "invented": record["invented"],
                "no_ground_truth": record["no_ground_truth"],
            }
        )
    path = _OUT.parent / "summary.json"
    path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(path)


def _one(family: str, seed: int) -> dict[str, object]:
    drawn = draw_valid(get_family(family), seed)
    interval = float(drawn.spec.scan_period_seconds or 1.0)
    trial = Thresholds().run_spec(drawn.child_seed, interval)
    run = RunSpec(
        seed=drawn.child_seed,
        start=trial.start,
        duration=timedelta(hours=8),
        sample_interval=trial.sample_interval,
    )
    plant = build_from_spec(drawn.spec, run)
    names = tuple(plant.description.signal_keys())
    values = _values(plant, names)
    windows = windows_for_period(interval)
    model = fit(
        [TrainFile(values=values, attack=numpy.zeros(values.shape[0], dtype=bool))],
        windows,
    )
    edges = kept_edges(
        names, [int(index) for index in model.live], model.windows.lags, model.weights
    )
    grouped: dict[str, set[str]] = {}
    for coupling in drawn.spec.couplings:
        grouped.setdefault(coupling.driven, set()).update(coupling.drivers)
    drivers = {key: tuple(sorted(sources)) for key, sources in grouped.items()}
    count = compare_edges(edges, drivers)
    record: dict[str, object] = {
        "family": family,
        "seed": seed,
        "plant_id": drawn.spec.plant_id,
        "cutoff": "absolute 0.02 and a tenth of the strongest weight into the signal",
        "lags": list(model.windows.lags),
        "edges": [
            {
                "target": edge.target,
                "source": edge.source,
                "lag": edge.lag,
                "weight": edge.weight,
            }
            for edge in edges
        ],
        "couplings": [
            {"driven": key, "drivers": list(sources)} for key, sources in sorted(drivers.items())
        ],
        "declared": count.declared,
        "found": None if count.no_ground_truth else count.found,
        "invented": None if count.no_ground_truth else count.invented,
        "no_ground_truth": count.no_ground_truth,
        "_picture": picture(drawn.spec.plant_id, names, edges, count),
    }
    return record


def _values(plant: Plant, names: tuple[str, ...]) -> numpy.ndarray:
    rows = []
    for _ in range(plant.spec.n_steps):
        step = plant.step(None)
        rows.append([float(step.report.values[key]) for key in names])
    return numpy.asarray(rows, dtype=numpy.float64)


if __name__ == "__main__":
    main()
