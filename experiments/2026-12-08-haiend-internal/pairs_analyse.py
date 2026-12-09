"""E-0025 follow-up, stage 2: what fired, on which family, and what it depends on.

Stage 1 (``pairs_fit.py``) fitted the ``combined`` arm and wrote the kept alerts plus the loop
weights. This stage answers the question those alerts raise:

1. Which signal column does each alert land on, and is it a ``DM-`` process measurement or a
   controller-logic output?
2. Of the alerts that land inside a labelled attack, which signals recur?
3. For those signals, which other signals does the ridge regression lean on hardest? The weights
   array has one column per predicted signal and one row per (predictor, lag), so a predicted
   signal's own rows are zero and every non-zero row is a partner.
4. Are those partners from the other family?

Reads ``pairs-model.npz`` and ``pairs-alerts.npz``; writes ``pairs.json`` and prints the tables the
write-up quotes. Development only: HAI 23.05 is a seen corpus.

Usage::

    uv run python experiments/2026-12-08-haiend-internal/pairs_analyse.py
"""

from __future__ import annotations

import json
import logging
import sys
from collections import Counter
from pathlib import Path
from typing import Final

import numpy
import pandas

ROOT = Path(__file__).resolve().parents[2]
for _entry in (ROOT, ROOT / "src"):
    if str(_entry) not in sys.path:
        sys.path.insert(0, str(_entry))

from phos.atlas import consistency  # noqa: E402
from phos.eval.baseline_table import SeriesGrid, grid_from_columns  # noqa: E402

logger = logging.getLogger(__name__)

HERE: Final = Path(__file__).resolve().parent
DATA: Final = ROOT / "data" / "haiend-23.05"
TESTS: Final = (("end-test1.csv", "label-test1.csv"), ("end-test2.csv", "label-test2.csv"))
_TIMESTAMP_NAMES: Final = frozenset({"timestamp", "time"})

#: How many partners to report per firing signal.
PARTNERS: Final = 6


def _family(column: str) -> str:
    return "measurement" if column.startswith("DM-") else "logic"


def _stamp_column(frame: pandas.DataFrame) -> str:
    for column in frame.columns:
        if str(column).strip().lower() in _TIMESTAMP_NAMES:
            return str(column)
    raise ValueError("a recording has no timestamp column")


def _grid(frame: pandas.DataFrame, columns: list[str], labels: list[int] | None) -> SeriesGrid:
    stamps = pandas.to_datetime(frame[_stamp_column(frame)], utc=True)
    values = (
        frame[list(columns)].apply(pandas.to_numeric, errors="coerce").to_numpy(dtype=numpy.float64)
    )
    attack = [False] * len(frame) if labels is None else [bool(v) for v in labels]
    return grid_from_columns(
        [stamp.to_pydatetime() for stamp in stamps],
        list(columns),
        values,
        attack,
        [False] * len(frame),
    )


