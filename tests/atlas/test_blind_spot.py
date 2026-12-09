"""The blind-spot map states a floor, names partners, and scores both directions.

The tests use a small synthetic plant where the right answer is known by construction: one signal
is a lagged copy of a command, another is pure noise nobody can predict, a third is constant in
training. The map must find the partners that exist, must give the unpredictable signal the widest
floor, must give the dead signal no loop floor at all, and must count a correct prediction in each
direction as correct and a wrong one in each direction as wrong.
"""

from __future__ import annotations

import json

import numpy as np
import pytest

from phos.atlas import consistency
from phos.atlas.blind_spot import (
    DEPARTURE_SPREADS,
    PARTNER_COVERAGE,
    BlindSpotMap,
    Confusion,
    Partner,
    Rule,
    SignalMap,
    WindowState,
    confusion,
    departure_scales,
    effective_partners,
    informative_partners,
    map_from_payload,
    map_to_payload,
    movement_scales,
    partner_shares,
    rule_magnitude,
    rule_map,
    rule_noise,
    signal_map,
    visible,
    window_state,
)

ROWS = 6000
SEED = 11
NAMES = ("command", "flow", "level", "dead", "noise", "alone")


def _plant(rows: int = ROWS, seed: int = SEED) -> np.ndarray:
    """Five related signals, one dead tag, one unpredictable signal with no partners."""
    rng = np.random.default_rng(seed)
    t = np.arange(rows, dtype=np.float64)
    command = 50.0 + 20.0 * np.sin(2.0 * np.pi * t / 900.0)
    flow = 2.0 * np.roll(command, 10) + rng.normal(0.0, 0.5, rows)
    level = command + flow + rng.normal(0.0, 0.5, rows)
    dead = np.full(rows, 3.0)
    noise = rng.normal(0.0, 1.0, rows)
    alone = rng.normal(0.0, 1.0, rows)
    return np.column_stack([command, flow, level, dead, noise, alone])


def _train(values: np.ndarray) -> list[consistency.TrainFile]:
    """Wrap a matrix as one attack-free training file."""
    return [consistency.TrainFile(values=values, attack=np.zeros(values.shape[0], dtype=bool))]


@pytest.fixture(scope="module")
def values() -> np.ndarray:
    """The synthetic plant."""
    return _plant()


@pytest.fixture(scope="module")
def model(values: np.ndarray) -> consistency.ConsistencyModel:
    """The frozen champion fitted on the synthetic plant."""
    return consistency.fit(_train(values))


@pytest.fixture(scope="module")
def blind(model: consistency.ConsistencyModel, values: np.ndarray) -> BlindSpotMap:
    """The map on the synthetic plant."""
    return signal_map(model, NAMES, movement_scales(_train(values)))


def test_partner_shares_are_a_distribution_over_other_signals(
    model: consistency.ConsistencyModel,
) -> None:
    shares = partner_shares(model)
    assert shares.shape == (int(model.live.size), int(model.live.size))
    np.testing.assert_allclose(shares.sum(axis=1), 1.0, atol=1e-12)
    np.testing.assert_allclose(np.diagonal(shares), 0.0)


def test_a_constant_signal_gets_no_loop_floor(blind: BlindSpotMap) -> None:
    found = {signal.name: signal for signal in blind.signals}["dead"]
    assert found.modelled is False
    assert found.loop_floor is None
    assert found.spread == 0.0
    assert found.blind_ratio is None
    assert found.informative_partners == 0


def test_the_unpredictable_signal_has_the_widest_floor(blind: BlindSpotMap) -> None:
    modelled = [signal for signal in blind.signals if signal.loop_floor is not None]
    widest = max(modelled, key=lambda signal: float(signal.loop_floor or 0.0))
    assert widest.name in {"noise", "alone"}


def test_a_related_signal_names_the_partner_that_explains_it(blind: BlindSpotMap) -> None:
    found = {signal.name: signal for signal in blind.signals}
    flow_partners = {partner.index for partner in found["flow"].top_partners}
    assert 0 in flow_partners or 2 in flow_partners
    assert found["flow"].informative_partners >= 1
    assert found["flow"].effective_partners >= 1.0
    assert found["dead"].top_partners == ()


def test_the_floor_is_the_calibration_the_champion_actually_applies(
    blind: BlindSpotMap, model: consistency.ConsistencyModel
) -> None:
    for signal in blind.signals:
        if signal.loop_floor is None:
            continue
        expected = (
            model.divisor[signal.index]
            * consistency.THRESHOLD
            * model.scale[signal.index]
            * model.spread[signal.index]
        )
        assert signal.loop_floor == pytest.approx(float(expected))


def test_partner_counts_bracket_the_effective_count() -> None:
    shares = np.array([0.7, 0.0, 0.2, 0.05, 0.05])
    assert informative_partners(shares, 0.90) == 2
    assert effective_partners(shares) == pytest.approx(1.0 / (0.49 + 0.04 + 0.0025 + 0.0025))
    assert effective_partners(np.zeros(5)) == 0.0
    assert informative_partners(np.zeros(5)) == 0


