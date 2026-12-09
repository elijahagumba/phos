"""What Atlas can and cannot see, signal by signal, derived from the champion's own fit.

`atlas-v1-consistency` reports *that* a reading disagrees with what the rest of the plant implies.
It cannot say, before any attack is labelled, **which departures it is incapable of reporting at
all**. This module computes that, per signal, from nothing but the fitted `ConsistencyModel` and
the training values, so the prediction exists before an attack corpus does.

Three numbers per signal, each with a fixed meaning:

- **Residual scale** (`residual_scale`, in training spreads). The 99.99th percentile of the loop
  residual in attack-free training, which is the number the champion divides every loop error by.
  A wide value means the plant is often surprised by this signal, so a departure must be larger to
  stand out from that habit.
- **Informative partners** (`informative_partners`, a count). How many other signals carry the
  weight of the prediction. The champion's ridge gives every partner a coefficient, almost all of
  them tiny, so a raw non-zero count says "all of them" and is false. The count here is the
  smallest set of partners whose squared weight mass covers `PARTNER_COVERAGE` of the prediction.
  `effective_partners` is the continuous companion (the participation ratio of that mass), and
  `top_partners` names the few that dominate.
- **Departure floor** (`loop_floor`, in the signal's own units). The smallest move away from what
  the partners imply that the loop score can turn into a threshold crossing:

  ``floor = divisor * THRESHOLD * residual_scale * spread``

  read as: the residual must exceed the calibrated noise floor by the factor the calibration
  divisor already applies, in raw units. A signal constant in training is not modelled at all
  (`modelled` is false, `loop_floor` is ``None``) and only the range channel can ever speak for
  it. `range_overshoot` is that channel's own floor: how far past the training bound a reading
  must sit.

`movement_scale` adds context, not prediction: it is how far the signal normally strays from its
own hour baseline, at the same 99.99th-percentile convention the champion uses for its noise
floor. Where the `loop_floor` sits above it, the signal has a band of behaviour it does not
normally show and Atlas still cannot report; `blind_ratio` is that ratio, and above one is a map
row worth reading.

**This module predicts; it does not detect.** Nothing here changes `consistency.py`, and no number
it produces is a detection result. `scripts/measure_blind_spot.py` scores the prediction against
labelled data in both directions: a departure predicted invisible that stays invisible is a
**confirmed blind spot** and a correct prediction, while a departure predicted visible that Atlas
misses is a **wrong prediction**. Both are counted, because a map that only counted successes
would be a map that promised nothing.

The controls exist because the floors are derived from a noise level, so the map may be nothing
more than "noisy signals are blind" in new units. `rule_noise` drops the calibration divisor and
the range channel; `rule_magnitude` replaces the floor with one training spread. The full map has
to beat both on the identical set of departed (window, signal) pairs to be worth its arithmetic.

**One known gap, stated rather than hidden.** The champion detrends each loop score against its
own median over the previous hour, so a departure sustained for longer than an hour is partly
subtracted from itself. The floors here are per-sample and do not model that, so for such a
departure the floor is a lower bound on visibility: it may say visible where the detrended score
stays down. That is a real blind spot the map does not cover, and the scored comparison shows how
often it bites as `over_promised`.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import Final, cast

import numpy
from numpy.typing import NDArray

from phos.atlas.consistency import (
    DETREND_WINDOW,
    RANGE_WEIGHT,
    RESID_QUANTILE,
    THRESHOLD,
    ConsistencyModel,
    TrainFile,
)

__all__ = [
    "DEPARTURE_SPREADS",
    "PARTNER_COVERAGE",
    "TOP_PARTNERS",
    "BlindSpotMap",
    "Confusion",
    "Partner",
    "Rule",
    "SignalMap",
    "WindowState",
    "confusion",
    "departure_scales",
    "effective_partners",
    "informative_partners",
    "map_from_payload",
    "map_to_payload",
    "movement_scales",
    "partner_shares",
    "rule_magnitude",
    "rule_map",
    "rule_noise",
    "signal_map",
    "visible",
    "window_state",
]

#: Share of a prediction's squared weight mass that counts as "the partners that inform it".
PARTNER_COVERAGE: Final = 0.90
#: How many of a signal's strongest partners the map names.
TOP_PARTNERS: Final = 5
#: A signal has departed when it moves this many of its own training spreads from where it was.
#: Declared before any label was read and fixed for every rule, so no rule is scored on an easier
#: set of departures than another.
DEPARTURE_SPREADS: Final = 0.5

_Float64 = NDArray[numpy.float64]
_Bool = NDArray[numpy.bool_]

#: The smallest positive double, so a threshold of it means "any move at all".
_TINY: Final = float(numpy.nextafter(0.0, 1.0))
#: Normal movement is measured against the trailing hour, the span the champion detrends over.
HOUR: Final = DETREND_WINDOW


# ---------------------------------------------------------------------------- who informs whom


def partner_shares(model: ConsistencyModel) -> _Float64:
    """Return each modelled signal's prediction weight, split by partner.

    The champion solves one ridge regression per signal from one shared Gram matrix, leaving that
    signal's own lags out of its own regression. Its coefficient for partner ``k`` at lag ``l``
    says how much of the reading partner ``k`` explains. Every partner gets some coefficient, so
    the useful question is not *which are non-zero* but *which carry the mass*.

    Args:
        model: A fitted champion model.

    Returns:
        A square array indexed ``[target, partner]`` over the modelled signals, in the order of
        ``model.live``. Each entry is that partner's share of the squared coefficient mass summed
        over lags, which is its share of the prediction's variance when the lagged inputs are
        treated as independent. Rows sum to one where a prediction exists and to zero where it
        does not.
    """
    n_live = int(model.live.size)
    if n_live == 0:
        return numpy.zeros((0, 0), dtype=numpy.float64)
    n_lags = len(model.windows.lags)
    # `weights` rows are lag-major and partner-minor, and its columns are the target signals, so
    # the reshaped block is [lag, partner, target] and the transpose gives [target, partner].
    coefficients = model.weights[: n_lags * n_live].reshape(n_lags, n_live, n_live)
    mass = (coefficients**2).sum(axis=0).T.copy()
    numpy.fill_diagonal(mass, 0.0)
    total = mass.sum(axis=1)
    shares = numpy.zeros_like(mass)
    informed = total > 0.0
    shares[informed] = mass[informed] / total[informed, None]
    return shares


def effective_partners(shares: _Float64) -> float:
    """Return the participation ratio of one signal's partner shares.

    One partner carrying everything gives 1.0; ``n`` partners carrying equal shares give ``n``.

    Args:
        shares: One row of `partner_shares`.

    Returns:
        The effective number of partners, or 0.0 where no prediction exists.
    """
    squared = float((shares**2).sum())
    return 1.0 / squared if squared > 0.0 else 0.0


def informative_partners(shares: _Float64, coverage: float = PARTNER_COVERAGE) -> int:
    """Return how many partners are needed to cover ``coverage`` of the prediction's mass.

    Args:
        shares: One row of `partner_shares`.
        coverage: The share of squared weight mass that counts as covered.

    Returns:
        The count, or 0 where no prediction exists.
    """
    total = float(shares.sum())
    if shares.size == 0 or total <= 0.0:
        return 0
    cumulative = numpy.cumsum(numpy.sort(shares)[::-1])
    # The boundary is compared with a relative tolerance, so a set that covers exactly the
    # coverage counts at its own size rather than one more because 0.7 + 0.2 fell short of 0.9 by
    # one float.
    target = coverage * total - 1e-12 * total
    found = int(numpy.searchsorted(cumulative, target, side="left")) + 1
    return min(found, int(shares.size))


@dataclass(frozen=True)
class Partner:
    """One signal's strongest predictor, by share of squared coefficient mass.

    Attributes:
        index: Column index in the corpus.
        share: Share of the target's prediction mass, between 0 and 1.
    """

    index: int
    share: float


# ---------------------------------------------------------------------------- normal movement


def _chunks(width: int, size: int) -> Iterator[slice]:
    """Yield column slices of at most ``size`` columns."""
    for start in range(0, width, size):
        yield slice(start, min(width, start + size))


def _rolling_hour_mean(values: _Float64, window: int) -> _Float64:
    """Return each row's mean over the previous ``window`` rows, for a block of columns.

    The sum is exact and cheap through a cumulative sum, which is why this is a mean where the
    champion's detrend base is a median: a median over every row of every training file would cost
    hours on HAIEnd, and the question here is only "where had this signal been". Rows with less
    than a full window of history use what they have, and row 0 is its own value.

    Args:
        values: Rows by a block of signals.
        window: Rows looked back.

    Returns:
        A same-shape array of trailing means.
    """
    n_rows = values.shape[0]
    running = numpy.add.accumulate(values, axis=0, dtype=numpy.float64)
    padded = numpy.vstack([numpy.zeros((1, values.shape[1])), running])
    ends = numpy.arange(1, n_rows + 1)
    starts = numpy.maximum(0, ends - window)
    means = (padded[ends] - padded[starts]) / (ends - starts)[:, None]
    return numpy.asarray(means, dtype=numpy.float64)


def movement_scales(
    train: Sequence[TrainFile],
    quantile: float = RESID_QUANTILE,
    block: int = 200_000,
    chunk: int = 16,
) -> _Float64:
    """Return how far each signal normally strays from its own hour baseline, in raw units.

    The statistic is the ``quantile`` of the absolute deviation from the previous hour's mean, over
    attack-free training rows. It puts normal movement on the same footing as the champion's own
    noise floor, which is also a 99.99th percentile of what quiet operation produces.

    Columns are processed in blocks of ``chunk`` and rows in blocks of ``block``, so the working set
    is a few tens of megabytes whatever the corpus size. On HAIEnd a corpus-wide deviation matrix
    would be a second copy of the corpus, which this machine does not have.

    Args:
        train: Training files sharing one signal order. Attack rows are left out.
        quantile: The quantile of normal movement to report.
        block: Rows held at once while scanning.
        chunk: Signals held at once while scanning.

    Returns:
        One movement scale per signal column.

    Raises:
        ValueError: If there is no training file, no attack-free row, or the quantile is outside
            ``(0, 1)``.
    """
    if not train:
        raise ValueError("movement scales need at least one training file")
    if not 0.0 < quantile < 1.0:
        raise ValueError(f"a quantile must be inside (0, 1), got {quantile!r}")
    rows_total = sum(int(recording.values.shape[0]) for recording in train)
    keep = int(min(8192, max(64, int(numpy.ceil((1.0 - quantile) * rows_total)) + 2)))
    width = train[0].values.shape[1]
    scales = numpy.zeros(width, dtype=numpy.float64)
    for columns in _chunks(width, chunk):
        largest = numpy.full((keep, columns.stop - columns.start), -numpy.inf)
        seen = 0
        for recording in train:
            for lo in range(0, recording.values.shape[0], block):
                hi = min(recording.values.shape[0], lo + block)
                rows = slice(max(0, lo - HOUR), hi)
                local = recording.values[rows, columns]
                base = _rolling_hour_mean(local, HOUR)
                deviation = numpy.abs(local - base)[lo - rows.start :]
                benign = ~recording.attack[lo:hi]
                if not benign.any():
                    continue
                part = deviation[benign]
                seen += int(part.shape[0])
                depth = min(keep, part.shape[0])
                top = numpy.partition(part, part.shape[0] - depth, axis=0)[-depth:]
                merged = numpy.vstack([largest, top])
                largest = numpy.partition(merged, merged.shape[0] - keep, axis=0)[-keep:]
        if seen == 0:
            raise ValueError("movement scales need at least one attack-free row")
        ordered = numpy.sort(largest, axis=0)[::-1]
        rank = seen - 1 - int(numpy.floor(quantile * (seen - 1)))
        scales[columns] = ordered[min(max(rank, 0), keep - 1)]
    return scales


# ---------------------------------------------------------------------------- the map


@dataclass(frozen=True)
class SignalMap:
    """What one signal's own fit says about the departures Atlas can and cannot report.

    Attributes:
        index: Column index in the corpus, matching the model's arrays.
        name: Column name, for a person reading the map.
        modelled: Whether the loop model has a prediction for this signal at all. A signal that
            was constant in training is not modelled, and only its range can speak.
        spread: Training standard deviation in raw units, or 0.0 when not modelled. The model
            stores a placeholder 1.0 there, which would otherwise read as a real scale.
        residual_scale: The champion's own divisor for the loop error, in training spreads: the
            99.99th percentile of the attack-free residual.
        divisor: The calibration divisor taken from the third-largest training episode peak, never
            below 1.0.
        movement_scale: The 99.99th percentile of the signal's normal deviation from its own hour
            baseline, in raw units.
        loop_floor: Smallest move away from the plant's implication, in raw units, that the loop
            score can turn into a threshold crossing. ``None`` when the signal is not modelled.
        range_overshoot: How far past a training bound, in raw units, a reading must sit for the
            range channel to cross the threshold.
        informative_partners: Smallest partner set covering `PARTNER_COVERAGE` of the prediction.
        effective_partners: Participation ratio of the partner mass.
        top_partners: The strongest partners, largest share first.
    """

    index: int
    name: str
    modelled: bool
    spread: float
    residual_scale: float
    divisor: float
    movement_scale: float
    loop_floor: float | None
    range_overshoot: float
    informative_partners: int
    effective_partners: float
    top_partners: tuple[Partner, ...]

    @property
    def blind_ratio(self) -> float | None:
        """How many times normal movement the loop floor is, or ``None`` where undefined.

        Above 1.0 means the signal can move further than quiet operation ever takes it and still
        not reach the champion's threshold, which is a blind band rather than a blind point.
        """
        if self.loop_floor is None or self.movement_scale <= 0.0:
            return None
        return self.loop_floor / self.movement_scale


@dataclass(frozen=True)
class BlindSpotMap:
    """The per-signal map for one corpus, derived from one fit and no labels.

    Attributes:
        signals: One entry per column, in corpus order.
        threshold: The score a signal must exceed, from the champion.
    """

    signals: tuple[SignalMap, ...]
    threshold: float

    def by_index(self) -> dict[int, SignalMap]:
        """Return the map keyed by column index."""
        return {signal.index: signal for signal in self.signals}

    def names(self) -> tuple[str, ...]:
        """Return the signal names in corpus order."""
        return tuple(signal.name for signal in self.signals)

    def predicted_blind(self) -> tuple[SignalMap, ...]:
        """Return the modelled signals whose floor sits above their own normal movement."""
        return tuple(
            signal
            for signal in self.signals
            if signal.blind_ratio is not None and signal.blind_ratio > 1.0
        )


def signal_map(
    model: ConsistencyModel,
    names: Sequence[str],
    movement: _Float64,
    coverage: float = PARTNER_COVERAGE,
    top: int = TOP_PARTNERS,
) -> BlindSpotMap:
    """Build the per-signal blind-spot map from a fitted champion and training movement scales.

    Args:
        model: A fitted champion model, unmodified.
        names: Column names in the model's signal order.
        movement: One normal-movement scale per column, from `movement_scales`.
        coverage: Share of squared weight mass that counts a partner as informative.
        top: How many partners to name per signal.

    Returns:
        The map, in corpus column order.

    Raises:
        ValueError: If ``names`` or ``movement`` do not match the model's signal count.
    """
    n_signals = int(model.mean.size)
    if len(names) != n_signals:
        raise ValueError(f"{len(names)} names against {n_signals} modelled columns")
    if movement.size != n_signals:
        raise ValueError(f"{movement.size} movement scales against {n_signals} columns")
    shares = partner_shares(model)
    position_of = {int(column): position for position, column in enumerate(model.live)}
    margin = (model.high - model.low) / 2.0
    range_scale = numpy.where(margin > 0.0, margin, numpy.maximum(numpy.abs(model.high), 1.0))
    overshoot = model.divisor * THRESHOLD * range_scale / RANGE_WEIGHT

    signals: list[SignalMap] = []
    for column in range(n_signals):
        position = position_of.get(column)
        modelled = position is not None
        row = shares[position] if position is not None else numpy.zeros(shares.shape[1])
        spread = float(model.spread[column]) if modelled else 0.0
        floor = float(model.divisor[column]) * THRESHOLD * float(model.scale[column]) * spread
        named = tuple(
            Partner(index=int(model.live[int(partner)]), share=float(row[int(partner)]))
            for partner in numpy.argsort(row)[::-1][:top]
            if row[int(partner)] > 0.0
        )
        signals.append(
            SignalMap(
                index=column,
                name=str(names[column]),
                modelled=modelled,
                spread=spread,
                residual_scale=float(model.scale[column]),
                divisor=float(model.divisor[column]),
                movement_scale=float(movement[column]),
                loop_floor=floor if modelled else None,
                range_overshoot=float(overshoot[column]),
                informative_partners=informative_partners(row, coverage),
                effective_partners=effective_partners(row),
                top_partners=named,
            )
        )
    return BlindSpotMap(signals=tuple(signals), threshold=THRESHOLD)


def departure_scales(blind: BlindSpotMap, spreads: float = DEPARTURE_SPREADS) -> _Float64:
    """Return the move, in raw units, that counts as a departure for each signal.

    Args:
        blind: The map, for each signal's training spread.
        spreads: How many training spreads a signal must move.

    Returns:
        One threshold per signal. Zero for an unmodelled signal, meaning any move at all.
    """
    return numpy.array([spreads * signal.spread for signal in blind.signals], dtype=numpy.float64)


# ---------------------------------------------------------------------------- what a window holds


@dataclass(frozen=True)
class WindowState:
    """How each signal behaved inside one window, against where it was before the window opened.

    Attributes:
        start: First row of the window.
        end: Last row, inclusive.
        move: Largest absolute deviation from the pre-window baseline, in raw units.
        above: Largest amount by which a reading sat above its training maximum.
        below: Largest amount by which a reading sat below its training minimum.
        departed: Whether the signal departed at all: it moved further than `DEPARTURE_SPREADS`
            of its own training spread, or it left its training range. Fixed for every rule, so
            every rule is scored on the same pairs.
    """

    start: int
    end: int
    move: _Float64
    above: _Float64
    below: _Float64
    departed: _Bool


def window_state(
    values: _Float64,
    model: ConsistencyModel,
    start: int,
    end: int,
    departure: _Float64,
) -> WindowState:
    """Measure each signal's behaviour inside one window.

    The baseline is the median of the hour before the window opens, the same hour the champion
    detrends against, so "moved" means "moved away from where it had been", not "differs from the
    training mean".

    Args:
        values: Rows by signals, raw units, as the model was fitted on.
        model: The fitted champion model, for its training bounds.
        start: First row of the window.
        end: Last row of the window, inclusive.
        departure: One departure threshold per column, from `departure_scales`.

    Returns:
        The window's state.

    Raises:
        ValueError: If the window is empty or outside the recording, or the scales are the wrong
            size.
    """
    n_rows = values.shape[0]
    if not 0 <= start <= end < n_rows:
        raise ValueError(f"window {start}..{end} is not inside a {n_rows}-row recording")
    if departure.size != values.shape[1]:
        raise ValueError(f"{departure.size} departure scales against {values.shape[1]} columns")
    history = values[max(0, start - model.windows.detrend_window) : start]
    baseline = values[start] if history.shape[0] == 0 else numpy.median(history, axis=0)
    inside = values[start : end + 1]
    move = numpy.abs(inside - baseline).max(axis=0)
    above = numpy.maximum(inside - model.high, 0.0).max(axis=0)
    below = numpy.maximum(model.low - inside, 0.0).max(axis=0)
    moved = numpy.where(departure > 0.0, move >= departure, move > 0.0)
    departed = (moved | (above > 0.0) | (below > 0.0)).astype(numpy.bool_)
    return WindowState(start=start, end=end, move=move, above=above, below=below, departed=departed)


# ---------------------------------------------------------------------------- rules


@dataclass(frozen=True)
class Rule:
    """One claim about which departures Atlas can report.

    Attributes:
        loop_floor: Per signal, the smallest move away from the plant's implication that the rule
            claims is reported, in raw units. ``inf`` where the rule claims no ability.
        range_overshoot: Per signal, how far past a training bound the rule claims is reported.
            ``inf`` where the rule has no range channel.
    """

    loop_floor: _Float64
    range_overshoot: _Float64


def rule_map(blind: BlindSpotMap) -> Rule:
    """Return the full map's rule: the calibrated loop floor plus the range channel."""
    floors = numpy.array(
        [numpy.inf if signal.loop_floor is None else signal.loop_floor for signal in blind.signals],
        dtype=numpy.float64,
    )
    overshoot = numpy.array(
        [signal.range_overshoot for signal in blind.signals], dtype=numpy.float64
    )
    return Rule(loop_floor=floors, range_overshoot=overshoot)


