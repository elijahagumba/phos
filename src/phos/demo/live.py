"""The live demo's plant and its watcher: a simulated power station, read by the real Atlas.

A person presses a gauge and its number is changed on the way to Atlas. Atlas is not told. It is the
frozen ``atlas-v1-consistency`` detector, unchanged, fitted on two ordinary days of the same station
and run on the last hour at every new sample.

Three things here are the demo's and not the detector's: how strong a score has to be before the
screen speaks (`BAR`), how long it waits before it names a gauge (`SETTLE`), and how long an attempt
lasts before it counts as missed (`PATIENCE`). ``scripts/measure_live_demo.py`` measures how often
that rule is right, and the screen shows the result.

SYNTHETIC-DERIVED: a plant we simulated. A demonstration, not a measurement of a real one.
"""

from __future__ import annotations

import copy
import random
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Final

import numpy
from numpy.typing import NDArray

from phos.atlas.consistency import (
    ConsistencyModel,
    TrainFile,
    feature_scores,
    fit,
    loop_expectation,
    windows_for_period,
)
from phos.synth.injection import HoldActuator, TimeWindow
from phos.synth.plant import Plant, RunSpec, SignalSpec
from phos.synth.plants.power import EXCITATION
from phos.synth.run import build_plant, run_plant

__all__ = ["BAR", "PATIENCE", "PLANT_ID", "SETTLE", "STEP", "Attempt", "LivePlant", "Row"]

PLANT_ID: Final = "power-generation"
STEP: Final = timedelta(seconds=10)
"""One sample of plant time."""
BAR: Final = 3.0
"""The screen speaks above this score. Two or three false alarms in a day of plant time."""
SETTLE: Final = 3
"""Samples Atlas waits after the first alarm before it names the strongest gauge."""
PATIENCE: Final = 60
"""Samples, ten minutes of plant time, after which an attempt counts as missed."""
REACH: Final = 2.5
"""How far a changed gauge is moved, in that gauge's ordinary day-to-day spread."""
CREEP: Final = 30
"""Samples a change takes to reach its full size."""

_FIT_SEED: Final = 11
_FIT_TIME: Final = timedelta(hours=48)
_START: Final = datetime(2026, 3, 2, tzinfo=UTC)
_BLOCK: Final = (
    6  # The detector's baseline moves once a minute, so history is cut on whole minutes.
)
_MEMORY: Final = 72 * _BLOCK
_FLOAT = numpy.float64


@dataclass(frozen=True)
class Row:
    """One sample, one value a gauge: what it says, what it would have said, what Atlas expects."""

    says: tuple[float, ...]
    real: tuple[float, ...]
    expects: tuple[float, ...]


@dataclass
class Attempt:
    """One thing a person did to the plant, and what Atlas made of it.

    Attributes:
        kind: ``"lie"`` for a changed gauge, ``"break"`` for a real failure, ``"none"`` for neither.
        gauge: Which gauge was changed, by position. ``None`` unless ``kind`` is ``"lie"``.
        push: How far its number is moved, in its own units.
        age: Samples since it began.
        alarm_age: ``age`` when Atlas first raised an alarm.
        named: The gauge Atlas blames, by position, once it has settled.
        outcome: ``""`` while undecided, then ``found``, ``wrong``, ``missed``, ``blamed``,
            ``quiet`` or ``false``.
    """

    kind: str = "none"
    gauge: int | None = None
    push: float = 0.0
    age: int = 0
    alarm_age: int | None = None
    named: int | None = None
    outcome: str = ""
    peak: NDArray[numpy.float64] = field(default_factory=lambda: numpy.zeros(0))

    def moved(self, age: int) -> float:
        """How far the changed gauge has been moved ``age`` samples in, in its own units."""
        return self.push * min(age / CREEP, 1.0)


