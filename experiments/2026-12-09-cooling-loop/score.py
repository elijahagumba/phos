"""Fit the cooling-loop law, then score it against the frozen champion.

Labels are opened only after ``fit.json`` is written. The champion must reproduce 36/52
on this machine or the comparison is abandoned.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "src"), str(Path(__file__).resolve().parent)]

from attacks import ATTACKS, ManualAttack  # noqa: E402
from law import CoolingFit, Series, fit_cooling, predict, self_check  # noqa: E402
from phos.atlas import consistency  # noqa: E402
from phos.atlas.consistency_windows import FROZEN_WINDOWS  # noqa: E402
from phos.eval.baseline_alerts import _attack_intervals, _keep_top  # noqa: E402
from phos.eval.baseline_table import (  # noqa: E402
    SeriesGrid,
    _score_detector,
    grid_from_columns,
)

DATA = ROOT / "data" / "hai-23.05"
HERE = Path(__file__).resolve().parent
TRIPLE = ("P1_PP04", "P1_PP04SP", "P1_TIT03")
TRAIN = tuple(DATA / f"hai-train{i}.csv" for i in range(1, 5))
TESTS = (
    (DATA / "hai-test1.csv", DATA / "label-test1.csv"),
    (DATA / "hai-test2.csv", DATA / "label-test2.csv"),
)
COMMAND = "P1_PP04"
SETPOINT = "P1_PP04SP"
TEMPERATURE = "P1_TIT03"
# The manual stamps attacks to the minute. Two windows in the first pass sat 33s and 52s
# after that minute, so a 30s gate left them unnamed. 90s is one minute plus the
# manual's own rounding, and it does not change the detector.
MATCH_SECONDS = 90
DURATION_SECONDS = 15


def _columns(path: Path, columns: tuple[str, ...]) -> pd.DataFrame:
    frame = pd.read_csv(path, usecols=["timestamp", *columns])
    stamps = pd.to_datetime(frame["timestamp"], utc=True)
    if len(stamps) > 2:
        step = (stamps.iloc[1] - stamps.iloc[0]).total_seconds()
        if step != 1.0:
            raise ValueError(f"{path.name} is not 1-second data (step {step})")
    return frame


def _series_from(frame: pd.DataFrame) -> Series:
    return (
        frame[SETPOINT].to_numpy(dtype=np.float64),
        frame[COMMAND].to_numpy(dtype=np.float64),
        frame[TEMPERATURE].to_numpy(dtype=np.float64),
    )


def _grid(frame: pd.DataFrame, columns: list[str], labels: list[int] | None) -> SeriesGrid:
    stamps = pd.to_datetime(frame["timestamp"], utc=True)
    values = frame[columns].apply(pd.to_numeric, errors="coerce").to_numpy(dtype=np.float64)
    attack = [False] * len(frame) if labels is None else [bool(v) for v in labels]
    return grid_from_columns(
        [stamp.to_pydatetime() for stamp in stamps],
        columns,
        values,
        attack,
        [False] * len(frame),
    )


def _calibrated_scores(fit: CoolingFit, train: list[Series], test: Series) -> np.ndarray:
    """One column of champion-scaled command residual. Training rows calibrate it."""
    chunks: list[np.ndarray] = []
    per_file: list[np.ndarray] = []
    for setpoint, command, temperature in train:
        aligned_sp, aligned_pp, aligned_t = (
            (setpoint, command, temperature)
            if fit.lag == 0
            else (setpoint[:-fit.lag], command[fit.lag :], temperature[fit.lag :])
        )
        residual = np.abs(aligned_pp - predict(fit, aligned_sp, aligned_t))
        full = np.zeros(command.shape, dtype=np.float64)
        full[fit.lag :] = residual
        chunks.append(residual)
        per_file.append(full)
    scale = max(float(np.quantile(np.concatenate(chunks), consistency.RESID_QUANTILE)), 1e-6)
    peaks: list[float] = []
    detrended_train: list[np.ndarray] = []
    for full in per_file:
        scored = consistency._detrend(
            (full / scale).astype(np.float32).reshape(-1, 1), FROZEN_WINDOWS
        )
        detrended_train.append(scored)
        for _s, _e, peak, _at, _j in consistency._all_episodes(
            scored, consistency.THRESHOLD, FROZEN_WINDOWS.feature_gap
        ):
            peaks.append(peak)
    divisor = 1.0
    if len(peaks) >= consistency.CALIBRATION_RANK:
        divisor = max(1.0, sorted(peaks)[-consistency.CALIBRATION_RANK])
    setpoint, command, temperature = test
    full = np.zeros(command.shape, dtype=np.float64)
    if fit.lag == 0:
        full = np.abs(command - predict(fit, setpoint, temperature))
    else:
        full[fit.lag :] = np.abs(
            command[fit.lag :] - predict(fit, setpoint[:-fit.lag], temperature[fit.lag :])
        )
    detrended = consistency._detrend(
        (full / scale).astype(np.float32).reshape(-1, 1), FROZEN_WINDOWS
    )
    return (detrended / np.float32(divisor)).astype(np.float32)


def _score_grid(
    name: str, grid: SeriesGrid, scores: np.ndarray
) -> tuple[dict[str, object], list[bool]]:
    if scores.shape != (len(grid.timestamps), grid.values.shape[1]):
        raise ValueError(
            f"{name}: scores {scores.shape} do not match the grid "
            f"({len(grid.timestamps)}, {grid.values.shape[1]})"
        )
    seconds = np.asarray([stamp.timestamp() for stamp in grid.timestamps], dtype=np.float64)
    rows, cols, values = consistency.budget_alerts(
        consistency.events(scores, windows=FROZEN_WINDOWS), seconds, FROZEN_WINDOWS
    )
    cells = [
        (int(row), grid.features[int(col)], float(value))
        for row, col, value in zip(rows, cols, values, strict=True)
    ]
    scored = _score_detector(name, cells, grid)
    kept = _keep_top(cells, grid.timestamps)
    intervals = _attack_intervals(grid)
    caught = [
        any(interval.start <= hit.timestamp <= interval.end for hit in kept)
        for interval in intervals
    ]
    if sum(caught) != scored.caught:
        raise RuntimeError(f"{name}: per-window catches {sum(caught)} != scorer {scored.caught}")
    inside = sum(1 for row, _col, _value in cells if bool(grid.attack[row]))
    return (
        {
            "caught": scored.caught,
            "attacks": scored.attacks,
            "alerts": len(cells),
            "quiet": len(cells) - inside,
        },
        caught,
    )


def _window_times(grid: SeriesGrid) -> list[tuple[datetime, datetime]]:
    intervals = _attack_intervals(grid)
    return [(interval.start, interval.end) for interval in intervals]


def _match(
    windows: list[tuple[str, datetime, datetime, bool, bool]],
) -> list[dict[str, object]]:
    used: set[int] = set()
    rows: list[dict[str, object]] = []
    for attack in ATTACKS:
        start = pd.Timestamp(attack.start, tz="UTC").to_pydatetime()
        best: tuple[float, int] | None = None
        for index, (_file, window_start, window_end, _loop, _champion) in enumerate(windows):
            if index in used:
                continue
            delta = abs((window_start - start).total_seconds())
            duration = (window_end - window_start).total_seconds() + 1
            if delta <= MATCH_SECONDS and abs(duration - attack.duration_seconds) <= DURATION_SECONDS:
                if best is None or delta < best[0]:
                    best = (delta, index)
        if best is None:
            rows.append({"id": attack.attack_id, "matched": False, "cooling": attack.cooling})
            continue
        used.add(best[1])
        file, window_start, window_end, loop, champion = windows[best[1]]
        rows.append(
            {
                "id": attack.attack_id,
                "matched": True,
                "cooling": attack.cooling,
                "controller": attack.controller,
                "file": file,
                "start": window_start.isoformat(),
                "end": window_end.isoformat(),
                "loop": loop,
                "champion": champion,
            }
        )
    unmatched = [index for index in range(len(windows)) if index not in used]
    return rows + [{"unmatched_window": index} for index in unmatched]


def _fit_and_write() -> CoolingFit:
    recovered = self_check()
    if not recovered:
        raise RuntimeError("the fitter did not recover a planted cooling law")
    series: list[Series] = []
    for path in TRAIN:
        frame = _columns(path, TRIPLE)
        finite = np.isfinite(frame[list(TRIPLE)].to_numpy(dtype=np.float64)).all(axis=1)
        kept = frame.loc[finite]
        series.append(_series_from(kept))
        print(f"train {path.name}: {len(kept)} finite rows", flush=True)
    fit = fit_cooling(series, synthetic_recovered=recovered)
    (HERE / "fit.json").write_text(json.dumps(fit.to_json(), indent=2) + "\n", encoding="utf-8")
    print(json.dumps(fit.to_json(), indent=2), flush=True)
    return fit


def _loop_scores(fit: CoolingFit) -> tuple[list[dict[str, object]], list[tuple[str, datetime, datetime, bool]]]:
    train: list[Series] = []
    for path in TRAIN:
        frame = _columns(path, TRIPLE)
        finite = np.isfinite(frame[list(TRIPLE)].to_numpy(dtype=np.float64)).all(axis=1)
        train.append(_series_from(frame.loc[finite]))
    summaries: list[dict[str, object]] = []
    windows: list[tuple[str, datetime, datetime, bool]] = []
    for series_path, label_path in TESTS:
        frame = _columns(series_path, TRIPLE)
        labels = [int(v) for v in pd.read_csv(label_path)["label"]]
        if len(labels) != len(frame):
            raise ValueError(f"{series_path.name} rows do not match its labels")
        grid = _grid(frame, list(TRIPLE), labels)
        # Residuals are computed on the grid, whose non-finite rows are already gone.
        names = grid.features
        test = (
            grid.values[:, names.index(SETPOINT)],
            grid.values[:, names.index(COMMAND)],
            grid.values[:, names.index(TEMPERATURE)],
        )
        residual = _calibrated_scores(fit, train, test)
        # The scorer's column index is into ``scores``, which must line up with grid.features.
        scores = np.zeros((len(grid.timestamps), len(names)), dtype=np.float32)
        scores[:, names.index(COMMAND)] = residual[:, 0]
        summary, caught = _score_grid("cooling-law", grid, scores)
        summary["file"] = series_path.name
        summaries.append(summary)
        for (start, end), hit in zip(_window_times(grid), caught, strict=True):
            windows.append((series_path.name, start, end, hit))
        print(series_path.name, summary, flush=True)
    return summaries, windows


def _champion() -> tuple[dict[str, object], list[tuple[str, datetime, datetime, bool]]]:
    first = pd.read_csv(TRAIN[0], nrows=0)
    columns = [str(c) for c in first.columns if str(c) != "timestamp"]
    train_files: list[consistency.TrainFile] = []
    for path in TRAIN:
        frame = _columns(path, tuple(columns))
        grid = _grid(frame, columns, None)
        train_files.append(consistency.TrainFile(values=grid.values, attack=grid.attack))
        print(f"champion fit file {path.name}: {grid.values.shape}", flush=True)
    model = consistency.fit(train_files)
    print(f"champion live signals {int(model.live.size)}", flush=True)
    total = {"caught": 0, "attacks": 0, "alerts": 0, "quiet": 0}
    windows: list[tuple[str, datetime, datetime, bool]] = []
    for series_path, label_path in TESTS:
        frame = _columns(series_path, tuple(columns))
        labels = [int(v) for v in pd.read_csv(label_path)["label"]]
        grid = _grid(frame, columns, labels)
        scores = consistency.feature_scores(model, grid.values)
        summary, caught = _score_grid("atlas-v1-consistency", grid, scores)
        for key in total:
            total[key] += int(summary[key])
        for (start, end), hit in zip(_window_times(grid), caught, strict=True):
            windows.append((series_path.name, start, end, hit))
        print(series_path.name, summary, flush=True)
    return total, windows


def main() -> int:
    """Fit, and unless ``--fit-only`` is set, score once."""
    fit = _fit_and_write()
    if "--fit-only" in sys.argv:
        return 0
    loop_summary, loop_windows = _loop_scores(fit)
    champion_total, champion_windows = _champion()
    if (champion_total["caught"], champion_total["attacks"]) != (36, 52):
        payload = {"abandoned": True, "champion": champion_total, "loop": loop_summary}
        (HERE / "score.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        print("ABANDONED", json.dumps(champion_total), flush=True)
        return 1
    joined: list[tuple[str, datetime, datetime, bool, bool]] = []
    for loop_row, champion_row in zip(loop_windows, champion_windows, strict=True):
        if loop_row[0] != champion_row[0] or loop_row[1] != champion_row[1]:
            raise RuntimeError("loop and champion windows are not the same windows")
        joined.append((loop_row[0], loop_row[1], loop_row[2], loop_row[3], champion_row[3]))
    overlap = _match(joined)
    cooling = [row for row in overlap if row.get("cooling") and row.get("matched")]
    payload = {
        "fit_bar_met": fit.fit_bar_met,
        "loop": loop_summary,
        "loop_caught": sum(int(row["caught"]) for row in loop_summary),
        "loop_attacks": sum(int(row["attacks"]) for row in loop_summary),
        "loop_alerts": sum(int(row["alerts"]) for row in loop_summary),
        "loop_quiet": sum(int(row["quiet"]) for row in loop_summary),
        "champion": champion_total,
        "cooling_caught_by_loop": sum(1 for row in cooling if row.get("loop")),
        "cooling_caught_by_champion": sum(1 for row in cooling if row.get("champion")),
        "cooling_n": len(cooling),
        "loop_only": [
            row["id"] for row in overlap if row.get("matched") and row.get("loop") and not row.get("champion")
        ],
        "champion_only": [
            row["id"] for row in overlap if row.get("matched") and row.get("champion") and not row.get("loop")
        ],
        "both": [
            row["id"] for row in overlap if row.get("matched") and row.get("loop") and row.get("champion")
        ],
        "attacks": overlap,
    }
    (HERE / "score.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: payload[key] for key in payload if key != "attacks"}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