def rule_noise(blind: BlindSpotMap) -> Rule:
    """Return the control that keeps only the residual scale, dropping divisor and range.

    If the full map cannot beat this, the divisor and the range channel carry no information and
    the map is the residual scale in different units.
    """
    floors = numpy.array(
        [
            numpy.inf if signal.loop_floor is None else signal.residual_scale * signal.spread
            for signal in blind.signals
        ],
        dtype=numpy.float64,
    )
    return Rule(loop_floor=floors, range_overshoot=numpy.full(floors.shape, numpy.inf))


def rule_magnitude(blind: BlindSpotMap) -> Rule:
    """Return the control that calls any move of one training spread visible, for every signal.

    This is the rule a person would write without modelling anything, so it is the floor the map
    has to clear to be worth its arithmetic. It has no range channel, being a claim about movement
    only.
    """
    floors = numpy.array(
        [
            signal.spread if signal.spread > 0.0 else max(signal.movement_scale, _TINY)
            for signal in blind.signals
        ],
        dtype=numpy.float64,
    )
    return Rule(loop_floor=floors, range_overshoot=numpy.full(floors.shape, numpy.inf))


def visible(state: WindowState, rule: Rule) -> _Bool:
    """Return which signals the rule predicts Atlas reports inside this window.

    Args:
        state: The window's measured behaviour.
        rule: The claim being tested.

    Returns:
        One flag per signal, false wherever the signal did not depart, so a rule cannot be credited
        for a departure that was not there.
    """
    loop = state.move >= rule.loop_floor
    ranged = (state.above >= rule.range_overshoot) | (state.below >= rule.range_overshoot)
    return (state.departed & (loop | ranged)).astype(numpy.bool_)


