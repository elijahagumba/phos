"""E-0025 follow-up: which attacks does each arm catch, and do they overlap?

The three arms of ``measure_haiend_internal`` differ by ~12 attacks on the same 52 labelled
windows, so the interesting question is not only *how many* but *which*. Two arms catching the
same twelve would be one mechanism counted twice; two arms catching disjoint sets would mean the
recordings are complementary and the union's failure to improve is a budget artefact rather than
a dilution effect.

Each arm is refitted and rescored here rather than reading saved alert lists, because the arms
write a row, not a per-attack verdict. The champion is not modified and no threshold moves.

Writes ``arms.json`` beside the declaration. Development only.
"""

from __future__ import annotations

import json
import logging
import sys
from collections.abc import Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from scripts.measure_haiend_internal import (  # noqa: E402
    OUT,
    TestFrame,
    TrainFrame,
    _grid,
    _seconds,
    _single,
    _union,
)

from phos.atlas import consistency  # noqa: E402

logger = logging.getLogger(__name__)


def _windows(labels: Sequence[int]) -> list[tuple[int, int]]:
    """Return ``(start, stop)`` of every maximal run of ``1``, half-open."""
    spans: list[tuple[int, int]] = []
    start: int | None = None
    for row, value in enumerate(labels):
        if value == 1 and start is None:
            start = row
        elif value != 1 and start is not None:
            spans.append((start, row))
            start = None
    if start is not None:
        spans.append((start, len(labels)))
    return spans


def _caught_windows(
    name: str,
    fit: list[TrainFrame],
    scored: list[TestFrame],
) -> dict[str, list[int]]:
    """Return, per test file, the index of every attack window that received a kept alert."""
    grids = [_grid(frame, frame_signals, None) for frame, frame_signals in fit]
    model = consistency.fit(
        [consistency.TrainFile(values=grid.values, attack=grid.attack) for grid in grids]
    )
    caught: dict[str, list[int]] = {}
    for series, frame, labels, frame_signals in scored:
        grid = _grid(frame, frame_signals, labels)
        rows, _columns, _values = consistency.budget_alerts(
            consistency.events(consistency.feature_scores(model, grid.values)), _seconds(grid)
        )
        spans = _windows(labels)
        hit: set[int] = set()
        for row in rows:
            for index, (start, stop) in enumerate(spans):
                if start <= int(row) < stop:
                    hit.add(index)
                    break
        caught[series] = sorted(hit)
        logger.info("%s %s caught %d of %d windows", name, series, len(hit), len(spans))
    return caught


def main() -> int:
    """Score each arm's per-attack verdict and write the overlap."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    arms: dict[str, dict[str, list[int]]] = {}
    for name in ("control", "internal", "measurement", "logic", "union"):
        fit, scored = _union() if name == "union" else _single(name)
        arms[name] = _caught_windows(name, fit, scored)
    payload: dict[str, object] = {
        "per_arm": arms,
        "counts": {
            name: {file: len(found) for file, found in files.items()}
            for name, files in arms.items()
        },
        "development_only": True,
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "windows.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload["counts"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
