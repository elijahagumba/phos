#!/usr/bin/env python3
"""Diagnose exploded residuals, hop links, and under-threshold misses.

Rebuilds the 17 December scoreboard plants. Does not modify the champion.
Reads the 18 December maps for the hop re-score.

Usage::

    uv run python scripts/diagnosis.py
"""

from __future__ import annotations

import json
from collections import defaultdict, deque
from collections.abc import Mapping, Sequence
from datetime import timedelta
from pathlib import Path
from typing import Final

import numpy
from numpy.typing import NDArray

from phos.atlas.consistency import (
    ConsistencyModel,
    TrainFile,
    budget_alerts,
    events,
    feature_components,
    feature_scores,
    fit,
)
from phos.atlas.consistency_windows import windows_for_period
from phos.breaker.tamper import TamperKind, apply_tamper
from phos.scoreboard import _FAULTS, _fault_plan, _genome, _reports, catch_counts, label_run
from phos.synth.families import get_family
from phos.synth.plant import RunSpec
from phos.synth.templates import build_from_spec
from phos.synth.validity import Thresholds, draw_valid

_ROOT = Path(__file__).resolve().parents[1]
_SCORE = _ROOT / "eval_runs" / "scoreboard" / "2026-12-17.json"
_MAP = _ROOT / "experiments" / "2026-12-18-relationship-map" / "plants"
_OUT = _ROOT / "experiments" / "2026-12-20-diagnosis" / "evidence.json"
_EXPLODE: Final = 1_000_000.0
_TRAIN_PEAK: Final = 100.0
_HOPS: Final = 3

_Float = NDArray[numpy.float64]


def hop_found(
    pairs: set[tuple[str, str]],
    drivers: Mapping[str, Sequence[str]],
    hops: int = _HOPS,
) -> int:
    """Count declared links with a directed path of at most ``hops`` kept edges.

    Args:
        pairs: Kept ``(driven, driver)`` pairs.
        drivers: Declared drivers of each driven signal.
        hops: Longest path, in edges. Three edges means two intermediate signals.
    """
    adj: dict[str, set[str]] = defaultdict(set)
    for target, source in pairs:
        adj[source].add(target)
    found = 0
    for target, sources in drivers.items():
        for source in sources:
            if _reaches(adj, source, target, hops):
                found += 1
    return found


def miss_class(max_change: float, noise: float) -> str:
    """Return the declared class of one under-threshold miss."""
    if max_change <= noise:
        return "small in noise"
    return "large but under-scored"


def signal_noise(column: _Float) -> float:
    """Three times the median absolute deviation, or 1e-9 when that deviation is 0."""
    median = float(numpy.median(column))
    deviation = float(numpy.median(numpy.abs(column - median)))
    if deviation == 0.0:
        return 1e-9
    return 3.0 * deviation


def main() -> None:
    """Write the diagnosis evidence for residuals, hops and misses."""
    document = json.loads(_SCORE.read_text(encoding="utf-8"))
    plants = [_one(row) for row in document["plants"]]
    hops = _hops()
    misses = [_miss(row, plants) for row in _champion_misses(document)]
    exploded: list[object] = []
    for plant in plants:
        rows = plant["exploded"]
        if not isinstance(rows, list):
            raise SystemExit("missing exploded list")
        exploded.extend(rows)
    control = _control(plants, document)
    evidence = {
        "plants": plants,
        "exploded": exploded,
        "exploded_count": len(exploded),
        "hops": hops,
        "misses": misses,
        "control": control,
        "named": _named(plants),
    }
    _OUT.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    print(_OUT)
    print("control", control["caught"], control["attacks"], control["alerts"])
    print("exploded", len(exploded), "hop found", hops["found"], "of", hops["declared"])


