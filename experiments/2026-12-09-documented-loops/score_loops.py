"""Score the two documented loops whose points are in HAI 23.05.

The fit bars are applied to attack-free training and written before the test labels are
used. A failed bar is still scored once. The champion is not refit: the cooling experiment
already reproduced 36/52 on these files.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(Path(__file__).resolve().parent)]

from phos.atlas import consistency  # noqa: E402
from phos.atlas.consistency_windows import FROZEN_WINDOWS  # noqa: E402
from phos.eval.baseline_table import _score_detector, grid_from_columns  # noqa: E402

DATA = ROOT / "data" / "hai-23.05"
HERE = Path(__file__).resolve().parent
TRAIN = tuple(DATA / f"hai-train{i}.csv" for i in range(1, 5))
TESTS = (
    (DATA / "hai-test1.csv", DATA / "label-test1.csv"),
    (DATA / "hai-test2.csv", DATA / "label-test2.csv"),
)


def _read(path: Path, columns: tuple[str, ...]) -> pd.DataFrame:
    return pd.read_csv(path, usecols=["timestamp", *columns])


def _train_matrix(columns: tuple[str, ...]) -> np.ndarray:
    parts = [_read(path, columns)[list(columns)].to_numpy(dtype=np.float64) for path in TRAIN]
    stacked = np.vstack(parts)
    return stacked[np.isfinite(stacked).all(axis=1)]


def _quality_p2(values: np.ndarray) -> dict[str, float]:
    speed, demand = values[:, 0], values[:, 1]
    error = np.abs(speed - demand)
    median_error = float(np.mean(np.abs(speed - np.median(speed))))
    correlation = (
        float(np.corrcoef(speed, demand)[0, 1]) if speed.std() > 0 and demand.std() > 0 else 0.0
    )
    return {
        "tracking_mae": float(error.mean()),
        "median_mae": median_error,
        "correlation": correlation,
        "fit_bar_met": bool(correlation >= 0.8 and error.mean() <= 0.5 * median_error),
        "speed_min": float(speed.min()),
        "speed_max": float(speed.max()),
        "demand_min": float(demand.min()),
        "demand_max": float(demand.max()),
    }


def _quality_p3(values: np.ndarray) -> dict[str, float]:
    level, low, high = values[:, 0], values[:, 1], values[:, 2]
    inside = (level >= low) & (level <= high)
    gap = np.where(level < low, low - level, np.where(level > high, level - high, 0.0))
    return {
        "inside_fraction": float(inside.mean()),
        "outside_rows": int((~inside).sum()),
        "median_gap": float(np.median(gap[~inside])) if (~inside).any() else 0.0,
        "fit_bar_met": bool(inside.mean() >= 0.99),
        "level_min": float(level.min()),
        "level_max": float(level.max()),
        "low_setpoint": float(np.median(low)),
        "high_setpoint": float(np.median(high)),
    }


class _Residual:
    def __init__(self, columns: tuple[str, ...], train_residual: np.ndarray, test_fn) -> None:
        self.columns = columns
        self._train = train_residual
        self._test_fn = test_fn
        self._scale = max(float(np.quantile(train_residual, consistency.RESID_QUANTILE)), 1e-6)
        train_score = consistency._detrend(
            (train_residual / self._scale).astype(np.float32).reshape(-1, 1), FROZEN_WINDOWS
        )
        peaks = [
            peak
            for _s, _e, peak, _at, _j in consistency._all_episodes(
                train_score, consistency.THRESHOLD, FROZEN_WINDOWS.feature_gap
            )
        ]
        self._divisor = 1.0
        if len(peaks) >= consistency.CALIBRATION_RANK:
            self._divisor = max(1.0, sorted(peaks)[-consistency.CALIBRATION_RANK])

    def __call__(self, frame: pd.DataFrame) -> np.ndarray:
        return self._test_fn(frame)

    def scores(self, residual: np.ndarray) -> np.ndarray:
        scored = consistency._detrend(
            (residual / self._scale).astype(np.float32).reshape(-1, 1), FROZEN_WINDOWS
        )
        return (scored / np.float32(self._divisor)).astype(np.float32)


def main() -> int:
    """Write the training fit, then score each loop once."""
    p2 = _train_matrix(("P2_SIT01", "P2_AutoSD", "P2_SCO"))
    p3 = _train_matrix(("P3_LIT01", "P3_LL01", "P3_LH01"))
    fit = {"P2-SC": _quality_p2(p2), "P3-LC": _quality_p3(p3)}
    (HERE / "fit.json").write_text(json.dumps(fit, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(fit, indent=2), flush=True)

    def p2_residual(frame: pd.DataFrame) -> np.ndarray:
        return np.abs(frame["P2_SIT01"].to_numpy(float) - frame["P2_AutoSD"].to_numpy(float))

    def p3_residual(frame: pd.DataFrame) -> np.ndarray:
        level = frame["P3_LIT01"].to_numpy(float)
        low = frame["P3_LL01"].to_numpy(float)
        high = frame["P3_LH01"].to_numpy(float)
        return np.where(level < low, low - level, np.where(level > high, level - high, 0.0))

    p2_model = _Residual(("P2_SIT01", "P2_AutoSD"), np.abs(p2[:, 0] - p2[:, 1]), p2_residual)
    p3_model = _Residual(("P3_LIT01", "P3_LL01", "P3_LH01"), _gap(p3), p3_residual)
    # The scorer recomputes the test residual from the grid's single column, which is wrong
    # for these laws: the grid would have to carry the residual, not the raw level.
    # Score from the frame residual directly.
    scored = {
        "P2-SC": _score_frames("P2-SC", p2_model),
        "P3-LC": _score_frames("P3-LC", p3_model),
    }
    payload = {"fit": fit, "score": scored}
    (HERE / "score.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(scored, indent=2), flush=True)
    return 0


def _gap(values: np.ndarray) -> np.ndarray:
    level, low, high = values[:, 0], values[:, 1], values[:, 2]
    return np.where(level < low, low - level, np.where(level > high, level - high, 0.0))


def _score_frames(name: str, model: _Residual) -> dict[str, object]:
    caught = attacks = alerts = 0
    files = []
    for series_path, label_path in TESTS:
        frame = _read(series_path, model.columns)
        labels = [int(value) for value in pd.read_csv(label_path)["label"]]
        if len(labels) != len(frame):
            raise ValueError(f"{series_path.name} does not match its labels")
        residual = model(frame)
        stamps = [stamp.to_pydatetime() for stamp in pd.to_datetime(frame["timestamp"], utc=True)]
        grid = grid_from_columns(
            stamps,
            [name],
            residual.reshape(-1, 1),
            [bool(value) for value in labels],
            [False] * len(frame),
        )
        scores = model.scores(grid.values[:, 0])
        seconds = np.asarray([stamp.timestamp() for stamp in grid.timestamps], dtype=np.float64)
        rows, cols, vals = consistency.budget_alerts(
            consistency.events(scores, windows=FROZEN_WINDOWS), seconds, FROZEN_WINDOWS
        )
        cells = [(int(row), name, float(value)) for row, _c, value in zip(rows, cols, vals, strict=True)]
        scored = _score_detector(name, cells, grid)
        caught += scored.caught
        attacks += scored.attacks
        alerts += len(cells)
        files.append(
            {"file": series_path.name, "caught": scored.caught, "attacks": scored.attacks, "alerts": len(cells)}
        )
    return {"caught": caught, "attacks": attacks, "alerts": alerts, "files": files}


if __name__ == "__main__":
    raise SystemExit(main())