def test_partner_coverage_is_a_share_not_a_count() -> None:
    shares = np.array([0.4, 0.4, 0.2])
    assert informative_partners(shares, PARTNER_COVERAGE) == 3
    assert informative_partners(shares, 0.5) == 2


def test_movement_scale_is_the_normal_swing_not_the_whole_range(values: np.ndarray) -> None:
    movement = movement_scales(_train(values))
    command = values[:, 0]
    swing = float(command.max() - command.min())
    assert movement[0] > 0.0
    assert movement[0] < swing


def test_movement_scale_is_zero_for_a_signal_that_never_moves(values: np.ndarray) -> None:
    assert movement_scales(_train(values))[3] == 0.0


def test_movement_scales_refuse_an_empty_fit() -> None:
    with pytest.raises(ValueError, match="at least one training file"):
        movement_scales([])


def test_movement_scales_refuse_a_quantile_outside_the_unit_interval(
    values: np.ndarray,
) -> None:
    with pytest.raises(ValueError, match="inside"):
        movement_scales(_train(values), quantile=1.0)


def test_movement_scales_do_not_depend_on_the_chunk_size(values: np.ndarray) -> None:
    whole = movement_scales(_train(values), chunk=16)
    split = movement_scales(_train(values), chunk=2, block=1000)
    np.testing.assert_allclose(whole, split, rtol=1e-12)


def test_the_map_refuses_a_name_or_movement_mismatch(
    model: consistency.ConsistencyModel, values: np.ndarray
) -> None:
    movement = movement_scales(_train(values))
    with pytest.raises(ValueError, match="names"):
        signal_map(model, NAMES[:-1], movement)
    with pytest.raises(ValueError, match="movement"):
        signal_map(model, NAMES, movement[:-1])


def test_predicted_blind_is_the_rows_whose_floor_exceeds_normal_movement(
    blind: BlindSpotMap,
) -> None:
    predicted = {signal.name for signal in blind.predicted_blind()}
    for signal in blind.signals:
        ratio = signal.blind_ratio
        assert (signal.name in predicted) == (ratio is not None and ratio > 1.0)


def test_a_window_sees_a_departure_it_was_given(
    values: np.ndarray, model: consistency.ConsistencyModel
) -> None:
    departure = np.full(values.shape[1], 0.5)
    moved = values.copy()
    moved[3000:3100, 0] += 40.0
    state = window_state(moved, model, 3000, 3099, departure)
    assert bool(state.departed[0])
    assert not bool(state.departed[3])
    assert state.move[0] > 0.0


def test_a_window_within_normal_movement_has_not_departed(
    values: np.ndarray, model: consistency.ConsistencyModel
) -> None:
    departure = np.full(values.shape[1], 1e6)
    state = window_state(values, model, 3000, 3099, departure)
    assert not bool(state.departed.any())
    assert state.move.shape == (values.shape[1],)


def test_a_reading_outside_its_training_range_has_departed(
    values: np.ndarray, model: consistency.ConsistencyModel
) -> None:
    departure = np.full(values.shape[1], 1e6)
    far = values.copy()
    far[3000:3010, 4] = float(model.high[4]) + 100.0
    state = window_state(far, model, 3000, 3009, departure)
    assert bool(state.departed[4])
    assert state.above[4] > 0.0


def test_a_window_outside_the_recording_is_refused(
    values: np.ndarray, model: consistency.ConsistencyModel
) -> None:
    with pytest.raises(ValueError, match="not inside"):
        window_state(values, model, 0, values.shape[0], np.zeros(values.shape[1]))


def test_the_departure_scale_is_a_share_of_the_training_spread(blind: BlindSpotMap) -> None:
    scales = departure_scales(blind)
    for signal in blind.signals:
        assert scales[signal.index] == pytest.approx(DEPARTURE_SPREADS * signal.spread)


def _rule(loop: float, rng: float, width: int = 2) -> Rule:
    return Rule(
        loop_floor=np.full(width, loop, dtype=np.float64),
        range_overshoot=np.full(width, rng, dtype=np.float64),
    )


def _state(move: list[float], above: list[float], departed: list[bool]) -> WindowState:
    return WindowState(
        start=0,
        end=1,
        move=np.array(move, dtype=np.float64),
        above=np.array(above, dtype=np.float64),
        below=np.zeros(len(move), dtype=np.float64),
        departed=np.array(departed, dtype=bool),
    )


def test_a_rule_cannot_be_credited_for_a_departure_that_was_not_there() -> None:
    state = _state(move=[100.0, 100.0], above=[0.0, 0.0], departed=[False, False])
    assert not bool(visible(state, _rule(1.0, 1.0)).any())


def test_a_large_enough_move_is_predicted_visible() -> None:
    state = _state(move=[10.0, 10.0], above=[0.0, 0.0], departed=[True, True])
    assert bool(visible(state, _rule(5.0, 1e9)).all())
    assert not bool(visible(state, _rule(50.0, 1e9)).any())


def test_the_range_channel_can_promise_a_signal_whose_loop_floor_it_misses() -> None:
    state = _state(move=[1.0, 1.0], above=[9.0, 0.0], departed=[True, True])
    says = visible(state, _rule(100.0, 5.0))
    assert bool(says[0])
    assert not bool(says[1])


