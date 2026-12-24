"""The daily scoreboard on practice plants.

Two catch arms, one budget. The frozen champion is `atlas-v1-consistency`,
called and not modified. The other arm is a per-signal training range plus a
rate-of-change limit. Those two arms do not decide fault from tampering, so
their three-way accuracy is the string ``not available``. The report also
carries three-way accuracy and a confusion table for ``conditioned-three-way``.

The default run grows a practice list across every public family until each
tamper genome has 25 windows. The published development pool is not edited.
Realism sensor faults are on. One tamper genome is laid on afterwards.
"""

from __future__ import annotations

import json
import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from pathlib import Path
from typing import Final, TypedDict

import numpy
from numpy.typing import NDArray

from phos.atlas.consistency import (
    ALERTS_PER_SHIFT,
    SHIFT_SECONDS,
    TrainFile,
    budget_alerts,
    events,
    feature_scores,
    fit,
)
from phos.atlas.consistency_windows import windows_for_period
from phos.breaker.tamper import TamperGenome, TamperKind, apply_tamper, same_unit_pair
from phos.scoreboard_pool import candidate_seeds, choose_genome, empty_need, still_short
from phos.scoreboard_stats import NORMAL_COLUMN, arm_summary, missed_tampering
from phos.scoreboard_three_way import accuracy_of, confusion_of, plant_labels, safety_of
from phos.synth.families import get_family
from phos.synth.plant import Plant, RunSpec, SignalSpec
from phos.synth.plant_spec import PlantSpec
from phos.synth.realism import RealismPlan, RealismProfile, plan_realism
from phos.synth.templates import build_from_spec
from phos.synth.validity import Thresholds, ValidDraw, draw_valid

__all__ = [
    "CHAMPION",
    "CHECKER",
    "NOT_AVAILABLE",
    "EventKind",
    "LabelledEvent",
    "catch_counts",
    "development_seeds",
    "label_run",
    "run_scoreboard",
]

CHAMPION: Final = "atlas-v1-consistency"
CHECKER: Final = "range-rate"
NOT_AVAILABLE: Final = "not available"
HOURS: Final = 8.0
_POOL: Final = Path(__file__).resolve().parents[2] / "data" / "development-pool.json"
_KINDS: Final = ("normal", "fault", "tampering")
_GENOMES: Final = (
    TamperKind.FREEZE,
    TamperKind.REPLAY,
    TamperKind.SLOW_DRIFT,
    TamperKind.SWAP,
)
_FAULTS: Final = RealismProfile(sensor_faults=1)
_DRAW_CAP: Final = 160
_BOOTSTRAP_SEED: Final = 20261216

_Float = NDArray[numpy.float64]


class _ArmRow(TypedDict):
    caught: dict[str, dict[str, int]]
    alerts: int
    shifts: int


class EventKind(StrEnum):
    """The three labels the scoreboard asks an arm to tell apart."""

    NORMAL = "normal"
    FAULT = "fault"
    TAMPERING = "tampering"


@dataclass(frozen=True)
class LabelledEvent:
    """One labelled stretch of a practice plant.

    Attributes:
        kind: Normal operation, a realism fault, or tampering.
        start: First instant of the stretch, inclusive.
        end: Last instant of the stretch, inclusive.
        signals: The signals the stretch is about.
    """

    kind: EventKind
    start: datetime
    end: datetime
    signals: tuple[str, ...]

    def contains(self, instant: datetime) -> bool:
        """Return whether ``instant`` falls inside the stretch, both ends included."""
        return self.start <= instant <= self.end


def label_run(
    *,
    normal: Sequence[tuple[datetime, datetime, tuple[str, ...]]],
    faults: Sequence[tuple[datetime, datetime, tuple[str, ...]]],
    tampering: tuple[datetime, datetime, tuple[str, ...]] | None,
) -> tuple[LabelledEvent, ...]:
    """Label every event. Order is normal, then fault, then tampering."""
    labelled: list[LabelledEvent] = []
    for kind, rows in ((EventKind.NORMAL, normal), (EventKind.FAULT, faults)):
        labelled.extend(
            LabelledEvent(kind=kind, start=start, end=end, signals=signals)
            for start, end, signals in rows
        )
    if tampering is not None:
        start, end, signals = tampering
        labelled.append(
            LabelledEvent(kind=EventKind.TAMPERING, start=start, end=end, signals=signals)
        )
    return tuple(labelled)


def catch_counts(
    labelled: Sequence[LabelledEvent], alerts: Sequence[datetime]
) -> dict[str, dict[str, int]]:
    """Count events of each class that contain a kept alert.

    An event is caught when any alert instant falls inside it. An alert in a
    normal event is a catch of that normal event, which is a nuisance hit.
    """
    counts = {kind: {"caught": 0, "of": 0} for kind in _KINDS}
    for event in labelled:
        slot = counts[event.kind.value]
        slot["of"] += 1
        if any(event.contains(instant) for instant in alerts):
            slot["caught"] += 1
    return counts