# ---------------------------------------------------------------------------- scoring, both ways


@dataclass(frozen=True)
class Confusion:
    """A rule's predictions against what Atlas did, counted in both directions.

    Attributes:
        seen: Predicted visible, and Atlas reported it. Correct.
        over_promised: Predicted visible, and Atlas did not. **Wrong in the dangerous direction.**
        under_promised: Predicted invisible, and Atlas did. Wrong, in the safe direction.
        blind: Predicted invisible, and Atlas did not. A **confirmed blind spot**, and correct.
    """

    seen: int = 0
    over_promised: int = 0
    under_promised: int = 0
    blind: int = 0

    @property
    def total(self) -> int:
        """Return how many departed pairs were scored."""
        return self.seen + self.over_promised + self.under_promised + self.blind

    @property
    def correct(self) -> int:
        """Return the pairs the rule got right, in either direction."""
        return self.seen + self.blind

    @property
    def accuracy(self) -> float:
        """Return ``correct / total``, or 0.0 when nothing was scored."""
        return self.correct / self.total if self.total else 0.0

    @property
    def promised(self) -> int:
        """Return how many pairs the rule said Atlas would see."""
        return self.seen + self.over_promised

    @property
    def promise_kept(self) -> float:
        """Return the share of promises Atlas kept, or 0.0 where the rule promised nothing."""
        return self.seen / self.promised if self.promised else 0.0

    def add(self, predicted_visible: bool, observed: bool) -> Confusion:
        """Return this tally with one more pair counted."""
        if predicted_visible and observed:
            return Confusion(self.seen + 1, self.over_promised, self.under_promised, self.blind)
        if predicted_visible:
            return Confusion(self.seen, self.over_promised + 1, self.under_promised, self.blind)
        if observed:
            return Confusion(self.seen, self.over_promised, self.under_promised + 1, self.blind)
        return Confusion(self.seen, self.over_promised, self.under_promised, self.blind + 1)

    def merge(self, other: Confusion) -> Confusion:
        """Return the sum of this tally and another."""
        return Confusion(
            seen=self.seen + other.seen,
            over_promised=self.over_promised + other.over_promised,
            under_promised=self.under_promised + other.under_promised,
            blind=self.blind + other.blind,
        )


