"""Modern multivariate baselines: the methods L1 said were missing."""

from __future__ import annotations

import numpy

from phos.evaluation import modern_baselines as baselines


def test_the_suite_names_exactly_the_four_declared_methods() -> None:
    assert [spec.name for spec in baselines.MODERN_BASELINES] == [
        "pca-spe-reconstruction",
        "mahalanobis-window",
        "isolation-forest-window",
        "knn-window-distance",
    ]


def test_pca_and_mahalanobis_are_deterministic_on_a_tiny_plant() -> None:
    generator = numpy.random.default_rng(0)
    train = generator.normal(size=(2_000, 4))
    test = generator.normal(size=(500, 4))
    test[100:120, 0] += 8.0
    for name in ("pca-spe-reconstruction", "mahalanobis-window"):
        baselines.assert_deterministic(name, train.tolist(), test.tolist())


def test_alerts_land_inside_the_scored_recording() -> None:
    generator = numpy.random.default_rng(1)
    train = [generator.normal(size=(3_000, 3)) for _ in range(2)]
    model = baselines.fit("pca-spe-reconstruction", train)
    values = generator.normal(size=(1_200, 3))
    values[600:660, 1] += 10.0
    found = baselines.alerts(model, values)
    assert found
    assert all(0 <= row < values.shape[0] for row, _name, _score in found)
    assert all(score >= model.threshold for _row, _name, score in found)
