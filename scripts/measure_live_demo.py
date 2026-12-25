"""How often does the live demo name the gauge that was changed? Prints the table, saves nothing.

Uses the demo's own class, so it measures exactly what a visitor sees: every gauge changed in turn,
on several unseen runs of the simulated station, then real failures, then hours with nothing done.

    uv run python scripts/measure_live_demo.py
"""

from __future__ import annotations

import argparse
from collections import Counter

from phos.demo.live import PATIENCE, SETTLE, LivePlant


def play(plant: LivePlant) -> str:
    """Run the present attempt until it is settled and return how it ended."""
    for _ in range(PATIENCE + SETTLE + 2):
        plant.tick()
        if plant.attempt.outcome:
            break
    return plant.attempt.outcome


def main() -> None:
    """Measure every gauge, a real failure, and quiet hours, and print the counts."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=8, help="unseen runs of the station")
    parser.add_argument("--hours", type=int, default=4, help="hours of plant time in each run")
    args = parser.parse_args()
    totals: Counter[str] = Counter()
    gauges: dict[str, Counter[str]] = {}
    quiet_hours = 0
    for seed in range(100, 100 + args.runs):
        plant = LivePlant(seed)
        for _ in range(args.hours):
            alarms = 0
            before = ""
            for _ in range(360):
                plant.tick()
                alarms += plant.attempt.outcome == "false" and before != "false"
                before = plant.attempt.outcome
            totals["false alarms"] += alarms
            quiet_hours += 1
            for index, signal in enumerate(plant.signals):
                plant.change(index)
                outcome = play(plant)
                totals[outcome] += 1
                gauges.setdefault(signal.label, Counter())[outcome] += 1
                plant.restore()
            plant.fail()
            totals[play(plant)] += 1
            plant.restore()
    tries = totals["found"] + totals["wrong"] + totals["missed"]
    for name in ("found", "wrong", "missed"):
        print(f"{name:7s} {totals[name]:5d} of {tries}  {totals[name] / tries:.1%}")
    failures = totals["blamed"] + totals["quiet"]
    print(f"real failures where a gauge was blamed: {totals['blamed']} of {failures}")
    print(f"false alarms: {totals['false alarms']} in {quiet_hours} quiet hours")
    for label, counts in gauges.items():
        print(f"  {label:36s} {counts['found']:3d} {counts['wrong']:3d} {counts['missed']:3d}")


if __name__ == "__main__":
    main()
