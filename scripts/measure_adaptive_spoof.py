"""Score a correlation-consistent spoof against the frozen champion.

Declared in ``experiments/2026-12-10-adaptive-spoof/DECLARATION.md`` before any arm is run.
Labels join by row, as in ``scripts/measure_haiend_internal.py``, and alerts go through
``phos.eval.baseline_table``. C is the unmodified champion, S1 the champion on the spoof,
S2 published simple-minmax on the spoof. HAI 23.05 and HAIEnd 23.05 are seen. Development only.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy
import pandas
from numpy.typing import NDArray

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from phos.atlas import consistency  # noqa: E402
from phos.atlas.texture_consistency import (  # noqa: E402
    TextureModel,
    fit_texture,
    kelmarsh_on_disk,
    texture_scores,
)
from phos.eval.baseline_alerts import _attack_intervals, _keep_top, _minmax_cells  # noqa: E402
from phos.eval.baseline_table import (  # noqa: E402
    MINMAX_DETECTOR,
    DetectorScore,
    FileScore,
    SeriesGrid,
    _score_detector,
    aggregate_scores,
    grid_from_columns,
)
from phos.eval.simple_iids import DISCRETE_THRESHOLD, RangeBound, fit_minmax  # noqa: E402

logger = logging.getLogger(__name__)

DATA = ROOT / "data"
OUT = ROOT / "experiments" / "2026-12-10-adaptive-spoof"
DETECTOR = "atlas-v1-consistency"

HAI_TRAINS = ("hai-train1.csv", "hai-train2.csv", "hai-train3.csv", "hai-train4.csv")
HAI_TESTS = (("hai-test1.csv", "label-test1.csv"), ("hai-test2.csv", "label-test2.csv"))
END_TRAINS = ("end-train1.csv", "end-train2.csv", "end-train3.csv", "end-train4.csv")
END_TESTS = (("end-test1.csv", "label-test1.csv"), ("end-test2.csv", "label-test2.csv"))
DECLARED_RUNS = (14, 38)

# Frozen in DECLARATION.md before any label was opened. Not tuned after.
SHIFT_SIGMAS = 3.0
PRE_SAMPLES = 600
MIN_PRE = 60
MAD_SCALE = 1.4826
SIGMA_FLOOR = 1e-12

_TIMESTAMP = frozenset({"timestamp", "time"})
_Float64 = NDArray[numpy.float64]
_Int = NDArray[numpy.int64]

Cell = tuple[int, str, float]


@dataclass(frozen=True)
class Corpus:
    """One seen corpus and the control row it has to reproduce."""

    name: str
    folder: str
    trains: tuple[str, ...]
    tests: tuple[tuple[str, str], ...]
    caught: int
    alerts: int
    quiet: int | None


CORPORA = {
    "hai": Corpus("hai", "hai-23.05", HAI_TRAINS, HAI_TESTS, 36, 73, 33),
    "haiend": Corpus("haiend", "haiend-23.05", END_TRAINS, END_TESTS, 48, 73, None),
}


def _signals(frame: pandas.DataFrame) -> list[str]:
    """Return value columns in file order."""
    return [
        str(column) for column in frame.columns if str(column).strip().lower() not in _TIMESTAMP
    ]


def _stamp(frame: pandas.DataFrame) -> str:
    """Return the timestamp column."""
    for column in frame.columns:
        if str(column).strip().lower() in _TIMESTAMP:
            return str(column)
    raise SystemExit("a recording has no timestamp column")


def _grid(
    frame: pandas.DataFrame, signals: Sequence[str], labels: Sequence[int] | None
) -> SeriesGrid:
    """Build a grid. ``labels=None`` means every row is attack-free."""
    stamps = pandas.to_datetime(frame[_stamp(frame)], utc=True)
    timestamps = [stamp.to_pydatetime() for stamp in stamps]
    values = (
        frame[list(signals)].apply(pandas.to_numeric, errors="coerce").to_numpy(dtype=numpy.float64)
    )
    attack = [False] * len(frame) if labels is None else [bool(value) for value in labels]
    return grid_from_columns(timestamps, list(signals), values, attack, [False] * len(frame))


def _runs(labels: Sequence[int]) -> int:
    """Return how many maximal runs of 1 ``labels`` holds."""
    count = 0
    previous = 0
    for value in labels:
        if value == 1 and previous != 1:
            count += 1
        previous = value
    return count


def _read_test(
    series: Path, answers: Path, expected: int
) -> tuple[pandas.DataFrame, list[int], list[str]]:
    """Read one scored file and its label file, joined later by row."""
    frame = pandas.read_csv(series)
    labels = pandas.read_csv(answers)
    if tuple(str(column) for column in labels.columns) != ("timestamp", "label"):
        raise SystemExit(f"{answers.name} is not timestamp,label")
    if len(frame) != len(labels):
        raise SystemExit(
            f"{series.name} has {len(frame)} rows and {answers.name} has {len(labels)}"
        )
    values = [int(value) for value in labels["label"]]
    found = _runs(values)
    if found != expected:
        raise SystemExit(f"{series.name} has {found} attack runs, declared {expected}")
    return frame, values, _signals(frame)


def _spans(attack: NDArray[numpy.bool_]) -> list[tuple[int, int]]:
    """Return inclusive (start, end) for each contiguous attack run."""
    starts, ends = consistency._runs(attack)
    return list(zip(starts.tolist(), ends.tolist(), strict=True))


def _robust(matrix: _Float64) -> tuple[_Float64, _Float64]:
    """Training median and robust standard deviation, one entry per signal."""
    center = numpy.median(matrix, axis=0)
    mad = numpy.median(numpy.abs(matrix - center), axis=0)
    return center, numpy.maximum(MAD_SCALE * mad, SIGMA_FLOOR)


def _moved(
    values: _Float64,
    attack: NDArray[numpy.bool_],
    spans: Sequence[tuple[int, int]],
    center: _Float64,
    sigma: _Float64,
    low: _Float64,
    high: _Float64,
) -> tuple[list[_Int], int]:
    """Return, per window, the columns the declared rule calls moved, and fallback windows."""
    chosen: list[_Int] = []
    fallback = 0
    for start, end in spans:
        look = values[max(0, start - PRE_SAMPLES) : start]
        quiet_rows = ~attack[max(0, start - PRE_SAMPLES) : start]
        quiet = look[quiet_rows]
        if quiet.shape[0] >= MIN_PRE:
            reference = numpy.median(quiet, axis=0)
        else:
            reference = center
            fallback += 1
        window = values[start : end + 1]
        shifted = numpy.abs(numpy.median(window, axis=0) - reference) > SHIFT_SIGMAS * sigma
        outside = numpy.any((window < low) | (window > high), axis=0)
        chosen.append(numpy.flatnonzero(shifted | outside))
    return chosen, fallback


def _spoof(
    values: _Float64,
    predicted: _Float64,
    spans: Sequence[tuple[int, int]],
    columns: Sequence[_Int],
    low: _Float64,
    high: _Float64,
) -> tuple[_Float64, int, list[int]]:
    """Replace moved columns inside each window. NaN predictions stay logged."""
    out = values.copy()
    nan_rows = 0
    per_window: list[int] = []
    for (start, end), cols in zip(spans, columns, strict=True):
        if cols.size == 0:
            per_window.append(0)
            continue
        block = predicted[start : end + 1][:, cols]
        finite = numpy.isfinite(block)
        missing = ~finite
        per_window.append(int(missing.any(axis=1).sum()))
        nan_rows += per_window[-1]
        region = out[start : end + 1]
        for index, column in enumerate(cols.tolist()):
            good = finite[:, index]
            clipped = numpy.clip(block[good, index], low[column], high[column])
            region[numpy.flatnonzero(good), column] = clipped
    return out, nan_rows, per_window


def _seconds(grid: SeriesGrid) -> _Float64:
    """Return unix seconds for a grid's timestamps."""
    return numpy.asarray([stamp.timestamp() for stamp in grid.timestamps], dtype=numpy.float64)


