#!/usr/bin/env python3
"""Score the champion and the conditioned arm on one half of the practice split.

Rebuilds the 17 December scoreboard plants. Does not modify the champion.
FIT is for choosing the conditioned floor. CHECK is scored once.

Usage::

    uv run python scripts/score_conditioned.py fit
    uv run python scripts/score_conditioned.py check
"""

from __future__ import annotations

import json
import sys
from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta
from pathlib import Path

import numpy
from numpy.typing import NDArray

from phos.atlas.conditioned import RESULT_NAME, fit_conditioned
from phos.atlas.consistency import (
    ConsistencyModel,
    TrainFile,
    budget_alerts,
    events,
    feature_scores,
    fit,
)
from phos.atlas.consistency_windows import windows_for_period
from phos.breaker.tamper import TamperKind, apply_tamper
from phos.scoreboard import (
    _FAULTS,
    LabelledEvent,
    _fault_plan,
    _genome,
    _reports,
    catch_counts,
    label_run,
)
from phos.synth.families import get_family
from phos.synth.plant import RunSpec
from phos.synth.templates import build_from_spec
from phos.synth.validity import Thresholds, draw_valid

_ROOT = Path(__file__).resolve().parents[1]
_SCORE = _ROOT / "eval_runs" / "scoreboard" / "2026-12-17.json"
_SPLIT = _ROOT / "experiments" / "2026-12-20-diagnosis" / "split.json"
_OUT = _ROOT / "experiments" / "2026-12-20-diagnosis"
_CHAMPION = "atlas-v1-consistency"

_Float = NDArray[numpy.float64]


def main() -> None:
    """Score one split half and write the arm table."""
    if len(sys.argv) != 2 or sys.argv[1] not in {"fit", "check"}:
        raise SystemExit("usage: score_conditioned.py fit|check")
    half = sys.argv[1]
    split = json.loads(_SPLIT.read_text(encoding="utf-8"))
    seeds = {int(seed) for seed in split[half]}
    document = json.loads(_SCORE.read_text(encoding="utf-8"))
    rows = [row for row in document["plants"] if int(row["seed"]) in seeds]
    if len(rows) != 50:
        raise SystemExit(f"{half}: expected 50 plants, found {len(rows)}")
    plants = [_one(row) for row in rows]
    report = {
        "half": half,
        "champion": _totals(plants, "champion"),
        "conditioned": _totals(plants, "conditioned"),
        "plants": plants,
    }
    path = _OUT / f"score-{half}.json"
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(path)
    print(half, "champion", report["champion"])
    print(half, "conditioned", report["conditioned"])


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
    columns = {signal.key: index for index, signal in enumerate(drawn.spec.signals)}
    plan = _fault_plan(run_spec, drawn.spec)
    genome, tamper_at = _genome(drawn.spec.signals, raw, times, TamperKind(genome_name), plan)
    if genome is None or tamper_at is None:
        raise SystemExit(f"{family}-{seed}: the rebuild produced no tamper window")
    scored = apply_tamper(raw, columns, genome)
    windows = windows_for_period(interval)
    files = [TrainFile(values=train, attack=numpy.zeros(train.shape[0], dtype=bool))]
    labelled = label_run(normal=(), faults=(), tampering=tamper_at)
    spread = train.std(axis=0)
    return {
        "family": family,
        "seed": seed,
        "champion": _row(labelled, _alerts(fit(files, windows), scored, times)),
        "conditioned": _row(labelled, _alerts(fit_conditioned(files, windows), scored, times)),
        "train_std_min_moving": float(min(std for std in spread if float(std) >= 1e-6)),
        "train_std_max_still": float(
            max((float(std) for std in spread if float(std) < 1e-6), default=0.0)
        ),
    }


def _alerts(
    model: ConsistencyModel,
    scored: _Float,
    times: tuple[datetime, ...],
) -> tuple[datetime, ...]:
    found = events(feature_scores(model, scored), windows=model.windows)
    clock = numpy.array([instant.timestamp() for instant in times], dtype=numpy.float64)
    rows, _cols, _scores = budget_alerts(found, clock, model.windows)
    return tuple(times[row] for row in rows)


def _row(labelled: Sequence[LabelledEvent], alerts: Sequence[datetime]) -> dict[str, object]:
    caught = catch_counts(labelled, alerts)["tampering"]["caught"] == 1
    quiet = sum(1 for instant in alerts if not labelled[-1].contains(instant))
    return {"caught": caught, "alerts": len(alerts), "quiet_alerts": quiet}


def _totals(plants: Sequence[Mapping[str, object]], arm: str) -> dict[str, int | str]:
    caught = 0
    alerts = 0
    quiet = 0
    for plant in plants:
        row = plant[arm]
        if not isinstance(row, dict):
            raise SystemExit("missing arm row")
        caught += int(row["caught"])
        alerts += int(row["alerts"])
        quiet += int(row["quiet_alerts"])
    return {
        "arm": _CHAMPION if arm == "champion" else RESULT_NAME,
        "caught": caught,
        "attacks": len(plants),
        "alerts": alerts,
        "quiet_alerts": quiet,
    }


if __name__ == "__main__":
    main()
