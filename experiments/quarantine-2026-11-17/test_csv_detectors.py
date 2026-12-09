# QUARANTINED by ADR 0461. Do not run.
# Moved out of scripts/ because this file scores HAI or BATADAL, which
# docs/rules/data-tiers.md says never to read, score or iterate on.
# It is kept as evidence of what those commits did. It is not a live entry point.

"""Test BATADAL detector on real water network telemetry."""

from __future__ import annotations

import pandas
from pathlib import Path

from phos.referee.demo import batadal_detector, _load_csv_dataset


def main() -> None:
    print("=" * 60)
    print("BATADAL water network detector")
    print("=" * 60)

    detector = batadal_detector()
    print(f"Detector: {detector.name}")
    print()

    # Normal (train) — false alarm check
    print("Loading training data...")
    train_ds = _load_csv_dataset(Path("data/batadal/batadal-train-prepared.csv"), "batadal-train")
    print(f"Loaded {len(train_ds.observations)} observations")
    print("Running detector on training data...")
    train_dets = detector.run(train_ds)
    print(f"Train (normal): {len(train_ds.observations)} observations, {len(train_dets)} detections")
    print(f"  False alarms: {len(train_dets)}")
    print()

    # Test (has attacks)
    print("Loading test data...")
    test_ds = _load_csv_dataset(Path("data/batadal/batadal-test-prepared.csv"), "batadal-test")
    print(f"Loaded {len(test_ds.observations)} observations")
    print("Running detector on test data...")
    test_dets = detector.run(test_ds)

    df = pandas.read_csv(Path("data/batadal/batadal-test-prepared.csv"))
    attack_rows = int((df["label"] == 1).sum())
    print(f"Test: {len(test_ds.observations)} observations, {attack_rows} attack-labelled rows")
    print(f"Test detections: {len(test_dets)}")
    print()

    # Show detection timestamps
    print("First 15 detection timestamps:")
    for det in test_dets[:15]:
        print(f"  {det.timestamp} score={det.score:.3f} confidence={det.confidence:.3f} feature={det.feature}")


if __name__ == "__main__":
    main()