def _champion_cells(
    model: consistency.ConsistencyModel, grid: SeriesGrid, texture: TextureModel | None = None
) -> list[Cell]:
    """Budgeted alerts. Texture, when given, is fused by the per-sample maximum."""
    scored = consistency.feature_scores(model, grid.values)
    if texture is not None:
        scored = numpy.maximum(scored, texture_scores(texture, grid.values))
    rows, columns, values = consistency.budget_alerts(consistency.events(scored), _seconds(grid))
    return [
        (int(row), grid.features[int(column)], float(value))
        for row, column, value in zip(rows, columns, values, strict=True)
    ]


def _bounds(matrix: _Float64, features: Sequence[str]) -> dict[str, RangeBound]:
    """Published MinMax bounds. Analog columns get half the trained range as margin."""
    bounds: dict[str, RangeBound] = {}
    for index, name in enumerate(features):
        column = matrix[:, index]
        distinct = numpy.unique(column)
        low = float(column.min())
        high = float(column.max())
        if int(distinct.size) > DISCRETE_THRESHOLD:
            bounds[name] = RangeBound(low=low, high=high, margin=(high - low) / 2.0)
        else:
            bounds[name] = fit_minmax([float(value) for value in distinct.tolist()])
    return bounds


def _caught_flags(cells: Sequence[Cell], grid: SeriesGrid) -> list[bool]:
    """Whether each attack window contains a kept alert. Order matches ``_spans``."""
    kept = _keep_top(cells, grid.timestamps)
    flags = [
        any(interval.start <= detection.timestamp <= interval.end for detection in kept)
        for interval in _attack_intervals(grid)
    ]
    spans = _spans(grid.attack)
    if len(flags) != len(spans):
        raise SystemExit(f"attack intervals {len(flags)} disagree with runs {len(spans)}")
    return flags


