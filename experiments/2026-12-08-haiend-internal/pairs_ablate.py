"""E-0025 follow-up, stage 3: is the cross-family relation load-bearing at the alerts?

Stages 1 and 2 establish *what fired* and *which signals the firing signal leans on*. Both are
suggestive and neither settles the question. The partner ranking can show "the strongest single
predictor is another logic output" while the measurement predictors collectively still carry most
of the prediction, because a joint ridge fit splits one physical relation across several named
outputs.

So this stage decomposes the model's own arithmetic at the exact rows where alerts fired. The
prediction for signal ``k`` at row ``r`` is a sum of terms, one per (predictor, lag); each term
belongs to whichever family its predictor is in. Summing by family gives exactly how much of
``predicted`` each family supplies, with no refitting and no approximation:

    predicted[r, k] = intercept + measurement_terms(r, k) + logic_terms(r, k)

For a reading that fired, the interesting quantity is not the size of each block but where the
*unexpectedness* comes from: ``z[r, k] - predicted[r, k]``. Removing a family and re-summing shows
how far the prediction would have moved, which is the closest thing to "which family made this
reading look wrong".

Also isolates the attack windows that the combined arm catches and **neither** single-family arm
catches, because those are the only windows where the interaction is unambiguously responsible.

Reads ``pairs-model.npz``, ``pairs-alerts.npz`` and ``windows.json``; writes ``pairs-attribution.json``.
Development only: HAI 23.05 is a seen corpus.

Usage::

    uv run python experiments/2026-12-08-haiend-internal/pairs_ablate.py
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

HERE: Final = ROOT / "experiments" / "2026-12-08-haiend-internal"
DATA: Final = ROOT / "data" / "haiend-23.05"
TESTS: Final = (("end-test1.csv", "label-test1.csv"), ("end-test2.csv", "label-test2.csv"))
_TIMESTAMP_NAMES: Final = frozenset({"timestamp", "time"})


def _family(column: str) -> str:
    return "measurement" if column.startswith("DM-") else "logic"


def main() -> int:
    model = numpy.load(HERE / "pairs-model.npz", allow_pickle=False)
    alerts = numpy.load(HERE / "pairs-alerts.npz", allow_pickle=False)
    signals = [str(s) for s in model["signals"]]
    live = model["live"]
    weights = model["weights"]
    lags = [int(v) for v in model["lags"]]
    mean = model["mean"]
    spread = model["spread"]
    n_live = live.size
    live_names = [signals[int(j)] for j in live]
    predictor_family = numpy.asarray([_family(name) for name in live_names])
    is_measurement = predictor_family == "measurement"

    # ------------------------------------------------- windows the interaction alone recovers
    windows = json.loads((HERE / "windows.json").read_text(encoding="utf-8"))["per_arm"]
    recovered: dict[str, list[int]] = {}
    for stem, key in (("end-test1", "end-test1.csv"), ("end-test2", "end-test2.csv")):
        combined = set(windows["internal"][key])
        alone = set(windows["measurement"][key]) | set(windows["logic"][key])
        recovered[stem] = sorted(combined - alone)
    print("windows caught by combined and by neither single-family arm:")
    for stem, found in recovered.items():
        print(f"  {stem}: {found}")

    results: list[dict[str, object]] = []
    for series, answers in TESTS:
        stem = Path(series).stem
        frame = pandas.read_csv(DATA / series, usecols=live_names)
        values = frame.to_numpy(dtype=numpy.float64)
        del frame
        z = (values - mean) / spread
        del values
        rows = alerts[f"{stem}__rows"].tolist()
        cols = alerts[f"{stem}__cols"].tolist()
        vals = alerts[f"{stem}__vals"].tolist()
        attack = alerts[f"{stem}__attack"]

        for row, col, val in zip(rows, cols, vals, strict=True):
            if not bool(attack[row]):
                continue
            position = int(numpy.flatnonzero(live == col)[0])
            prediction = float(weights[-1, position])
            by_family = {"measurement": 0.0, "logic": 0.0}
            for lag_index, lag in enumerate(lags):
                block = z[row - lag, :] * weights[lag_index * n_live : (lag_index + 1) * n_live, position]
                by_family["measurement"] += float(block[is_measurement].sum())
                by_family["logic"] += float(block[~is_measurement].sum())
            observed = float(z[row, position])
            total = by_family["measurement"] + by_family["logic"]
            error = abs(observed - prediction)
            results.append(
                {
                    "file": series,
                    "stem": stem,
                    "row": int(row),
                    "signal": signals[col],
                    "family": _family(signals[col]),
                    "score": float(val),
                    "second_alert": float(val) < 0.01,
                    "observed_z": observed,
                    "predicted_z": prediction,
                    "intercept": float(weights[-1, position]),
                    "measurement_contribution": by_family["measurement"],
                    "logic_contribution": by_family["logic"],
                    "sum_check": total + float(weights[-1, position]) - prediction,
                    "residual": error,
                    "measurement_share": abs(by_family["measurement"])
                    / (abs(by_family["measurement"]) + abs(by_family["logic"]) + 1e-12),
                }
            )
        del z

    print(f"\n{len(results)} alerts inside attacks decomposed")
    worst = max(abs(r["sum_check"]) for r in results)  # type: ignore[arg-type]
    print(f"largest reconstruction error across all alerts: {worst:.3e}")
    if worst > 1e-9:
        raise SystemExit("the decomposition does not reconstruct the model's prediction")

    # ------------------------------------------------- which family supplies the prediction
    shares = numpy.asarray([r["measurement_share"] for r in results], dtype=float)
    print("\nmeasurement family's share of |prediction|, across attack alerts:")
    for q in (10, 25, 50, 75, 90):
        print(f"  {q}th percentile: {numpy.percentile(shares, q):.3f}")
    print(f"  mean: {shares.mean():.3f}")
    print(f"  alerts where the logic block supplies < 50% of the prediction: {(shares > 0.5).sum()}")
    print(f"  alerts where both blocks supply >= 25%: {int(((shares >= 0.25) & (shares <= 0.75)).sum())}")

    # ------------------------------------------------- the interaction-only windows
    print("\nalerts inside windows that only the combined arm catches:")
    isolated = []
    for stem, found in recovered.items():
        spans = alerts[f"{stem}__windows"]
        for entry in results:
            if entry["stem"] != stem:
                continue
            row = int(entry["row"])
            window = next(
                (i for i, (s, e) in enumerate(spans.tolist()) if s <= row < e),
                None,
            )
            if window in found:
                entry["interaction_only_window"] = window
                isolated.append(entry)

    for entry in sorted(isolated, key=lambda e: (str(e["stem"]), int(e["row"]))):
        print(
            f"  {entry['stem']} window {entry['interaction_only_window']} row {entry['row']} "
            f"`{entry['signal']}` ({entry['family']}) z={entry['observed_z']:+.2f} "
            f"pred={entry['predicted_z']:+.2f}  meas={entry['measurement_contribution']:+.3f} "
            f"logic={entry['logic_contribution']:+.3f}  meas_share={entry['measurement_share']:.2f}"
        )

    payload = {
        "development_only": True,
        "explanation": (
            "predicted[r,k] = intercept + measurement_terms + logic_terms, exact decomposition of "
            "the fitted ridge prediction; measured_share = |measurement terms| / (|measurement| + "
            "|logic|)"
        ),
        "max_reconstruction_error": worst,
        "windows_recovered_by_combination_only": recovered,
        "measurement_share_percentiles": {
            str(q): float(numpy.percentile(shares, q)) for q in (10, 25, 50, 75, 90)
        },
        "alerts_measurement_dominant": int((shares > 0.5).sum()),
        "alerts_mixed": int(((shares >= 0.25) & (shares <= 0.75)).sum()),
        "alerts": results,
    }
    (HERE / "pairs-attribution.json").write_text(
        json.dumps(payload, indent=2) + "\n", encoding="utf-8"
    )
    print("\nwrote pairs-attribution.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
