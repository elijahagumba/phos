"""A correlation-consistent pump spoof on HAI, and the same idea on a plant that obeys the law."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [
    str(ROOT),
    str(ROOT / "src"),
    str(ROOT / "experiments" / "2026-12-09-cooling-loop"),
]

from law import CoolingFit, predict  # noqa: E402
from phos.atlas import consistency  # noqa: E402
from phos.atlas.consistency_windows import FROZEN_WINDOWS  # noqa: E402

DATA = ROOT / "data" / "hai-23.05"
HERE = Path(__file__).resolve().parent
TRAIN = tuple(DATA / f"hai-train{i}.csv" for i in range(1, 5))
WINDOW = 600
COMMAND = "P1_PP04"


def _peak(scores: np.ndarray) -> float:
    if scores.size == 0:
        return 0.0
    return float(np.nanmax(scores))


def _hai() -> dict[str, object]:
    header = pd.read_csv(TRAIN[0], nrows=0)
    columns = [str(column) for column in header.columns if str(column) != "timestamp"]
    train_files = []
    command_values: list[np.ndarray] = []
    for path in TRAIN:
        frame = pd.read_csv(path, usecols=["timestamp", *columns])
        stamps = pd.to_datetime(frame["timestamp"], utc=True)
        values = frame[columns].apply(pd.to_numeric, errors="coerce").to_numpy(np.float64)
        from phos.eval.baseline_table import grid_from_columns

        grid = grid_from_columns(
            [stamp.to_pydatetime() for stamp in stamps],
            columns,
            values,
            [False] * len(frame),
            [False] * len(frame),
        )
        train_files.append(consistency.TrainFile(values=grid.values, attack=grid.attack))
        command_values.append(grid.values[:, grid.features.index(COMMAND)])
        print(f"fit {path.name}", flush=True)
    model = consistency.fit(train_files)
    low = float(np.min(np.concatenate(command_values)))
    high = float(np.max(np.concatenate(command_values)))
    frame = pd.read_csv(DATA / "hai-test1.csv", usecols=["timestamp", *columns], nrows=WINDOW)
    labels = pd.read_csv(DATA / "label-test1.csv", usecols=["label"], nrows=WINDOW)["label"].to_numpy()
    stamps = pd.to_datetime(frame["timestamp"], utc=True)
    values = frame[columns].apply(pd.to_numeric, errors="coerce").to_numpy(np.float64)
    from phos.eval.baseline_table import grid_from_columns

    grid = grid_from_columns(
        [stamp.to_pydatetime() for stamp in stamps],
        columns,
        values,
        [bool(value) for value in labels],
        [False] * len(frame),
    )
    index = grid.features.index(COMMAND)
    before = consistency.feature_scores(model, grid.values)
    predicted, _half = consistency.loop_expectation(model, grid.values)
    spoofed = grid.values.copy()
    finite = np.isfinite(predicted[:, index])
    spoofed[finite, index] = np.clip(predicted[finite, index], low, high)
    after = consistency.feature_scores(model, spoofed)
    fit = CoolingFit(**json.loads((ROOT / "experiments/2026-12-09-cooling-loop/fit.json").read_text()))
    names = grid.features
    def law_score(matrix: np.ndarray) -> np.ndarray:
        residual = np.abs(
            matrix[:, names.index(COMMAND)]
            - predict(fit, matrix[:, names.index("P1_PP04SP")], matrix[:, names.index("P1_TIT03")])
        )
        # Same scale the cooling score used would need the training residual. Report the raw
        # absolute error, and whether it exceeds the training 0.9999 quantile already stored
        # by recomputing it from the training command files above.
        return residual

    train_command = np.concatenate(command_values)
    # The law's training residual is not the command's distance from its range. Recompute it
    # on the training matrices the champion just built, which still hold the triple.
    train_residuals = []
    for trained in train_files:
        names_t = grid.features
        block = trained.values
        train_residuals.append(
            np.abs(
                block[:, names_t.index(COMMAND)]
                - predict(
                    fit,
                    block[:, names_t.index("P1_PP04SP")],
                    block[:, names_t.index("P1_TIT03")],
                )
            )
        )
    scale = max(float(np.quantile(np.concatenate(train_residuals), consistency.RESID_QUANTILE)), 1e-6)
    return {
        "rows": int(len(grid.timestamps)),
        "labelled_attack_fraction": float(np.mean(grid.attack)),
        "spoof_rows": int(finite.sum()),
        "champion_command_peak_before": _peak(before[:, index]),
        "champion_command_peak_after": _peak(after[:, index]),
        "champion_any_peak_before": _peak(before),
        "champion_any_peak_after": _peak(after),
        "law_score_peak_before": _peak(law_score(grid.values) / scale),
        "law_score_peak_after": _peak(law_score(spoofed) / scale),
        "law_threshold": 1.0,
    }


def _synthetic() -> dict[str, object]:
    """A plant that obeys the figure. The logged temperature is spoofed; the true one is kept."""
    rng = np.random.default_rng(1)
    n = 4000
    true_temperature = rng.uniform(10.0, 40.0, n)
    setpoint = rng.uniform(0.0, 100.0, n)
    active = (true_temperature >= 20.0) & (true_temperature < 30.0)
    command = np.where(active, setpoint, 0.0)
    # Attack: the logged temperature stays inside the band and a neighbour copies it.
    logged = true_temperature.copy()
    attack = np.zeros(n, dtype=bool)
    attack[2000:2500] = True
    logged[attack] = rng.uniform(22.0, 28.0, int(attack.sum()))
    command = command.copy()
    command[attack] = setpoint[attack]  # controller follows the spoof, so the pump stays on
    neighbour = logged + rng.normal(0.0, 0.05, n)
    fit_rows = ~attack
    from law import fit_cooling

    fit = fit_cooling(
        [(setpoint[fit_rows], command[fit_rows], logged[fit_rows])], synthetic_recovered=True
    )
    logged_error = np.abs(command - predict(fit, setpoint, logged))
    true_error = np.abs(command - predict(fit, setpoint, true_temperature))
    # Correlation of the logged temperature with its neighbour, attack versus normal.
    def corr(mask: np.ndarray) -> float:
        if mask.sum() < 10:
            return 0.0
        return float(np.corrcoef(logged[mask], neighbour[mask])[0, 1])

    return {
        "fit_gate": fit.gate,
        "fit_mae": fit.full_mae,
        "logged_attack_mae": float(logged_error[attack].mean()),
        "true_attack_mae": float(true_error[attack].mean()),
        "normal_mae": float(logged_error[fit_rows].mean()),
        "correlation_normal": corr(fit_rows),
        "correlation_attack": corr(attack),
        "law_sees_logged_spoof": bool(logged_error[attack].mean() > 5.0),
        "law_sees_true_temperature": bool(true_error[attack].mean() > 5.0),
    }


def main() -> int:
    """Score the synthetic plant first, then the HAI spoof."""
    synthetic = _synthetic()
    print(json.dumps({"synthetic": synthetic}, indent=2), flush=True)
    hai = _hai()
    print(json.dumps({"hai": hai}, indent=2), flush=True)
    (HERE / "score.json").write_text(
        json.dumps({"synthetic": synthetic, "hai": hai}, indent=2) + "\n", encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
