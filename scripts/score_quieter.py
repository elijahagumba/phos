#!/usr/bin/env python3
"""Score quieter arms on the best c0 arm, FIT first, CHECK once.

Rebuilds the 17 December scoreboard plants. Does not modify the champion.
Persistence length, merge window, and whether to treat a declared operation
as context are chosen on FIT. CHECK is scored once.

Usage::

    uv run python scripts/score_quieter.py fit
    uv run python scripts/score_quieter.py check
"""

from __future__ import annotations

import json
import sys
from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta
from pathlib import Path
from typing import Final

import numpy
from numpy.typing import NDArray

from phos.atlas.conditioned import RESULT_NAME, fit_conditioned
from phos.atlas.consistency import (
    SHIFT_SECONDS,
    ConsistencyModel,
    TrainFile,
    budget_alerts,
    events,
    feature_scores,
)
from phos.atlas.consistency_windows import windows_for_period
from phos.atlas.quieter import context_keep, merge_keep, persist_samples, persist_scores
from phos.breaker.tamper import TamperKind, apply_tamper
from phos.scoreboard import (
    _FAULTS,
    LabelledEvent,
    _fault_events,
    _fault_plan,
    _genome,
    _normal_events,
    _open_time,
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
_OUT = _ROOT / "experiments" / "2026-12-21-quieter"
_BASE: Final = RESULT_NAME
_PERSIST_SECONDS: Final = (30, 60, 120, 300, 600)
_MERGE_SECONDS: Final = (30, 60, 120, 300, 600)
_FIT_FALSE: Final = 0.5
_FIT_RATIO: Final = 0.5
_FIT_LOST: Final = 2
_CONTROL_FIT: Final = {"caught": 40, "alerts": 350, "quiet_alerts": 224}
_CONTROL_CHECK: Final = {"caught": 43, "alerts": 350, "quiet_alerts": 222}

_Float = NDArray[numpy.float64]
_Float32 = NDArray[numpy.float32]


def _count(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise SystemExit(f"expected an integer, got {value!r}")
    return value


def _number(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise SystemExit(f"expected a number, got {value!r}")
    return float(value)


def _mapping(value: object) -> Mapping[str, object]:
    if not isinstance(value, dict):
        raise SystemExit("expected a mapping")
    return value


def main() -> None:
    """Score one split half."""
    if len(sys.argv) != 2 or sys.argv[1] not in {"fit", "check"}:
        raise SystemExit("usage: score_quieter.py fit|check")
    half = sys.argv[1]
    plants = [_rebuild(row) for row in _rows(half)]
    if half == "fit":
        report = _fit(plants)
    else:
        report = _check(plants)
    path = _OUT / f"score-{half}.json"
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(path)
    print(half, "base", report["base"])
    print(half, "chosen", report["chosen"])


def _rows(half: str) -> list[Mapping[str, object]]:
    split = json.loads(_SPLIT.read_text(encoding="utf-8"))
    seeds = {int(seed) for seed in split[half]}
    document = json.loads(_SCORE.read_text(encoding="utf-8"))
    rows = [row for row in document["plants"] if int(row["seed"]) in seeds]
    if len(rows) != 50:
        raise SystemExit(f"{half}: expected 50 plants, found {len(rows)}")
    return rows


def _rebuild(recorded: Mapping[str, object]) -> dict[str, object]:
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
    model = fit_conditioned(files, windows)
    labelled = label_run(
        normal=_normal_events(score_plant),
        faults=_fault_events(plan),
        tampering=tamper_at,
    )
    blocked = (*_fault_events(plan), tamper_at)
    normal_seconds, _clean = _open_time(times, interval, blocked)
    scores = feature_scores(model, scored)
    return {
        "family": family,
        "seed": seed,
        "interval": interval,
        "times": times,
        "scores": scores,
        "model": model,
        "labelled": labelled,
        "blocked": blocked,
        "normal_seconds": normal_seconds,
        "schedule": tuple((event.started_at, event.ended_at) for event in score_plant.events),
        "tamper": tamper_at,
    }


def _alerts(
    plant: Mapping[str, object],
    persist: int = 1,
    merge: int = 0,
    context: bool = False,
) -> tuple[datetime, ...]:
    scores = plant["scores"]
    model = plant["model"]
    times = plant["times"]
    if not isinstance(scores, numpy.ndarray) or not isinstance(model, ConsistencyModel):
        raise SystemExit("plant scores missing")
    if not isinstance(times, tuple):
        raise SystemExit("plant times missing")
    found = events(persist_scores(scores, persist), windows=model.windows)
    clock = numpy.array([instant.timestamp() for instant in times], dtype=numpy.float64)
    rows, _cols, strength = budget_alerts(found, clock, model.windows)
    keep = merge_keep(rows, strength, merge)
    rows = [rows[index] for index in keep]
    if context:
        schedule = plant["schedule"]
        if not isinstance(schedule, tuple):
            raise SystemExit("plant schedule missing")
        keep = context_keep(times, rows, schedule)
        rows = [rows[index] for index in keep]
    return tuple(times[row] for row in rows)


def _plant_row(plant: Mapping[str, object], alerts: Sequence[datetime]) -> dict[str, object]:
    labelled = plant["labelled"]
    blocked = plant["blocked"]
    tamper = plant["tamper"]
    if not isinstance(labelled, tuple) or not isinstance(blocked, tuple):
        raise SystemExit("plant labels missing")
    if not isinstance(tamper, tuple):
        raise SystemExit("plant tamper missing")
    events_labelled = tuple(item for item in labelled if isinstance(item, LabelledEvent))
    counts = catch_counts(events_labelled, alerts)
    quiet = sum(1 for instant in alerts if not (tamper[0] <= instant <= tamper[1]))
    false = sum(
        1
        for instant in alerts
        if not any(start <= instant <= end for start, end, _signals in blocked)
    )
    return {
        "caught": counts["tampering"]["caught"] == 1,
        "alerts": len(alerts),
        "quiet_alerts": quiet,
        "false_alerts": false,
        "scheduled_hits": counts["normal"]["caught"],
        "scheduled_events": counts["normal"]["of"],
        "normal_seconds": plant["normal_seconds"],
    }


def _score_arm(
    plants: Sequence[Mapping[str, object]],
    persist_seconds: int = 0,
    merge_seconds: int = 0,
    context: bool = False,
) -> dict[str, object]:
    rows = []
    for plant in plants:
        interval = _number(plant["interval"])
        persist = 1 if persist_seconds == 0 else persist_samples(persist_seconds, interval)
        merge = 0 if merge_seconds == 0 else persist_samples(merge_seconds, interval)
        row = _plant_row(plant, _alerts(plant, persist, merge, context))
        row["family"] = plant["family"]
        row["seed"] = plant["seed"]
        rows.append(row)
    return _totals(rows)


def _totals(rows: Sequence[Mapping[str, object]]) -> dict[str, object]:
    caught = sum(int(bool(row["caught"])) for row in rows)
    alerts = sum(_count(row["alerts"]) for row in rows)
    quiet = sum(_count(row["quiet_alerts"]) for row in rows)
    false = sum(_count(row["false_alerts"]) for row in rows)
    hits = sum(_count(row["scheduled_hits"]) for row in rows)
    events_n = sum(_count(row["scheduled_events"]) for row in rows)
    normal_shifts = sum(_number(row["normal_seconds"]) for row in rows) / SHIFT_SECONDS
    rate = None if normal_shifts <= 0 else false / normal_shifts
    return {
        "caught": caught,
        "attacks": len(rows),
        "alerts": alerts,
        "quiet_alerts": quiet,
        "false_alerts": false,
        "normal_shifts": normal_shifts,
        "false_alerts_per_normal_shift": rate,
        "scheduled_hits": hits,
        "scheduled_events": events_n,
        "plants": [
            {
                "family": row["family"],
                "seed": _count(row["seed"]),
                "caught": bool(row["caught"]),
                "alerts": _count(row["alerts"]),
                "quiet_alerts": _count(row["quiet_alerts"]),
                "false_alerts": _count(row["false_alerts"]),
                "scheduled_hits": _count(row["scheduled_hits"]),
            }
            for row in rows
        ],
    }


def _against(base: Mapping[str, object], arm: Mapping[str, object]) -> dict[str, object]:
    base_plants = base["plants"]
    arm_plants = arm["plants"]
    if not isinstance(base_plants, list) or not isinstance(arm_plants, list):
        raise SystemExit("plant rows missing")
    lost_plants = []
    for left_raw, right_raw in zip(base_plants, arm_plants, strict=True):
        left = _mapping(left_raw)
        right = _mapping(right_raw)
        if bool(left["caught"]) and not bool(right["caught"]):
            lost_plants.append({"family": left["family"], "seed": _count(left["seed"])})
    base_hits = _count(base["scheduled_hits"])
    ratio = None if base_hits == 0 else _count(arm["scheduled_hits"]) / base_hits
    return {
        "false_alerts_per_normal_shift": arm["false_alerts_per_normal_shift"],
        "scheduled_hit_ratio_vs_base": ratio,
        "tamper_windows_lost": len(lost_plants),
        "lost": lost_plants,
    }


def _meets(gate: Mapping[str, object]) -> bool:
    rate = gate["false_alerts_per_normal_shift"]
    ratio = gate["scheduled_hit_ratio_vs_base"]
    lost = _count(gate["tamper_windows_lost"])
    if not isinstance(rate, float) or not isinstance(ratio, float):
        return False
    return rate <= _FIT_FALSE and ratio <= _FIT_RATIO and lost <= _FIT_LOST


def _control_ok(base: Mapping[str, object], expect: Mapping[str, int]) -> bool:
    return (
        _count(base["caught"]) == expect["caught"]
        and _count(base["alerts"]) == expect["alerts"]
        and _count(base["quiet_alerts"]) == expect["quiet_alerts"]
    )


def _arm_name(persist: int, merge: int, context: bool) -> str:
    parts = [_BASE]
    if persist:
        parts.append(f"persist{persist}s")
    if merge:
        parts.append(f"merge{merge}s")
    if context:
        parts.append("context")
    return "-".join(parts) if len(parts) > 1 else _BASE


def _candidate(
    plants: Sequence[Mapping[str, object]],
    base: Mapping[str, object],
    persist: int,
    merge: int,
    context: bool,
) -> dict[str, object]:
    scored = _score_arm(plants, persist, merge, context)
    gate = _against(base, scored)
    return {
        "arm": _arm_name(persist, merge, context),
        "persist_seconds": persist,
        "merge_seconds": merge,
        "context": context,
        "score": {key: scored[key] for key in scored if key != "plants"},
        "gate": gate,
        "meets_fit_bars": _meets(gate),
        "plants": scored["plants"],
    }


def _gate(item: Mapping[str, object]) -> Mapping[str, object]:
    gate = item["gate"]
    if not isinstance(gate, dict):
        raise SystemExit("arm gate missing")
    return gate


def _pick(candidates: Sequence[Mapping[str, object]]) -> Mapping[str, object]:
    eligible = [
        item for item in candidates if _count(_gate(item)["tamper_windows_lost"]) <= _FIT_LOST
    ]
    pool = eligible or list(candidates)

    def key(item: Mapping[str, object]) -> tuple[float, float, int]:
        gate = _gate(item)
        ratio = gate["scheduled_hit_ratio_vs_base"]
        return (
            _number(gate["false_alerts_per_normal_shift"]),
            _number(ratio) if isinstance(ratio, float) else 1e9,
            _count(item["persist_seconds"])
            + _count(item["merge_seconds"])
            + int(bool(item["context"])),
        )

    return min(pool, key=key)


def _fit(plants: Sequence[Mapping[str, object]]) -> dict[str, object]:
    base = _score_arm(plants)
    if not _control_ok(base, _CONTROL_FIT):
        got = {key: base[key] for key in _CONTROL_FIT}
        raise SystemExit(f"control did not reproduce FIT: {got}")
    tried: list[dict[str, object]] = []
    chosen: Mapping[str, object] | None = None
    persist_arms = [_candidate(plants, base, seconds, 0, False) for seconds in _PERSIST_SECONDS]
    tried.extend(persist_arms)
    hit = next((item for item in persist_arms if bool(item["meets_fit_bars"])), None)
    best_persist = _count(_pick(persist_arms)["persist_seconds"])
    if hit is not None:
        chosen = hit
    else:
        merge_arms = [_candidate(plants, base, 0, seconds, False) for seconds in _MERGE_SECONDS]
        merge_on_persist = [
            _candidate(plants, base, best_persist, seconds, False) for seconds in _MERGE_SECONDS
        ]
        tried.extend(merge_arms)
        tried.extend(merge_on_persist)
        merged = [*merge_arms, *merge_on_persist]
        hit = next((item for item in merged if bool(item["meets_fit_bars"])), None)
        if hit is not None:
            chosen = hit
        else:
            context_arms = [
                _candidate(plants, base, 0, 0, True),
                _candidate(plants, base, best_persist, 0, True),
                _candidate(plants, base, 0, _count(_pick(merge_arms)["merge_seconds"]), True),
                _candidate(
                    plants,
                    base,
                    best_persist,
                    _count(_pick(merged)["merge_seconds"]),
                    True,
                ),
            ]
            tried.extend(context_arms)
            hit = next((item for item in context_arms if bool(item["meets_fit_bars"])), None)
            chosen = hit if hit is not None else _pick([*persist_arms, *merged, *context_arms])
    assert chosen is not None
    choice = {
        "arm": chosen["arm"],
        "persist_seconds": chosen["persist_seconds"],
        "merge_seconds": chosen["merge_seconds"],
        "context": chosen["context"],
        "met_fit_bars": chosen["meets_fit_bars"],
    }
    (_OUT / "choice.json").write_text(json.dumps(choice, indent=2) + "\n", encoding="utf-8")
    return {
        "half": "fit",
        "base": {key: base[key] for key in base if key != "plants"},
        "tried": [{key: item[key] for key in item if key != "plants"} for item in tried],
        "chosen": {key: chosen[key] for key in chosen if key != "plants"},
        "plants": [{"family": plant["family"], "seed": plant["seed"]} for plant in plants],
    }


def _check(plants: Sequence[Mapping[str, object]]) -> dict[str, object]:
    choice_path = _OUT / "choice.json"
    if not choice_path.exists():
        raise SystemExit("CHECK needs FIT choice.json")
    choice = json.loads(choice_path.read_text(encoding="utf-8"))
    base = _score_arm(plants)
    if not _control_ok(base, _CONTROL_CHECK):
        got = {key: base[key] for key in _CONTROL_CHECK}
        raise SystemExit(f"control did not reproduce CHECK: {got}")
    arm = _candidate(
        plants,
        base,
        int(choice["persist_seconds"]),
        int(choice["merge_seconds"]),
        bool(choice["context"]),
    )
    score = arm["score"]
    gate = arm["gate"]
    if not isinstance(score, dict) or not isinstance(gate, dict):
        raise SystemExit("CHECK arm is missing its score")
    artefact = {
        "arm": arm["arm"],
        "corpus": "practice-plants-check",
        "development_only": True,
        "caught": int(score["caught"]),
        "attacks": int(score["attacks"]),
        "alerts": int(score["alerts"]),
        "quiet_alerts": int(score["quiet_alerts"]),
        "false_alerts_per_normal_shift": float(gate["false_alerts_per_normal_shift"]),
        "scheduled_hit_ratio_vs_base": float(gate["scheduled_hit_ratio_vs_base"]),
        "tamper_windows_lost": int(gate["tamper_windows_lost"]),
    }
    (_OUT / "gate.json").write_text(json.dumps(artefact, indent=2) + "\n", encoding="utf-8")
    return {
        "half": "check",
        "base": {key: base[key] for key in base if key != "plants"},
        "base_against": _against(base, base),
        "chosen": {key: arm[key] for key in arm if key != "plants"},
        "choice": choice,
        "plants": arm["plants"],
        "base_plants": base["plants"],
    }


if __name__ == "__main__":
    main()
