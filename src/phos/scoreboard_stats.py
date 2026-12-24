"""Catch intervals and the false-alert rate for one scoreboard arm.

Windows are resampled with replacement. The false-alert rate resamples
plants, because the numerator and the normal time belong to a plant.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Final, cast

import numpy
from numpy.random import Generator

from phos.atlas.consistency import SHIFT_SECONDS

__all__ = [
    "BOOTSTRAP_DRAWS",
    "NORMAL_COLUMN",
    "arm_summary",
    "catch_interval",
    "missed_tampering",
    "ratio_interval",
]

BOOTSTRAP_DRAWS: Final = 1000
_KINDS: Final = ("normal", "fault", "tampering")
_GENOMES: Final = ("freeze", "replay", "slow_drift", "swap")
_NOT_AVAILABLE: Final = "not available"
NORMAL_COLUMN: Final = (
    "A scheduled operating event that contains a kept alert. "
    "A nuisance hit on a planned event, not a false-alert rate."
)


def catch_interval(
    flags: Sequence[bool], rng: Generator, draws: int = BOOTSTRAP_DRAWS
) -> dict[str, object]:
    """Point catch rate and a percentile 95% interval."""
    values = numpy.asarray(list(flags), dtype=numpy.float64)
    count = int(values.size)
    caught = int(values.sum()) if count else 0
    if count == 0:
        return {"caught": 0, "of": 0, "rate": None, "low": None, "high": None}
    point = float(values.mean())
    sample = numpy.empty(draws, dtype=numpy.float64)
    for index in range(draws):
        sample[index] = float(rng.choice(values, size=count, replace=True).mean())
    low, high = numpy.quantile(sample, [0.025, 0.975])
    return {
        "caught": caught,
        "of": count,
        "rate": point,
        "low": float(low),
        "high": float(high),
    }


def ratio_interval(
    numerators: Sequence[float],
    denominators: Sequence[float],
    rng: Generator,
    draws: int = BOOTSTRAP_DRAWS,
) -> dict[str, object]:
    """Sum of numerators over sum of denominators, plants resampled.

    A draw whose denominators sum to zero is left out of the interval.
    The point rate is ``None`` when the original denominator is zero.
    """
    numer = numpy.asarray(list(numerators), dtype=numpy.float64)
    denom = numpy.asarray(list(denominators), dtype=numpy.float64)
    total = float(denom.sum())
    point = None if total <= 0.0 else float(numer.sum() / total)
    sample: list[float] = []
    size = int(numer.size)
    if size:
        for _ in range(draws):
            pick = rng.integers(0, size, size=size)
            bottom = float(denom[pick].sum())
            if bottom <= 0.0:
                continue
            sample.append(float(numer[pick].sum() / bottom))
    low = high = None
    if sample:
        low, high = (float(value) for value in numpy.quantile(sample, [0.025, 0.975]))
    return {
        "rate": point,
        "low": low,
        "high": high,
        "false_alerts": int(numer.sum()) if size else 0,
        "normal_seconds": total * SHIFT_SECONDS,
    }


def _row(plant: Mapping[str, object], name: str) -> Mapping[str, object]:
    flags = plant["flags"]
    if not isinstance(flags, dict):
        raise TypeError("plant flags are not a mapping")
    row = flags[name]
    if not isinstance(row, dict):
        raise TypeError("arm flags are not a mapping")
    return cast(Mapping[str, object], row)


def _bools(value: object) -> list[bool]:
    if not isinstance(value, list):
        raise TypeError("catch flags are not a list")
    return [bool(item) for item in value]


def missed_tampering(
    plants: Sequence[Mapping[str, object]], arms: Sequence[str]
) -> dict[str, list[dict[str, object]]]:
    """Tamper windows with no kept alert, per arm."""
    missed: dict[str, list[dict[str, object]]] = {name: [] for name in arms}
    for plant in plants:
        for name in arms:
            tamper = _bools(_row(plant, name)["tampering"])
            if tamper and not tamper[0]:
                missed[name].append(
                    {
                        "family": plant["family"],
                        "seed": plant["seed"],
                        "signals": plant["signals"],
                        "genome": plant["genome"],
                    }
                )
    return missed


def arm_summary(
    rows: Sequence[Mapping[str, object]],
    plants: Sequence[Mapping[str, object]],
    name: str,
    rng: Generator,
) -> dict[str, object]:
    """Class and genome intervals, plus false alerts per normal shift."""
    totals = {kind: {"caught": 0, "of": 0} for kind in _KINDS}
    alerts = 0
    shifts = 0
    for row in rows:
        alerts += int(cast(int, row["alerts"]))
        shifts += int(cast(int, row["shifts"]))
        caught = cast(Mapping[str, Mapping[str, int]], row["caught"])
        for kind in _KINDS:
            totals[kind]["caught"] += caught[kind]["caught"]
            totals[kind]["of"] += caught[kind]["of"]
    class_flags: dict[str, list[bool]] = {kind: [] for kind in _KINDS}
    genome_flags: dict[str, list[bool]] = {kind: [] for kind in _GENOMES}
    false_alerts: list[float] = []
    normal_shifts: list[float] = []
    clean = 0
    for plant in plants:
        row = _row(plant, name)
        for kind in _KINDS:
            class_flags[kind].extend(_bools(row[kind]))
        genome = plant["genome"]
        tamper = _bools(row["tampering"])
        if isinstance(genome, str) and tamper:
            genome_flags[genome].append(tamper[0])
        false_alerts.append(float(cast(int, row["false_alerts"])))
        normal_shifts.append(float(cast(float, plant["normal_seconds"])) / SHIFT_SECONDS)
        clean += int(cast(int, plant["clean_shifts"]))
    bands = intervals_for(class_flags, genome_flags, rng)
    return {
        "events_caught": totals,
        "by_class": bands["by_class"],
        "by_genome": bands["by_genome"],
        "false_alerts_per_normal_shift": ratio_interval(false_alerts, normal_shifts, rng),
        "clean_shifts": clean,
        "normal_column": NORMAL_COLUMN,
        "alerts": alerts,
        "shifts": shifts,
        "alerts_per_shift": (alerts / shifts) if shifts else 0.0,
        "three_way_accuracy": _NOT_AVAILABLE,
    }


def intervals_for(
    class_flags: Mapping[str, Sequence[bool]],
    genome_flags: Mapping[str, Sequence[bool]],
    rng: Generator,
) -> dict[str, dict[str, dict[str, object]]]:
    """Bootstrap every class and every genome with the same generator."""
    return {
        "by_class": {name: catch_interval(flags, rng) for name, flags in class_flags.items()},
        "by_genome": {name: catch_interval(flags, rng) for name, flags in genome_flags.items()},
    }
