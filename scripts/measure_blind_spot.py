"""E-0026: build the blind-spot map, file it before any label is read, then score it both ways.

Two phases, and the separation is the point rather than a convenience:

``--phase predict``
    Load the four attack-free training recordings, fit the frozen champion, measure each signal's
    normal movement, and write ``prediction-<corpus>.json`` plus ``model-<corpus>.npz``. **No label
    file is opened, referenced or reachable from this code path.** The file it writes is the
    prediction: one row per signal stating the smallest departure Atlas can turn into a threshold
    crossing.

``--phase score``
    Load that filed prediction, the fitted model and the two labelled recordings. For every
    labelled attack window, measure what each signal actually did, ask the filed map whether Atlas
    could have reported it, and compare against whether Atlas did. Both directions are counted: a
    departure predicted invisible that stays invisible is a **confirmed blind spot** and scores as
    correct; a departure predicted visible that Atlas misses is a **wrong prediction**. Two control
    rules are scored on the identical pairs, so the map has to beat a plain noise floor and a plain
    one-spread rule to be worth anything.

Splitting the phases is not ceremony. It means the prediction is a file on disk whose write time
precedes the labels being opened, and it means a reviewer can rerun the scoring without the map
having been able to see anything.

Usage::

    uv run python scripts/measure_blind_spot.py --phase predict --corpus hai
    uv run python scripts/measure_blind_spot.py --phase predict --corpus haiend
    uv run python scripts/measure_blind_spot.py --phase score --corpus hai
    uv run python scripts/measure_blind_spot.py --phase score --corpus haiend

Each corpus runs in its own process: the HAIEnd fit holds about 1.6 GB of training values and this
machine has 16 GB shared with other work. The training arrays are released before the map is
written.

Every number this produces is **development only**. HAI 23.05 and HAIEnd 23.05 are seen tier;
`FINDINGS.md` section 8. Nothing here changes the champion and nothing here is a detection result.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Final, TypedDict

import numpy
import pandas

ROOT = Path(__file__).resolve().parents[1]
for _entry in (ROOT, ROOT / "src"):
    if str(_entry) not in sys.path:
        sys.path.insert(0, str(_entry))

from phos.atlas import blind_spot, consistency  # noqa: E402
from phos.atlas.blind_spot import BlindSpotMap, Confusion, Rule, confusion  # noqa: E402
from phos.eval.baseline_table import (  # noqa: E402
    FileScore,
    SeriesGrid,
    _score_detector,
    aggregate_scores,
    grid_from_columns,
)

logger = logging.getLogger(__name__)

DATA: Final = ROOT / "data"
OUT: Final = ROOT / "experiments" / "2026-12-08-blind-spot"
_TIMESTAMP_COLUMNS: Final = frozenset({"timestamp", "time"})


class _Corpus(TypedDict):
    """Where one corpus lives and which files are which."""

    folder: str
    prefix: str
    trains: tuple[str, ...]
    tests: tuple[str, ...]


#: One corpus: where it lives, which files are which, and what it is called in a report.
CORPORA: Final[dict[str, _Corpus]] = {
    "hai": {
        "folder": "hai-23.05",
        "prefix": "hai",
        "trains": ("train1", "train2", "train3", "train4"),
        "tests": ("test1", "test2"),
    },
    "haiend": {
        "folder": "haiend-23.05",
        "prefix": "end",
        "trains": ("train1", "train2", "train3", "train4"),
        "tests": ("test1", "test2"),
    },
}
#: Attack runs each scored file declares, from the publisher's label summaries.
DECLARED_RUNS: Final = (14, 38)
#: The champion's own budgeted row, for the control arm to reproduce. `FINDINGS.md` section 1.
PUBLISHED_HAI: Final = (36, 52)

_Float = numpy.typing.NDArray[numpy.float64]
_Bool = numpy.typing.NDArray[numpy.bool_]


# ---------------------------------------------------------------------------- loading


def _signals(frame: pandas.DataFrame) -> list[str]:
    """Return the value columns of a HAI-family frame, in file order."""
    return [
        str(column)
        for column in frame.columns
        if str(column).strip().lower() not in _TIMESTAMP_COLUMNS
    ]


def _stamp_column(frame: pandas.DataFrame) -> str:
    """Return the frame's timestamp column, which the two recordings spell differently.

    Raises:
        SystemExit: If the frame has no timestamp column, since every later step needs one.
    """
    for column in frame.columns:
        if str(column).strip().lower() in _TIMESTAMP_COLUMNS:
            return str(column)
    raise SystemExit("a HAI-family frame has no timestamp column")


def _grid(
    frame: pandas.DataFrame, signals: Sequence[str], labels: Sequence[int] | None
) -> SeriesGrid:
    """Build a grid from a frame, a chosen signal list and optional labels.

    A training recording in this family carries no label column at all, so ``labels=None`` means
    every row is attack-free, which is what a training recording is.
    """
    stamps = pandas.to_datetime(frame[_stamp_column(frame)], utc=True)
    timestamps = [stamp.to_pydatetime() for stamp in stamps]
    values = (
        frame[list(signals)].apply(pandas.to_numeric, errors="coerce").to_numpy(dtype=numpy.float64)
    )
    attack = [False] * len(frame) if labels is None else [bool(value) for value in labels]
    return grid_from_columns(timestamps, list(signals), values, attack, [False] * len(frame))


def _folder(corpus: str) -> Path:
    """Return one corpus's directory."""
    return DATA / str(CORPORA[corpus]["folder"])


