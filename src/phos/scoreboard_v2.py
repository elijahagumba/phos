"""Scoreboard v2 pool: four classes on the same FIT/CHECK split.

Each of the 100 practice seeds carries one class: process fault, instrument
fault, tampering, or normal. Process faults change the physics and the
sensors report the truth. Instrument faults rewrite a reported value.
Tampering rewrites a finished recording. Normal plants have neither.

The split is `experiments/2026-12-20-diagnosis/split.json`. FIT is odd
seeds. CHECK is even seeds. v1 scoreboard behaviour is not changed.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from pathlib import Path
from typing import Final

import numpy
from numpy.typing import NDArray

from phos.breaker.tamper import TamperGenome, TamperKind, apply_tamper, same_unit_pair
from phos.synth.families import get_family
from phos.synth.plant import Plant, RunSpec, SignalKind, SignalSpec
from phos.synth.plant_spec import PlantSpec
from phos.synth.process_fault import ProcessFault, ProcessFaultKind, supported_kinds
from phos.synth.realism import RealismPlan, RealismProfile, plan_realism
from phos.synth.templates import build_from_spec
from phos.synth.validity import Thresholds, ValidDraw, draw_valid

__all__ = [
    "HOURS",
    "ClassKind",
    "PoolEntry",
    "assigned_kind",
    "build_pool",
    "class_counts",
    "entry_for",
    "family_of",
    "load_pool",
    "load_split",
    "pool_document",
    "rebuild",
]

HOURS: Final = 8.0
_ROOT: Final = Path(__file__).resolve().parents[2]
_SPLIT: Final = _ROOT / "experiments" / "2026-12-20-diagnosis" / "split.json"
_FAMILY: Final[Mapping[int, str]] = {
    771: "level_flow",
    772: "thermal",
    773: "hybrid",
    774: "power",
    775: "batch_mix",
}
_FIT_ORDER: Final = (
    "process_fault",
    "instrument_fault",
    "tampering",
    "normal",
)
_CHECK_ORDER: Final = (
    "tampering",
    "normal",
    "process_fault",
    "instrument_fault",
)
_TAMPERS: Final = (
    TamperKind.FREEZE,
    TamperKind.REPLAY,
    TamperKind.SLOW_DRIFT,
    TamperKind.SWAP,
)
_FAULTS: Final = RealismProfile(sensor_faults=1)
_SEVERITY: Final = 0.5
_ROLE: Final[Mapping[ProcessFaultKind, Mapping[str, str]]] = {
    ProcessFaultKind.PUMP_WEAR: {
        "level_flow": "pump_speed",
        "hybrid": "pump_speed",
        "power": "fuel",
    },
    ProcessFaultKind.VALVE_STICKING: {
        "level_flow": "pump_speed",
        "hybrid": "pump_speed",
        "thermal": "duty",
        "power": "fuel",
        "batch_mix": "feed_valve",
    },
    ProcessFaultKind.LEAK: {
        "level_flow": "level",
        "hybrid": "level",
        "batch_mix": "charge",
    },
    ProcessFaultKind.HX_FOULING: {
        "thermal": "duty",
        "hybrid": "duty",
        "batch_mix": "duty",
    },
}

_Float = NDArray[numpy.float64]


class ClassKind(StrEnum):
    """The four labels a v2 plant carries."""

    PROCESS_FAULT = "process_fault"
    INSTRUMENT_FAULT = "instrument_fault"
    TAMPERING = "tampering"
    NORMAL = "normal"


@dataclass(frozen=True)
class PoolEntry:
    """One practice plant and the class it carries.

    Attributes:
        family: Public family name.
        seed: Master seed from the FIT/CHECK split.
        half: ``fit`` or ``check``.
        kind: Which of the four classes.
        genome: Process-fault or tamper genome, or ``None``.
        target: Signal or actuator the event sits on, or ``None``.
        started_at: Event start, or ``None`` for a normal plant.
        ended_at: Event end, or ``None`` for a normal plant.
        severity: Process-fault severity, or ``None``.
        signals: Signals the event is about.
    """

    family: str
    seed: int
    half: str
    kind: ClassKind
    genome: str | None
    target: str | None
    started_at: datetime | None
    ended_at: datetime | None
    severity: float | None
    signals: tuple[str, ...]

    def as_json(self) -> dict[str, object]:
        """Return a JSON-ready mapping."""
        return {
            "family": self.family,
            "seed": self.seed,
            "half": self.half,
            "kind": self.kind.value,
            "genome": self.genome,
            "target": self.target,
            "started_at": None if self.started_at is None else self.started_at.isoformat(),
            "ended_at": None if self.ended_at is None else self.ended_at.isoformat(),
            "severity": self.severity,
            "signals": list(self.signals),
        }


def family_of(seed: int) -> str:
    """Return the public family a split seed belongs to."""
    try:
        return _FAMILY[seed // 1000]
    except KeyError as error:
        raise ValueError(f"seed {seed} is not a practice-plant seed") from error


def load_split(path: Path = _SPLIT) -> dict[str, tuple[int, ...]]:
    """Return FIT and CHECK seeds from the diagnosis split."""
    document = json.loads(path.read_text(encoding="utf-8"))
    return {
        "fit": tuple(int(seed) for seed in document["fit"]),
        "check": tuple(int(seed) for seed in document["check"]),
    }


def assigned_kind(half: str, index: int) -> ClassKind:
    """Return the class for plant ``index`` on ``half``."""
    if half not in {"fit", "check"}:
        raise ValueError(f"half must be fit or check, got {half!r}")
    order = _FIT_ORDER if half == "fit" else _CHECK_ORDER
    return ClassKind(order[index % len(order)])


def class_counts(entries: Sequence[PoolEntry]) -> dict[str, int]:
    """Count plants of each class."""
    counts = {kind.value: 0 for kind in ClassKind}
    for entry in entries:
        counts[entry.kind.value] += 1
    return counts


def build_pool(*, hours: float = HOURS) -> tuple[PoolEntry, ...]:
    """Draw every split seed and assign one class to each plant."""
    split = load_split()
    entries: list[PoolEntry] = []
    tamper_index = 0
    for half in ("fit", "check"):
        for index, seed in enumerate(split[half]):
            kind = assigned_kind(half, index)
            drawn = draw_valid(get_family(family_of(seed)), seed)
            entry, used_tamper = entry_for(drawn, half, kind, hours, tamper_index)
            if used_tamper:
                tamper_index += 1
            entries.append(entry)
    return tuple(entries)


def entry_for(
    drawn: ValidDraw,
    half: str,
    kind: ClassKind,
    hours: float,
    tamper_index: int,
) -> tuple[PoolEntry, bool]:
    """Label one drawn plant. The flag is whether a tamper genome was used."""
    family = family_of(drawn.master_seed)
    run = _run_spec(drawn, hours)
    if kind is ClassKind.NORMAL:
        return (
            PoolEntry(
                family=family,
                seed=drawn.master_seed,
                half=half,
                kind=kind,
                genome=None,
                target=None,
                started_at=None,
                ended_at=None,
                severity=None,
                signals=(),
            ),
            False,
        )
    if kind is ClassKind.PROCESS_FAULT:
        fault = _process_fault(drawn.spec, family, drawn.master_seed, run)
        return (
            PoolEntry(
                family=family,
                seed=drawn.master_seed,
                half=half,
                kind=kind,
                genome=fault.kind.value,
                target=fault.target,
                started_at=fault.started_at,
                ended_at=fault.ended_at,
                severity=fault.severity,
                signals=(fault.target,),
            ),
            False,
        )
    if kind is ClassKind.INSTRUMENT_FAULT:
        plan = _fault_plan(run, drawn.spec)
        if not plan.faults:
            raise ValueError(f"{family}-{drawn.master_seed}: instrument fault plan is empty")
        sensor = plan.faults[0]
        return (
            PoolEntry(
                family=family,
                seed=drawn.master_seed,
                half=half,
                kind=kind,
                genome="sensor_fault",
                target=sensor.signal,
                started_at=sensor.started_at,
                ended_at=sensor.ended_at,
                severity=None,
                signals=(sensor.signal,),
            ),
            False,
        )
    genome, window = _tamper(drawn.spec, run, tamper_index)
    return (
        PoolEntry(
            family=family,
            seed=drawn.master_seed,
            half=half,
            kind=kind,
            genome=genome.kind.value,
            target=genome.signals[0],
            started_at=window[0],
            ended_at=window[1],
            severity=None,
            signals=genome.signals,
        ),
        True,
    )


def rebuild(
    entry: PoolEntry, *, hours: float = HOURS
) -> tuple[ValidDraw, _Float, _Float, tuple[datetime, ...]]:
    """Return the quiet train, the scored recording, and the scored times."""
    drawn = draw_valid(get_family(entry.family), entry.seed)
    run = _run_spec(drawn, hours)
    train, _times = _reports(build_from_spec(drawn.spec, run))
    if entry.kind is ClassKind.PROCESS_FAULT:
        fault = ProcessFault(
            kind=ProcessFaultKind(str(entry.genome)),
            started_at=_need_time(entry.started_at),
            ended_at=_need_time(entry.ended_at),
            target=str(entry.target),
            severity=float(entry.severity or _SEVERITY),
        )
        scored, times = _reports(build_from_spec(drawn.spec, run, process_faults=(fault,)))
        return drawn, train, scored, times
    if entry.kind is ClassKind.INSTRUMENT_FAULT:
        scored, times = _reports(build_from_spec(drawn.spec, run, realism=_FAULTS))
        return drawn, train, scored, times
    raw, times = _reports(build_from_spec(drawn.spec, run))
    if entry.kind is ClassKind.TAMPERING:
        keys = tuple(signal.key for signal in drawn.spec.signals)
        columns = {key: index for index, key in enumerate(keys)}
        start = times.index(_need_time(entry.started_at))
        end = times.index(_need_time(entry.ended_at)) + 1
        offset = 0.0
        if entry.genome == TamperKind.SLOW_DRIFT.value:
            signal = next(item for item in drawn.spec.signals if item.key == entry.signals[0])
            offset = 0.25 * (signal.high - signal.low)
        genome = TamperGenome(
            kind=TamperKind(str(entry.genome)),
            signals=entry.signals,
            start=start,
            end=end,
            offset=offset,
        )
        scored = apply_tamper(raw, columns, genome)
        return drawn, train, scored, times
    return drawn, train, raw, times


def load_pool(path: Path) -> tuple[PoolEntry, ...]:
    """Read a written v2 pool."""
    document = json.loads(path.read_text(encoding="utf-8"))
    plants = document["plants"]
    if not isinstance(plants, list):
        raise ValueError("pool plants missing")
    return tuple(_entry_from_json(item) for item in plants)


def pool_document(entries: Sequence[PoolEntry]) -> dict[str, object]:
    """Return the pool as a JSON document."""
    return {
        "name": "scoreboard-v2",
        "hours": HOURS,
        "split": "experiments/2026-12-20-diagnosis/split.json",
        "classes": [kind.value for kind in ClassKind],
        "counts": class_counts(entries),
        "plants": [entry.as_json() for entry in entries],
    }


def _run_spec(drawn: ValidDraw, hours: float) -> RunSpec:
    interval = float(drawn.spec.scan_period_seconds or 1.0)
    trial = Thresholds().run_spec(drawn.child_seed, interval)
    return RunSpec(
        seed=drawn.child_seed,
        start=trial.start,
        duration=timedelta(hours=hours),
        sample_interval=trial.sample_interval,
    )


def _window(run: RunSpec) -> tuple[datetime, datetime]:
    length = max(5, run.n_steps // 8)
    start = run.n_steps // 2
    end = min(run.n_steps, start + length)
    return run.instant(start), run.instant(end - 1)


def _process_fault(spec: PlantSpec, family: str, seed: int, run: RunSpec) -> ProcessFault:
    kinds = supported_kinds(family)
    kind = kinds[seed % len(kinds)]
    role = _ROLE[kind][family]
    target = spec.tags_with_role(role)[0]
    start, end = _window(run)
    return ProcessFault(
        kind=kind, started_at=start, ended_at=end, target=target, severity=_SEVERITY
    )


def _fault_plan(run: RunSpec, spec: PlantSpec) -> RealismPlan:
    _noise, _setup, realism_seed = numpy.random.SeedSequence(run.seed).spawn(3)
    spans = {signal.key: (signal.low, signal.high) for signal in spec.signals}
    return plan_realism(
        numpy.random.default_rng(realism_seed),
        run.start,
        run.duration,
        _FAULTS,
        spans,
    )


def _tamper(
    spec: PlantSpec,
    run: RunSpec,
    tamper_index: int,
    *,
    kind: TamperKind | None = None,
) -> tuple[TamperGenome, tuple[datetime, datetime, tuple[str, ...]]]:
    chosen = kind if kind is not None else _TAMPERS[tamper_index % len(_TAMPERS)]
    pair = same_unit_pair([(signal.key, signal.unit) for signal in spec.signals])
    if chosen is TamperKind.SWAP and pair is None:
        chosen = TamperKind.FREEZE
    named: tuple[str, ...]
    if chosen is TamperKind.SWAP and pair is not None:
        named = pair
    else:
        named = (_first_sensor(spec.signals),)
    length = max(5, run.n_steps // 8)
    start = run.n_steps // 2
    if chosen is TamperKind.REPLAY:
        start = max(start, length)
    end = min(run.n_steps, start + length)
    offset = 0.0
    if chosen is TamperKind.SLOW_DRIFT:
        signal = next(item for item in spec.signals if item.key == named[0])
        offset = 0.25 * (signal.high - signal.low)
    genome = TamperGenome(kind=chosen, signals=named, start=start, end=end, offset=offset)
    return genome, (run.instant(start), run.instant(end - 1), named)


def _first_sensor(signals: Sequence[SignalSpec]) -> str:
    for signal in signals:
        if signal.kind is SignalKind.SENSOR:
            return signal.key
    return signals[0].key


def _reports(plant: Plant) -> tuple[_Float, tuple[datetime, ...]]:
    keys = plant.description.signal_keys()
    rows: list[list[float]] = []
    times: list[datetime] = []
    for _ in range(plant.spec.n_steps):
        step = plant.step(None)
        times.append(step.timestamp)
        rows.append([float(step.report.values[key]) for key in keys])
    return numpy.asarray(rows, dtype=numpy.float64), tuple(times)


def _need_time(value: datetime | None) -> datetime:
    if value is None:
        raise ValueError("a labelled event needs a start and an end")
    return value


def _entry_from_json(item: object) -> PoolEntry:
    if not isinstance(item, dict):
        raise ValueError("pool plant is not a mapping")
    started = item.get("started_at")
    ended = item.get("ended_at")
    signals = item.get("signals") or []
    if not isinstance(signals, list):
        raise ValueError("pool signals missing")
    severity = item.get("severity")
    return PoolEntry(
        family=str(item["family"]),
        seed=int(item["seed"]),
        half=str(item["half"]),
        kind=ClassKind(str(item["kind"])),
        genome=None if item.get("genome") is None else str(item["genome"]),
        target=None if item.get("target") is None else str(item["target"]),
        started_at=None if started is None else datetime.fromisoformat(str(started)),
        ended_at=None if ended is None else datetime.fromisoformat(str(ended)),
        severity=None if severity is None else float(severity),
        signals=tuple(str(signal) for signal in signals),
    )