def development_seeds(pool: Path = _POOL) -> tuple[tuple[str, int], ...]:
    """Return ``(family, seed)`` from the published development pool, in file order."""
    document = json.loads(pool.read_text(encoding="utf-8"))
    return tuple((str(item["family"]), int(item["seed"])) for item in document["entries"])


def run_scoreboard(
    *,
    seeds: Sequence[tuple[str, int]] | None = None,
    hours: float = HOURS,
) -> dict[str, object]:
    """Score both arms on the practice plants and return the report.

    Args:
        seeds: ``(family, seed)`` pairs. The grown practice list when omitted.
        hours: How long each plant is run. Eight hours is one shift.

    Returns:
        The scoreboard report. Catch arms keep ``three_way_accuracy`` as
        ``not available``. The ``three_way`` block holds the labelling arm.
    """
    jobs: list[tuple[str, int, TamperKind, ValidDraw | None]]
    shortfall: dict[str, int]
    if seeds is not None:
        jobs = [
            (family, seed, _GENOMES[index % len(_GENOMES)], None)
            for index, (family, seed) in enumerate(seeds)
        ]
        shortfall = {}
        draws = len(jobs)
    else:
        jobs, shortfall, draws = _practice_jobs()
    per_arm: dict[str, list[_ArmRow]] = {CHAMPION: [], CHECKER: []}
    plants: list[dict[str, object]] = []
    labelled_rows: list[tuple[str, str]] = []
    for family, seed, kind, drawn in jobs:
        plant_report, arm_rows = _one_plant(family, seed, hours, kind, drawn)
        plants.append(plant_report)
        extra = plant_report.get("three_way")
        if isinstance(extra, list):
            labelled_rows.extend((str(item[0]), str(item[1])) for item in extra)
        for name, row in arm_rows.items():
            per_arm[name].append(row)
    three_way = {
        "arm": "conditioned-three-way",
        "three_way_accuracy": accuracy_of(labelled_rows),
        "confusion": confusion_of(labelled_rows),
        "tampering_labelled_fault_or_routine": safety_of(labelled_rows),
        "caught_events": len(labelled_rows),
    }
    return {
        "hours": hours,
        "alerts_per_shift_budget": ALERTS_PER_SHIFT,
        "draws": draws,
        "quota_shortfall": shortfall,
        "normal_column": NORMAL_COLUMN,
        "plants": plants,
        "missed_tampering": missed_tampering(plants, (CHAMPION, CHECKER)),
        "three_way": three_way,
        "arms": {
            name: arm_summary(rows, plants, name, numpy.random.default_rng(_BOOTSTRAP_SEED))
            for name, rows in per_arm.items()
        },
    }


def _one_plant(
    family_id: str,
    seed: int,
    hours: float,
    kind: TamperKind,
    drawn: ValidDraw | None,
) -> tuple[dict[str, object], dict[str, _ArmRow]]:
    resolved = drawn if drawn is not None else draw_valid(get_family(family_id), seed)
    interval = float(resolved.spec.scan_period_seconds or 1.0)
    trial = Thresholds().run_spec(resolved.child_seed, interval)
    run_spec = RunSpec(
        seed=resolved.child_seed,
        start=trial.start,
        duration=timedelta(hours=hours),
        sample_interval=trial.sample_interval,
    )
    train, _unused_times = _reports(build_from_spec(resolved.spec, run_spec))
    score_plant = build_from_spec(resolved.spec, run_spec, realism=_FAULTS)
    raw, times = _reports(score_plant)
    keys = tuple(signal.key for signal in resolved.spec.signals)
    columns = {key: index for index, key in enumerate(keys)}
    plan = _fault_plan(run_spec, resolved.spec)
    genome, tamper_at = _genome(resolved.spec.signals, raw, times, kind, plan)
    scored = apply_tamper(raw, columns, genome) if genome is not None else raw
    labelled = label_run(
        normal=_normal_events(score_plant),
        faults=_fault_events(plan),
        tampering=tamper_at,
    )
    champion_alerts = _champion_alerts(train, scored, times, interval)
    checker_alerts = _checker_alerts(train, scored, times)
    shifts = _shifts(times)
    alerts = {CHAMPION: champion_alerts, CHECKER: checker_alerts}
    arm_rows = {name: _arm_row(labelled, rows, shifts) for name, rows in alerts.items()}
    blocked = _fault_events(plan)
    if tamper_at is not None:
        blocked = (*blocked, tamper_at)
    normal_seconds, clean_shifts = _open_time(times, interval, blocked)
    tamper_window = None if tamper_at is None else (tamper_at[0], tamper_at[1])
    three_way = plant_labels(
        train=train,
        scored=scored,
        times=times,
        names=keys,
        interval=interval,
        schedule=_normal_events(score_plant),
        tamper=tamper_window,
        faults=tuple((start, end) for start, end, _signals in _fault_events(plan)),
        routine=tuple((start, end) for start, end, _signals in _normal_events(score_plant)),
    )
    return {
        "family": family_id,
        "seed": seed,
        "genome": None if genome is None else genome.kind.value,
        "signals": None if genome is None else list(genome.signals),
        "normal_seconds": normal_seconds,
        "clean_shifts": clean_shifts,
        "flags": {name: _flags(labelled, rows, blocked) for name, rows in alerts.items()},
        "arms": {name: row["caught"] for name, row in arm_rows.items()},
        "three_way": three_way,
    }, arm_rows


