"""Process-fault genomes: the plant itself changes, and the sensors report it.

An instrument fault rewrites a reported value. A process fault changes the
physics. Pump wear delivers less flow for the same command. A stuck actuator
stops following its command. A leak takes mass out of the balance. Fouling
cuts the heat a heater or jacket can move. Each genome carries a start and
an end.

These are not attacks. The true state moves, and the instruments report that
moved state through the ordinary noise model.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Final

__all__ = [
    "FAMILY_KINDS",
    "ProcessFault",
    "ProcessFaultKind",
    "choose_kind",
    "supported_kinds",
]


class ProcessFaultKind(StrEnum):
    """The four ways the process itself can break."""

    PUMP_WEAR = "pump_wear"
    VALVE_STICKING = "valve_sticking"
    LEAK = "leak"
    HX_FOULING = "hx_fouling"


FAMILY_KINDS: Final[Mapping[str, tuple[ProcessFaultKind, ...]]] = {
    "level_flow": (
        ProcessFaultKind.PUMP_WEAR,
        ProcessFaultKind.VALVE_STICKING,
        ProcessFaultKind.LEAK,
    ),
    "thermal": (ProcessFaultKind.VALVE_STICKING, ProcessFaultKind.HX_FOULING),
    "power": (ProcessFaultKind.PUMP_WEAR, ProcessFaultKind.VALVE_STICKING),
    "batch_mix": (
        ProcessFaultKind.VALVE_STICKING,
        ProcessFaultKind.LEAK,
        ProcessFaultKind.HX_FOULING,
    ),
    "hybrid": (
        ProcessFaultKind.PUMP_WEAR,
        ProcessFaultKind.VALVE_STICKING,
        ProcessFaultKind.LEAK,
        ProcessFaultKind.HX_FOULING,
    ),
}


@dataclass(frozen=True)
class ProcessFault:
    """One process fault, labelled with the window it occupies.

    Attributes:
        kind: Which genome.
        started_at: When the fault began, UTC.
        ended_at: When it ended, UTC.
        target: The actuator, tank or vessel the fault sits on.
        severity: How hard the fault hits, from 0 to 1. Wear, leak and
            fouling use it as a fraction. Sticking ignores it and holds.
    """

    kind: ProcessFaultKind
    started_at: datetime
    ended_at: datetime
    target: str
    severity: float = 0.4

    def __post_init__(self) -> None:
        """Refuse a window or a severity the genome cannot apply."""
        if self.ended_at < self.started_at:
            raise ValueError("a process fault cannot end before it starts")
        if not self.target:
            raise ValueError("a process fault needs a target")
        if not 0.0 < self.severity <= 1.0:
            raise ValueError("severity must be in (0, 1]")

    def contains(self, clock: datetime) -> bool:
        """Return whether ``clock`` falls inside the fault, both ends included."""
        return self.started_at <= clock <= self.ended_at


def supported_kinds(family: str) -> tuple[ProcessFaultKind, ...]:
    """Return the genomes this family can physically take."""
    try:
        return FAMILY_KINDS[family]
    except KeyError as error:
        raise ValueError(f"no process-fault map for family {family!r}") from error


def choose_kind(family: str, seed: int) -> ProcessFaultKind:
    """Pick one supported genome from the seed, so the choice is stable."""
    kinds = supported_kinds(family)
    return kinds[seed % len(kinds)]


def active_faults(faults: Sequence[ProcessFault], clock: datetime) -> tuple[ProcessFault, ...]:
    """Return the faults in force at ``clock``."""
    return tuple(fault for fault in faults if fault.contains(clock))


def wear_factor(faults: Sequence[ProcessFault], clock: datetime, target: str) -> float:
    """Return the delivery multiplier for ``target``. 1 means no wear."""
    factor = 1.0
    for fault in active_faults(faults, clock):
        if fault.kind is ProcessFaultKind.PUMP_WEAR and fault.target == target:
            factor *= 1.0 - fault.severity
    return factor


def leak_share(faults: Sequence[ProcessFault], clock: datetime, target: str) -> float:
    """Return the leak fraction of capacity leaving ``target``. 0 means no leak."""
    share = 0.0
    for fault in active_faults(faults, clock):
        if fault.kind is ProcessFaultKind.LEAK and fault.target == target:
            share += fault.severity
    return share


def heat_factor(faults: Sequence[ProcessFault], clock: datetime, target: str) -> float:
    """Return the heat-transfer multiplier for ``target``. 1 means clean."""
    factor = 1.0
    for fault in active_faults(faults, clock):
        if fault.kind is ProcessFaultKind.HX_FOULING and fault.target == target:
            factor *= 1.0 - fault.severity
    return factor


def stick_targets(faults: Sequence[ProcessFault], clock: datetime) -> tuple[str, ...]:
    """Return the actuators that are stuck at ``clock``."""
    return tuple(
        fault.target
        for fault in active_faults(faults, clock)
        if fault.kind is ProcessFaultKind.VALVE_STICKING
    )
