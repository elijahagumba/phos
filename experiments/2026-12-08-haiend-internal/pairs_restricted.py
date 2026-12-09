"""E-0025 follow-up, stage 4: does the ridge actually need the other family?

Stages 2 and 3 describe the fitted model: which signals fire, which predictors their coefficients
lean on, and how the prediction splits by family. All three are descriptions of one fitted object
and none of them is decisive, because a joint ridge splits one physical relation across several
near-collinear predictors and the coefficient magnitudes are then an artefact of that split.

This stage asks the question operationally instead. **Refit the champion with the ridge restricted
to same-family predictors, and separately to cross-family predictors, and score both at the same
budget.** Same arithmetic, same windows, same calibration procedure, same budget; the only change
is which predictors a signal is allowed to see.

    A  all           every live signal predicts every other         (must reproduce 48/52)
    B  same-family   a measurement is predicted only by measurements,
                     a logic output only by logic outputs
    C  cross-family  a measurement is predicted only by logic outputs,
                     a logic output only by measurements

If C reproduces the combined arm's 48, the gain is carried by cross-family relations. If B does,
the gain is within-family and the cross-family story in RESULTS.md is wrong. Both are measured.

**Method.** `consistency.fit` is not modified. The Gram matrix of the standardised, lagged,
attack-free training rows is accumulated once with the same row selection `_fit_loop` uses, and each
restriction is then a ridge solve over a submatrix of that one Gram, which is exactly what
`_fit_loop` does per signal. The post-fit calibration (residual quantile, episode-peak divisor) is a
copy of the tail of `fit`; arm A exists to prove the copy is faithful, and the script refuses to
report B or C if A fails to reproduce the recorded 48/52.

Writes ``pairs-restricted.json``. Development only: HAI 23.05 is a seen corpus.

Usage::

    uv run python experiments/2026-12-08-haiend-internal/pairs_restricted.py
"""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path
from typing import Final

import numpy
import pandas

ROOT: Final = Path(__file__).resolve().parents[2]
for _entry in (ROOT, ROOT / "src"):
    if str(_entry) not in sys.path:
        sys.path.insert(0, str(_entry))

from phos.atlas import consistency  # noqa: E402
from phos.eval.baseline_table import SeriesGrid, grid_from_columns  # noqa: E402

logger = logging.getLogger(__name__)

HERE: Final = ROOT / "experiments" / "2026-12-08-haiend-internal"
DATA: Final = ROOT / "data" / "haiend-23.05"
TRAINS: Final = ("end-train1.csv", "end-train2.csv", "end-train3.csv", "end-train4.csv")
TESTS: Final = (("end-test1.csv", "label-test1.csv"), ("end-test2.csv", "label-test2.csv"))
_TIMESTAMP_NAMES: Final = frozenset({"timestamp", "time"})

#: The recorded combined arm, from RESULTS.md. Arm A must hit this or nothing below it is read.
EXPECTED_CAUGHT: Final = 48
EXPECTED_ATTACKS: Final = 52


def _family(column: str) -> str:
    return "measurement" if column.startswith("DM-") else "logic"


def _stamp_column(frame: pandas.DataFrame) -> str:
    for column in frame.columns:
        if str(column).strip().lower() in _TIMESTAMP_NAMES:
            return str(column)
    raise ValueError("a recording has no timestamp column")


def _grid(
    frame: pandas.DataFrame, columns: list[str], labels: list[int] | None
) -> SeriesGrid:
    stamps = pandas.to_datetime(frame[_stamp_column(frame)], utc=True)
    values = (
        frame[columns].apply(pandas.to_numeric, errors="coerce").to_numpy(dtype=numpy.float64)
    )
    attack = [False] * len(frame) if labels is None else [bool(v) for v in labels]
    return grid_from_columns(
        [stamp.to_pydatetime() for stamp in stamps],
        columns,
        values,
        attack,
        [False] * len(frame),
    )


def _windows(labels: list[int]) -> list[tuple[int, int]]:
    spans: list[tuple[int, int]] = []
    start: int | None = None
    for row, value in enumerate(labels):
        if int(value) == 1 and start is None:
            start = row
        elif int(value) != 1 and start is not None:
            spans.append((start, row))
            start = None
    if start is not None:
        spans.append((start, len(labels)))
    return spans


