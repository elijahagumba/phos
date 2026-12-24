"""Four tamper genomes the breaker can lay on a recording.

Freeze holds the last honest value. Replay repeats an earlier normal window.
Slow drift ramps an offset. Swap exchanges two signals. Each one rewrites the
reported samples in ``[start, end)`` and leaves every other sample alone.

These act on a finished recording. They do not step a plant, and they do not
import Atlas.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum

import numpy
from numpy.typing import NDArray

__all__ = ["TamperGenome", "TamperKind", "apply_tamper", "same_unit_pair"]

_Float = NDArray[numpy.float64]


class TamperKind(StrEnum):
    """The classic ways to falsify a reading without naming a protocol."""

    FREEZE = "freeze"
    REPLAY = "replay"
    SLOW_DRIFT = "slow_drift"
    SWAP = "swap"


@dataclass(frozen=True)
class TamperGenome:
    """One falsification of a finished recording.

    Attributes:
        kind: Which genome.
        signals: One signal, or two for a swap.
        start: First rewritten sample.
        end: First sample after the rewritten window.
        offset: The offset a slow drift reaches at ``end - 1``. Ignored otherwise.
    """

    kind: TamperKind
    signals: tuple[str, ...]
    start: int
    end: int
    offset: float = 0.0

    def __post_init__(self) -> None:
        """Refuse a window or a signal list the genome cannot apply."""
        if self.end <= self.start:
            raise ValueError("a tamper window must contain at least one sample")
        if self.start < 0:
            raise ValueError("a tamper cannot start before the recording")
        needed = 2 if self.kind is TamperKind.SWAP else 1
        if len(self.signals) != needed:
            raise ValueError(
                f"{self.kind.value} rewrites {needed} signal(s), got {len(self.signals)}"
            )
        if len(set(self.signals)) != len(self.signals):
            raise ValueError("a tamper cannot name the same signal twice")
        length = self.end - self.start
        if self.kind is TamperKind.REPLAY and self.start < length:
            raise ValueError("replay needs an earlier window of the same length")


def same_unit_pair(signals: Sequence[tuple[str, str]]) -> tuple[str, str] | None:
    """Return two signal keys that share an engineering unit, or ``None``.

    Args:
        signals: ``(key, unit)`` pairs, in any order.

    Returns:
        The alphabetically first pair that shares a unit. Units are tried in
        alphabetical order, so the choice does not depend on input order.
    """
    grouped: dict[str, list[str]] = {}
    for key, unit in signals:
        grouped.setdefault(unit, []).append(key)
    for unit in sorted(grouped):
        keys = sorted(set(grouped[unit]))
        if len(keys) >= 2:
            return (keys[0], keys[1])
    return None


def apply_tamper(
    values: _Float,
    columns: Mapping[str, int],
    genome: TamperGenome,
) -> _Float:
    """Return a copy of ``values`` with ``genome`` applied.

    Args:
        values: Rows by signals.
        columns: Signal key to column index.
        genome: What to rewrite, and where.

    Returns:
        A new array. ``values`` is not modified.

    Raises:
        ValueError: If the window runs past the recording, or a named signal
            is not a column.
    """
    if values.ndim != 2:
        raise ValueError("values must be rows by signals")
    if genome.end > values.shape[0]:
        raise ValueError("tamper window runs past the recording")
    out = numpy.array(values, dtype=numpy.float64, copy=True)
    index = [_column(columns, key) for key in genome.signals]
    start, end = genome.start, genome.end
    if genome.kind is TamperKind.FREEZE:
        held = out[start - 1, index[0]] if start else out[start, index[0]]
        out[start:end, index[0]] = held
    elif genome.kind is TamperKind.REPLAY:
        length = end - start
        out[start:end, index[0]] = out[start - length : start, index[0]]
    elif genome.kind is TamperKind.SLOW_DRIFT:
        ramp = numpy.linspace(0.0, genome.offset, end - start, dtype=numpy.float64)
        out[start:end, index[0]] = out[start:end, index[0]] + ramp
    else:
        left = out[start:end, index[0]].copy()
        out[start:end, index[0]] = out[start:end, index[1]]
        out[start:end, index[1]] = left
    return out


def _column(columns: Mapping[str, int], key: str) -> int:
    try:
        return columns[key]
    except KeyError as error:
        raise ValueError(f"tamper names {key!r}, which is not a column") from error