def _partners(
    weights: numpy.ndarray,
    signals: numpy.ndarray,
    live: numpy.ndarray,
    lags: numpy.ndarray,
    column: int,
    n: int,
) -> list[dict[str, object]]:
    """Top partners of one predicted signal, by absolute coefficient summed over lags.

    Layout, from `_fit_loop`: ``weights`` is ``(n_live * len(lags) + 1, n_live)``. Row
    ``lag_index * n_live + j`` is predictor ``live[j]`` at ``lags[lag_index]``; column ``k`` is the
    signal ``live[k]`` being predicted. A predicted signal's own rows are excluded at fit time, so
    they are exactly zero here and never appear as partners.
    """
    n_live = live.size
    position = int(numpy.flatnonzero(live == column)[0])
    coefficients = weights[:-1, position].reshape(len(lags), n_live)
    total = numpy.abs(coefficients).sum(axis=0)
    total[position] = 0.0
    order = numpy.argsort(-total)[:n]
    out: list[dict[str, object]] = []
    for j in order:
        if total[j] <= 0:
            continue
        partner = str(signals[live[j]])
        out.append(
            {
                "partner": partner,
                "family": _family(partner),
                "sum_abs_coefficient": float(total[j]),
                "lag0_coefficient": float(coefficients[0, j]),
                "per_lag": [float(v) for v in coefficients[:, j]],
            }
        )
    return out


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    model_file = numpy.load(HERE / "pairs-model.npz", allow_pickle=False)
    signals = model_file["signals"]
    live = model_file["live"]
    weights = model_file["weights"]
    lags = model_file["lags"]
    alert_file = numpy.load(HERE / "pairs-alerts.npz", allow_pickle=False)

    live_names = [str(signals[int(i)]) for i in live]
    live_families = Counter(_family(name) for name in live_names)
    print(f"live signals: {len(live_names)}  {dict(live_families)}")
    print(f"weights shape {weights.shape}, lags {lags.tolist()}")

    # ---------------------------------------------------------------- which signals fired
    rows_all: list[dict[str, object]] = []
    for series, answers in TESTS:
        stem = Path(series).stem
        rows = alert_file[f"{stem}__rows"]
        cols = alert_file[f"{stem}__cols"]
        vals = alert_file[f"{stem}__vals"]
        attack = alert_file[f"{stem}__attack"]
        spans = alert_file[f"{stem}__windows"]
        for row, col, val in zip(rows.tolist(), cols.tolist(), vals.tolist(), strict=True):
            inside = bool(attack[row])
            window = next(
                (i for i, (s, e) in enumerate(spans.tolist()) if s <= row < e),
                None,
            )
            rows_all.append(
                {
                    "file": series,
                    "row": int(row),
                    "column": int(col),
                    "signal": str(signals[int(col)]),
                    "family": _family(str(signals[int(col)])),
                    "score": float(val),
                    "inside_attack": inside,
                    "window": window,
                    "second_alert": float(val) < 0.01,
                }
            )

    inside = [r for r in rows_all if r["inside_attack"]]
    quiet = [r for r in rows_all if not r["inside_attack"]]
    windows_hit = len({(r["file"], r["window"]) for r in inside})
    print(f"\nalerts: {len(rows_all)} total, {len(inside)} inside an attack, {len(quiet)} quiet")
    print(f"attack windows with at least one alert: {windows_hit} of 52")

    fired: Counter[tuple[str, str]] = Counter((str(r["signal"]), str(r["family"])) for r in inside)
    fired_quiet: Counter[str] = Counter(str(r["signal"]) for r in quiet)

    table = []
    for (signal, family), count in fired.most_common():
        windows = len({r["window"] for r in inside if r["signal"] == signal})
        table.append(
            {
                "signal": signal,
                "family": family,
                "alerts_inside_attack": count,
                "distinct_windows": windows,
                "alerts_quiet": fired_quiet.get(signal, 0),
            }
        )

    print("\n| signal | family | alerts inside attack | attack windows | quiet alerts |")
    print("|---|---|---:|---:|---:|")
    for item in table:
        print(
            f"| `{item['signal']}` | {item['family']} | {item['alerts_inside_attack']} | "
            f"{item['distinct_windows']} | {item['alerts_quiet']} |"
        )

    inside_family = Counter(str(r["family"]) for r in inside)
    quiet_family = Counter(str(r["family"]) for r in quiet)
    print(f"\nfamilies of firing signals, inside attack: {dict(inside_family)}")
    print(f"families of firing signals, quiet:        {dict(quiet_family)}")

    # ---------------------------------------------------------------- partners of the top signals
    analysis = []
    for item in table[:8]:
        column = int(numpy.flatnonzero(signals == item["signal"])[0])
        if column not in set(live.tolist()):
            item["partners"] = []
            item["note"] = "not live: the fit had no spread for it"
            analysis.append(item)
            continue
        partners = _partners(weights, signals, live, lags, column, PARTNERS)
        cross = sum(1 for p in partners if p["family"] != item["family"])
        item["partners"] = partners
        item["partners_across_families"] = cross
        analysis.append(item)
        print(f"\n{item['signal']} ({item['family']}, {item['alerts_inside_attack']} attack alerts)")
        for partner in partners:
            mark = "CROSS" if partner["family"] != item["family"] else "same "
            print(
                f"  {mark} {partner['partner']:<22} {partner['family']:<12} "
                f"sum|coef|={partner['sum_abs_coefficient']:.3f}  lag0={partner['lag0_coefficient']:+.3f}"
            )

    # ---------------------------------------------------------------- which component fired
    component = []
    for series, answers in TESTS:
        frame = pandas.read_csv(DATA / series)
        columns = [str(c) for c in frame.columns if str(c).strip().lower() not in _TIMESTAMP_NAMES]
        labels = [int(v) for v in pandas.read_csv(DATA / answers)["label"]]
        grid = _grid(frame, columns, labels)
        del frame
        reconstructed = consistency.ConsistencyModel(
            mean=model_file["mean"],
            spread=model_file["spread"],
            live=numpy.asarray(model_file["live"], dtype=numpy.int64),
            low=model_file["low"],
            high=model_file["high"],
            weights=model_file["weights"],
            scale=model_file["scale"],
            divisor=model_file["divisor"],
            windows=consistency.FROZEN_WINDOWS,
        )
        loop, rng = consistency.feature_components(reconstructed, grid.values)
        for entry in rows_all:
            if entry["file"] != series:
                continue
            row = int(entry["row"])
            col = int(entry["column"])
            entry["loop"] = float(loop[row, col])
            entry["range"] = float(rng[row, col])
            entry["driver"] = "loop" if entry["loop"] >= entry["range"] else "range"
        del loop, rng, grid

    drivers = Counter(str(r["driver"]) for r in inside)
    print(f"\ncomponent driving attack alerts: {dict(drivers)}")
    quiet_drivers = Counter(str(r["driver"]) for r in quiet)
    print(f"component driving quiet alerts:  {dict(quiet_drivers)}")

    # ---------------------------------------------------------------- window detail
    detail_file = HERE / "pairs-windows.json"
    needs: dict[str, set[str]] = {}
    for item in analysis[:3]:
        signals_needed = {str(item["signal"])}
        for partner in item["partners"][:2]:  # type: ignore[index]
            signals_needed.add(str(partner["partner"]))
        needs[str(item["signal"])] = signals_needed

    # One window per top signal, the earliest alert that lands inside an attack.
    chosen: list[dict[str, object]] = []
    used: set[tuple[str, int]] = set()
    for item in analysis[:3]:
        candidates = sorted(
            (r for r in inside if r["signal"] == item["signal"]),
            key=lambda r: (r["file"], int(r["row"])),
        )
        for candidate in candidates:
            key = (str(candidate["file"]), int(candidate["window"]))
            if key in used:
                continue
            used.add(key)
            chosen.append(
                {
                    "signal": item["signal"],
                    "family": item["family"],
                    "file": candidate["file"],
                    "row": candidate["row"],
                    "window": candidate["window"],
                    "partners": [str(p["partner"]) for p in item["partners"][:2]],  # type: ignore[index]
                    "partner_families": [str(p["family"]) for p in item["partners"][:2]],  # type: ignore[index]
                }
            )
            break

    print("\nchosen windows for the raw time series:")
    for choice in chosen:
        print(f"  {choice['signal']} in {choice['file']} window {choice['window']} at row {choice['row']}")

    payload = {
        "development_only": True,
        "live_signals": len(live_names),
        "live_families": dict(live_families),
        "alerts_total": len(rows_all),
        "alerts_inside_attack": len(inside),
        "alerts_quiet": len(quiet),
        "windows_hit": windows_hit,
        "families_inside_attack": dict(inside_family),
        "families_quiet": dict(quiet_family),
        "driver_inside_attack": dict(drivers),
        "driver_quiet": dict(quiet_drivers),
        "firing": table,
        "top_analysis": analysis,
        "chosen_windows": chosen,
        "alerts": rows_all,
    }
    (HERE / "pairs.json").write_text(json.dumps(payload, indent=2, default=str) + "\n", encoding="utf-8")
    detail_file.write_text(json.dumps(chosen, indent=2) + "\n", encoding="utf-8")
    print("\nwrote pairs.json and pairs-windows.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
