"""Scoreboard v2 assigns four classes on the same FIT/CHECK split."""

from __future__ import annotations

from phos.scoreboard_v2 import (
    ClassKind,
    assigned_kind,
    entry_for,
    family_of,
    load_split,
)
from phos.synth.families import get_family
from phos.synth.process_fault import supported_kinds
from phos.synth.validity import draw_valid


def test_the_split_is_the_same_fifty_and_fifty() -> None:
    split = load_split()
    assert len(split["fit"]) == 50
    assert len(split["check"]) == 50
    assert all(seed % 2 == 1 for seed in split["fit"])
    assert all(seed % 2 == 0 for seed in split["check"])
    assert set(split["fit"]).isdisjoint(split["check"])


def test_each_half_carries_all_four_classes_and_the_pool_has_twenty_five_of_each() -> None:
    split = load_split()
    counts = {kind.value: 0 for kind in ClassKind}
    for half in ("fit", "check"):
        seen = {assigned_kind(half, index) for index in range(len(split[half]))}
        assert seen == set(ClassKind)
        for index in range(len(split[half])):
            counts[assigned_kind(half, index).value] += 1
    assert counts == {
        "process_fault": 25,
        "instrument_fault": 25,
        "tampering": 25,
        "normal": 25,
    }


def test_split_seeds_map_to_the_five_public_families() -> None:
    split = load_split()
    families = {family_of(seed) for seed in (*split["fit"], *split["check"])}
    assert families == {"batch_mix", "hybrid", "level_flow", "power", "thermal"}


def test_a_process_fault_entry_uses_a_genome_the_family_can_take() -> None:
    drawn = draw_valid(get_family("thermal"), 772001)
    entry, used = entry_for(drawn, "fit", ClassKind.PROCESS_FAULT, 2.0, 0)
    assert used is False
    assert entry.kind is ClassKind.PROCESS_FAULT
    assert entry.genome in {kind.value for kind in supported_kinds("thermal")}
    assert entry.started_at is not None
    assert entry.ended_at is not None
    assert entry.ended_at >= entry.started_at
    assert entry.target
    assert entry.severity == 0.5


def test_an_instrument_fault_entry_has_a_labelled_window() -> None:
    drawn = draw_valid(get_family("level_flow"), 771001)
    entry, used = entry_for(drawn, "fit", ClassKind.INSTRUMENT_FAULT, 2.0, 0)
    assert used is False
    assert entry.kind is ClassKind.INSTRUMENT_FAULT
    assert entry.genome == "sensor_fault"
    assert entry.started_at is not None
    assert entry.ended_at is not None
    assert entry.target


def test_a_tampering_entry_records_its_genome_and_window() -> None:
    drawn = draw_valid(get_family("hybrid"), 773001)
    entry, used = entry_for(drawn, "check", ClassKind.TAMPERING, 2.0, 0)
    assert used is True
    assert entry.kind is ClassKind.TAMPERING
    assert entry.genome in {"freeze", "replay", "slow_drift", "swap"}
    assert entry.started_at is not None
    assert entry.ended_at is not None
    assert entry.signals


def test_a_normal_entry_has_no_fault_window() -> None:
    drawn = draw_valid(get_family("power"), 774001)
    entry, used = entry_for(drawn, "fit", ClassKind.NORMAL, 2.0, 0)
    assert used is False
    assert entry.kind is ClassKind.NORMAL
    assert entry.started_at is None
    assert entry.ended_at is None
    assert entry.genome is None
