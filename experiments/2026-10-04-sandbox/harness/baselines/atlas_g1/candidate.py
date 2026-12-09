"""Reference candidate: the G1 table's Atlas cell (ungated Mahalanobis, threshold 3.0).

Scoring this must reproduce the published 9/38 on HAI 20.07.
"""

from datetime import UTC, datetime

import numpy

from phos.eval.baseline_alerts import _atlas_cells
from phos.eval.baseline_table import SeriesGrid, _fit_atlas


def run(train, test):
    features = train[0]["features"]
    parts = [f["values"][~f["attack"]] for f in train]
    matrix = numpy.vstack(parts)
    window = (
        datetime.fromtimestamp(float(train[0]["time"][0]), tz=UTC),
        datetime.fromtimestamp(float(train[-1]["time"][-1]), tz=UTC),
    )
    fitted, _facts = _fit_atlas(features, matrix, window)
    index = {name: i for i, name in enumerate(features)}
    out = []
    for f in test:
        n = f["values"].shape[0]
        grid = SeriesGrid(
            timestamps=tuple(datetime.fromtimestamp(float(t), tz=UTC) for t in f["time"]),
            features=features,
            values=f["values"],
            attack=numpy.zeros(n, dtype=bool),
            unscored=numpy.zeros(n, dtype=bool),
        )
        cells = _atlas_cells(fitted, features, grid)
        out.append(
            (
                [r for r, _, _ in cells],
                [index[name] for _, name, _ in cells],
                [s for _, _, s in cells],
            )
        )
    return out
