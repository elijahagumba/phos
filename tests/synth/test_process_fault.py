"""Process-fault genomes change the plant, and the sensors still report the truth."""

from datetime import datetime, timedelta

import numpy
import pytest

from phos.synth.families import get_family
from phos.synth.plant import Plant, PlantStep, RunSpec
from phos.synth.plant_spec import PlantSpec
from phos.synth.process_fault import ProcessFault, ProcessFaultKind, choose_kind, supported_kinds
from phos.synth.templates import build_from_spec
from phos.synth.validity import Thresholds, ValidDraw, draw_valid

_HOURS = 2.0


def _run(
    family: str, seed: int, faults: tuple[ProcessFault, ...] | None = None
) -> tuple[ValidDraw, Plant, list[PlantStep]]:
    drawn = draw_valid(get_family(family), seed)
    interval = float(drawn.spec.scan_period_seconds or 1.0)
    trial = Thresholds().run_spec(drawn.child_seed, interval)
    run = RunSpec(
        seed=drawn.child_seed,
        start=trial.start,
        duration=timedelta(hours=_HOURS),
        sample_interval=trial.sample_interval,
    )
    plant = build_from_spec(drawn.spec, run, process_faults=faults)
    steps = [plant.step() for _ in range(plant.spec.n_steps)]
    return drawn, plant, steps


def _window(plant: Plant) -> tuple[datetime, datetime]:
    start = plant.spec.start + plant.spec.duration / 4
    end = plant.spec.start + plant.spec.duration / 2
    return start, end


def _target(family: str, kind: ProcessFaultKind, spec: PlantSpec) -> str:
    roles = {
        ProcessFaultKind.PUMP_WEAR: {
            "level_flow": "pump_speed",
            "hybrid": "pump_speed",
            "power": "fuel",
        },
        ProcessFaultKind.VALVE_STICKING: {
            "level_flow": "pump_speed",
            "hybrid": "pump_speed",
            "thermal": "duty",
            "power": "fuel",
            "batch_mix": "feed_valve",
        },
        ProcessFaultKind.LEAK: {
            "level_flow": "level",
            "hybrid": "level",
            "batch_mix": "charge",
        },
        ProcessFaultKind.HX_FOULING: {
            "thermal": "duty",
            "hybrid": "duty",
            "batch_mix": "duty",
        },
    }
    role = roles[kind][family]
    if kind is ProcessFaultKind.PUMP_WEAR and family in {"level_flow", "hybrid"}:
        inflows = {
            (declared.train, declared.stage)
            for declared in spec.roles.values()
            if declared.role == "inflow"
        }
        for key in spec.tags_with_role(role):
            declared = spec.roles[key]
            if (declared.train, declared.stage) in inflows:
                return key
    return spec.tags_with_role(role)[0]


def _truth_moved(quiet: list[PlantStep], faulted: list[PlantStep], key: str) -> bool:
    left = numpy.array([step.truth.values[key] for step in quiet], dtype=float)
    right = numpy.array([step.truth.values[key] for step in faulted], dtype=float)
    return bool(numpy.max(numpy.abs(left - right)) > 1e-6)


def _sensors_follow(steps: list[PlantStep], key: str, noise: float, drift: float) -> bool:
    gaps = [abs(step.report.values[key] - step.truth.values[key]) for step in steps]
    return max(gaps) <= max(8.0 * noise + abs(drift), 1e-6)


@pytest.mark.parametrize(
    ("kind", "family", "seed", "watch"),
    [
        (ProcessFaultKind.PUMP_WEAR, "level_flow", 771001, "inflow"),
        (ProcessFaultKind.VALVE_STICKING, "batch_mix", 775001, "feed_valve"),
        (ProcessFaultKind.LEAK, "level_flow", 771001, "level"),
        (ProcessFaultKind.HX_FOULING, "thermal", 772001, "temperature"),
    ],
)
def test_each_genome_moves_the_process_and_the_sensors_follow(
    kind: ProcessFaultKind, family: str, seed: int, watch: str
) -> None:
    drawn, quiet_plant, quiet = _run(family, seed)
    start, end = _window(quiet_plant)
    target = _target(family, kind, drawn.spec)
    fault = ProcessFault(kind=kind, started_at=start, ended_at=end, target=target, severity=0.5)
    _drawn, faulted_plant, faulted = _run(family, seed, (fault,))
    if kind is ProcessFaultKind.PUMP_WEAR and watch == "inflow":
        pump = drawn.spec.roles[target]
        key = drawn.spec.tag("inflow", pump.train, pump.stage)
    else:
        key = drawn.spec.tags_with_role(watch)[0]
    signal = next(item for item in drawn.spec.signals if item.key == key)
    assert fault.started_at == start
    assert fault.ended_at == end
    assert faulted_plant.process_faults == (fault,)
    assert _truth_moved(quiet, faulted, key)
    assert _sensors_follow(faulted, key, float(signal.noise_stddev), float(signal.drift_amplitude))


def test_a_fault_outside_its_window_leaves_the_run_alone() -> None:
    drawn, quiet_plant, quiet = _run("hybrid", 773001)
    start = quiet_plant.spec.start + quiet_plant.spec.duration
    end = start + timedelta(minutes=5)
    target = drawn.spec.tags_with_role("pump_speed")[0]
    fault = ProcessFault(
        kind=ProcessFaultKind.PUMP_WEAR,
        started_at=start,
        ended_at=end,
        target=target,
    )
    _drawn, _plant, later = _run("hybrid", 773001, (fault,))
    key = drawn.spec.tags_with_role("level")[0]
    left = [step.truth.values[key] for step in quiet]
    right = [step.truth.values[key] for step in later]
    assert left == right


def test_every_public_family_can_take_at_least_one_genome() -> None:
    for family in ("batch_mix", "hybrid", "level_flow", "power", "thermal"):
        assert supported_kinds(family)
        assert choose_kind(family, 1) in supported_kinds(family)


def test_an_inverted_window_is_refused() -> None:
    start = draw_valid(get_family("thermal"), 772001)
    clock = Thresholds().run_spec(start.child_seed, 1.0).start
    with pytest.raises(ValueError, match="end before it starts"):
        ProcessFault(
            kind=ProcessFaultKind.HX_FOULING,
            started_at=clock + timedelta(hours=1),
            ended_at=clock,
            target="duty",
        )