def confusion(pairs: Sequence[tuple[bool, bool]]) -> Confusion:
    """Count ``(predicted visible, observed)`` pairs into the four cells.

    Args:
        pairs: One entry per scored pair.

    Returns:
        The tally.
    """
    tally = Confusion()
    for predicted, observed in pairs:
        tally = tally.add(predicted, observed)
    return tally


# ---------------------------------------------------------------------------- persistence


def map_to_payload(blind: BlindSpotMap) -> dict[str, object]:
    """Return a JSON-safe rendering of a map, so a prediction can be filed before scoring.

    Args:
        blind: The map.

    Returns:
        A dict of plain Python values, one entry per signal plus the threshold.
    """
    signals: list[dict[str, object]] = []
    for signal in blind.signals:
        signals.append(
            {
                "index": signal.index,
                "name": signal.name,
                "modelled": signal.modelled,
                "spread": signal.spread,
                "residual_scale": signal.residual_scale,
                "divisor": signal.divisor,
                "movement_scale": signal.movement_scale,
                "loop_floor": signal.loop_floor,
                "range_overshoot": signal.range_overshoot,
                "informative_partners": signal.informative_partners,
                "effective_partners": signal.effective_partners,
                "blind_ratio": signal.blind_ratio,
                "top_partners": [[partner.index, partner.share] for partner in signal.top_partners],
            }
        )
    return {"threshold": blind.threshold, "signals": signals}


