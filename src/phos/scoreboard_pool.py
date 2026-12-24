"""Which practice plants the scoreboard runs, and which genome each one gets.

The published development pool stays at 14 seeds. This list continues that
numbering across the five public families until each genome has a full quota.
Sealed families are not asked for.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from typing import Final

from phos.breaker.tamper import TamperKind
from phos.synth.families import family_ids

__all__ = ["PER_GENOME", "candidate_seeds", "choose_genome"]

PER_GENOME: Final = 25
_ORDER: Final = (
    TamperKind.FREEZE,
    TamperKind.REPLAY,
    TamperKind.SLOW_DRIFT,
    TamperKind.SWAP,
)
_BASE: Final[Mapping[str, int]] = {
    "batch_mix": 775000,
    "hybrid": 773000,
    "level_flow": 771000,
    "power": 774000,
    "thermal": 772000,
}


def candidate_seeds() -> Iterator[tuple[str, int]]:
    """Yield ``(family, seed)`` in round-robin order, published seeds first.

    Raises:
        ValueError: If the public registry is not the five families this
            numbering was written for.
    """
    families = family_ids()
    if set(families) != set(_BASE):
        raise ValueError(
            "public families changed: "
            + ", ".join(families)
            + ". The practice numbering has no base for that set."
        )
    number = 1
    while True:
        for family in families:
            yield family, _BASE[family] + number
        number += 1


def choose_genome(need: dict[TamperKind, int], *, can_swap: bool) -> TamperKind | None:
    """Return the genome this plant should carry, or ``None`` to skip it.

    The genome with the most windows still to place wins. A tie follows
    freeze, replay, slow drift, swap. Swap is offered only when the plant
    has two signals of one unit.
    """
    options: list[TamperKind] = []
    for kind in _ORDER:
        if need[kind] <= 0:
            continue
        if kind is TamperKind.SWAP and not can_swap:
            continue
        options.append(kind)
    if not options:
        return None
    return max(options, key=lambda kind: (need[kind], -_ORDER.index(kind)))


def empty_need(per_genome: int = PER_GENOME) -> dict[TamperKind, int]:
    """A fresh quota, 25 of each genome unless a test asks for fewer."""
    return dict.fromkeys(_ORDER, per_genome)


def still_short(need: Mapping[TamperKind, int]) -> bool:
    """Return whether any genome still needs a window."""
    return any(count > 0 for count in need.values())


def scheduled(
    can_swap: Sequence[bool], per_genome: int = PER_GENOME
) -> tuple[TamperKind | None, ...]:
    """Assign genomes to a fixed list, for tests that do not draw plants."""
    need = empty_need(per_genome)
    chosen: list[TamperKind | None] = []
    for able in can_swap:
        if not still_short(need):
            chosen.append(None)
            continue
        kind = choose_genome(need, can_swap=able)
        if kind is not None:
            need[kind] -= 1
        chosen.append(kind)
    return tuple(chosen)