def _one(recorded: Mapping[str, object]) -> dict[str, object]:
    family = str(recorded["family"])
    seed = int(str(recorded["seed"]))
    genome_name = str(recorded["genome"])
    drawn = draw_valid(get_family(family), seed)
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
        raise SystemExit(f"{family}-{seed}: the rebuild produced no tamper window")
    named = recorded["signals"]
    if not isinstance(named, list) or list(genome.signals) != [str(item) for item in named]:
        raise SystemExit(f"{family}-{seed}: the rebuild tampered a different signal")
    scored = apply_tamper(raw, columns, genome)
    windows = windows_for_period(interval)
    model = fit(
        [TrainFile(values=train, attack=numpy.zeros(train.shape[0], dtype=bool))],
        windows,
    )
    scores = feature_scores(model, scored)
    loop, _rng = feature_components(model, scored)
    found = events(scores, windows=windows)
    clock = numpy.array([instant.timestamp() for instant in times], dtype=numpy.float64)
    alert_rows, _cols, _alert_scores = budget_alerts(found, clock, windows)
    alerts = tuple(times[row] for row in alert_rows)
    labelled = label_run(normal=(), faults=(), tampering=tamper_at)
    caught = catch_counts(labelled, alerts)["tampering"]["caught"] == 1
    quiet = sum(1 for instant in alerts if not labelled[-1].contains(instant))
    train_resid, train_cal = _undetrended(model, train)
    scored_resid, scored_cal = _undetrended(model, scored)
    exploded = []
    signals = []
    for index, name in enumerate(keys):
        train_peak = _peak(train_cal[:, index])
        scored_peak = _peak(scored_cal[:, index])
        row = {
            "signal": name,
            "train_std": float(train[:, index].std()),
            "spread": float(model.spread[index]),
            "scale": float(model.scale[index]),
            "divisor": float(model.divisor[index]),
            "live": int(index) in {int(item) for item in model.live},
            "train_residual_peak": _peak(train_resid[:, index]),
            "scored_residual_peak": _peak(scored_resid[:, index]),
            "train_calibrated_peak": train_peak,
            "scored_calibrated_peak": scored_peak,
        }
        signals.append(row)
        if scored_peak >= _EXPLODE and train_peak < _TRAIN_PEAK:
            exploded.append(
                {
                    "family": family,
                    "seed": seed,
                    "signal": name,
                    "train_calibrated_peak": train_peak,
                    "scored_calibrated_peak": scored_peak,
                    "train_std": row["train_std"],
                    "spread": row["spread"],
                }
            )
    recorded_caught = recorded["flags"]
    if not isinstance(recorded_caught, dict):
        raise SystemExit(f"{family}-{seed}: missing flags")
    champion = recorded_caught["atlas-v1-consistency"]
    if not isinstance(champion, dict) or bool(champion["tampering"][0]) != caught:
        raise SystemExit(f"{family}-{seed}: the rebuild did not match the scoreboard catch")
    start, end = genome.start, genome.end
    tampered = []
    for name in genome.signals:
        column = columns[name]
        change = numpy.abs(scored[start:end, column] - raw[start:end, column])
        tampered.append(
            {
                "signal": name,
                "peak_loop": float(numpy.max(loop[start:end, column])),
                "max_change": float(numpy.max(change)),
                "noise": signal_noise(train[:, column]),
            }
        )
    return {
        "family": family,
        "seed": seed,
        "genome": genome_name,
        "start": start,
        "end": end,
        "caught": caught,
        "alerts": len(alerts),
        "quiet_alerts": quiet,
        "fault": plan.faults[0].signal if plan.faults else None,
        "tampered": tampered,
        "signals": signals if seed in {772004, 772018} and family == "thermal" else [],
        "exploded": exploded,
        "min_train_std": min(float(str(item["train_std"])) for item in signals),
        "min_moving_std": _min_moving(signals),
    }


def _undetrended(model: ConsistencyModel, values: _Float) -> tuple[_Float, _Float]:
    """Absolute loop residual in z-units, and the calibrated undetrended score."""
    residual = numpy.full(values.shape, numpy.nan)
    calibrated = numpy.full(values.shape, numpy.nan)
    live = model.live
    lags = model.windows.lags
    n = values.shape[0]
    if live.size == 0 or n <= max(lags):
        return residual, calibrated
    z = (values - model.mean) / model.spread
    rows = numpy.arange(max(lags), n)
    lagged = numpy.hstack([z[rows - lag][:, live] for lag in lags])
    prediction = lagged @ model.weights[:-1] + model.weights[-1]
    residual[numpy.ix_(rows, live)] = numpy.abs(z[rows][:, live] - prediction)
    calibrated[:, live] = residual[:, live] / model.scale[live] / model.divisor[live]
    return residual, calibrated


def _peak(column: _Float) -> float:
    finite = column[numpy.isfinite(column)]
    if finite.size == 0:
        return 0.0
    return float(finite.max())


def _min_moving(signals: Sequence[Mapping[str, object]]) -> float:
    moving = [
        float(str(item["train_std"])) for item in signals if float(str(item["train_std"])) > 1e-9
    ]
    return min(moving) if moving else 0.0