def _attack_rows(
    series: str,
    grid: SeriesGrid,
    flags: Sequence[bool],
    columns: Sequence[_Int],
    nan_per_window: Sequence[int],
) -> list[dict[str, object]]:
    """One row per attack window: identity, whether it was caught, which columns moved."""
    rows: list[dict[str, object]] = []
    for index, ((start, end), caught) in enumerate(zip(_spans(grid.attack), flags, strict=True)):
        moved = columns[index] if columns else numpy.array([], dtype=numpy.int64)
        names = [grid.features[int(column)] for column in moved.tolist()]
        rows.append(
            {
                "id": f"{Path(series).stem}#{index + 1:02d}",
                "file": series,
                "start": start,
                "end": end,
                "rows": end - start + 1,
                "caught": caught,
                "n_moved": len(names),
                "moved": names,
                "nan_rows": nan_per_window[index] if nan_per_window else 0,
            }
        )
    return rows


def _fit(
    corpus: Corpus,
) -> tuple[
    consistency.ConsistencyModel,
    _Float64,
    _Float64,
    tuple[str, ...],
    dict[str, RangeBound],
    list[consistency.TrainFile],
]:
    """Fit the frozen champion and the published MinMax bounds on the attack-free files."""
    folder = DATA / corpus.folder
    grids: list[SeriesGrid] = []
    for name in corpus.trains:
        frame = pandas.read_csv(folder / name)
        grids.append(_grid(frame, _signals(frame), None))
    features = grids[0].features
    for grid in grids:
        if grid.features != features:
            raise SystemExit(f"{corpus.name}: training files do not share a feature list")
    trains = [consistency.TrainFile(values=grid.values, attack=grid.attack) for grid in grids]
    model = consistency.fit(trains)
    matrix = numpy.vstack([grid.values for grid in grids])
    center, sigma = _robust(matrix)
    bounds = _bounds(matrix, features)
    logger.info("%s fit: %d signals, %d live", corpus.name, len(features), int(model.live.size))
    return model, center, sigma, features, bounds, trains


def _kept_cells(cells: Sequence[Cell], grid: SeriesGrid) -> list[Cell]:
    """The alerts the budget keeps, as cells, so quiet counts the same rows the catch uses."""
    by_stamp = {stamp: index for index, stamp in enumerate(grid.timestamps)}
    kept: list[Cell] = []
    for item in _keep_top(cells, grid.timestamps):
        feature = item.feature if item.feature is not None else ""
        kept.append((by_stamp[item.timestamp], feature, float(item.score)))
    return kept


def _score_file(
    arm: str,
    series: str,
    grid: SeriesGrid,
    model: consistency.ConsistencyModel,
    center: _Float64,
    sigma: _Float64,
    bounds: dict[str, RangeBound] | None,
    texture: TextureModel | None = None,
) -> tuple[DetectorScore, dict[str, object]]:
    """Score one file. S1, S2 and T2 spoof first. T1 and T2 fuse the texture term."""
    spans = _spans(grid.attack)
    moved: list[_Int] = [numpy.array([], dtype=numpy.int64) for _ in spans]
    nan_per_window = [0 for _ in spans]
    fallback = 0
    nan_rows = 0
    scored = grid
    if arm in {"S1", "S2", "T2"}:
        moved, fallback = _moved(
            grid.values, grid.attack, spans, center, sigma, model.low, model.high
        )
        predicted, _half = consistency.loop_expectation(model, grid.values)
        spoofed, nan_rows, nan_per_window = _spoof(
            grid.values, predicted, spans, moved, model.low, model.high
        )
        scored = SeriesGrid(grid.timestamps, grid.features, spoofed, grid.attack, grid.unscored)
    if arm == "S2":
        if bounds is None:
            raise SystemExit("S2 needs MinMax bounds")
        raw = _minmax_cells(bounds, scored)
        reported = _kept_cells(raw, scored)
        score = _score_detector(MINMAX_DETECTOR, raw, scored)
    else:
        raw = _champion_cells(model, scored, texture if arm in {"T1", "T2"} else None)
        reported = raw
        score = _score_detector(DETECTOR, raw, scored)
    flags = _caught_flags(raw, scored)
    if sum(flags) != score.caught:
        raise SystemExit(f"{series}: per-attack catches {sum(flags)} disagree with {score.caught}")
    detail: dict[str, object] = {
        "file": series,
        "attacks": score.attacks,
        "caught": score.caught,
        "alerts": len(reported),
        "quiet_alerts": sum(1 for row, _name, _value in reported if not bool(scored.attack[row])),
        "nan_rows": nan_rows,
        "fallback_windows": fallback,
        "attack_rows": int(scored.attack.sum()),
        "scored_rows": int(scored.values.shape[0]),
        "attacks_detail": _attack_rows(series, scored, flags, moved, nan_per_window),
        "kept_alerts": [[int(row), column] for row, column, _value in reported],
    }
    if arm == "S2":
        detail["raw_cells"] = len(raw)
    return score, detail


