"""Fit the cooling-loop command law the HAI manual names, on attack-free rows only.

The triple is fixed by the declaration. This module never reads a label. It searches the
operation range, the gain and the lag, and it refuses to keep a gate that does not beat the
ungated command law on training error.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np

LAGS: tuple[int, ...] = (0, 1, 5, 15, 30, 60)
FIT_STEP: int = 5
BIN_WIDTH: float = 1.0
SAT_LO: float = 0.0
SAT_HI: float = 100.0
MIN_FRACTION: float = 0.05
GATE_MARGIN: float = 0.90
CORR_BAR: float = 0.8
ERROR_BAR: float = 0.5

Series = tuple[np.ndarray, np.ndarray, np.ndarray]


@dataclass(frozen=True)
class CoolingFit:
    """The command law selected on training, and the numbers that say whether it fit."""

    lag: int
    gate: bool
    t_lo: float | None
    t_hi: float | None
    gain: float
    bias: float
    inactive: float
    selection_mae: float
    static_selection_mae: float
    full_mae: float
    median_mae: float
    active_mae: float
    active_median_mae: float
    active_correlation: float
    active_fraction: float
    saturation_fraction: float
    residual_acf1: float
    n_transitions: int
    transition_mae: float | None
    steady_active_mae: float | None
    fit_bar_met: bool
    synthetic_recovered: bool

    def to_json(self) -> dict[str, object]:
        """A JSON-ready copy. Numpy scalars become Python floats."""
        raw = asdict(self)
        return {
            key: (None if value is None else value.item() if isinstance(value, np.generic) else value)
            for key, value in raw.items()
        }


def predict(fit: CoolingFit, setpoint: np.ndarray, temperature: np.ndarray) -> np.ndarray:
    """Return the command the fitted law expects at each row.

    ``setpoint`` is already lagged: row t holds the setpoint from t minus ``fit.lag``.
    """
    linear = fit.gain * setpoint + fit.bias
    commanded = np.clip(linear, SAT_LO, SAT_HI)
    if not fit.gate or fit.t_lo is None or fit.t_hi is None:
        return commanded
    active = (temperature >= fit.t_lo) & (temperature < fit.t_hi)
    return np.where(active, commanded, fit.inactive)


def _align(setpoint: np.ndarray, command: np.ndarray, temperature: np.ndarray, lag: int) -> Series:
    if lag == 0:
        return setpoint, command, temperature
    return setpoint[:-lag], command[lag:], temperature[lag:]


def _line(setpoint: np.ndarray, command: np.ndarray) -> tuple[float, float] | None:
    n = int(setpoint.size)
    if n < 10:
        return None
    sum_sp = float(setpoint.sum())
    sum_pp = float(command.sum())
    sum_sp2 = float(np.dot(setpoint, setpoint))
    sum_cross = float(np.dot(setpoint, command))
    det = sum_sp2 * n - sum_sp * sum_sp
    if abs(det) < 1e-6:
        return None
    gain = (n * sum_cross - sum_sp * sum_pp) / det
    bias = (sum_sp2 * sum_pp - sum_sp * sum_cross) / det
    return gain, bias


def _mae(command: np.ndarray, predicted: np.ndarray) -> float:
    if command.size == 0:
        return float("inf")
    return float(np.mean(np.abs(command - predicted)))


def _correlation(left: np.ndarray, right: np.ndarray) -> float:
    if left.size < 10 or float(left.std()) == 0.0 or float(right.std()) == 0.0:
        return 0.0
    return float(np.corrcoef(left, right)[0, 1])


def _strided(series: list[Series], lag: int) -> Series:
    parts_sp: list[np.ndarray] = []
    parts_pp: list[np.ndarray] = []
    parts_t: list[np.ndarray] = []
    for setpoint, command, temperature in series:
        sp, pp, temp = _align(setpoint, command, temperature, lag)
        parts_sp.append(sp[::FIT_STEP])
        parts_pp.append(pp[::FIT_STEP])
        parts_t.append(temp[::FIT_STEP])
    return np.concatenate(parts_sp), np.concatenate(parts_pp), np.concatenate(parts_t)


def _gated_mae(
    setpoint: np.ndarray,
    command: np.ndarray,
    temperature: np.ndarray,
    t_lo: float,
    t_hi: float,
) -> tuple[float, float, float, float] | None:
    active = (temperature >= t_lo) & (temperature < t_hi)
    n_active = int(active.sum())
    n = int(command.size)
    if n_active < 10 or n - n_active < 10:
        return None
    fraction = n_active / n
    if fraction < MIN_FRACTION or fraction > 1.0 - MIN_FRACTION:
        return None
    line = _line(setpoint[active], command[active])
    if line is None:
        return None
    gain, bias = line
    inactive = float(command[~active].mean())
    predicted = np.where(active, np.clip(gain * setpoint + bias, SAT_LO, SAT_HI), inactive)
    return _mae(command, predicted), gain, bias, inactive


def _best_gate(
    setpoint: np.ndarray, command: np.ndarray, temperature: np.ndarray
) -> tuple[float, float, float, float, float, float] | None:
    origin = float(np.floor(temperature.min()))
    bins = np.floor((temperature - origin) / BIN_WIDTH).astype(np.int64)
    if bins.size == 0:
        return None
    best: tuple[float, int, int, float, float, float, float] | None = None
    lo_bin = int(bins.min())
    hi_bin = int(bins.max())
    for start in range(lo_bin, hi_bin + 1):
        for stop in range(start, hi_bin + 1):
            t_lo = origin + start * BIN_WIDTH
            t_hi = origin + (stop + 1) * BIN_WIDTH
            scored = _gated_mae(setpoint, command, temperature, t_lo, t_hi)
            if scored is None:
                continue
            mae, gain, bias, inactive = scored
            width = stop - start
            if best is None or (mae, width, start) < (best[0], best[1], best[2]):
                best = (mae, width, start, t_lo, t_hi, gain, bias, inactive)  # type: ignore[assignment]
    if best is None:
        return None
    mae, _width, _start, t_lo, t_hi, gain, bias, inactive = best
    return mae, t_lo, t_hi, gain, bias, inactive


def _static(
    setpoint: np.ndarray, command: np.ndarray
) -> tuple[float, float, float] | None:
    line = _line(setpoint, command)
    if line is None:
        return None
    gain, bias = line
    predicted = np.clip(gain * setpoint + bias, SAT_LO, SAT_HI)
    return _mae(command, predicted), gain, bias


def _full_rows(series: list[Series], lag: int) -> Series:
    parts = [_align(sp, pp, temp, lag) for sp, pp, temp in series]
    return (
        np.concatenate([item[0] for item in parts]),
        np.concatenate([item[1] for item in parts]),
        np.concatenate([item[2] for item in parts]),
    )


def _acf1(series: list[Series], fit: CoolingFit) -> float:
    weighted = 0.0
    weight = 0
    for setpoint, command, temperature in series:
        sp, pp, temp = _align(setpoint, command, temperature, fit.lag)
        residual = pp - predict(fit, sp, temp)
        if residual.size < 20 or float(residual.std()) == 0.0:
            continue
        corr = _correlation(residual[1:], residual[:-1])
        weighted += corr * (residual.size - 1)
        weight += residual.size - 1
    if weight == 0:
        return 0.0
    return weighted / weight


def _transitions(series: list[Series], fit: CoolingFit) -> tuple[int, float | None, float | None]:
    if not fit.gate or fit.t_lo is None or fit.t_hi is None:
        return 0, None, None
    after: list[float] = []
    steady: list[float] = []
    flips = 0
    for setpoint, command, temperature in series:
        sp, pp, temp = _align(setpoint, command, temperature, fit.lag)
        active = (temp >= fit.t_lo) & (temp < fit.t_hi)
        residual = np.abs(pp - predict(fit, sp, temp))
        changed = np.flatnonzero(active[1:] != active[:-1]) + 1
        flips += int(changed.size)
        near = np.zeros(active.shape, dtype=bool)
        for index in changed.tolist():
            near[index : index + 10] = True
        if near.any():
            after.append(float(residual[near].mean()))
        stable = active & ~near
        # A row is steady only when the previous ten rows were active too.
        run = np.convolve(active.astype(np.int64), np.ones(10, dtype=np.int64), mode="full")[: active.size]
        steady_rows = stable & (run >= 10)
        if steady_rows.any():
            steady.append(float(residual[steady_rows].mean()))
    transition = float(np.mean(after)) if after else None
    steady_mae = float(np.mean(steady)) if steady else None
    return flips, transition, steady_mae


def fit_cooling(series: list[Series], *, synthetic_recovered: bool) -> CoolingFit:
    """Select the lag and the gate on ``series``, which must be attack-free."""
    best: tuple[float, int, bool, float | None, float | None, float, float, float] | None = None
    static_mae_at_best = float("inf")
    for lag in LAGS:
        print(f"selecting lag {lag}", flush=True)
        setpoint, command, temperature = _strided(series, lag)
        static = _static(setpoint, command)
        gated = _best_gate(setpoint, command, temperature)
        if static is None and gated is None:
            continue
        static_mae = float("inf") if static is None else static[0]
        use_gate = gated is not None and gated[0] < GATE_MARGIN * static_mae
        if use_gate and gated is not None:
            mae, t_lo, t_hi, gain, bias, inactive = gated
            candidate = (mae, lag, True, t_lo, t_hi, gain, bias, inactive)
        elif static is not None:
            mae, gain, bias = static
            candidate = (mae, lag, False, None, None, gain, bias, 0.0)
        else:
            continue
        if best is None or candidate[0] < best[0]:
            best = candidate
            static_mae_at_best = static_mae
    if best is None:
        raise ValueError("the cooling columns have no usable attack-free rows")
    selection_mae, lag, gate, t_lo, t_hi, gain, bias, inactive = best
    chosen = CoolingFit(
        lag=lag,
        gate=gate,
        t_lo=t_lo,
        t_hi=t_hi,
        gain=gain,
        bias=bias,
        inactive=inactive,
        selection_mae=selection_mae,
        static_selection_mae=static_mae_at_best,
        full_mae=0.0,
        median_mae=0.0,
        active_mae=0.0,
        active_median_mae=0.0,
        active_correlation=0.0,
        active_fraction=0.0,
        saturation_fraction=0.0,
        residual_acf1=0.0,
        n_transitions=0,
        transition_mae=None,
        steady_active_mae=None,
        fit_bar_met=False,
        synthetic_recovered=synthetic_recovered,
    )
    return _with_full_quality(series, chosen)


def _with_full_quality(series: list[Series], fit: CoolingFit) -> CoolingFit:
    setpoint, command, temperature = _full_rows(series, fit.lag)
    predicted = predict(fit, setpoint, temperature)
    linear = fit.gain * setpoint + fit.bias
    if fit.gate and fit.t_lo is not None and fit.t_hi is not None:
        active = (temperature >= fit.t_lo) & (temperature < fit.t_hi)
    else:
        active = np.ones(command.shape, dtype=bool)
    active_command = command[active]
    active_setpoint = setpoint[active]
    active_median = float(np.median(active_command)) if active_command.size else 0.0
    global_median = float(np.median(command))
    full_mae = _mae(command, predicted)
    median_mae = _mae(command, np.full(command.shape, global_median))
    active_mae = _mae(active_command, predicted[active])
    active_median_mae = _mae(active_command, np.full(active_command.shape, active_median))
    saturated = (linear < SAT_LO) | (linear > SAT_HI)
    flips, transition_mae, steady_mae = _transitions(series, fit)
    bar = (
        _correlation(active_setpoint, active_command) >= CORR_BAR
        and active_mae <= ERROR_BAR * active_median_mae
        and full_mae <= ERROR_BAR * median_mae
    )
    return CoolingFit(
        lag=fit.lag,
        gate=fit.gate,
        t_lo=fit.t_lo,
        t_hi=fit.t_hi,
        gain=fit.gain,
        bias=fit.bias,
        inactive=fit.inactive,
        selection_mae=fit.selection_mae,
        static_selection_mae=fit.static_selection_mae,
        full_mae=full_mae,
        median_mae=median_mae,
        active_mae=active_mae,
        active_median_mae=active_median_mae,
        active_correlation=_correlation(active_setpoint, active_command),
        active_fraction=float(active.mean()) if command.size else 0.0,
        saturation_fraction=float(saturated.mean()) if command.size else 0.0,
        residual_acf1=_acf1(series, fit),
        n_transitions=flips,
        transition_mae=transition_mae,
        steady_active_mae=steady_mae,
        fit_bar_met=bool(bar),
        synthetic_recovered=fit.synthetic_recovered,
    )


def self_check() -> bool:
    """Recover a planted gate. A fitter that cannot do this is not fit to be scored."""
    rng = np.random.default_rng(0)
    temperature = rng.uniform(10.0, 40.0, 20_000)
    setpoint = rng.uniform(0.0, 100.0, 20_000)
    active = (temperature >= 20.0) & (temperature < 30.0)
    command = np.where(active, np.clip(setpoint, SAT_LO, SAT_HI), 0.0)
    fit = fit_cooling([(setpoint, command, temperature)], synthetic_recovered=False)
    recovered = (
        fit.gate
        and fit.t_lo is not None
        and fit.t_hi is not None
        and 19.0 <= fit.t_lo <= 21.0
        and 29.0 <= fit.t_hi <= 31.0
        and abs(fit.gain - 1.0) < 0.05
        and abs(fit.bias) < 1.0
        and abs(fit.inactive) < 1.0
        and fit.full_mae < 0.5
        and fit.lag == 0
    )
    return recovered
