"""E-0025 follow-up, stage 5: print the raw numbers around an alert, for both sides of the pair.

Every other stage summarises. This one exists so a person can look at the values and decide for
themselves whether the relationship the ridge found is physical or an artefact of the fit. For each
chosen alert it prints rows before, during and after the attack onset, for the signal that fired and
for the partner the model leans on hardest, plus the model's own prediction for the firing signal
so the departure can be read in the signal's own units.

Reads ``pairs-windows.json`` and ``pairs-model.npz``; writes ``pairs-series.json`` and prints tables.
Development only.

Usage::

    uv run python experiments/2026-12-08-haiend-internal/pairs_series.py
"""

from __future__ import annotations

import json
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

HERE: Final = ROOT / "experiments" / "2026-12-08-haiend-internal"
DATA: Final = ROOT / "data" / "haiend-23.05"
_TIMESTAMP_NAMES: Final = frozenset({"timestamp", "time"})

#: Rows either side of the alert to print.
SPAN: Final = 12
#: Rows between printed rows.
STRIDE: Final = 4


def main() -> int:
    model_file = numpy.load(HERE / "pairs-model.npz", allow_pickle=False)
    choices = json.loads((HERE / "pairs-windows.json").read_text(encoding="utf-8"))
    mean = model_file["mean"]
    spread = model_file["spread"]
    weights = model_file["weights"]
    live = model_file["live"]
    lags = [int(v) for v in model_file["lags"]]
    n_live = live.size
    all_signals = [str(s) for s in model_file["signals"]]
    live_names = [all_signals[int(j)] for j in live]

    windows = consistency.FROZEN_WINDOWS
    fitted = consistency.ConsistencyModel(
        mean=mean,
        spread=spread,
        live=live,
        low=model_file["low"],
        high=model_file["high"],
        weights=weights,
        scale=model_file["scale"],
        divisor=model_file["divisor"],
        windows=windows,
    )

    payload: list[dict[str, object]] = []
    for choice in choices:
        series = str(choice["file"])
        row = int(choice["row"])
        firing = str(choice["signal"])
        partners = [str(p) for p in choice["partners"]]
        columns = [firing, *partners]
        frame = pandas.read_csv(DATA / series)
        stamps = pandas.to_datetime(
            frame[[c for c in frame.columns if str(c).strip().lower() in _TIMESTAMP_NAMES][0]],
            utc=True,
        )
        raw = frame[columns].to_numpy(dtype=numpy.float64)
        full = frame[all_signals].to_numpy(dtype=numpy.float64)
        del frame

        # The model's prediction for the firing signal, in the signal's own units, and the band the
        # reading has to leave before the loop score passes the threshold.
        predicted, half_width = consistency.loop_expectation(fitted, full)
        del full
        column_index = all_signals.index(firing)
        if column_index not in set(live.tolist()):
            raise SystemExit(f"{firing} is not live; it cannot have a loop prediction")
        live_index = int(numpy.flatnonzero(live == column_index)[0])

        rows = []
        start = max(int(lags[-1] if lags[-1] > 0 else 0), row - SPAN)
        for at in range(start, min(len(raw), row + SPAN * 2), STRIDE):
            entry = {
                "row": int(at),
                "timestamp": stamps.iloc[at].isoformat(),
                "relative_to_alert": int(at - row),
                "values": {name: float(raw[at, i]) for i, name in enumerate(columns)},
                "predicted": float(predicted[at, live_index]),
                "half_width": float(half_width[at, live_index]),
            }
            entry["outside_band"] = bool(
                abs(entry["values"][firing] - entry["predicted"]) > entry["half_width"]
            )
            rows.append(entry)

        print(f"\n=== {firing} ({choice['family']}) in {series}, alert row {row}, window {choice['window']}")
        header = "  ".join(f"{name:>16}" for name in columns)
        print(f"{'rel':>5} {'row':>7}  {header} {'predicted':>14} {'±band':>10}  out")
        for entry in rows:
            values = "  ".join(f"{entry['values'][name]:>16.4f}" for name in columns)
            print(
                f"{entry['relative_to_alert']:>+5} {entry['row']:>7}  {values} "
                f"{entry['predicted']:>14.4f} {entry['half_width']:>10.4f}  "
                f"{'YES' if entry['outside_band'] else ''}"
            )
        payload.append(
            {
                "signal": firing,
                "family": choice["family"],
                "file": series,
                "row": row,
                "window": choice["window"],
                "partners": partners,
                "partner_families": choice["partner_families"],
                "rows": rows,
            }
        )

    (HERE / "pairs-series.json").write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8"
    )
    print("\nwrote pairs-series.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
