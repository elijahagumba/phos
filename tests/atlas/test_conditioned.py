"""Near-constant training channels are left out of the conditioned live set."""

from __future__ import annotations

import numpy

from phos.atlas.conditioned import SPREAD_FLOOR, fit_conditioned
from phos.atlas.consistency import TrainFile, fit


def test_the_floor_sits_above_numerical_stillness() -> None:
    assert SPREAD_FLOOR == 1e-6


def test_conditioned_fit_drops_the_near_constant_channel() -> None:
    rng = numpy.random.default_rng(1)
    moving = rng.normal(0.0, 1.0, size=(200, 2))
    stuck = numpy.full((200, 1), 143.717762755)
    values = numpy.hstack([moving, stuck])
    train = [TrainFile(values=values, attack=numpy.zeros(200, dtype=bool))]
    champion = fit(train)
    conditioned = fit_conditioned(train)
    assert 2 in {int(index) for index in champion.live}
    assert 2 not in {int(index) for index in conditioned.live}
    assert {int(index) for index in conditioned.live} == {0, 1}


def test_a_moving_channel_stays_live() -> None:
    rng = numpy.random.default_rng(2)
    values = rng.normal(0.0, 1.0, size=(200, 3))
    train = [TrainFile(values=values, attack=numpy.zeros(200, dtype=bool))]
    conditioned = fit_conditioned(train)
    assert {int(index) for index in conditioned.live} == {0, 1, 2}
