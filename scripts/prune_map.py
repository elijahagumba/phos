#!/usr/bin/env python3
"""Prune the 18 December relationship map on the 100 practice plants.

Reads the frozen champion and does not modify it. Tries the declared arms in
order and stops at the first that clears the bar.

Usage::

    uv run python scripts/prune_map.py
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path

import numpy
from numpy.typing import NDArray

from phos.atlas.consistency import ConsistencyModel, TrainFile, fit
from phos.atlas.consistency_windows import Windows, windows_for_period
from phos.prune_map import WINDOWS, significant_edges, stable_edges, strongest_lag
from phos.relationship import Edge, compare_edges, kept_edges
from phos.synth.families import get_family
from phos.synth.plant import Plant, RunSpec
from phos.synth.templates import build_from_spec
from phos.synth.validity import Thresholds, draw_valid

_ROOT = Path(__file__).resolve().parents[1]
_SCOREBOARD = _ROOT / "eval_runs" / "scoreboard" / "2026-12-17.json"
_MAP = _ROOT / "experiments" / "2026-12-18-relationship-map"
_OUT = _ROOT / "experiments" / "2026-12-21-prune-map"
_BAR_RATIO = 1.0
_BAR_FOUND = 0.60

_Float = NDArray[numpy.float64]


@dataclass(frozen=True)
class _Fit:
    family: str
    seed: int
    names: tuple[str, ...]
    values: _Float
    model: ConsistencyModel
    edges: tuple[Edge, ...]
    drivers: dict[str, tuple[str, ...]]
    windows: Windows


def main() -> None:
    """Run the declared arms in order and write the pruned graphs."""
    document = json.loads(_SCOREBOARD.read_text(encoding="utf-8"))
    chosen = [(str(item["family"]), int(item["seed"])) for item in document["plants"]]
    plants: dict[tuple[str, int], _Fit] = {}
    for family, seed in chosen:
        plants[(family, seed)] = _load(family, seed)
        print(f"fit {family}-{seed}", flush=True)
    arms: list[dict[str, object]] = []
    chosen_arm = ""
    chosen_edges: dict[tuple[str, int], tuple[Edge, ...]] = {}
    for name in ("stability", "strongest_lag", "significance"):
        edges = {key: _prune(name, plant) for key, plant in plants.items()}
        summary = _score(name, plants, edges)
        arms.append(summary)
        print(
            f"{name}: found {summary['found']} of {summary['declared']}, "
            f"invented {summary['invented']}, ratio {summary['ratio']}"
        )
        chosen_arm = name
        chosen_edges = edges
        if bool(summary["clears"]):
            break
    _write(plants, chosen_arm, chosen_edges, arms)
    print(_OUT / "summary.json")


def _load(family: str, seed: int) -> _Fit:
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
    recorded = json.loads((_MAP / "plants" / f"{family}-{seed}.json").read_text(encoding="utf-8"))
    recorded_keys = {
        (str(edge["target"]), str(edge["source"]), int(edge["lag"])) for edge in recorded["edges"]
    }
    fresh_keys = {(edge.target, edge.source, edge.lag) for edge in edges}
    if recorded_keys != fresh_keys:
        raise SystemExit(f"{family}-{seed}: the refit does not match the 18 December map")
    grouped: dict[str, set[str]] = {}
    for coupling in drawn.spec.couplings:
        grouped.setdefault(coupling.driven, set()).update(coupling.drivers)
    drivers = {key: tuple(sorted(sources)) for key, sources in grouped.items()}
    return _Fit(family, seed, names, values, model, edges, drivers, windows)


def _prune(name: str, plant: _Fit) -> tuple[Edge, ...]:
    if name == "strongest_lag":
        return strongest_lag(plant.edges)
    if name == "stability":
        return stable_edges(plant.edges, _window_edges(plant))
    return significant_edges(
        plant.edges,
        plant.names,
        plant.values,
        plant.model.mean,
        plant.model.spread,
        [int(index) for index in plant.model.live],
        plant.model.windows.lags,
        plant.model.weights,
        plant.model.windows.fit_step,
    )


def _window_edges(plant: _Fit) -> tuple[tuple[Edge, ...], ...]:
    n = plant.values.shape[0]
    edges: list[tuple[Edge, ...]] = []
    for index in range(WINDOWS):
        start = (n * index) // WINDOWS
        stop = (n * (index + 1)) // WINDOWS
        piece = plant.values[start:stop]
        if piece.shape[0] <= max(plant.windows.lags):
            raise SystemExit(f"{plant.family}-{plant.seed}: window {index} is shorter than the lag")
        model = fit(
            [TrainFile(values=piece, attack=numpy.zeros(piece.shape[0], dtype=bool))],
            plant.windows,
        )
        edges.append(
            kept_edges(
                plant.names,
                [int(item) for item in model.live],
                model.windows.lags,
                model.weights,
            )
        )
    return tuple(edges)


def _score(
    name: str,
    plants: dict[tuple[str, int], _Fit],
    edges: dict[tuple[str, int], tuple[Edge, ...]],
) -> dict[str, object]:
    found = declared = invented = 0
    rows: list[dict[str, object]] = []
    for key, plant in plants.items():
        count = compare_edges(edges[key], plant.drivers)
        found += count.found
        declared += count.declared
        invented += count.invented
        rows.append(
            {
                "family": key[0],
                "seed": key[1],
                "found": count.found,
                "declared": count.declared,
                "invented": count.invented,
            }
        )
    ratio = None if found == 0 else invented / found
    recall = found / declared
    clears = ratio is not None and ratio <= _BAR_RATIO and recall >= _BAR_FOUND
    return {
        "arm": name,
        "found": found,
        "declared": declared,
        "invented": invented,
        "ratio": ratio,
        "recall": recall,
        "clears": clears,
        "plants": rows,
    }


def _write(
    plants: dict[tuple[str, int], _Fit],
    arm: str,
    edges: dict[tuple[str, int], tuple[Edge, ...]],
    arms: list[dict[str, object]],
) -> None:
    _OUT.mkdir(parents=True, exist_ok=True)
    for key, plant in plants.items():
        count = compare_edges(edges[key], plant.drivers)
        record = {
            "family": key[0],
            "seed": key[1],
            "arm": arm,
            "edges": [
                {
                    "target": edge.target,
                    "source": edge.source,
                    "lag": edge.lag,
                    "weight": edge.weight,
                }
                for edge in edges[key]
            ],
            "found": count.found,
            "declared": count.declared,
            "invented": count.invented,
        }
        path = _MAP / "plants" / f"{key[0]}-{key[1]}.pruned.json"
        path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    summary = {
        "control": {"found": 1939, "declared": 2961, "invented": 19104},
        "arms": [
            {key: value for key, value in arm_row.items() if key != "plants"} for arm_row in arms
        ],
        "stopped_at": arm,
        "plants": {str(arm_row["arm"]): arm_row["plants"] for arm_row in arms},
    }
    (_OUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")


def _values(plant: Plant, names: tuple[str, ...]) -> _Float:
    rows = []
    for _ in range(plant.spec.n_steps):
        step = plant.step(None)
        rows.append([float(step.report.values[key]) for key in names])
    return numpy.asarray(rows, dtype=numpy.float64)


if __name__ == "__main__":
    main()