def _prefix(corpus: str) -> str:
    """Return one corpus's file name prefix."""
    return str(CORPORA[corpus]["prefix"])


def _train_grids(corpus: str) -> tuple[list[SeriesGrid], list[str]]:
    """Load one corpus's four attack-free training recordings.

    Returns:
        The grids and the signal list they share.

    Raises:
        SystemExit: If a recording is missing or does not share the first one's signals.
    """
    folder, prefix = _folder(corpus), _prefix(corpus)
    grids: list[SeriesGrid] = []
    signals: list[str] | None = None
    for tag in CORPORA[corpus]["trains"]:
        path = folder / f"{prefix}-{tag}.csv"
        frame = pandas.read_csv(path)
        names = _signals(frame)
        if signals is None:
            signals = names
        elif names != signals:
            raise SystemExit(f"{path.name} does not share the first training file's signals")
        grids.append(_grid(frame, names, None))
        logger.info("loaded %s: %d rows, %d signals", path.name, len(frame), len(names))
        del frame
    if signals is None:
        raise SystemExit(f"{corpus}: no training recording")
    return grids, signals


def _test_grids(corpus: str, signals: Sequence[str]) -> list[tuple[str, SeriesGrid]]:
    """Load one corpus's scored recordings with their labels.

    Raises:
        SystemExit: If a recording and its label file disagree in length, or the run count is not
            the declared one.
    """
    folder, prefix = _folder(corpus), _prefix(corpus)
    scored: list[tuple[str, SeriesGrid]] = []
    for tag, runs in zip(CORPORA[corpus]["tests"], DECLARED_RUNS, strict=True):
        frame = pandas.read_csv(folder / f"{prefix}-{tag}.csv")
        labels = pandas.read_csv(folder / f"label-{tag}.csv")
        if len(frame) != len(labels):
            raise SystemExit(f"{prefix}-{tag}: {len(frame)} rows against {len(labels)} labels")
        answers = [int(value) for value in labels["label"]]
        if _runs(answers) != runs:
            raise SystemExit(f"{prefix}-{tag} holds {_runs(answers)} attack runs, declared {runs}")
        scored.append((f"{prefix}-{tag}", _grid(frame, signals, answers)))
        logger.info("loaded %s with %d attack runs", f"{prefix}-{tag}", runs)
        del frame, labels
    return scored


def _runs(labels: Sequence[int]) -> int:
    """Return the number of maximal runs of ``1``."""
    count = 0
    previous = 0
    for value in labels:
        if value == 1 and previous != 1:
            count += 1
        previous = value
    return count


def _windows(attack: numpy.ndarray) -> list[tuple[int, int]]:
    """Return each attack window as ``(first row, last row)``, in order."""
    flags = attack.astype(numpy.int8)
    edges = numpy.diff(numpy.concatenate(([0], flags, [0])))
    starts = numpy.flatnonzero(edges == 1)
    ends = numpy.flatnonzero(edges == -1) - 1
    return [(int(a), int(b)) for a, b in zip(starts, ends, strict=True)]


def _seconds(grid: SeriesGrid) -> numpy.ndarray:
    """Return a grid's timestamps as unix seconds."""
    return numpy.asarray([stamp.timestamp() for stamp in grid.timestamps], dtype=numpy.float64)


# ---------------------------------------------------------------------------- phase 1: predict