def _reaches(adj: Mapping[str, set[str]], source: str, target: str, hops: int) -> bool:
    if source == target:
        return False
    seen = {source}
    queue: deque[tuple[str, int]] = deque([(source, 0)])
    while queue:
        node, dist = queue.popleft()
        if dist >= hops:
            continue
        for nxt in adj.get(node, ()):
            if nxt == target:
                return True
            if nxt not in seen and dist + 1 < hops:
                seen.add(nxt)
                queue.append((nxt, dist + 1))
    return False


def _hops() -> dict[str, object]:
    declared = found_direct = found_hop = invented = 0
    plants = []
    for path in sorted(_MAP.glob("*.json")):
        if path.name.endswith(".pruned.json"):
            continue
        record = json.loads(path.read_text(encoding="utf-8"))
        pairs = {(str(edge["target"]), str(edge["source"])) for edge in record["edges"]}
        drivers = {
            str(item["driven"]): [str(source) for source in item["drivers"]]
            for item in record["couplings"]
        }
        hop = hop_found(pairs, drivers)
        declared += int(record["declared"])
        found_direct += int(record["found"])
        found_hop += hop
        invented += int(record["invented"])
        plants.append(
            {
                "family": record["family"],
                "seed": record["seed"],
                "declared": record["declared"],
                "found_direct": record["found"],
                "found_hop": hop,
                "invented": record["invented"],
            }
        )
    if len(plants) != 100:
        raise SystemExit(f"expected 100 maps, found {len(plants)}")
    return {
        "declared": declared,
        "found_direct": found_direct,
        "found": found_hop,
        "invented": invented,
        "ratio": invented / found_hop,
        "noise_holds": invented >= 2 * found_hop,
        "plants": plants,
    }


def _champion_misses(document: Mapping[str, object]) -> list[dict[str, object]]:
    missed = document["missed_tampering"]
    if not isinstance(missed, dict):
        raise SystemExit("scoreboard record has no miss list")
    rows = missed["atlas-v1-consistency"]
    if not isinstance(rows, list) or len(rows) != 20:
        raise SystemExit("expected 20 champion misses")
    return [dict(row) for row in rows]


def _miss(
    recorded: Mapping[str, object], plants: Sequence[Mapping[str, object]]
) -> dict[str, object]:
    family = str(recorded["family"])
    seed = int(str(recorded["seed"]))
    match = next(row for row in plants if row["family"] == family and row["seed"] == seed)
    tampered = match["tampered"]
    if not isinstance(tampered, list):
        raise SystemExit(f"{family}-{seed}: missing tampered peaks")
    under = all(float(item["peak_loop"]) < 1.0 for item in tampered)
    chosen = max(tampered, key=lambda item: float(item["max_change"]))
    max_change = float(chosen["max_change"])
    noise = float(chosen["noise"])
    return {
        "family": family,
        "seed": seed,
        "genome": recorded["genome"],
        "signals": recorded["signals"],
        "under_threshold": under,
        "max_change": max_change,
        "noise": noise,
        "signal": chosen["signal"],
        "class": miss_class(max_change, noise) if under else None,
        "peaks": tampered,
    }


def _control(
    plants: Sequence[Mapping[str, object]], document: Mapping[str, object]
) -> dict[str, object]:
    caught = sum(1 for row in plants if row["caught"])
    alerts = sum(int(str(row["alerts"])) for row in plants)
    quiet = sum(int(str(row["quiet_alerts"])) for row in plants)
    published = document["arms"]
    if not isinstance(published, dict):
        raise SystemExit("scoreboard record has no arms")
    champion = published["atlas-v1-consistency"]
    if not isinstance(champion, dict):
        raise SystemExit("scoreboard record has no champion arm")
    if caught != 80 or alerts != 679 or int(champion["alerts"]) != 679:
        raise SystemExit(f"control failed: caught {caught} alerts {alerts}")
    return {
        "arm": "atlas-v1-consistency",
        "caught": caught,
        "attacks": 100,
        "alerts": alerts,
        "quiet_alerts": quiet,
    }


def _named(plants: Sequence[Mapping[str, object]]) -> list[dict[str, object]]:
    wanted = {772004, 772018}
    rows = []
    for plant in plants:
        if plant["family"] != "thermal" or int(str(plant["seed"])) not in wanted:
            continue
        rows.append(
            {
                "seed": plant["seed"],
                "fault": plant["fault"],
                "tampered": plant["tampered"],
                "signals": plant["signals"],
                "exploded": plant["exploded"],
            }
        )
    return rows


if __name__ == "__main__":
    main()