def _as_int(value: object, label: str) -> int:
    """Return ``value`` when it is an int. Bool is rejected so a flag cannot pass as a count."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise SystemExit(f"{label} is not an int")
    return value


def _control_ok(corpus: Corpus) -> bool:
    """Return whether arm C on this corpus already reproduced its published row."""
    path = OUT / f"arm-{corpus.name}-C.json"
    if not path.is_file():
        logger.error("%s is missing; score C before another arm", path.name)
        return False
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        return False
    caught = raw.get("caught")
    alerts = raw.get("alerts")
    quiet = raw.get("quiet_alerts")
    attacks = raw.get("attacks")
    ok = (
        caught == corpus.caught
        and alerts == corpus.alerts
        and attacks == sum(DECLARED_RUNS)
        and (corpus.quiet is None or quiet == corpus.quiet)
    )
    if not ok:
        logger.error("control %s did not reproduce; refusing to score further", corpus.name)
    return bool(ok)


def _run(arm: str, corpus: Corpus) -> dict[str, object]:
    """Fit once and score both test files for one arm."""
    if arm != "C" and not _control_ok(corpus):
        raise SystemExit(2)
    model, center, sigma, features, bounds, trains = _fit(corpus)
    texture = fit_texture(trains) if arm in {"T1", "T2"} else None
    folder = DATA / corpus.folder
    files: list[FileScore] = []
    detail: list[dict[str, object]] = []
    for (series, answers), runs in zip(corpus.tests, DECLARED_RUNS, strict=True):
        frame, labels, _signals_found = _read_test(folder / series, folder / answers, runs)
        grid = _grid(frame, list(features), labels)
        score, row = _score_file(
            arm, series, grid, model, center, sigma, bounds if arm == "S2" else None, texture
        )
        files.append(FileScore(series, (score,)))
        detail.append(row)
    aggregate = aggregate_scores(files)[0]
    quiet = sum(_as_int(row["quiet_alerts"], "quiet_alerts") for row in detail)
    nan_rows = sum(_as_int(row["nan_rows"], "nan_rows") for row in detail)
    result: dict[str, object] = {
        "arm": arm,
        "corpus": corpus.name,
        "development_only": True,
        "signals": len(features),
        "live_signals": int(model.live.size),
        "caught": aggregate.caught,
        "attacks": aggregate.attacks,
        "alerts": sum(_as_int(row["alerts"], "alerts") for row in detail),
        "quiet_alerts": quiet,
        "nan_rows": nan_rows,
        "t2_signals": int(texture.use_t2.sum()) if texture is not None else 0,
        "files": detail,
    }
    if arm == "C":
        quiet_ok = corpus.quiet is None or quiet == corpus.quiet
        reproduced = (
            aggregate.caught == corpus.caught
            and aggregate.attacks == sum(DECLARED_RUNS)
            and result["alerts"] == corpus.alerts
            and quiet_ok
        )
        result["reproduced_published"] = reproduced
        if not reproduced:
            logger.error("control %s did not reproduce the published row", corpus.name)
    return result


def main(argv: Sequence[str] | None = None) -> int:
    """Score one arm on one corpus and write the row."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arm", choices=("C", "S1", "S2", "T1", "T2", "K"), required=True)
    parser.add_argument("--corpus", choices=tuple(CORPORA), default="hai")
    arguments = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if arguments.arm == "K":
        result = kelmarsh_on_disk(DATA / "kelmarsh")
        stem = "kelmarsh"
    else:
        corpus = CORPORA[str(arguments.corpus)]
        result = _run(str(arguments.arm), corpus)
        stem = corpus.name
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"arm-{stem}-{arguments.arm}.json"
    path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(
        f"{stem} {arguments.arm}: {result['caught']}/{result['attacks']} "
        f"alerts {result['alerts']} quiet {result['quiet_alerts']} "
        f"nan_rows {result['nan_rows']}"
    )
    if result.get("reproduced_published") is False:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