def _fault_plan(run_spec: RunSpec, spec: PlantSpec) -> RealismPlan:
    """The fault plan the score plant draws. Same third seed child as `Plant`."""
    _noise, _setup, realism_seed = numpy.random.SeedSequence(run_spec.seed).spawn(3)
    spans = {signal.key: (signal.low, signal.high) for signal in spec.signals}
    return plan_realism(
        numpy.random.default_rng(realism_seed),
        run_spec.start,
        run_spec.duration,
        _FAULTS,
        spans,
    )


def _reports(plant: Plant) -> tuple[_Float, tuple[datetime, ...]]:
    keys = plant.description.signal_keys()
    rows: list[list[float]] = []
    times: list[datetime] = []
    for _ in range(plant.spec.n_steps):
        step = plant.step(None)
        times.append(step.timestamp)
        rows.append([float(step.report.values[key]) for key in keys])
    if not rows:
        raise ValueError("the practice run has no samples")
    return numpy.asarray(rows, dtype=numpy.float64), tuple(times)


def _genome(
    signals: Sequence[SignalSpec],
    values: _Float,
    times: tuple[datetime, ...],
    kind: TamperKind,
    plan: RealismPlan,
) -> tuple[TamperGenome | None, tuple[datetime, datetime, tuple[str, ...]] | None]:
    specs = list(signals)
    faulted = {fault.signal for fault in plan.faults}
    ordered = [signal.key for signal in specs if signal.key not in faulted]
    if not ordered:
        ordered = [signal.key for signal in specs]
    if not ordered:
        return None, None
    length = max(5, values.shape[0] // 8)
    start = values.shape[0] // 2
    if kind is TamperKind.REPLAY:
        start = max(start, length)
    end = min(values.shape[0], start + length)
    if end <= start:
        return None, None
    chosen = kind
    named: tuple[str, ...]
    if chosen is TamperKind.SWAP:
        pair = same_unit_pair([(signal.key, signal.unit) for signal in specs])
        if pair is None:
            chosen = TamperKind.FREEZE
            named = (ordered[0],)
        else:
            named = pair
    else:
        named = (ordered[0],)
    if chosen is TamperKind.REPLAY and start < end - start:
        return None, None
    offset = 0.0
    if chosen is TamperKind.SLOW_DRIFT:
        signal = next(item for item in specs if item.key == named[0])
        offset = 0.25 * (signal.high - signal.low)
    genome = TamperGenome(kind=chosen, signals=named, start=start, end=end, offset=offset)
    window = (times[start], times[end - 1], named)
    return genome, window


def _normal_events(plant: Plant) -> tuple[tuple[datetime, datetime, tuple[str, ...]], ...]:
    return tuple((event.started_at, event.ended_at, tuple(event.writes)) for event in plant.events)


def _fault_events(plan: RealismPlan) -> tuple[tuple[datetime, datetime, tuple[str, ...]], ...]:
    return tuple((fault.started_at, fault.ended_at, (fault.signal,)) for fault in plan.faults)


def _champion_alerts(
    train: _Float, scored: _Float, times: tuple[datetime, ...], interval: float
) -> tuple[datetime, ...]:
    windows = windows_for_period(interval)
    model = fit(
        [TrainFile(values=train, attack=numpy.zeros(train.shape[0], dtype=bool))],
        windows,
    )
    found = events(feature_scores(model, scored), windows=windows)
    clock = numpy.array([instant.timestamp() for instant in times], dtype=numpy.float64)
    rows, _columns, _scores = budget_alerts(found, clock, windows)
    return tuple(times[row] for row in rows)


def _checker_alerts(
    train: _Float, scored: _Float, times: tuple[datetime, ...]
) -> tuple[datetime, ...]:
    low = train.min(axis=0)
    high = train.max(axis=0)
    span = numpy.maximum(high - low, 1e-12)
    if train.shape[0] > 1:
        limit = numpy.maximum(numpy.abs(numpy.diff(train, axis=0)).max(axis=0), 1e-12)
    else:
        limit = numpy.full(train.shape[1], 1e-12)
    outside = numpy.maximum(low - scored, 0.0) + numpy.maximum(scored - high, 0.0)
    score = outside / span
    if scored.shape[0] > 1:
        jumped = numpy.abs(numpy.diff(scored, axis=0))
        rate = numpy.maximum(jumped - limit, 0.0) / limit
        score = score.copy()
        score[1:] = numpy.maximum(score[1:], rate)
    found: list[tuple[int, float]] = []
    for column in range(score.shape[1]):
        found.extend(_runs(score[:, column]))
    origin = times[0].timestamp()
    by_shift: dict[int, list[tuple[int, float]]] = {}
    for at, peak in found:
        shift = int((times[at].timestamp() - origin) // SHIFT_SECONDS)
        by_shift.setdefault(shift, []).append((at, peak))
    kept: list[datetime] = []
    for shift in sorted(by_shift):
        chosen = sorted(by_shift[shift], key=lambda item: -item[1])[:ALERTS_PER_SHIFT]
        kept.extend(times[at] for at, _peak in chosen)
    return tuple(kept)


def _runs(column: _Float) -> list[tuple[int, float]]:
    hot = column > 0.0
    if not bool(hot.any()):
        return []
    change = numpy.diff(hot.astype(numpy.int8))
    starts = numpy.flatnonzero(change == 1) + 1
    ends = numpy.flatnonzero(change == -1) + 1
    if bool(hot[0]):
        starts = numpy.concatenate((numpy.array([0]), starts))
    if bool(hot[-1]):
        ends = numpy.concatenate((ends, numpy.array([column.shape[0]])))
    found: list[tuple[int, float]] = []
    for start, end in zip(starts.tolist(), ends.tolist(), strict=True):
        segment = column[int(start) : int(end)]
        at = int(start) + int(segment.argmax())
        found.append((at, float(segment.max())))
    return found


def _shifts(times: tuple[datetime, ...]) -> int:
    span = times[-1].timestamp() - times[0].timestamp()
    return max(1, math.ceil(span / SHIFT_SECONDS))


def _arm_row(labelled: Sequence[LabelledEvent], alerts: Sequence[datetime], shifts: int) -> _ArmRow:
    return {"caught": catch_counts(labelled, alerts), "alerts": len(alerts), "shifts": shifts}


def _practice_jobs() -> tuple[
    list[tuple[str, int, TamperKind, ValidDraw | None]], dict[str, int], int
]:
    """Draw plants until each genome has 25 windows, or 160 draws are spent."""
    need = empty_need()
    jobs: list[tuple[str, int, TamperKind, ValidDraw | None]] = []
    draws = 0
    for family, seed in candidate_seeds():
        if not still_short(need) or draws >= _DRAW_CAP:
            break
        draws += 1
        drawn = draw_valid(get_family(family), seed)
        pair = same_unit_pair([(signal.key, signal.unit) for signal in drawn.spec.signals])
        kind = choose_genome(need, can_swap=pair is not None)
        if kind is None:
            continue
        need[kind] -= 1
        jobs.append((family, seed, kind, drawn))
    short = {kind.value: count for kind, count in need.items() if count}
    return jobs, short, draws


def _outside(
    instant: datetime, blocked: Sequence[tuple[datetime, datetime, tuple[str, ...]]]
) -> bool:
    return not any(start <= instant <= end for start, end, _signals in blocked)


def _open_time(
    times: tuple[datetime, ...],
    interval: float,
    blocked: Sequence[tuple[datetime, datetime, tuple[str, ...]]],
) -> tuple[float, int]:
    """Seconds outside fault and tamper windows, and how many shifts are fully clear."""
    origin = times[0].timestamp()
    dirty: set[int] = set()
    open_samples = 0
    for instant in times:
        if _outside(instant, blocked):
            open_samples += 1
            continue
        dirty.add(int((instant.timestamp() - origin) // SHIFT_SECONDS))
    return open_samples * interval, _shifts(times) - len(dirty)


def _flags(
    labelled: Sequence[LabelledEvent],
    alerts: Sequence[datetime],
    blocked: Sequence[tuple[datetime, datetime, tuple[str, ...]]],
) -> dict[str, object]:
    flags: dict[str, object] = {
        kind: [
            any(event.contains(instant) for instant in alerts)
            for event in labelled
            if event.kind.value == kind
        ]
        for kind in _KINDS
    }
    flags["false_alerts"] = sum(1 for instant in alerts if _outside(instant, blocked))
    return flags
