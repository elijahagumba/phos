"""Reference candidate: the checked MinMax opponent. Must reproduce the published 15/38."""

import numpy

from phos.eval.baseline_alerts import _minmax_cells
from phos.eval.baseline_table import SeriesGrid, _fit_opponents


def run(train, test):
    features = train[0]["features"]
    matrix = numpy.vstack([f["values"][~f["attack"]] for f in train])
    minmax, _steady, _histogram = _fit_opponents(features, matrix)
    index = {name: i for i, name in enumerate(features)}
    out = []
    for f in test:
        n = f["values"].shape[0]
        grid = SeriesGrid(
            timestamps=tuple(range(n)),  # only values are read
            features=features,
            values=f["values"],
            attack=numpy.zeros(n, dtype=bool),
            unscored=numpy.zeros(n, dtype=bool),
        )
        cells = _minmax_cells(minmax, grid)
        out.append(([r for r, _, _ in cells], [index[n] for _, n, _ in cells], [s for _, _, s in cells]))
    return out