def predict(corpus: str) -> dict[str, object]:
    """Fit the champion, derive the map, and write it. Never opens a label file."""
    grids, signals = _train_grids(corpus)
    train = [consistency.TrainFile(values=grid.values, attack=grid.attack) for grid in grids]
    logger.info("%s: fitting the frozen champion on %d signals", corpus, len(signals))
    model = consistency.fit(train)
    logger.info("%s: %d of %d signals modelled", corpus, int(model.live.size), len(signals))
    movement = blind_spot.movement_scales(train)
    blind = blind_spot.signal_map(model, signals, movement)
    payload = blind_spot.map_to_payload(blind)
    payload["corpus"] = corpus
    payload["signals_total"] = len(signals)
    payload["signals_modelled"] = int(model.live.size)
    payload["train_files"] = [f"{_prefix(corpus)}-{tag}.csv" for tag in CORPORA[corpus]["trains"]]
    payload["train_rows"] = int(sum(grid.values.shape[0] for grid in grids))
    payload["labels_read"] = False
    payload["development_only"] = True
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"prediction-{corpus}.json").write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8"
    )
    numpy.savez_compressed(
        OUT / f"model-{corpus}.npz",
        mean=model.mean,
        spread=model.spread,
        live=model.live,
        low=model.low,
        high=model.high,
        weights=model.weights,
        scale=model.scale,
        divisor=model.divisor,
    )
    logger.info("%s: wrote %s", corpus, OUT / f"prediction-{corpus}.json")
    return payload


def load_model(corpus: str) -> consistency.ConsistencyModel:
    """Rebuild the fitted champion from what the predict phase saved.

    Returns:
        The model, carrying the frozen windows it was fitted with.
    """
    saved = numpy.load(OUT / f"model-{corpus}.npz")
    return consistency.ConsistencyModel(
        mean=saved["mean"],
        spread=saved["spread"],
        live=saved["live"],
        low=saved["low"],
        high=saved["high"],
        weights=saved["weights"],
        scale=saved["scale"],
        divisor=saved["divisor"],
    )


# ---------------------------------------------------------------------------- phase 2: score


def _spoke(model: consistency.ConsistencyModel, values: _Float) -> tuple[_Bool, _Bool, _Bool]:
    """Return which channel crossed the threshold at each row and signal.

    This is the champion's own calibrated arithmetic read at its own threshold, before the event
    grouping and the alert budget, which is the right object for a per-signal map to be scored
    against: a signal either spoke at some row of the window or it did not.

    Args:
        model: The fitted champion.
        values: Rows by signals, raw units.

    Returns:
        ``(loop, range, either)`` boolean arrays, rows by signals.
    """
    loop, rng = consistency.feature_components(model, values)
    spoke_loop = loop > consistency.THRESHOLD
    spoke_range = rng > consistency.THRESHOLD
    return spoke_loop, spoke_range, (spoke_loop | spoke_range)


