"""Texture separates a smooth series from white noise, and does not retune the champion."""

from __future__ import annotations

import numpy

from phos.atlas.consistency import TrainFile, feature_scores, fit
from phos.atlas.texture_consistency import (
    TEXTURE_WINDOW,
    fit_texture,
    lag1_autocorr,
    second_diff_std,
    texture_scores,
)


def _noise(rows: int, signals: int, seed: int) -> numpy.ndarray:
    """White noise. Its first difference is an MA(1) whose lag-1 correlation is -0.5."""
    return numpy.random.default_rng(seed).standard_normal((rows, signals))


def test_the_window_is_the_declared_sixty_samples() -> None:
    """The trailing window is the one written down before any test label was opened."""
    assert TEXTURE_WINDOW == 60


def test_white_noise_sits_near_minus_one_half() -> None:
    """White measurement noise on a flat process drives the statistic toward -0.5."""
    stat = lag1_autocorr(_noise(4000, 1, 3))
    finite = stat[TEXTURE_WINDOW:, 0]
    finite = finite[numpy.isfinite(finite)]
    assert abs(float(numpy.median(finite)) + 0.5) < 0.08


def test_a_straight_ramp_is_the_smooth_limit() -> None:
    """A line has a constant first difference, which is the +1 limit, not a missing value."""
    ramp = numpy.arange(500, dtype=numpy.float64)[:, None]
    stat = lag1_autocorr(ramp)
    finite = stat[TEXTURE_WINDOW:, 0]
    assert numpy.isfinite(finite).all()
    assert float(numpy.median(finite)) == 1.0


def test_one_window_matches_a_direct_correlation() -> None:
    """The rolling coefficient at one row is the correlation of that window's differences."""
    values = _noise(800, 1, 9)
    stat = lag1_autocorr(values)
    row = 400
    difference = numpy.diff(values[row - TEXTURE_WINDOW : row + 1, 0])
    direct = numpy.corrcoef(difference[:-1], difference[1:])[0, 1]
    assert (
        float(stat[row, 0]) == numpy.float64(direct).item()
        or abs(float(stat[row, 0]) - direct) < 1e-8
    )


def test_a_smooth_series_departs_from_noise_it_was_fit_on() -> None:
    """Fit on noise. A ramp then scores higher than a fresh draw from the same noise."""
    train = _noise(3000, 2, 5)
    model = fit_texture(
        [TrainFile(values=train, attack=numpy.zeros(len(train), dtype=numpy.bool_))]
    )
    assert not bool(model.use_t2.any())
    ramp = numpy.column_stack([numpy.linspace(0.0, 50.0, 800), numpy.linspace(10.0, -20.0, 800)])
    held = _noise(800, 2, 6)
    ramp_score = float(numpy.max(texture_scores(model, ramp)))
    noise_score = float(numpy.max(texture_scores(model, held)))
    assert ramp_score > noise_score
    assert ramp_score > 1.0


def test_second_difference_of_a_line_is_zero() -> None:
    """A line has no curvature, so the second-difference scale is zero once the window is full."""
    ramp = numpy.arange(400, dtype=numpy.float64)[:, None]
    scale = second_diff_std(ramp)
    finite = scale[TEXTURE_WINDOW + 1 :, 0]
    assert numpy.isfinite(finite).all()
    assert float(numpy.max(finite)) == 0.0


def test_texture_does_not_move_the_champions_scores() -> None:
    """Fitting and scoring texture leaves the frozen champion's scores byte-identical."""
    values = _noise(1500, 3, 8)
    attack = numpy.zeros(len(values), dtype=numpy.bool_)
    trained = TrainFile(values=values, attack=attack)
    champion = fit([trained])
    before = feature_scores(champion, values).tobytes()
    texture = fit_texture([trained])
    _ = texture_scores(texture, values)
    after = feature_scores(champion, values).tobytes()
    assert before == after