def _gram(
    train: list[consistency.TrainFile],
    mean: numpy.ndarray,
    spread: numpy.ndarray,
    live: numpy.ndarray,
    windows: consistency.Windows,
) -> numpy.ndarray:
    """Accumulate the same Gram matrix `_fit_loop` builds, in the same row order."""
    lags = windows.lags
    n_live = live.size
    width = n_live * len(lags)
    gram = numpy.zeros((width + 1, width + 1))
    for item in train:
        z = (item.values - mean) / spread
        rows = numpy.arange(max(lags), z.shape[0], windows.fit_step)
        rows = rows[~item.attack[rows]]
        x = numpy.hstack(
            [
                numpy.hstack([z[rows - lag][:, live] for lag in lags]),
                numpy.ones((rows.size, 1)),
            ]
        )
        gram += x.T @ x
        del z, rows, x
    return gram


def _solve(
    gram: numpy.ndarray,
    live: numpy.ndarray,
    windows: consistency.Windows,
    allowed_by_signal: numpy.ndarray,
) -> numpy.ndarray:
    """One ridge solve per predicted signal, using only the predictor rows allowed for it.

    `allowed_by_signal` is boolean, shaped ``(n_live, n_live * len(lags))``: row ``k`` says which
    (predictor, lag) rows may predict signal ``k``. The intercept is always kept. This is
    `_fit_loop` with a restricted design, and the predicted signal's own rows are excluded, as
    there.
    """
    lags = windows.lags
    n_live = live.size
    width = n_live * len(lags)
    weights = numpy.zeros((width + 1, n_live))
    for k in range(n_live):
        usable = allowed_by_signal[k].copy()
        usable[[lag_index * n_live + k for lag_index in range(len(lags))]] = False
        keep = numpy.flatnonzero(usable)
        if keep.size == 0:
            continue
        keep = numpy.append(keep, width)  # the intercept row, always last
        a = gram[numpy.ix_(keep, keep)] + consistency.RIDGE * numpy.eye(keep.size)
        weights[keep, k] = numpy.linalg.solve(a, gram[keep, k])
    return weights


def _model_like(
    train: list[consistency.TrainFile],
    windows: consistency.Windows,
    weights: numpy.ndarray,
    mean: numpy.ndarray,
    spread: numpy.ndarray,
    live: numpy.ndarray,
    low: numpy.ndarray,
    high: numpy.ndarray,
) -> consistency.ConsistencyModel:
    """The calibration half of `consistency.fit`, with weights supplied rather than solved."""
    residuals = numpy.vstack(
        [consistency._loop_residual(f.values, mean, spread, live, weights, windows.lags) for f in train]
    )
    scale = numpy.ones(mean.shape[0])
    scale[live] = numpy.maximum(numpy.quantile(residuals, consistency.RESID_QUANTILE, axis=0), 1e-6)
    del residuals
    n_signals = train[0].values.shape[1]
    peaks: list[list[float]] = [[] for _ in range(n_signals)]
    for f in train:
        loop, rng = consistency._components(
            f.values, mean, spread, live, low, high, weights, scale, windows
        )
        raw = numpy.maximum(loop, rng)
        raw[f.attack] = 0.0
        for _s, _e, peak, _at, j in consistency._all_episodes(
            raw, consistency.THRESHOLD, windows.feature_gap
        ):
            peaks[j].append(peak)
    divisor = numpy.ones(n_signals)
    for j in range(n_signals):
        if len(peaks[j]) >= consistency.CALIBRATION_RANK:
            divisor[j] = max(1.0, sorted(peaks[j])[-consistency.CALIBRATION_RANK])
    return consistency.ConsistencyModel(
        mean=mean,
        spread=spread,
        live=live,
        low=low,
        high=high,
        weights=weights,
        scale=scale,
        divisor=divisor,
        windows=windows,
    )