def _require(payload: Mapping[str, object], key: str) -> object:
    """Return a payload field, refusing one that is absent.

    Raises:
        ValueError: If the field is missing.
    """
    if key not in payload:
        raise ValueError(f"a signal payload has no {key!r}")
    return payload[key]


def _as_int(payload: Mapping[str, object], key: str) -> int:
    """Return a payload field as an int, refusing a float, a bool or a string.

    Raises:
        ValueError: If the field is not an int.
    """
    value = _require(payload, key)
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValueError(f"{key!r} is {value!r}, not an int")
    return value


def _as_float(payload: Mapping[str, object], key: str) -> float:
    """Return a payload field as a float, refusing a bool or a non-number.

    Raises:
        ValueError: If the field is not a number.
    """
    value = _require(payload, key)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{key!r} is {value!r}, not a number")
    return float(value)


def _as_float_or_none(payload: Mapping[str, object], key: str) -> float | None:
    """Return a payload field as a float or ``None``.

    Raises:
        ValueError: If the field is neither.
    """
    return None if _require(payload, key) is None else _as_float(payload, key)


def map_from_payload(payload: Mapping[str, object]) -> BlindSpotMap:
    """Rebuild a map from what `map_to_payload` wrote.

    Args:
        payload: The parsed prediction file.

    Returns:
        The map it describes.

    Raises:
        ValueError: If a field is missing or of the wrong type, so a corrupt prediction file fails
            loudly rather than scoring a different prediction from the one filed.
    """
    raw = _require(payload, "signals")
    if not isinstance(raw, list):
        raise ValueError("'signals' is not a list")
    signals: list[SignalMap] = []
    for entry in raw:
        if not isinstance(entry, dict):
            raise ValueError(f"a signal entry is {type(entry).__name__}, not a mapping")
        block = cast("dict[str, object]", entry)
        index = _as_int(block, "index")
        name = _require(block, "name")
        modelled = _require(block, "modelled")
        partners_raw = _require(block, "top_partners")
        if not isinstance(name, str) or not isinstance(modelled, bool):
            raise ValueError("a signal entry has a non-string name or a non-bool 'modelled'")
        if not isinstance(partners_raw, list):
            raise ValueError("'top_partners' is not a list")
        partners: list[Partner] = []
        for pair in partners_raw:
            if not isinstance(pair, (list, tuple)) or len(pair) != 2:
                raise ValueError("a partner is not a two-element list")
            index_raw, share_raw = cast(tuple[object, object], (pair[0], pair[1]))
            if isinstance(index_raw, bool) or not isinstance(index_raw, int):
                raise ValueError(f"a partner index is {index_raw!r}, not an int")
            if isinstance(share_raw, bool) or not isinstance(share_raw, (int, float)):
                raise ValueError(f"a partner share is {share_raw!r}, not a number")
            partners.append(Partner(index=index_raw, share=float(share_raw)))
        signals.append(
            SignalMap(
                index=index,
                name=name,
                modelled=modelled,
                spread=_as_float(block, "spread"),
                residual_scale=_as_float(block, "residual_scale"),
                divisor=_as_float(block, "divisor"),
                movement_scale=_as_float(block, "movement_scale"),
                loop_floor=_as_float_or_none(block, "loop_floor"),
                range_overshoot=_as_float(block, "range_overshoot"),
                informative_partners=_as_int(block, "informative_partners"),
                effective_partners=_as_float(block, "effective_partners"),
                top_partners=tuple(partners),
            )
        )
    return BlindSpotMap(signals=tuple(signals), threshold=_as_float(payload, "threshold"))