class LivePlant:
    """A running plant, the readings sent on from it, and Atlas watching them."""

    def __init__(self, seed: int) -> None:
        """Learn an ordinary two days, then start a different run of the same station.

        Args:
            seed: Seeds the live run and the choices made for the visitor. Never the training seed.
        """
        self.seed = seed if seed != _FIT_SEED else seed + 1
        self._rng = random.Random(self.seed)
        history = run_plant(
            PLANT_ID,
            RunSpec(seed=_FIT_SEED, start=_START, duration=_FIT_TIME, sample_interval=STEP),
        )
        self.signals: tuple[SignalSpec, ...] = history.description.signals
        self._keys = [signal.key for signal in self.signals]
        ordinary = numpy.array([self._values(step.report.values) for step in history.steps])
        self._spread = ordinary.std(axis=0)
        self.model: ConsistencyModel = fit(
            [TrainFile(ordinary, numpy.zeros(len(ordinary), dtype=bool))],
            windows_for_period(STEP.total_seconds()),
        )
        spec = RunSpec(
            seed=self.seed,
            start=_START + _FIT_TIME,
            duration=timedelta(days=30),
            sample_interval=STEP,
        )
        self._plant: Plant = build_plant(PLANT_ID, spec)
        self._clock = spec.start
        self._break: HoldActuator | None = None
        self._real: list[list[float]] = []
        self._says: list[list[float]] = []
        self._index = 0
        self._saved: tuple[Plant, list[list[float]], int] | None = None
        self.attempt = Attempt()
        self.epoch = 0
        self.tally = {"found": 0, "wrong": 0, "missed": 0}
        for _ in range(_MEMORY):
            self._advance()

    def _values(self, values: Mapping[str, float]) -> list[float]:
        return [float(values[key]) for key in self._keys]

    @property
    def spread(self) -> list[float]:
        """How much each gauge moves on an ordinary day, in its own units."""
        return [float(value) for value in self._spread]

    def _advance(self) -> None:
        """Move the plant on by one sample and pass its readings along, changed if need be."""
        real = self._values(self._plant.step(self._break).report.values)
        says = list(real)
        trying = self.attempt
        if trying.kind == "lie" and trying.gauge is not None:
            says[trying.gauge] += trying.moved(trying.age + 1)
        self._real.append(real)
        self._says.append(says)
        self._index += 1
        if self._index % _BLOCK == 0 and len(self._says) > _MEMORY:
            del self._says[:_BLOCK], self._real[:_BLOCK]

    def tick(self) -> Row:
        """Take one sample, let Atlas read it, and settle the attempt if there is one."""
        self._advance()
        seen = numpy.array(self._says, dtype=_FLOAT)
        scores = feature_scores(self.model, seen)[-1].astype(_FLOAT)
        expected = loop_expectation(self.model, seen)[0][-1]
        self._judge(scores)
        return Row(
            says=tuple(self._says[-1]), real=tuple(self._real[-1]), expects=tuple(expected.tolist())
        )

    def _judge(self, scores: NDArray[numpy.float64]) -> None:
        """Raise an alarm, name a gauge once it has settled, and mark how the attempt ended."""
        now = self.attempt
        now.age += 1
        loud = float(scores.max()) > BAR
        if now.outcome:
            # A false alarm nobody caused leaves the screen by itself once it has been read.
            old = now.alarm_age is not None and now.age - now.alarm_age > 5 * _BLOCK
            if now.outcome == "false" and old and not loud:
                self.attempt = Attempt()
            return
        if now.alarm_age is None:
            if loud:
                now.alarm_age, now.peak = now.age, scores
            elif now.age >= PATIENCE:
                now.outcome = {"lie": "missed", "break": "quiet"}.get(now.kind, "")
        else:
            now.peak = numpy.maximum(now.peak, scores)
            if now.age - now.alarm_age >= SETTLE:
                now.named = int(now.peak.argmax())
                right = "found" if now.named == now.gauge else "wrong"
                now.outcome = {"lie": right, "break": "blamed"}.get(now.kind, "false")
        if now.outcome in self.tally:
            self.tally[now.outcome] += 1

    def change(self, gauge: int | None = None) -> None:
        """Change what one gauge says. Atlas is not told. A random gauge if none is given."""
        if gauge is not None and not 0 <= gauge < len(self.signals):
            raise ValueError(f"no gauge {gauge}")
        self.restore()
        self._save()
        chosen = self._rng.randrange(len(self.signals)) if gauge is None else gauge
        push = REACH * float(self._spread[chosen]) * self._rng.choice((-1.0, 1.0))
        self.attempt = Attempt(kind="lie", gauge=chosen, push=push)

    def fail(self) -> None:
        """Break the station for real: the generator's exciter loses a fifth of its strength."""
        self.restore()
        self._save()
        at = self._keys.index(EXCITATION)
        window = TimeWindow(_START, _START + timedelta(days=400))
        self._break = HoldActuator(EXCITATION, self._real[-1][at] * 0.8, window)
        self.attempt = Attempt(kind="break")

    def _save(self) -> None:
        self._saved = (copy.deepcopy(self._plant), [list(row) for row in self._real], self._index)

    def restore(self) -> None:
        """Go back to the moment before the last change, as though it never happened."""
        self._break = None
        if self._saved is not None:
            self._plant, self._real, self._index = self._saved
            self._says = [list(row) for row in self._real]
            self._saved = None
            self.epoch += 1
        self.attempt = Attempt()
