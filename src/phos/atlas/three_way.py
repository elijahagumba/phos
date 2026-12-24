"""Label a caught conditioned event as fault, tampering or routine.

The kept alerts stay the ``conditioned`` alerts. This module only names each
caught event. Learned links use the 18 December map cutoff. The intercept and
a signal's own lag are not links. ``PlantSpec.couplings`` is not read.

``consistency.py`` is not modified. Result name: ``conditioned-three-way``.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Final

import numpy
from numpy.typing import NDArray

from phos.atlas.consistency import THRESHOLD, ConsistencyModel
from phos.relationship import kept_edges

__all__ = [
    "BASELINE_NAME",
    "RESULT_NAME",
    "CaughtEvent",
    "Label",
    "RuleParams",
    "baseline_label",
    "label_rules",
    "learned_links",
    "rule_evidence",
    "true_class",
]

RESULT_NAME: Final = "conditioned-three-way"
BASELINE_NAME: Final = "one-signal-baseline"
_KINDS: Final = ("fault", "tampering", "routine")

_Float = NDArray[numpy.float64]
_Float32 = NDArray[numpy.float32]


@dataclass(frozen=True)
class RuleParams:
    """Thresholds chosen on FIT. Frozen before CHECK is scored."""

    slack: int
    freeze_ratio: float
    train_floor: float
    replay_gap: float


@dataclass(frozen=True)
class Label:
    """One three-way name and the evidence sentence that produced it."""

    kind: str
    sentence: str


@dataclass(frozen=True)
class CaughtEvent:
    """One kept alert that fell inside a labelled window, plus labeller inputs."""

    family: str
    seed: int
    alert_at: datetime
    start: int
    end: int
    members: tuple[int, ...]
    names: tuple[str, ...]
    links: tuple[tuple[int, int, int], ...]
    loop: _Float32
    values: _Float
    residual: _Float
    train: _Float
    train_residual: _Float
    schedule: tuple[tuple[datetime, datetime, tuple[str, ...]], ...]
    times: tuple[datetime, ...]


def learned_links(
    names: Sequence[str], model: ConsistencyModel
) -> tuple[tuple[int, int, int], ...]:
    """Return kept directed links as ``(source, target, lag)`` column indices."""
    index = {name: column for column, name in enumerate(names)}
    edges = kept_edges(names, [int(item) for item in model.live], model.windows.lags, model.weights)
    found: list[tuple[int, int, int]] = []
    for edge in edges:
        if edge.source not in index or edge.target not in index:
            continue
        found.append((index[edge.source], index[edge.target], int(edge.lag)))
    return tuple(found)


def baseline_label(members: Sequence[int]) -> Label:
    """One distinct member signal is tampering. Two or more is fault."""
    count = len({int(column) for column in members})
    if count <= 1:
        return Label(
            "tampering", f"The alert sits on {count} signal, so the baseline says tampering."
        )
    return Label("fault", f"The alert sits on {count} signals, so the baseline says fault.")


def true_class(
    instant: datetime,
    tamper: tuple[datetime, datetime] | None,
    faults: Sequence[tuple[datetime, datetime]],
    routine: Sequence[tuple[datetime, datetime]],
) -> str | None:
    """Score class. Tampering wins an overlap. Not a labeller input."""
    if tamper is not None and tamper[0] <= instant <= tamper[1]:
        return "tampering"
    if any(start <= instant <= end for start, end in faults):
        return "fault"
    if any(start <= instant <= end for start, end in routine):
        return "routine"
    return None


def label_rules(event: CaughtEvent, params: RuleParams) -> Label:
    """Apply the declared tests in order. Unexplained events are tampering."""
    departing = _departing(event)
    tamper = _tampering(event, params, departing)
    if tamper is not None:
        return tamper
    routine = _routine(event, departing)
    if routine is not None:
        return routine
    fault = _fault(event, params, departing)
    if fault is not None:
        return fault
    return Label("tampering", "No rule matched, so the event is labelled tampering.")


def rule_evidence(event: CaughtEvent, params: RuleParams) -> tuple[float, ...]:
    """Numeric evidence the rules may use. True class is not included."""
    departing = _departing(event)
    outgoing = _outgoing(event)
    contradictions = 0
    freezes = 0
    replays = 0
    change_ratios: list[float] = []
    ac_train_gaps: list[float] = []
    ac_neighbour_gaps: list[float] = []
    last = min(event.end, event.loop.shape[0] - 1)
    peak = 0.0
    for column, began in departing.items():
        peak = max(peak, float(event.loop[event.start : last + 1, column].max()))
        neighbours = outgoing.get(column, [])
        travelled = False
        for target, lag in neighbours:
            stop = min(last, began + lag + params.slack)
            if stop >= began and bool((event.loop[began : stop + 1, target] >= THRESHOLD).any()):
                travelled = True
                break
        if not travelled:
            contradictions += 1
        event_change = _median_change(event.values, event.start, event.end, column)
        train_change = _median_change(event.train, 0, event.train.shape[0] - 1, column)
        change_ratios.append(event_change / max(train_change, 1e-12))
        if train_change > params.train_floor and event_change <= params.freeze_ratio * max(
            train_change, 1e-12
        ):
            freezes += 1
        event_ac = _lag1(event.residual[event.start : event.end + 1, column])
        train_ac = _lag1(event.train_residual[:, column])
        ac_train_gaps.append(abs(event_ac - train_ac))
        neighbour_acs = [
            _lag1(event.residual[event.start : event.end + 1, target])
            for target, _lag in neighbours
        ]
        if neighbour_acs:
            neighbour_ac = float(numpy.mean(neighbour_acs))
            ac_neighbour_gaps.append(abs(event_ac - neighbour_ac))
            if abs(event_ac - neighbour_ac) > params.replay_gap and abs(event_ac - train_ac) > (
                params.replay_gap
            ):
                replays += 1
    scheduled = 0.0
    for start, end, _writes in event.schedule:
        if start <= event.alert_at <= end:
            scheduled = 1.0
            break
    propagated = 1.0 if _fault(event, params, departing) is not None else 0.0
    routine = 1.0 if _routine(event, departing) is not None else 0.0
    return (
        float(len(set(event.members))),
        float(len(departing)),
        float(contradictions),
        float(freezes),
        float(replays),
        propagated,
        routine,
        scheduled,
        peak,
        float(numpy.min(change_ratios)) if change_ratios else 0.0,
        float(numpy.max(ac_train_gaps)) if ac_train_gaps else 0.0,
        float(numpy.max(ac_neighbour_gaps)) if ac_neighbour_gaps else 0.0,
    )


def _departing(event: CaughtEvent) -> dict[int, int]:
    first: dict[int, int] = {}
    end = min(event.end, event.loop.shape[0] - 1)
    for column in range(event.loop.shape[1]):
        hits = numpy.flatnonzero(event.loop[: end + 1, column] >= THRESHOLD)
        if hits.size and bool((event.loop[event.start : end + 1, column] >= THRESHOLD).any()):
            first[column] = int(hits[0])
    return first


def _outgoing(event: CaughtEvent) -> dict[int, list[tuple[int, int]]]:
    out: dict[int, list[tuple[int, int]]] = {}
    for source, target, lag in event.links:
        out.setdefault(source, []).append((target, lag))
    return out


def _median_change(values: _Float, start: int, end: int, column: int) -> float:
    sliver = values[max(start, 0) : end + 1, column]
    if sliver.size < 2:
        return 0.0
    return float(numpy.median(numpy.abs(numpy.diff(sliver))))


def _lag1(series: _Float) -> float:
    finite = series[numpy.isfinite(series)]
    if finite.size < 3:
        return 0.0
    left = finite[:-1]
    right = finite[1:]
    if float(left.std()) < 1e-12 or float(right.std()) < 1e-12:
        return 1.0 if bool(numpy.allclose(left, right)) else 0.0
    return float(numpy.corrcoef(left, right)[0, 1])


def _name(event: CaughtEvent, column: int) -> str:
    if 0 <= column < len(event.names):
        return event.names[column]
    return str(column)


def _tampering(
    event: CaughtEvent, params: RuleParams, departing: Mapping[int, int]
) -> Label | None:
    outgoing = _outgoing(event)
    for column, began in departing.items():
        neighbours = outgoing.get(column, [])
        travelled = False
        last = min(event.end, event.loop.shape[0] - 1)
        for target, lag in neighbours:
            stop = min(last, began + lag + params.slack)
            if stop < began:
                continue
            if bool((event.loop[began : stop + 1, target] >= THRESHOLD).any()):
                travelled = True
                break
        if not travelled:
            return Label(
                "tampering",
                f"{_name(event, column)} departed and no learned neighbour followed "
                f"within the learned lag plus {params.slack} samples.",
            )
        event_change = _median_change(event.values, event.start, event.end, column)
        train_change = _median_change(event.train, 0, event.train.shape[0] - 1, column)
        if train_change > params.train_floor and event_change <= params.freeze_ratio * max(
            train_change, 1e-12
        ):
            return Label(
                "tampering",
                f"{_name(event, column)} has almost no sample-to-sample change "
                f"({event_change:.4g} against training {train_change:.4g}).",
            )
        event_ac = _lag1(event.residual[event.start : event.end + 1, column])
        train_ac = _lag1(event.train_residual[:, column])
        neighbour_acs = [
            _lag1(event.residual[event.start : event.end + 1, target])
            for target, _lag in neighbours
        ]
        if neighbour_acs:
            neighbour_ac = float(numpy.mean(neighbour_acs))
            if abs(event_ac - neighbour_ac) > params.replay_gap and abs(event_ac - train_ac) > (
                params.replay_gap
            ):
                return Label(
                    "tampering",
                    f"{_name(event, column)} residual autocorrelation {event_ac:.2f} "
                    f"no longer matches its neighbours ({neighbour_ac:.2f}) or training "
                    f"({train_ac:.2f}).",
                )
    return None


def _routine(event: CaughtEvent, departing: Mapping[int, int]) -> Label | None:
    keys = dict(enumerate(event.names))
    allowed_from = {name: index for index, name in keys.items()}
    outgoing = _outgoing(event)
    for start, end, writes in event.schedule:
        if not (start <= event.alert_at <= end):
            continue
        allowed = set()
        for written in writes:
            column = allowed_from.get(written)
            if column is None:
                continue
            allowed.add(column)
            for target, _lag in outgoing.get(column, []):
                allowed.add(target)
        if departing and all(column in allowed for column in departing):
            written = ", ".join(writes) if writes else "no named signal"
            return Label(
                "routine",
                f"The alert falls in a scheduled operation that wrote {written}, "
                "and every departing signal is that write or a learned neighbour of it.",
            )
    return None


def _fault(event: CaughtEvent, params: RuleParams, departing: Mapping[int, int]) -> Label | None:
    if not departing:
        return None
    first_col = min(departing, key=lambda column: (departing[column], column))
    began = departing[first_col]
    for source, target, lag in event.links:
        if source != first_col:
            continue
        arrived = departing.get(target)
        if arrived is None:
            continue
        if began < arrived <= began + lag + params.slack:
            return Label(
                "fault",
                f"{_name(event, first_col)} departed first, then {_name(event, target)} "
                f"followed along a learned link at lag {lag}.",
            )
    return None