def _score(model: consistency.ConsistencyModel, columns: list[str]) -> dict[str, object]:
    files: list[dict[str, object]] = []
    hit: set[int] = set()
    windows_total = 0
    alerts_total = 0
    quiet_total = 0
    for series, answers in TESTS:
        frame = pandas.read_csv(DATA / series)
        labels = [int(v) for v in pandas.read_csv(DATA / answers)["label"]]
        grid = _grid(frame, columns, labels)
        del frame
        seconds = numpy.asarray([s.timestamp() for s in grid.timestamps], dtype=numpy.float64)
        rows, cols, _vals = consistency.budget_alerts(
            consistency.events(consistency.feature_scores(model, grid.values), windows=model.windows),
            seconds,
            model.windows,
        )
        spans = _windows(labels)
        caught = {
            index
            for row in rows
            for index, (start, stop) in enumerate(spans)
            if start <= int(row) < stop
        }
        inside = sum(1 for row in rows if bool(grid.attack[int(row)]))
        files.append(
            {
                "file": series,
                "alerts": len(rows),
                "inside_attack": inside,
                "quiet": len(rows) - inside,
                "windows": len(spans),
                "caught": len(caught),
            }
        )
        hit |= {(series, index) for index in caught}
        windows_total += len(spans)
        alerts_total += len(rows)
        quiet_total += len(rows) - inside
        del grid
    return {
        "caught": len(hit),
        "attacks": windows_total,
        "alerts": alerts_total,
        "quiet": quiet_total,
        "files": files,
    }


def main() -> int:
    logging.basicConfig(level="INFO", format="%(message)s")

    first = pandas.read_csv(DATA / TRAINS[0], nrows=1)
    columns = [str(c) for c in first.columns if str(c).strip().lower() not in _TIMESTAMP_NAMES]
    logger.info("%d signals", len(columns))

    train: list[consistency.TrainFile] = []
    for name in TRAINS:
        frame = pandas.read_csv(DATA / name)
        grid = _grid(frame, columns, None)
        train.append(consistency.TrainFile(values=grid.values, attack=grid.attack))
        del frame, grid
    mean, spread, live, low, high = consistency._standardise(train)
    logger.info("%d live signals", live.size)
    windows = consistency.FROZEN_WINDOWS
    lags = windows.lags
    n_live = live.size

    gram = _gram(train, mean, spread, live, windows)
    logger.info("gram %s accumulated", gram.shape)

    names = [_family(str(columns[int(j)])) for j in live]
    families = numpy.asarray(names)
    width = n_live * len(lags)

    # allowed_by_signal[k] is the set of (predictor, lag) rows signal k may regress on.
    def allowed_for(rule: str) -> numpy.ndarray:
        mask = numpy.ones((n_live, width), dtype=bool)
        for k in range(n_live):
            per_lag = (
                numpy.ones(n_live, dtype=bool)
                if rule == "all"
                else families != families[k]
                if rule == "cross"
                else families == families[k]
            )
            mask[k] = numpy.tile(per_lag, len(lags))
        return mask

    results: dict[str, dict[str, object]] = {}
    for name, rule in (("A_all", "all"), ("B_same_family", "same"), ("C_cross_family", "cross")):
        weights = _solve(gram, live, windows, allowed_for(rule))
        model = _model_like(train, windows, weights, mean, spread, live, low, high)
        results[name] = _score(model, columns)
        logger.info("%s: %s/%s", name, results[name]["caught"], results[name]["attacks"])
        del model, weights

    control = (results["A_all"]["caught"], results["A_all"]["attacks"])
    if control != (EXPECTED_CAUGHT, EXPECTED_ATTACKS):
        raise SystemExit(
            f"arm A scored {control}, expected {(EXPECTED_CAUGHT, EXPECTED_ATTACKS)}; "
            "the calibration copy is not faithful and B and C must not be read"
        )

    print("\n| arm | predictors allowed | live | caught | alerts | quiet |")
    print("|---|---|---:|---:|---:|---:|")
    labels = {
        "A_all": "every other signal",
        "B_same_family": "same family only",
        "C_cross_family": "other family only",
    }
    for name in ("A_all", "B_same_family", "C_cross_family"):
        row = results[name]
        print(
            f"| {name} | {labels[name]} | {n_live} | **{row['caught']}/{row['attacks']}** | "
            f"{row['alerts']} | {row['quiet']} |"
        )

    payload = {
        "development_only": True,
        "live_signals": int(n_live),
        "arms": results,
        "control_checked": True,
    }
    (HERE / "pairs-restricted.json").write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8"
    )
    print("\nwrote pairs-restricted.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