def score(corpus: str) -> dict[str, object]:
    """Apply the filed map to labelled data and count both directions.

    Raises:
        SystemExit: If the prediction file is absent, so scoring cannot quietly invent a map.
    """
    path = OUT / f"prediction-{corpus}.json"
    if not path.is_file():
        raise SystemExit(f"{path.name} is missing: run --phase predict first")
    blind: BlindSpotMap = blind_spot.map_from_payload(json.loads(path.read_text(encoding="utf-8")))
    if not any(signal.loop_floor is not None for signal in blind.signals):
        raise SystemExit(f"{path.name} holds no modelled signal")
    model = load_model(corpus)
    signals = blind.names()
    departure = blind_spot.departure_scales(blind)
    rules: dict[str, Rule] = {
        "map": blind_spot.rule_map(blind),
        "noise": blind_spot.rule_noise(blind),
        "magnitude": blind_spot.rule_magnitude(blind),
    }
    tallies: dict[str, Confusion] = {name: Confusion() for name in rules}
    per_signal: dict[int, dict[str, int]] = {
        signal.index: {"pairs": 0, "seen": 0, "blind": 0, "over": 0, "under": 0}
        for signal in blind.signals
    }
    by_ratio: dict[str, dict[str, int]] = {"below_one": {}, "above_one": {}}
    windows_detail: list[dict[str, object]] = []
    champion_files: list[FileScore] = []
    quiet = 0
    attacks = 0
    caught = 0
    agreed = 0
    for name, grid in _test_grids(corpus, signals):
        spoke_loop, spoke_range, spoke = _spoke(model, grid.values)
        seconds = _seconds(grid)
        rows, columns, values = consistency.budget_alerts(
            consistency.events(consistency.feature_scores(model, grid.values)), seconds
        )
        alerts = [
            (int(row), grid.features[int(column)], float(value))
            for row, column, value in zip(rows, columns, values, strict=True)
        ]
        champion_files.append(
            FileScore(name, (_score_detector(consistency.RESULT_NAME, alerts, grid),))
        )
        inside = sum(1 for row, _signal, _value in alerts if bool(grid.attack[int(row)]))
        quiet += len(alerts) - inside
        for start, end in _windows(grid.attack):
            attacks += 1
            state = blind_spot.window_state(grid.values, model, start, end, departure)
            hit = any(start <= row <= end for row in rows)
            caught += int(hit)
            departed = [int(column) for column in numpy.flatnonzero(state.departed).tolist()]
            observed = {column: bool(spoke[start : end + 1, column].any()) for column in departed}
            claims = {name: blind_spot.visible(state, rule) for name, rule in rules.items()}
            says = claims["map"]
            for rule_name, claim in claims.items():
                tallies[rule_name] = tallies[rule_name].merge(
                    confusion([(bool(claim[column]), observed[column]) for column in departed])
                )
            for column in departed:
                record = per_signal[column]
                record["pairs"] += 1
                predicted, seen = bool(says[column]), observed[column]
                if predicted and seen:
                    record["seen"] += 1
                    cell = "seen"
                elif predicted:
                    record["over"] += 1
                    cell = "over"
                elif seen:
                    record["under"] += 1
                    cell = "under"
                else:
                    record["blind"] += 1
                    cell = "blind"
                ratio = blind.signals[column].blind_ratio
                band = "above_one" if ratio is not None and ratio > 1.0 else "below_one"
                by_ratio[band][cell] = by_ratio[band].get(cell, 0) + 1
            predicted_any = bool(says[state.departed].any())
            agreed += int(predicted_any == hit)
            window_loop = numpy.where(
                state.departed, spoke_loop[start : end + 1].max(axis=0), False
            )
            window_range = numpy.where(
                state.departed, spoke_range[start : end + 1].max(axis=0), False
            )
            windows_detail.append(
                {
                    "file": name,
                    "attack": attacks,
                    "start": start,
                    "end": end,
                    "rows": end - start + 1,
                    "departed_signals": len(departed),
                    "predicted_any_visible": predicted_any,
                    "caught_by_budget": hit,
                    "signal_channel_loop": int(window_loop.sum()),
                    "signal_channel_range": int(window_range.sum()),
                }
            )
        del spoke_loop, spoke_range, spoke
        logger.info("%s: %d alerts, %d inside an attack", name, len(alerts), inside)
    aggregate = aggregate_scores(champion_files)[0]
    result: dict[str, object] = {
        "corpus": corpus,
        "development_only": True,
        "champion": {
            "caught": aggregate.caught,
            "attacks": aggregate.attacks,
            "alerts": aggregate.alerts,
            "quiet_alerts": quiet,
        },
        "rules": {
            name: {
                "seen": tally.seen,
                "over_promised": tally.over_promised,
                "under_promised": tally.under_promised,
                "blind": tally.blind,
                "total": tally.total,
                "correct": tally.correct,
                "accuracy": tally.accuracy,
                "promise_kept": tally.promise_kept,
            }
            for name, tally in tallies.items()
        },
        "window_agreement": {"agreed": agreed, "attacks": attacks},
        "by_blind_ratio": by_ratio,
        "signals": {
            signal.name: {
                **per_signal[signal.index],
                "modelled": signal.modelled,
                "informative_partners": signal.informative_partners,
                "effective_partners": signal.effective_partners,
                "blind_ratio": signal.blind_ratio,
                "loop_floor": signal.loop_floor,
                "residual_scale": signal.residual_scale,
                "divisor": signal.divisor,
                "movement_scale": signal.movement_scale,
            }
            for signal in blind.signals
        },
        "windows": windows_detail,
    }
    (OUT / f"scored-{corpus}.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    return result


def main(argv: Sequence[str] | None = None) -> int:
    """Run one phase for one corpus. Returns a process exit code."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=("predict", "score"), required=True)
    parser.add_argument("--corpus", choices=tuple(CORPORA), required=True)
    arguments = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if arguments.phase == "predict":
        print(json.dumps(_predict_summary(predict(arguments.corpus)), indent=2))
        return 0
    result = score(arguments.corpus)
    print(json.dumps(_score_summary(result), indent=2))
    return 0


def _predict_summary(result: dict[str, object]) -> dict[str, object]:
    """Return the short form of a prediction worth printing."""
    signals = result["signals"]
    assert isinstance(signals, list)
    rows = [row for row in signals if isinstance(row, dict)]
    blind = [
        row
        for row in rows
        if isinstance(row.get("blind_ratio"), float) and row["blind_ratio"] > 1.0
    ]
    return {
        "corpus": result["corpus"],
        "signals": result["signals_total"],
        "modelled": result["signals_modelled"],
        "predicted_blind": len(blind),
        "mean_partners": round(
            sum(float(row["informative_partners"]) for row in rows if row["modelled"])
            / max(1, sum(1 for row in rows if row["modelled"])),
            2,
        ),
        "development_only": True,
    }


def _score_summary(result: dict[str, object]) -> dict[str, object]:
    """Return the short form of a scoring run worth printing."""
    return {
        "corpus": result["corpus"],
        "champion": result["champion"],
        "rules": result["rules"],
        "window_agreement": result["window_agreement"],
        "by_blind_ratio": result["by_blind_ratio"],
        "development_only": True,
    }


if __name__ == "__main__":
    raise SystemExit(main())
