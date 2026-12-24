#!/usr/bin/env python3
"""Join map recall to the champion's tamper catch on the 100 practice plants.

Reads the 18 December map summary and the 17 December scoreboard. Does not
re-fit a plant and does not modify the champion.

Usage::

    uv run python scripts/map_vs_misses.py
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import TypedDict, cast

import numpy

_ROOT = Path(__file__).resolve().parents[1]
_MAP = _ROOT / "experiments" / "2026-12-18-relationship-map"
_SCORE = _ROOT / "eval_runs" / "scoreboard" / "2026-12-17.json"
_OUT = _ROOT / "experiments" / "2026-12-21-map-vs-misses" / "join.json"
_SEED = 20261221
_DRAWS = 1000
_CHAMPION = "atlas-v1-consistency"


class _Plant(TypedDict):
    family: str
    seed: int
    genome: object
    signals: list[str]
    recall: float
    invented_ratio: float | None
    found: int
    declared: int
    invented: int
    caught: bool


def main() -> None:
    """Write the joined table, the correlations, and the miss check."""
    report = join()
    _OUT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(_OUT)


def join() -> dict[str, object]:
    """Return the per-plant join and the rank correlations."""
    maps = {
        (str(row["family"]), int(row["seed"])): row
        for row in json.loads((_MAP / "summary.json").read_text(encoding="utf-8"))
    }
    score = json.loads(_SCORE.read_text(encoding="utf-8"))
    plants: list[_Plant] = []
    for row in score["plants"]:
        key = (str(row["family"]), int(row["seed"]))
        mapped = maps[key]
        found = int(mapped["found"])
        declared = int(mapped["declared"])
        invented = int(mapped["invented"])
        caught = bool(row["flags"][_CHAMPION]["tampering"][0])
        plants.append(
            {
                "family": key[0],
                "seed": key[1],
                "genome": row["genome"],
                "signals": [str(name) for name in row["signals"]],
                "recall": found / declared,
                "invented_ratio": None if found == 0 else invented / found,
                "found": found,
                "declared": declared,
                "invented": invented,
                "caught": caught,
            }
        )
    if len(plants) != 100 or len(maps) != 100:
        raise SystemExit(f"expected 100 plants, got map {len(maps)} score {len(plants)}")
    recall = [row["recall"] for row in plants]
    ratio = [row["invented_ratio"] for row in plants]
    if any(value is None for value in ratio):
        raise SystemExit("a plant found no declared link, so the invented ratio is undefined")
    ratios = [float(value) for value in ratio if value is not None]
    caught_flag = [1.0 if row["caught"] else 0.0 for row in plants]
    rng = numpy.random.default_rng(_SEED)
    misses = [_miss_edges(row) for row in plants if not row["caught"]]
    return {
        "plants": plants,
        "recall_vs_catch": _with_interval(recall, caught_flag, rng),
        "ratio_vs_catch": _with_interval(ratios, caught_flag, rng),
        "families": _families(plants),
        "misses": misses,
        "misses_with_correct_edge": sum(1 for row in misses if row["correct_edge"]),
        "misses_without_spec_link": sum(1 for row in misses if row["no_spec_link"]),
    }


def _miss_edges(row: _Plant) -> dict[str, object]:
    """Whether the map kept a declared link that names a tampered signal."""
    family = row["family"]
    seed = row["seed"]
    record = json.loads((_MAP / "plants" / f"{family}-{seed}.json").read_text(encoding="utf-8"))
    kept = {(str(edge["target"]), str(edge["source"])) for edge in record["edges"]}
    signals = row["signals"]
    per_signal = []
    any_correct = False
    any_named = False
    for signal in signals:
        named, found = _signal_link(signal, record["couplings"], kept)
        any_named = any_named or named
        any_correct = any_correct or found
        per_signal.append({"signal": signal, "spec_names_a_link": named, "correct_edge": found})
    return {
        "family": family,
        "seed": seed,
        "genome": row["genome"],
        "signals": per_signal,
        "correct_edge": any_correct,
        "no_spec_link": not any_named,
    }


def _signal_link(signal: str, couplings: object, kept: set[tuple[str, str]]) -> tuple[bool, bool]:
    rows = cast(list[dict[str, object]], couplings)
    named = False
    found = False
    for coupling in rows:
        driven = str(coupling["driven"])
        drivers = [str(name) for name in cast(list[object], coupling["drivers"])]
        if driven == signal:
            named = True
            if any((driven, driver) in kept for driver in drivers):
                found = True
        if signal in drivers:
            named = True
            if (driven, signal) in kept:
                found = True
    return named, found


def _families(plants: list[_Plant]) -> dict[str, object]:
    grouped: dict[str, list[_Plant]] = defaultdict(list)
    for row in plants:
        grouped[str(row["family"])].append(row)
    out: dict[str, object] = {}
    for family, rows in sorted(grouped.items()):
        misses = sum(1 for row in rows if not row["caught"])
        catches = len(rows) - misses
        recall = [row["recall"] for row in rows]
        ratio = [float(row["invented_ratio"] or 0.0) for row in rows]
        caught = [1.0 if row["caught"] else 0.0 for row in rows]
        rho = None
        if catches >= 3 and misses >= 3:
            rho = spearman(recall, caught)
        out[family] = {
            "plants": len(rows),
            "misses": misses,
            "mean_recall": float(numpy.mean(recall)),
            "mean_invented_ratio": float(numpy.mean(ratio)),
            "recall_vs_catch": rho,
        }
    return out


def _with_interval(
    left: list[float], right: list[float], rng: numpy.random.Generator
) -> dict[str, object]:
    point = spearman(left, right)
    sample: list[float] = []
    size = len(left)
    dropped = 0
    left_a = numpy.asarray(left, dtype=numpy.float64)
    right_a = numpy.asarray(right, dtype=numpy.float64)
    for _ in range(_DRAWS):
        pick = rng.integers(0, size, size=size)
        rho = spearman(left_a[pick].tolist(), right_a[pick].tolist())
        if rho is None:
            dropped += 1
            continue
        sample.append(rho)
    low = high = None
    if sample:
        low, high = (float(value) for value in numpy.quantile(sample, [0.025, 0.975]))
    return {"rho": point, "low": low, "high": high, "draws": len(sample), "dropped": dropped}


def spearman(left: list[float], right: list[float]) -> float | None:
    """Spearman rank correlation, average ranks for ties. None if a side is flat."""
    if len(left) != len(right) or len(left) < 2:
        return None
    ranked_left = _ranks(left)
    ranked_right = _ranks(right)
    ranked_left = ranked_left - ranked_left.mean()
    ranked_right = ranked_right - ranked_right.mean()
    denom = float(numpy.sqrt((ranked_left**2).sum() * (ranked_right**2).sum()))
    if denom == 0.0:
        return None
    return float((ranked_left * ranked_right).sum() / denom)


def _ranks(values: list[float]) -> numpy.ndarray:
    array = numpy.asarray(values, dtype=numpy.float64)
    order = numpy.argsort(array, kind="mergesort")
    ranks = numpy.empty(array.size, dtype=numpy.float64)
    start = 0
    while start < array.size:
        end = start + 1
        while end < array.size and array[order[end]] == array[order[start]]:
            end += 1
        ranks[order[start:end]] = 0.5 * (start + end - 1) + 1.0
        start = end
    return ranks


if __name__ == "__main__":
    main()
