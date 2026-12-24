#!/usr/bin/env python3
"""Read champion residuals on the ten thermal tamper windows the scoreboard missed.

Rebuilds each plant the way the 17 December scoreboard did. Does not modify
the champion and does not change a detector.

Usage::

    uv run python scripts/thermal_misses.py
"""

from __future__ import annotations

import json
from datetime import timedelta
from pathlib import Path

import numpy

from phos.atlas.consistency import (
    TrainFile,
    budget_alerts,
    events,
    feature_components,
    feature_scores,
    fit,
)
from phos.atlas.consistency_windows import windows_for_period
from phos.breaker.tamper import TamperKind, apply_tamper
from phos.scoreboard import _FAULTS, _fault_plan, _genome, _reports
from phos.synth.families import get_family
from phos.synth.plant import Coupling, RunSpec
from phos.synth.templates import build_from_spec
from phos.synth.validity import Thresholds, draw_valid

_ROOT = Path(__file__).resolve().parents[1]
_SCORE = _ROOT / "eval_runs" / "scoreboard" / "2026-12-17.json"
_OUT = _ROOT / "experiments" / "2026-12-21-thermal-misses" / "evidence.json"

_MISSES = (
    (772002, "replay"),
    (772004, "swap"),
    (772006, "replay"),
    (772008, "swap"),
    (772009, "freeze"),
    (772010, "replay"),
    (772013, "freeze"),
    (772017, "freeze"),
    (772018, "replay"),
    (772020, "swap"),
)


def main() -> None:
    """Write the residual evidence for the ten thermal misses."""
    recorded = {
        (str(row["family"]), int(row["seed"])): row
        for row in json.loads(_SCORE.read_text(encoding="utf-8"))["plants"]
    }
    rows = [_one(seed, genome, recorded[("thermal", seed)]) for seed, genome in _MISSES]
    _OUT.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    print(_OUT)


def _one(seed: int, genome_name: str, recorded: dict[str, object]) -> dict[str, object]:
    flags = recorded["flags"]
    if not isinstance(flags, dict):
        raise SystemExit(f"thermal-{seed}: the scoreboard record has no flags")
    champion = flags["atlas-v1-consistency"]
    if recorded["genome"] != genome_name or champion["tampering"] != [False]:
        raise SystemExit(f"thermal-{seed}: the scoreboard record is not this miss")
    drawn = draw_valid(get_family("thermal"), seed)
    interval = float(drawn.spec.scan_period_seconds or 1.0)
    trial = Thresholds().run_spec(drawn.child_seed, interval)
    run_spec = RunSpec(
        seed=drawn.child_seed,
        start=trial.start,
        duration=timedelta(hours=8),
        sample_interval=trial.sample_interval,
    )
    train, _unused = _reports(build_from_spec(drawn.spec, run_spec))
    score_plant = build_from_spec(drawn.spec, run_spec, realism=_FAULTS)
    raw, times = _reports(score_plant)
    keys = tuple(signal.key for signal in drawn.spec.signals)
    columns = {key: index for index, key in enumerate(keys)}
    plan = _fault_plan(run_spec, drawn.spec)
    genome, tamper_at = _genome(drawn.spec.signals, raw, times, TamperKind(genome_name), plan)
    if genome is None or tamper_at is None:
        raise SystemExit(f"thermal-{seed}: the rebuild produced no tamper window")
    named = recorded["signals"]
    if not isinstance(named, list) or list(genome.signals) != [str(item) for item in named]:
        raise SystemExit(f"thermal-{seed}: the rebuild tampered a different signal")
    scored = apply_tamper(raw, columns, genome)
    windows = windows_for_period(interval)
    model = fit(
        [TrainFile(values=train, attack=numpy.zeros(train.shape[0], dtype=bool))],
        windows,
    )
    scores = feature_scores(model, scored)
    loop, rng = feature_components(model, scored)
    found = events(scores, windows=windows)
    clock = numpy.array([instant.timestamp() for instant in times], dtype=numpy.float64)
    alert_rows, _alert_cols, _alert_scores = budget_alerts(found, clock, windows)
    start, end = genome.start, genome.end
    kept_inside = [times[row].isoformat() for row in alert_rows if start <= row < end]
    events_inside = [
        {"onset": event.onset, "score": event.score, "column": keys[event.column]}
        for event in found
        if start <= event.onset < end
    ]
    if kept_inside:
        raise SystemExit(f"thermal-{seed}: the rebuild caught the window")
    neighbours = _neighbours(drawn.spec.couplings, genome.signals)
    train_loop, _train_range = feature_components(model, train)
    return {
        "seed": seed,
        "genome": genome_name,
        "signals": list(genome.signals),
        "start": start,
        "end": end,
        "kept_alerts_inside": kept_inside,
        "events_inside": events_inside,
        "tampered": [
            _signal_row(name, columns, scored, raw, loop, rng, scores, train_loop, start, end)
            for name in genome.signals
        ],
        "neighbours": [
            _signal_row(name, columns, scored, raw, loop, rng, scores, train_loop, start, end)
            for name in neighbours
        ],
    }


def _neighbours(couplings: tuple[Coupling, ...], signals: tuple[str, ...]) -> list[str]:
    named = set(signals)
    found: set[str] = set()
    for coupling in couplings:
        driven = coupling.driven
        drivers = list(coupling.drivers)
        if driven in named:
            found.update(drivers)
        if named.intersection(drivers):
            found.add(driven)
    return sorted(found - named)


def _signal_row(
    name: str,
    columns: dict[str, int],
    scored: numpy.ndarray,
    raw: numpy.ndarray,
    loop: numpy.ndarray,
    rng: numpy.ndarray,
    scores: numpy.ndarray,
    train_loop: numpy.ndarray,
    start: int,
    end: int,
) -> dict[str, object]:
    column = columns[name]
    change = numpy.abs(scored[start:end, column] - raw[start:end, column])
    return {
        "signal": name,
        "peak_loop": float(numpy.max(loop[start:end, column])),
        "peak_range": float(numpy.max(rng[start:end, column])),
        "peak_score": float(numpy.max(scores[start:end, column])),
        "median_loop": float(numpy.median(loop[start:end, column])),
        "train_peak_loop": float(numpy.max(train_loop[:, column])),
        "max_change": float(numpy.max(change)),
        "median_change": float(numpy.median(change)),
    }


if __name__ == "__main__":
    main()