def test_the_controls_drop_what_they_claim_to_drop(blind: BlindSpotMap) -> None:
    full = rule_map(blind)
    noise = rule_noise(blind)
    magnitude = rule_magnitude(blind)
    for signal in blind.signals:
        column = signal.index
        if signal.loop_floor is None:
            assert not np.isfinite(full.loop_floor[column])
            assert not np.isfinite(noise.loop_floor[column])
            continue
        assert full.loop_floor[column] == pytest.approx(signal.loop_floor)
        assert noise.loop_floor[column] == pytest.approx(signal.residual_scale * signal.spread)
        assert magnitude.loop_floor[column] == pytest.approx(signal.spread)
    assert np.isfinite(full.range_overshoot).all()
    assert not np.isfinite(noise.range_overshoot).any()
    assert not np.isfinite(magnitude.range_overshoot).any()


def test_the_calibrated_floor_is_never_below_the_noise_floor(blind: BlindSpotMap) -> None:
    full = rule_map(blind)
    noise = rule_noise(blind)
    for signal in blind.signals:
        if signal.loop_floor is None:
            continue
        assert full.loop_floor[signal.index] >= noise.loop_floor[signal.index]


def test_both_correct_directions_count_as_correct() -> None:
    tally = confusion([(True, True), (False, False)])
    assert (tally.seen, tally.blind) == (1, 1)
    assert tally.correct == 2
    assert tally.accuracy == 1.0
    assert tally.total == 2


def test_both_wrong_directions_count_as_wrong() -> None:
    tally = confusion([(True, False), (False, True)])
    assert (tally.over_promised, tally.under_promised) == (1, 1)
    assert tally.correct == 0
    assert tally.accuracy == 0.0


def test_a_promise_kept_is_measured_over_promises_only() -> None:
    tally = Confusion(seen=3, over_promised=1, under_promised=5, blind=11)
    assert tally.promised == 4
    assert tally.promise_kept == pytest.approx(0.75)
    assert Confusion().promise_kept == 0.0
    assert Confusion().accuracy == 0.0


def test_confusion_tallies_merge_additively() -> None:
    left = Confusion(seen=1, over_promised=2, under_promised=3, blind=4)
    right = Confusion(seen=10, over_promised=20, under_promised=30, blind=40)
    merged = left.merge(right)
    assert (merged.seen, merged.over_promised) == (11, 22)
    assert (merged.under_promised, merged.blind) == (33, 44)
    assert merged.total == left.total + right.total


def test_a_confirmed_blind_spot_is_a_correct_prediction_not_a_failure() -> None:
    tally = confusion([(False, False)] * 5)
    assert tally.blind == 5
    assert tally.correct == 5
    assert tally.over_promised == 0


def _signal(index: int, name: str) -> SignalMap:
    return SignalMap(
        index=index,
        name=name,
        modelled=True,
        spread=2.0,
        residual_scale=1.5,
        divisor=1.0,
        movement_scale=1.0,
        loop_floor=3.0,
        range_overshoot=4.0,
        informative_partners=2,
        effective_partners=1.75,
        top_partners=(Partner(index=1, share=0.8),),
    )


def test_a_map_survives_a_file_round_trip() -> None:
    blind = BlindSpotMap(signals=(_signal(0, "a"), _signal(1, "b")), threshold=1.0)
    written = map_to_payload(blind)
    assert json.loads(json.dumps(written)) == written
    restored = map_from_payload(json.loads(json.dumps(written)))
    assert restored.threshold == blind.threshold
    assert restored.names() == ("a", "b")
    for before, after in zip(blind.signals, restored.signals, strict=True):
        assert after.loop_floor == pytest.approx(float(before.loop_floor or 0.0))
        assert after.top_partners == before.top_partners
        assert after.blind_ratio == pytest.approx(float(before.blind_ratio or 0.0))


def test_an_unmodelled_signal_survives_the_round_trip_with_no_floor() -> None:
    blind = BlindSpotMap(signals=(_signal(0, "a"),), threshold=1.0)
    payload = map_to_payload(blind)
    signals = payload["signals"]
    assert isinstance(signals, list)
    first = signals[0]
    assert isinstance(first, dict)
    first["loop_floor"] = None
    first["modelled"] = False
    restored = map_from_payload(payload)
    assert restored.signals[0].loop_floor is None
    assert restored.signals[0].modelled is False


def test_a_corrupt_prediction_file_fails_loudly() -> None:
    with pytest.raises(ValueError, match="no 'threshold'"):
        map_from_payload({"signals": []})
    with pytest.raises(ValueError, match="not a list"):
        map_from_payload({"threshold": 1.0, "signals": "nope"})
    with pytest.raises(ValueError, match="not an int"):
        map_from_payload({"threshold": 1.0, "signals": [{"index": 0.5}]})


def test_the_map_names_are_the_corpus_order(blind: BlindSpotMap) -> None:
    assert blind.names() == NAMES
    assert blind.by_index()[0].name == "command"
    assert blind.threshold == consistency.THRESHOLD
